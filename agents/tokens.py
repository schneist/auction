#!/usr/bin/env python3
"""Table of the article, "what a statement costs to produce": mean output tokens of a call under pivot and under
pay-as-bid, by model, on the 595 cases of the 80 large rounds. No runs; reads the rows of trials 42 and 44.

    python3 agents/tokens.py OUT.json

For the three models billed by the call also the ratio of the mean cost of a call (the second provider's calls
carry no cost in the result file).

Checks before anything is written (CLAUDE.md of ase, L#27): every cell has 595 calls; the cost of a cell, summed
over its rows, is the cost the trial wrote in its summary for all cases (to 0.0001 USD);
the means and ratios are those first computed on 9 December in the session and written into the review of the
drafts (ase, knowledge/o71/gegenpruefung-jaamas-geschichte.md), a computation that was not kept as a script.
One figure differs and is corrected here: the review has 4.34 for opus, the quotient of the rounded means
(995 / 229); from the exact means it is 4.36.
"""

from __future__ import annotations

import json
import sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
CELLS = [("haiku", "round42"), ("sonnet", "round42"), ("opus", "round42"), ("gemini-hydrogen-low", "round44")]
RULES = ["pivot", "pay-as-bid"]
CASES = 595
EARLIER = {"haiku": (614, 3366, "5.48", "2.84"), "sonnet": (295, 1041, "3.53", "1.65"), "opus": (229, 995, "4.36", "1.71"),
           "gemini-hydrogen-low": (648, 1641, "2.53", None)}          # review of 9 December: pivot, pay-as-bid, ratio, cost ratio


def main(out):
    result = []
    for bidder, trial in CELLS:
        data = json.loads((HERE / trial / "serie.json").read_text())
        row = {"model": bidder, "trial": trial}
        cost = {}
        for rule in RULES:
            rows = [r for r in data["rows"] if r["bidder"] == bidder and r["rule"] == rule]
            assert len(rows) == CASES, (bidder, rule, len(rows))
            tokens = Fraction(sum(r["outputTokens"] for r in rows), len(rows))
            cost[rule] = sum(Fraction(str(r["costUsd"] or 0)) for r in rows)
            (total,) = [s for s in data["summary"] if s["bidder"] == bidder and s["rule"] == rule and s["group"] == "alle"]
            assert total["statements"] == CASES, (bidder, rule, total["statements"])
            assert abs(cost[rule] - Fraction(str(total["costUsd"]))) <= Fraction(1, 10000), (bidder, rule, float(cost[rule]), total["costUsd"])
            row[rule] = {"calls": len(rows), "meanOutputTokens": round(float(tokens), 2), "costUsd": round(float(cost[rule]), 4)}
            row[rule + "Exact"] = tokens
        ratio = row["pay-as-bidExact"] / row["pivotExact"]
        row["outputRatio"] = f"{float(ratio):.2f}"
        row["costRatio"] = f"{float(cost['pay-as-bid'] / cost['pivot']):.2f}" if cost["pivot"] else None
        was = EARLIER[bidder]
        now = (round(row["pivotExact"]), round(row["pay-as-bidExact"]), row["outputRatio"], row["costRatio"])
        assert now == was, (bidder, now, was)
        del row["pivotExact"], row["pay-as-bidExact"]
        result.append(row)
        print(f"{bidder:20} pivot {now[0]:5} pay-as-bid {now[1]:5} ratio {now[2]} cost ratio {now[3]}")
    Path(out).write_text(json.dumps({"cases": CASES, "rows": result}, indent=1) + "\n")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
