#!/usr/bin/env python3
"""Trial 67, B: does a true figure stand in the question that tells it in parts? (Section 6.5.3 of the article; ase L#117)

    python3 agents/round67/zahlen_in_frage.py FRAGEN      FRAGEN: v67/fragen/zusammen of v67.tgz (branch rohdaten)

For every order of the 74 buyers and every figure it has (worth, cost of waiting, cost of being late) the number is looked for in the
question under the pivot rule, and apart from that in the lines of the buyer's own contracts. Prints the counts, no judgement.
"""
import json
import re
import sys
from pathlib import Path


def main(argv):
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    d = json.loads((Path(argv[0]) / "cases.json").read_text())
    rounds = {r["id"]: r for r in d["rounds"]}
    n = one = 0
    elsewhere, own = [], []
    for c in d["cases"]:
        if c["rule"] != "pivot":
            continue
        text = (Path(argv[0]) / "prompts" / f"{c['id']}.txt").read_text()
        head = "The buyer's orders and what its contracts say:"
        assert text.count(head) == 1, c["id"]
        contracts = text[text.index(head):].split("\n\n")[0]
        for o in rounds[c["round"]]["orders"][c["buyer"]]["orders"]:
            for kind, v in [("worth", o["value"])] + ([("waiting", o["waiting"]["amount"])] if "waiting" in o else []) + ([("late", o["deadline"]["lateCost"])] if "deadline" in o else []):
                n += 1
                word = rf"(?<![\d.]){v}(?!\d|\.\d)"
                if v == 1:
                    one += 1
                elif re.search(word, contracts):
                    own.append((c["id"], kind, v, [z for z in contracts.split("\n") if re.search(word, z)]))
                elif re.search(word, text):
                    elsewhere.append((c["id"], kind, v))
    print(f"figures of the 74 buyers: {n}; equal to 1, which cannot be split: {one}; of 2 or more and also a number of the buyer's own contracts: {len(own)}; "
          f"also a number elsewhere in the question (prices, durations, limits): {len(elsewhere)}")
    for x in own:
        print("  own contracts:", *x[:3], *x[3], sep=" | ")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
