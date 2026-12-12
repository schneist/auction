#!/usr/bin/env python3
"""Appendix F of the article: what the gain of the exchange over a queue consists of (trial 59) and what the
models state for the cost of time.

    python3 agents/anhang_f.py OUT.md

Nothing is computed anew: the script reads `round59/preisfindung.json` as `preisfindung.py` wrote it and prints
its tables (`preisfindung.tables`, the rows that script checks against the README), and the count of
`zeitangabe.py` (`zeitangabe.tables`). Checked before anything is written: the figures the article states (EXPECT,
typed from the README of the trial, a second way).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import preisfindung
import zeitangabe

HERE = Path(__file__).resolve().parent
# typed from the README of trial 59: share of the optimum and points over the queue by arrival
EXPECT = {"byWorth": (96.71, 0.47), "running": (98.13, 1.90), "smithRunning": (98.15, 1.92), "lowest": (95.73, -0.50), "best": (99.26, 3.02)}


def main(argv):
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    result = json.loads((HERE / "round59" / "preisfindung.json").read_text())
    by = {r["key"]: r for r in result["further"]["rules"]}
    assert len(by) == 14 and all((by[k]["pct"], by[k]["gain"]["points"]) == v for k, v in EXPECT.items()), "probe: the figures of the article"
    whole = next(g for g in result["groups"] if g["group"] == "all")
    assert (whole["queuePct"], whole["whole"], whole["listPct"], whole["discountSeen"]) == (96.24, 3.76, 99.56, 0.44), "probe: the whole gain"
    t = preisfindung.tables(result)
    heads = [i for i, l in enumerate(t) if l.startswith("| rounds | number |") or l.startswith("| the queue, each order") or l.startswith("| rounds in which")]
    assert len(heads) == 5, heads
    parts = [t[a:b] for a, b in zip(heads, heads[1:] + [len(t)])]
    L = ["## Appendix F: what the gain over a queue consists of (trial 59)", "",
         "A calculation on the 80 large rounds at true statements, supplier bids fixed, no model call. Every surplus is the true worth of the orders done less their waiting less what "
         "the suppliers' bids ask, as a share of the optimum; points are points of the optimum. The queue serves each order for itself at list prices; \"by arrival\" is the mean of 200 "
         "drawn sequences of arrival a round. An interval is the 2.5 % and 97.5 % point of 10 000 draws of the rounds with replacement. In the tables \"order of service\" and \"drawn "
         "orders\" name the sequence in which the queue serves the orders, and a \"rule of thumb\" is a priority rule of the article.", "",
         "**Table F.1.** The gain in three parts along a first path: the queue by arrival, the queue by worth (highest first), the clearing at list prices, the optimum.", ""] + parts[0] + ["",
         "**Table F.2.** Counts to Table F.1.", ""] + parts[1] + ["",
         "**Table F.3.** The same queue served by thirteen priority rules and in the best of the 200 drawn sequences of each round. The first rule was fixed before its result, the "
         "others were tried after it; the last two divide the cost of waiting by the order's shortest run time (for every stage the quickest supplier, the queue empty). The last row "
         "is chosen after the fact, a lower bound on what the best sequence reaches.", ""] + parts[2] + ["",
         "**Table F.4.** A second path, over the contract net (it sees the discount, not the worth).", ""] + parts[3] + ["",
         "**Table F.5.** Rounds in which the sequence moves nothing, and the queue by worth against the queue by arrival.", ""] + parts[4] + ["",
         "The shares of the thirteen rules and of the best drawn sequence are asserted in the script against the output of readers who computed them with scripts of their own.", "",
         "**Table F.6.** What the models state for the cost of time (the amount of a cost of waiting, or the late cost of a deadline), by price of a statement: a count on the stored "
         "statements. On the 80 rounds the directions under pay-as-bid were not written, so the three rules stand side by side on the 16 repeated rounds only.", ""] + zeitangabe.tables(zeitangabe.count()) + ["",
         "Not counted: by how much a stated cost of time departs from the true one, and what that does to the sequence of the clearing."]
    Path(argv[0]).write_text("\n".join(L) + "\n")
    print(f"{len(L)} lines to {argv[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
