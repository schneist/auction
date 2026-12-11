#!/usr/bin/env python3
"""Trial 55: the questions, taken from those of trials 53 and 54 (no model call).

    python3 agents/wechsel_fragen.py FRAGEN53 FRAGEN54 OUT [SPEC.json]

FRAGEN53 and FRAGEN54 are the folders `melden_gross.py fragen` writes for `round53/spec.json` (first wording) and
`round54/spec.json` (second wording). Writes OUT/fragen-erste and OUT/fragen-zweite (the 315 cases of
"pivot-covered" each, the prompts byte for byte) and OUT/listen/teil0.txt to teil4.txt (the cases in 5 parts, the
same for both wordings). Checks: the same 315 cases in the same order under both wordings; the two prompts of a
case differ in exactly one line, the one that begins "What you pay: ". Prints a SHA-256 over case names and
prompts of each wording; with SPEC.json these must be the ones recorded there (`round55/spec.json`), so that
questions written anew are known to be the ones prepared.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

RULE, PARTS = "pivot-covered", 5


def main(argv):
    if len(argv) not in (3, 4):
        print(__doc__, file=sys.stderr)
        return 2
    out, sums, order = Path(argv[2]), {}, None
    for name, src in (("erste", Path(argv[0])), ("zweite", Path(argv[1]))):
        data = json.loads((src / "cases.json").read_text())
        data["cases"] = [c for c in data["cases"] if c["rule"] == RULE]
        ids = [c["id"] for c in data["cases"]]
        assert len(ids) == 315 and (order is None or order == ids), ("the same 315 cases in the same order", name, len(ids))
        order = ids
        to = out / f"fragen-{name}"
        (to / "prompts").mkdir(parents=True, exist_ok=True)
        (to / "cases.json").write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", newline="\n")
        h = hashlib.sha256()
        for i in ids:
            shutil.copyfile(src / "prompts" / f"{i}.txt", to / "prompts" / f"{i}.txt")
            h.update(i.encode() + b"\0" + (to / "prompts" / f"{i}.txt").read_bytes() + b"\0")
        assert len(list((to / "prompts").iterdir())) == 315, ("no other prompt in the folder", name)
        sums[name] = h.hexdigest()
    for i in order:
        a, b = ((out / f"fragen-{w}" / "prompts" / f"{i}.txt").read_text().split("\n") for w in ("erste", "zweite"))
        differ = [(x, y) for x, y in zip(a, b) if x != y]
        assert len(a) == len(b) and len(differ) == 1 and all(x.startswith("What you pay: ") for x in differ[0]), ("the wordings differ in the line of the rule only", i)
    (out / "listen").mkdir(exist_ok=True)
    for k in range(PARTS):
        (out / "listen" / f"teil{k}.txt").write_text("\n".join(order[k::PARTS]) + "\n", newline="\n")
    print(json.dumps({"cases": len(order), "parts": PARTS, "sha256OfCaseNamesAndPrompts": sums}, indent=1, sort_keys=True))
    if len(argv) == 4:
        said = json.loads(Path(argv[3]).read_text())["questions"]["sha256OfCaseNamesAndPrompts"]
        assert said == sums, ("the questions are not the ones recorded in the spec", said, sums)
        print(f"the questions are those recorded in {argv[3]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
