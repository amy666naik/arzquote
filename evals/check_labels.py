"""Go through the labels one by one and confirm them. A test set is only as good as the person who checked it.

    python -m evals.check_labels               Arabic, Hinglish and Urdu messages that nobody has checked yet
    python -m evals.check_labels --lang en     the English ones
"""

from __future__ import annotations

import argparse
import json
from datetime import date

from arzquote.catalog import DATA, get

PATH = DATA / "golden.jsonl"


def describe(expect: dict) -> str:
    if expect["intent"] == "other":
        return "  not a price request"
    lines = []
    for i in expect["items"]:
        if "sku" in i:
            what, unit = get(i["sku"]).name["en"], get(i["sku"]).unit
        elif "candidates" in i:
            what, unit = "ask which: " + " or ".join(get(s).name["en"] for s in i["candidates"]), ""
        else:
            what, unit = f"{i['unknown']} (we don't sell this)", ""
        lines.append(f"  {i['qty'] if i['qty'] is not None else 'no quantity'} {unit}  {what}")
    lines += [f"  {k}: {expect[k]}" for k in ("emirate", "pickup", "needed_by", "payment", "company", "trn") if expect[k]]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--lang", choices=("en", "ar", "hi"), nargs="*", default=["ar", "hi"])
    langs = parser.parse_args().lang
    rows = [json.loads(line) for line in PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    todo = [r for r in rows if r["lang"] in langs and not r["checked"]]
    print(f"{len(todo)} to check. Enter = the label is right, n = it is wrong, q = stop here.\n")
    wrong = []
    for number, row in enumerate(todo, 1):
        print(f"[{number}/{len(todo)}] {row['id']}, sent {date.fromisoformat(row['received']):%A %d %b %Y}\n{row['text']}\n{describe(row['expect'])}")
        answer = input("> ").strip().lower()
        print()
        if answer == "q":
            break
        if answer == "n":
            wrong.append(row["id"])
        else:
            row["checked"] = True
    PATH.write_text("".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in rows), encoding="utf-8")
    done = sum(r["checked"] for r in rows)
    print(f"Saved. {done} of {len(rows)} labels checked." + (f" Fix these in {PATH.name}, then run it again: {', '.join(wrong)}" if wrong else ""))


if __name__ == "__main__":
    main()
