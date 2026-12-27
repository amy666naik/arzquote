"""Write the results tables in the README from the saved results, so the README can't drift from the code.

    python -m evals.report             update the README
    python -m evals.report --check     fail if the README is out of date
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from arzquote.business import DATA, every, load

from .run import RESULTS

README = Path(__file__).resolve().parent.parent / "README.md"
START, END = "<!-- results:start -->", "<!-- results:end -->"
SETS = {"test": "clean", "hard": "messy"}
LANGUAGES = {"en": "English", "ar": "Arabic", "hi": "Hinglish and Urdu"}


def called(reader: str) -> str:
    return "Rules, no AI" if reader == "rules" else reader.replace("-", " ").title().replace("Flash Lite", "Flash-Lite")


def row(*cells: str) -> str:
    return f"| {' | '.join(cells)} |"


def tables() -> str:
    saved = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(RESULTS.glob("*/*.json"))]
    saved = {(r["business"], r["split"], r["reader"]): r for r in saved if r["split"] in SETS}
    readers = sorted({reader for *_, reader in saved}, key=lambda name: (name != "rules", name))
    out = [row("Company", "Messages", *map(called, readers)), row(*["---"] * (2 + len(readers)))]
    for business in every():
        for split, name in SETS.items():
            results = [saved.get((business, split, reader)) for reader in readers]
            count = next((r["overall"]["messages"] for r in results if r), 0)
            if count:
                out.append(row(load(business).label if split == "test" else "", f"{count} {name}",
                               *(str(r["overall"]["whole_message_right"]) if r else "not run" for r in results)))
    out.append(row("**All**", "", *(total(r for (_, _, name), r in saved.items() if name == reader) for reader in readers)))

    out += ["", row("Language", *map(called, readers)), row(*["---"] * (1 + len(readers)))]
    for code, name in LANGUAGES.items():
        out.append(row(name, *(total(({"overall": r["by_language"][code]} for (_, _, who), r in saved.items() if who == reader), bold=False)
                               for reader in readers)))

    silent = ", ".join(f"{called(reader)} {sum(r['overall']['wrong_but_not_flagged'] for (_, _, who), r in saved.items() if who == reader)}" for reader in readers)
    out += ["", f"Wrong product or quantity with no warning to staff: {silent}."]
    speeds = {}
    for reader in readers:                                   # the median of each set, averaged over all the messages
        timed = [(r["speed"]["p50_ms"], r["overall"]["messages"]) for (_, _, who), r in saved.items() if who == reader and "speed" in r]
        if timed:
            speeds[reader] = sum(ms * n for ms, n in timed) / sum(n for _, n in timed) / 1000
    if speeds:
        out += ["", "Typical time for one message: " + ", ".join(f"{called(who)} {seconds:.1f} seconds" for who, seconds in speeds.items()) + "."]
    labels = [json.loads(line) for b in every() for line in (DATA / b / "golden.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    checked = sum(r["checked"] for r in labels)
    if checked:
        out += ["", f"{checked} of the {len(labels)} answers have been checked by hand, one by one."]
    return "\n".join(out)


def total(results, bold: bool = True) -> str:
    results = list(results)
    right, of = (sum(r["overall"][k] for r in results) for k in ("whole_message_right", "messages"))
    text = f"{right} of {of} ({100 * right / of:.0f}%)" if of else ""
    return f"**{text}**" if bold else text


def main() -> int:
    text = README.read_text(encoding="utf-8")
    new = f"{text.split(START)[0]}{START}\n{tables()}\n{END}{text.split(END)[1]}"
    if "--check" in sys.argv:
        print("README matches the results." if new == text else "README is out of date. Run: python -m evals.report")
        return 0 if new == text else 1
    README.write_text(new, encoding="utf-8")
    print("README updated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
