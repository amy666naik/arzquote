"""Write the results table in the README from the saved results, so the README can't drift from the code.

    python -m evals.report             update the README
    python -m evals.report --check     fail if the README is out of date
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from arzquote.catalog import DATA

from .run import RESULTS

README = Path(__file__).resolve().parent.parent / "README.md"
START, END = "<!-- results:start -->", "<!-- results:end -->"
SETS = {"test": "Clean", "hard": "Messy"}


def cell(s: dict) -> str:
    return f"{s['whole_message_right']} of {s['messages']} ({s['whole_message_pct']:.0f}%)"


def table() -> str:
    saved = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(RESULTS.glob("*.json"))]
    saved.sort(key=lambda r: r["reader"] != "rules")         # the baseline comes first
    rows = ["| Messages | Reader | All | English | Arabic | Hinglish and Urdu | Wrong items, no warning |", "|---|---|---|---|---|---|---|"]
    for split, name in SETS.items():
        for r in [r for r in saved if r["split"] == split]:
            lang = r["by_language"]
            rows.append(f"| {name} | {'Rules, no model' if r['reader'] == 'rules' else '`' + r['reader'] + '`'} | **{cell(r['overall'])}** | {cell(lang['en'])} | "
                        f"{cell(lang['ar'])} | {cell(lang['hi'])} | {r['overall']['wrong_but_not_flagged']} |")
    for r in [r for r in saved if r["reader"] != "rules" and r["split"] == "test"]:
        speed, tokens = r["speed"], r["tokens_per_message"]
        used = f" and used about {tokens['in']:,} tokens in and {tokens['out']:,} out" if tokens["in"] else ""
        rows += ["", f"`{r['reader']}` took {speed['p50_ms'] / 1000:.1f} seconds on a typical message{used}."]
    labels = [json.loads(line) for line in (DATA / "golden.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    checked = sum(r["checked"] for r in labels)
    if checked:
        rows += ["", f"{checked} of the {len(labels)} labels have been checked by hand, one by one."]
    return "\n".join(rows)


def main() -> int:
    text = README.read_text(encoding="utf-8")
    before, after = text.split(START)[0], text.split(END)[1]
    new = f"{before}{START}\n{table()}\n{END}{after}"
    if "--check" in sys.argv:
        print("README matches the results." if new == text else "README is out of date. Run: python -m evals.report")
        return 0 if new == text else 1
    README.write_text(new, encoding="utf-8")
    print("README updated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
