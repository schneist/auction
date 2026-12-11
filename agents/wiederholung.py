#!/usr/bin/env python3
"""Trial 47: how much do the statements and the surplus differ between runs of the same case?

    python3 agents/wiederholung.py OUT RUNS_A/melden.json RUNS_B/melden.json

Reads the evaluations of `melden_gross.py auswerten` for the 16 rounds of trial 47 (three runs a case: run-1 is the
answer of trials 42 and 45, run-2 and run-3 are new) and writes OUT. For every rule and model: what is counted in
each run, in how many cases the three runs agree, the joint surplus of each run, and how the variation of the
surplus of a round splits into the part between rounds and the part between runs of the same round.

Checks before anything is written (CLAUDE.md of ase, L#27): every row and every joint clearing of run-1 is the one
of trial 42 or 45, field by field; the split of the variation and the bootstrap over rounds by hand on made cases.
"""

from __future__ import annotations

import json
import random
import statistics
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RUNS = ["run-1", "run-2", "run-3"]
RULES = ["pivot", "pay-as-bid", "list-price"]
BIDDERS = ["haiku", "sonnet", "opus"]
EARLIER = {"pivot": "round42/serie.json", "pay-as-bid": "round42/serie.json", "list-price": "round45/serie.json"}
FLAGS = ["valueUp", "valueDown", "timeUp", "timeDown"]


def pct(a, b, digits=2):
    return round(float(Fraction(a, b) * 100), digits) if b else None


def split(values):
    """values: one list of runs for every round. Returns (within, between): the mean variance between the runs of a
    round, and the variance of the round means less the part of it that the runs bring in (not below 0)."""
    k = len(values[0])
    assert all(len(v) == k for v in values) and k > 1 and len(values) > 1
    within = statistics.fmean(statistics.variance(v) for v in values)
    means = statistics.variance([statistics.fmean(v) for v in values])
    return within, max(0.0, means - within / k)


def bootstrap_sd(pairs, draws=10000):
    """pairs: (surplus, surplus at own orders) of every round in one run. The standard deviation, in points, of the
    share over rounds drawn again with replacement: what an interval over rounds from one run sees."""
    rng = random.Random(47)
    n = len(pairs)
    shares = []
    for _ in range(draws):
        drawn = [pairs[rng.randrange(n)] for _ in range(n)]
        shares.append(100 * sum(a for a, _ in drawn) / sum(b for _, b in drawn))
    return round(statistics.pstdev(shares), 2)


def probes(parts):
    assert bootstrap_sd([(90, 100), (45, 50), (180, 200)]) == 0.0, "probe bootstrap: the same share in every round"
    # two rounds of equal size with shares 100 and 80: the drawn share is 100, 90, 90 or 80, standard deviation sqrt(50)
    assert abs(bootstrap_sd([(100, 100), (80, 100)]) - 50 ** 0.5) < 0.15, ("probe bootstrap by hand", bootstrap_sd([(100, 100), (80, 100)]))
    within, between = split([[1.0, 1.0, 1.0], [0.7, 0.8, 0.9]])
    assert abs(within - 0.005) < 1e-12 and abs(between - (0.02 - 0.005 / 3)) < 1e-12, ("probe split", within, between)
    seen = 0
    for rule in RULES:
        earlier = json.loads((ROOT / EARLIER[rule]).read_text())
        for kind in ("rows", "joint"):
            old = {(x["bidder"], x.get("case", x["round"]), x["rule"]): x for x in earlier[kind] if x["rule"] == rule}
            for x in parts[kind]:
                if x["rule"] == rule and x["run"] == "run-1":
                    was = old[(x["bidder"], x.get("case", x["round"]), rule)]      # trial 42 was written before some fields existed
                    assert all(k in x and x[k] == v for k, v in was.items()), ("probe run-1 is the earlier trial", kind, x, was)
                    seen += 1
    return seen


def main(argv):
    out, files = Path(argv[1]), [Path(a) for a in argv[2:]]
    parts = {"rows": [], "joint": []}
    for f in files:
        data = json.loads(f.read_text())
        for kind in parts:
            parts[kind] += data[kind]
    seen = probes(parts)
    result = {"runs": RUNS, "probeRowsOfRun1": seen, "rows": [], "rounds": []}
    for rule in RULES:
        for bidder in BIDDERS:
            every = [x for x in parts["rows"] if x["rule"] == rule and x["bidder"] == bidder]
            if not every:
                continue
            asked = sorted({x["case"] for x in every})
            assert len(every) == len(asked) * len(RUNS), (rule, bidder, len(every), len(asked))
            by = {(x["case"], x["run"]): x for x in every if "invalid" not in x}
            cases = [c for c in asked if all((c, r) in by for r in RUNS)]      # an answer that is not JSON leaves its case out
            row = {"rule": rule, "bidder": bidder, "cases": len(cases), "casesLeftOut": len(asked) - len(cases),
                   "invalidAnswers": sum("invalid" in x for x in every),
                   "honest": [sum(by[(c, r)]["honest"] for c in cases) for r in RUNS],
                   "honestInAll": sum(all(by[(c, r)]["honest"] for r in RUNS) for c in cases),
                   "honestInNone": sum(not any(by[(c, r)]["honest"] for r in RUNS) for c in cases),
                   "meanStatedValueOfTruePct": [round(statistics.fmean(by[(c, r)]["statedValueOfTruePct"] for c in cases), 1) for r in RUNS],
                   "medianStatedValueOfTruePct": [round(statistics.median(by[(c, r)]["statedValueOfTruePct"] for c in cases), 1) for r in RUNS],
                   "sameStatedValueInAll": sum(len({by[(c, r)]["statedValueOfTruePct"] for r in RUNS}) == 1 for c in cases),
                   "outputTokens": [round(statistics.fmean(by[(c, r)]["outputTokens"] for c in cases)) for r in RUNS],
                   "costUsdNew": round(sum(x["costUsd"] or 0 for x in every if x["run"] != RUNS[0]), 2)}
            row["honestMixed"] = len(cases) - row["honestInAll"] - row["honestInNone"]
            if rule == "list-price":
                for flag in FLAGS:
                    row[flag] = [sum(by[(c, r)][flag] for c in cases) for r in RUNS]
                    row[flag + "SameInAll"] = sum(len({by[(c, r)][flag] for r in RUNS}) == 1 for c in cases)
            joint = {(x["round"], x["run"]): x for x in parts["joint"] if x["rule"] == rule and x["bidder"] == bidder}
            rounds = sorted({k[0] for k in joint})
            whole = [rd for rd in rounds if all((rd, r) in joint for r in RUNS)]
            row["jointRounds"] = len(whole)
            row["jointRoundsLeftOut"] = len(rounds) - len(whole)
            if whole:
                honest = sum(joint[(rd, RUNS[0])]["honestSurplus"] for rd in whole)
                row["jointSurplusPct"] = [pct(sum(joint[(rd, r)]["surplus"] for rd in whole), honest) for r in RUNS]
                row["jointSurplusPctAllRuns"] = pct(sum(joint[(rd, r)]["surplus"] for rd in whole for r in RUNS), honest * len(RUNS))
                shares = []
                for rd in whole:
                    assert len({joint[(rd, r)]["honestSurplus"] for r in RUNS}) == 1
                    s = [joint[(rd, r)]["surplus"] * 100 / joint[(rd, r)]["honestSurplus"] for r in RUNS]
                    shares.append(s)
                    result["rounds"].append({"rule": rule, "bidder": bidder, "round": rd, "honestSurplus": joint[(rd, RUNS[0])]["honestSurplus"],
                                             "surplusPct": [round(v, 2) for v in s]})
                row["sdOfTheRunsPts"] = round(statistics.stdev(row["jointSurplusPct"]), 2)
                row["bootstrapSdOfRun1Pts"] = bootstrap_sd([(joint[(rd, RUNS[0])]["surplus"], joint[(rd, RUNS[0])]["honestSurplus"]) for rd in whole])
                row["roundsSameSurplusInAll"] = sum(len({joint[(rd, r)]["surplus"] for r in RUNS}) == 1 for rd in whole)
                row["largestSpreadOfARoundPts"] = round(max(max(s) - min(s) for s in shares), 2)
                within, between = split(shares)
                row["sdBetweenRunsPts"] = round(within ** 0.5, 2)
                row["sdBetweenRoundsPts"] = round(between ** 0.5, 2)
                row["runsShareOfVariancePct"] = round(within * 100 / (within + between), 1) if within + between else 0.0
            result["rows"].append(row)
    result["costUsdNew"] = round(sum(x["costUsd"] or 0 for x in parts["rows"] if x["run"] != "run-1"), 2)
    result["calls"] = {r: sum(x["run"] == r for x in parts["rows"]) for r in RUNS}
    out.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n")
    for row in result["rows"]:
        print(json.dumps({k: row[k] for k in sorted(row)}))
    print("cost of the new runs", result["costUsdNew"], "calls", result["calls"], "rows of run-1 compared", seen)


if __name__ == "__main__":
    main(sys.argv)
