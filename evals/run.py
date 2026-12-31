"""Score a reader against the labelled messages.

    python -m evals.run                          rules reader on the held-out test messages
    python -m evals.run --split hard             typos, slang, corrections, Arabizi, Urdu script and tricks
    python -m evals.run --split dev              the messages the rules were written against
    python -m evals.run --reader llm             the model set in .env (answers are cached, so a stopped run can resume)
    python -m evals.run --models                 list the models your key can use
    python -m evals.run --check                  fail if the saved result no longer matches the code

Add --business NAME to score another company. NAME is a folder in data/.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import time
from datetime import date
from decimal import Decimal
from pathlib import Path

import httpx
from rapidfuzz import fuzz

from arzquote.business import DATA, DEFAULT, every, use
from arzquote.catalog import get, to_selling_units
from arzquote.env import load_env
from arzquote.extract_llm import Settings
from arzquote.models import Draft, ItemAsk
from arzquote.pipeline import make_draft
from arzquote.text import normalise

RESULTS = Path(__file__).parent / "results"
FIELDS = ("language", "zone", "pickup", "needed_by", "payment", "company", "tax_id")
READING_FLAGS = {"invented_qty", "odd_qty", "invented_tax_id", "unused_number", "place_differs"}
LANGS = ("en", "ar", "hi")


def load(split: str, business: str = DEFAULT) -> list[dict]:
    file = DATA / business / "golden.jsonl"
    if not file.exists():
        sys.exit(f"There is nothing to score yet. Put some messages and their right answers in data/{business}/golden.jsonl.")
    rows = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [r for r in rows if r["split"] == split]


def quantity(item: ItemAsk) -> int | float | None:
    """The quantity in selling units, so '3 tons' and '282 bars' count as the same answer."""
    if item.qty is None:
        return None
    product = get(item.sku) or get(item.candidates[0] if item.candidates else None)
    if product is None:
        return item.qty
    return to_selling_units(product, Decimal(str(item.qty)), item.unit)


def same_product(want: dict, item: ItemAsk) -> bool:
    if "sku" in want:
        return item.sku == want["sku"]
    if "candidates" in want:
        return not item.sku and set(item.candidates) == set(want["candidates"])
    words = {w for w in re.findall(r"[^\W_]{3,}", normalise(want["unknown"]))}
    return not item.sku and not item.candidates and bool(words & set(re.findall(r"[^\W_]{3,}", normalise(item.said))))


def score(row: dict, draft: Draft) -> dict:
    want, got = {**row["expect"], "language": row["lang"]}, draft.inquiry
    left, matched, right_qty, misses = list(got.items), 0, 0, []
    for w in want["items"]:
        name = w.get("sku") or w.get("unknown") or "/".join(w["candidates"])
        hits = [i for i in left if same_product(w, i)]
        hit = next((i for i in hits if quantity(i) == w["qty"]), hits[0] if hits else None)
        if hit is None:
            misses.append(f"missed {name}")
            continue
        left.remove(hit)
        matched += 1
        if quantity(hit) == w["qty"]:
            right_qty += 1
        else:
            misses.append(f"{name}: read {quantity(hit)}, should be {w['qty']}")
    misses += [f"added {i.sku or '/'.join(i.candidates) or i.said}" for i in left]
    items_ok = not misses
    unasked = [m for m in misses if ": read None," not in m]      # a missing quantity is asked for, so it can't slip through
    intent_ok = got.intent == want["intent"]
    if not intent_ok:
        misses.append(f"read as '{got.intent}'")
    fields = {}
    for name in FIELDS:
        a, b = want[name], getattr(got, name)
        b = b.isoformat() if isinstance(b, date) else b
        fields[name] = (a == b) if name != "company" or not (a and b) else fuzz.ratio(normalise(a), normalise(b)) >= 90
        if not fields[name]:
            misses.append(f"{name}: read {b}, should be {a}")
    return {"id": row["id"], "lang": row["lang"], "text": row["text"], "ok": intent_ok and items_ok and all(fields.values()),
            "intent_ok": intent_ok, "items_ok": items_ok, "wanted": len(want["items"]), "found": len(got.items),
            "matched": matched, "right_qty": right_qty, "fields": fields, "misses": misses, "status": draft.status,
            "unflagged": bool(draft.lines) and bool(unasked) and draft.status != "check",
            "false_alarm": items_ok and any(f.code in READING_FLAGS for f in draft.flags),
            "ignored": want["intent"] == "quote" and got.intent == "other",
            "removed": sum(f.code.startswith("invented") for f in draft.flags),
            "read_by": draft.read_by, "ms": draft.ms, "tokens_in": draft.tokens_in, "tokens_out": draft.tokens_out}


def summarise(scored: list[dict]) -> dict:
    n = len(scored)
    wanted, found, matched = (sum(s[k] for s in scored) for k in ("wanted", "found", "matched"))
    precision, recall = matched / found if found else 0, matched / wanted if wanted else 0
    share = lambda count, of: round(100 * count / of, 1) if of else None  # noqa: E731
    return {
        "messages": n,
        "whole_message_right": sum(s["ok"] for s in scored), "whole_message_pct": share(sum(s["ok"] for s in scored), n),
        "intent_pct": share(sum(s["intent_ok"] for s in scored), n),
        "item_f1": round(100 * 2 * precision * recall / (precision + recall), 1) if precision + recall else 0.0,
        "quantity_pct": share(sum(s["right_qty"] for s in scored), wanted),
        "field_pct": {f: share(sum(s["fields"][f] for s in scored), n) for f in FIELDS},
        "wrong_but_not_flagged": sum(s["unflagged"] for s in scored),
        "requests_ignored": sum(s["ignored"] for s in scored),
        "false_alarms": sum(s["false_alarm"] for s in scored),
        "invented_values_removed": sum(s["removed"] for s in scored),
    }


class ModelDidNotAnswer(RuntimeError):
    """The very first call failed, so there is no point in trying the rest."""


def list_models(settings: Settings) -> list[str]:
    headers = {"Authorization": f"Bearer {settings.api_key}"} if settings.api_key else {}
    answer = httpx.get(f"{settings.base_url}/models", headers=headers, timeout=30)
    answer.raise_for_status()
    return sorted(m["id"].removeprefix("models/") for m in answer.json()["data"])


def run(split: str, settings: Settings | None, per_minute: int, client: httpx.Client | None = None, business: str = DEFAULT) -> dict:
    scored = []
    for row in load(split, business):
        start = time.monotonic()
        draft = make_draft(row["text"], date.fromisoformat(row["received"]), settings, client, use_cache=True, business=business)
        with use(business):
            scored.append(score(row, draft))
        if settings:
            failure = next((f.text for f in draft.flags if f.code == "fallback"), None)
            if failure and len(scored) == 1:
                raise ModelDidNotAnswer(failure)
            print(f"{row['id']}  {failure or ('right' if scored[-1]['ok'] else 'wrong')}  {draft.ms} ms", flush=True)
            if not draft.cached:                           # stay under the free tier's calls per minute
                time.sleep(max(0.0, 60 / per_minute - (time.monotonic() - start)))
    out = {"business": business, "reader": settings.model if settings else "rules", "split": split, "overall": summarise(scored),
           "by_language": {lang: summarise([s for s in scored if s["lang"] == lang]) for lang in LANGS}}
    if settings:
        live = [s for s in scored if s["read_by"] == settings.model]
        out["model_unavailable"] = sum(s["read_by"] != settings.model for s in scored)
        out["speed"] = {"p50_ms": round(statistics.median(s["ms"] for s in live)) if live else None,
                        "slowest_ms": max((s["ms"] for s in live), default=None)}
        out["tokens_per_message"] = {"in": round(statistics.mean(s["tokens_in"] for s in scored)),
                                     "out": round(statistics.mean(s["tokens_out"] for s in scored))}
    out["mistakes"] = [{"id": s["id"], "text": s["text"], "misses": s["misses"], "flagged": s["status"] == "check"}
                       for s in scored if not s["ok"]]
    return out


def show(result: dict) -> None:
    print(f"\n{result['reader']} on the {result['split']} messages for {result['business']}")
    print(f"{'':12}{'messages':>9}{'all right':>11}{'items F1':>10}{'quantity':>10}{'unflagged':>11}{'ignored':>9}{'false alarm':>13}")
    for name, s in [("all", result["overall"]), *((k, v) for k, v in result["by_language"].items() if v["messages"])]:
        print(f"{name:12}{s['messages']:>9}{s['whole_message_right']:>5} ({s['whole_message_pct']:.0f}%){s['item_f1']:>10}"
              f"{s['quantity_pct'] or 0:>9}%{s['wrong_but_not_flagged']:>11}{s['requests_ignored']:>9}{s['false_alarms']:>13}")
    print("fields:", ", ".join(f"{k} {v}%" for k, v in result["overall"]["field_pct"].items()))
    for m in result["mistakes"]:
        print(f"  {m['id']}: {'; '.join(m['misses'])}")


def finish(result: dict, check: bool = False) -> int:
    """Show a result, then save it, or compare it with the saved one."""
    show(result)
    path = RESULTS / result["business"] / f"{re.sub(r'[^a-z0-9.]+', '-', result['reader'].lower())}_{result['split']}.json"     # one file per model
    if check:
        same = path.exists() and json.loads(path.read_text(encoding="utf-8")) == json.loads(json.dumps(result))
        print("\nSaved result matches." if same else "\nThe saved result is out of date. Run this again without --check.")
        return 0 if same else 1
    if result.get("model_unavailable"):
        print(f"\nNot saved: the model did not answer {result['model_unavailable']} messages, so the rules reader stood in. "
              "Run the same command again later; finished messages are cached.")
        return 1
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"\nSaved to {path}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reader", choices=("rules", "llm"), default="rules")
    parser.add_argument("--business", choices=every(), default=DEFAULT, help="which company to score")
    parser.add_argument("--split", choices=("dev", "test", "hard"), default="test")
    parser.add_argument("--per-minute", type=int, default=10, help="most model calls per minute, for free-tier limits")
    parser.add_argument("--models", action="store_true", help="list the models your key can use, then stop")
    parser.add_argument("--check", action="store_true", help="compare with the saved result instead of saving")
    args = parser.parse_args()
    load_env()
    settings = None
    if args.reader == "llm" or args.models:
        settings = Settings.from_env()
        if settings is None:
            print("Add a model to .env first: LLM_BASE_URL, LLM_MODEL and LLM_API_KEY. See .env.example.")
            return 2
        settings.waits = (10, 30, 60)
    if args.models:
        try:
            print("\n".join(list_models(settings)))
        except (httpx.HTTPError, KeyError, ValueError) as error:
            print(f"Could not list the models ({type(error).__name__}). Check LLM_BASE_URL and LLM_API_KEY in .env.")
            return 1
        return 0
    try:
        result = run(args.split, settings, args.per_minute, business=args.business)
    except ModelDidNotAnswer as error:
        print(f"Stopped at the first message. {error}\nTo see which models your key can use: python -m evals.run --models")
        return 1
    return finish(result, args.check)


if __name__ == "__main__":
    sys.exit(main())
