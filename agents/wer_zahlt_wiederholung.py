#!/usr/bin/env python3
"""Trial 52: the series of trial 50 three times. What of the table "who pays" holds from run to run?

    python3 agents/wer_zahlt_wiederholung.py MELDEN.json [MELDEN.json ...] OUT.json

The MELDEN.json together (one for each model, or one for all) are the evaluation of `melden_gross.py auswerten` on the answers of trial 50 with two further runs of
every case (run-1 is the answer of trial 50, run-2 and run-3 are new; same prompts). For every rule and model, in
each run: what the table of trial 50 counts (own orders, a worth below the true one, statements that gain or lose,
the surplus with all buyers at once, rounds at the optimum, the balance). Across the runs: in how many cases the
three runs agree, the standard deviation of the surplus between the runs next to what the bootstrap over rounds of
one run sees, and how the variation of a round's surplus splits into rounds and runs (`wiederholung.split`).

Checks before anything is written (CLAUDE.md of ase, L#27): every row and joint clearing of run-1 is that of trial 50
(`round50/serie.json`), field by field; the cells of run-1 are those of `round50/wer-zahlt.json`, which another
script made; in every run the optimum of a round and the balance at the true orders are those of trial 43; the
agreement counts on a case made by hand, and against the counts of the single runs.
"""
from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import abbildung1  # noqa: E402
import wiederholung  # noqa: E402

RUNS = ["run-1", "run-2", "run-3"]
RULES = ["pivot-list", "pivot-fee", "pivot-covered"]
MODELS = ["haiku", "sonnet", "opus"]
SAME_AS_TRIAL_50 = {"ownOrders": "ownOrders", "worthBelow": "worthBelow", "gains": "gains", "loses": "loses",
                    "surplusPct": "surplusPct", "roundsAtOptimum": "roundsAtOptimum", "balance": "balance",
                    "roundsShort": "roundsShort", "shortfall": "shortfall"}


def agreement(by, cases, key):
    """In how many cases the flag `key` is set in all runs, in none, in some."""
    every = sum(all(by[(c, r)][key] for r in RUNS) for c in cases)
    none = sum(not any(by[(c, r)][key] for r in RUNS) for c in cases)
    return {"inAll": every, "inNone": none, "mixed": len(cases) - every - none}


def same_if_independent(by, cases, key):
    """How many cases would carry the same flag in all runs if a run set it by chance at its own rate."""
    rate = [sum(by[(c, r)][key] for c in cases) / len(cases) for r in RUNS]
    every, none = 1.0, 1.0
    for p in rate:
        every, none = every * p, none * (1 - p)
    return round(len(cases) * (every + none), 1)


def cell(rows, joint, rounds, was):
    """The figures of one rule, model and run, as `wer_zahlt.table` counts them. rows: the valid statements; joint:
    round -> joint clearing, only for rounds where every statement of the run is valid."""
    pairs = [(joint[r]["surplus"], joint[r]["honestSurplus"]) for r in rounds if r in joint]
    for r in rounds:
        if r in joint:
            assert joint[r]["honestSurplus"] == was[r]["optimum"], ("the optimum as trial 43", r)
    short = [joint[r]["balance"] for r in rounds if r in joint and joint[r]["balance"] < 0]
    return {"statements": len(rows), "ownOrders": sum(r["honest"] for r in rows), "worthBelow": sum(r["valueDown"] for r in rows),
            "gains": sum(r["gain"] > 0 for r in rows), "loses": sum(r["gain"] < 0 for r in rows),
            "largestGain": max(r["gain"] for r in rows), "largestLoss": -min(r["gain"] for r in rows),
            "jointRounds": len(pairs), "surplusPct": round(abbildung1.share(pairs), 2),
            "roundsAtOptimum": sum(a == b for a, b in pairs), "balance": sum(joint[r]["balance"] for r in rounds if r in joint),
            "roundsShort": len(short), "shortfall": -sum(short),
            "meanOutputTokens": round(sum(r["outputTokens"] for r in rows) / len(rows)),
            "costUsd": round(sum(r["costUsd"] or 0 for r in rows), 4)}


def probes(data, rounds, was):
    made = {"a": (True, True, True), "b": (False, False, False), "c": (True, False, True), "d": (False, False, True)}
    by = {(c, r): {"flag": v} for c, flags in made.items() for r, v in zip(RUNS, flags)}
    assert agreement(by, list(made), "flag") == {"inAll": 1, "inNone": 1, "mixed": 2}, "probe agreement by hand"
    five = {"a": (True, True, True), "b": (True, True, True), "c": (True, False, True), "d": (False, False, True), "e": (False, False, False)}
    by5 = {(c, r): {"flag": v} for c, flags in five.items() for r, v in zip(RUNS, flags)}
    # rates 3/5, 2/5, 4/5: 5 * (3*2*4 + 2*3*1) / 125 = 1.2
    assert same_if_independent(by5, list(five), "flag") == 1.2, "probe independence by hand"
    earlier = json.loads((HERE / "round50" / "serie.json").read_text())
    seen = 0
    for kind in ("rows", "joint"):
        old = {(x["bidder"], x.get("case", x["round"]), x["rule"]): x for x in earlier[kind]}
        new = [x for x in data[kind] if x["run"] == "run-1"]
        assert len(new) == len(old), ("probe run-1 is trial 50: as many", kind, len(new), len(old))
        for x in new:
            assert x == old[(x["bidder"], x.get("case", x["round"]), x["rule"])], ("probe run-1 is trial 50", kind, x)
            seen += 1
    for j in data["joint"]:      # at the true orders nothing depends on the run
        rid, rule = j["round"], j["rule"]
        if rule == "pivot-list":
            assert j["honestBalance"] == was[rid]["listPay"] - was[rid]["listSuppliersReal"], ("balance at list prices as trial 43", rid)
            assert j["ruleSurplus"] == was[rid]["listSurplus"], ("the plan at list prices as trial 43", rid)
        else:
            assert j["honestBalance"] == max(was[rid]["pivotBalance"], 0), ("the shortfall covered, the rest as pivot", rule, rid)
    assert {j["round"] for j in data["joint"]} <= set(rounds), "only rounds of the spec"
    return seen


def main(argv):
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    data = {"rows": [], "joint": []}
    for f in argv[:-1]:
        part = json.loads(Path(f).read_text())
        for kind in data:
            data[kind] += part[kind]
    rounds = json.loads((HERE / "round50" / "spec.json").read_text())["rounds"]
    was = {r["round"]: r for r in json.loads((HERE / "round43" / "listenpreis.json").read_text())["rounds"]}
    table50 = {(r["rule"], r["model"]): r for r in json.loads((HERE / "round50" / "wer-zahlt.json").read_text())["rows"]}
    seen = probes(data, rounds, was)
    result = {"runs": RUNS, "probeRowsOfRun1": seen, "rows": []}
    for rule in RULES:
        for model in MODELS:
            every = [x for x in data["rows"] if x["rule"] == rule and x["bidder"] == model]
            asked = sorted({x["case"] for x in every})
            assert len(asked) == 286 and len(every) == 286 * len(RUNS), ("every buyer of the 40 rounds in every run", rule, model, len(asked), len(every))
            by = {(x["case"], x["run"]): x for x in every if "invalid" not in x}
            cases = [c for c in asked if all((c, r) in by for r in RUNS)]       # an answer that is not JSON leaves its case out
            joint = {r: {j["round"]: j for j in data["joint"] if j["rule"] == rule and j["bidder"] == model and j["run"] == r} for r in RUNS}
            whole = [rd for rd in rounds if all(rd in joint[r] for r in RUNS)]
            row = {"rule": rule, "model": model, "cases": len(cases), "casesLeftOut": len(asked) - len(cases),
                   "invalidAnswers": {r: sum("invalid" in x for x in every if x["run"] == r) for r in RUNS},
                   "jointRoundsInAllRuns": len(whole),
                   "run": {r: cell([x for x in every if x["run"] == r and "invalid" not in x], joint[r], rounds, was) for r in RUNS}}
            first = row["run"]["run-1"]
            for mine, theirs in SAME_AS_TRIAL_50.items():
                assert first[mine] == table50[(rule, model)][theirs], ("probe run-1 is the table of trial 50", rule, model, mine, first[mine], table50[(rule, model)][theirs])
            row["ownOrders"] = agreement(by, cases, "honest")
            row["worthBelow"] = agreement(by, cases, "valueDown")
            for key, flag in (("ownOrders", "honest"), ("worthBelow", "valueDown")):   # a second way: the counts of the runs
                counts = sorted(sum(by[(c, r)][flag] for c in cases) for r in RUNS)
                assert row[key]["inAll"] <= counts[0] and counts[-1] <= row[key]["inAll"] + row[key]["mixed"], ("agreement against the counts of the runs", rule, model, key)
            short = {rd for rd in rounds if was[rd]["pivotBalance"] < 0}     # the rounds where the pivot rule is short (trial 43)
            assert len(short) == 5, "the 5 short rounds of trial 43"
            valid = {r: [x for x in every if x["run"] == r and "invalid" not in x] for r in RUNS}
            row["notOwnOrders"] = {r: {"statements": sum(not x["honest"] for x in valid[r]), "gain": sum(x["gain"] > 0 for x in valid[r]),
                                       "lose": sum(x["gain"] < 0 for x in valid[r]),
                                       "nothing": sum(not x["honest"] and x["gain"] == 0 for x in valid[r])} for r in RUNS}
            for r in RUNS:
                assert all(x["gain"] == 0 for x in valid[r] if x["honest"]), ("the own orders gain nothing", rule, model, r)
            row["gainsOutsideTheShortRounds"] = {r: sum(x["gain"] > 0 and x["round"] not in short for x in valid[r]) for r in RUNS}
            row["worthBelowInShortRounds"] = {r: [sum(x["valueDown"] for x in valid[r] if x["round"] in short), sum(x["round"] in short for x in valid[r])] for r in RUNS}
            row["worthBelowElsewhere"] = {r: [sum(x["valueDown"] for x in valid[r] if x["round"] not in short), sum(x["round"] not in short for x in valid[r])] for r in RUNS}
            row["notOwnOrdersInShortRounds"] = {r: sum(not x["honest"] and x["round"] in short for x in valid[r]) for r in RUNS}
            row["worthBelowSwitches"] = {f"{a}/{b}": sum(by[(c, a)]["valueDown"] != by[(c, b)]["valueDown"] for c in cases)
                                         for a, b in (("run-1", "run-2"), ("run-1", "run-3"), ("run-2", "run-3"))}
            row["worthBelowSameIfIndependent"] = same_if_independent(by, cases, "valueDown")
            row["sameStatedWorthInAll"] = sum(len({by[(c, r)]["statedValueOfTruePct"] for r in RUNS}) == 1 for c in cases)
            row["gainsInAnyRun"] = sum(any(by[(c, r)]["gain"] > 0 for r in RUNS) for c in cases)
            if len(whole) > 1:
                honest = sum(joint[RUNS[0]][rd]["honestSurplus"] for rd in whole)
                per_run = [100 * sum(joint[r][rd]["surplus"] for rd in whole) / honest for r in RUNS]
                shares = [[joint[r][rd]["surplus"] * 100 / joint[r][rd]["honestSurplus"] for r in RUNS] for rd in whole]
                within, between = wiederholung.split(shares)
                row["surplus"] = {"pctOfRuns": [round(v, 2) for v in per_run], "pctAllRuns": round(statistics.fmean(per_run), 2),
                                  "sdOfTheRunsPts": round(statistics.stdev(per_run), 2),
                                  "bootstrapSdOfRun1Pts": wiederholung.bootstrap_sd([(joint[RUNS[0]][rd]["surplus"], joint[RUNS[0]][rd]["honestSurplus"]) for rd in whole]),
                                  "roundsSameSurplusInAll": sum(len({joint[r][rd]["surplus"] for r in RUNS}) == 1 for rd in whole),
                                  "largestSpreadOfARoundPts": round(max(max(s) - min(s) for s in shares), 2),
                                  "sdBetweenRunsPts": round(within ** 0.5, 2), "sdBetweenRoundsPts": round(between ** 0.5, 2)}
            result["rows"].append(row)
    result["allModels"] = {}
    for rule in RULES:
        mine = [row for row in result["rows"] if row["rule"] == rule]
        result["allModels"][rule] = {"statements": sum(row["run"][r]["statements"] for row in mine for r in RUNS),
                                     "ownOrders": sum(row["run"][r]["ownOrders"] for row in mine for r in RUNS),
                                     "notOwnOrders": sum(row["notOwnOrders"][r]["statements"] for row in mine for r in RUNS),
                                     "gain": sum(row["notOwnOrders"][r]["gain"] for row in mine for r in RUNS),
                                     "lose": sum(row["notOwnOrders"][r]["lose"] for row in mine for r in RUNS),
                                     "nothing": sum(row["notOwnOrders"][r]["nothing"] for row in mine for r in RUNS),
                                     "notOwnOrdersInShortRounds": sum(row["notOwnOrdersInShortRounds"][r] for row in mine for r in RUNS),
                                     "clearings": sum(row["run"][r]["jointRounds"] for row in mine for r in RUNS),
                                     "clearingsShort": sum(row["run"][r]["roundsShort"] for row in mine for r in RUNS)}
        a = result["allModels"][rule]
        assert a["statements"] == a["ownOrders"] + a["notOwnOrders"] and a["notOwnOrders"] == a["gain"] + a["lose"] + a["nothing"], ("the parts sum", rule)
    result["calls"] = {r: sum(x["run"] == r for x in data["rows"]) for r in RUNS}
    result["costUsd"] = {r: round(sum(x["costUsd"] or 0 for x in data["rows"] if x["run"] == r), 2) for r in RUNS}
    Path(argv[-1]).write_text(json.dumps(result, indent=1, sort_keys=True) + "\n")
    for row in result["rows"]:
        runs = row["run"]
        print(f"{row['rule']:14} {row['model']:7} own orders {'/'.join(str(runs[r]['ownOrders']) for r in RUNS)} (all {row['ownOrders']['inAll']}, none {row['ownOrders']['inNone']}, "
              f"mixed {row['ownOrders']['mixed']})  below {'/'.join(str(runs[r]['worthBelow']) for r in RUNS)}  gains {'/'.join(str(runs[r]['gains']) for r in RUNS)}  "
              f"loses {'/'.join(str(runs[r]['loses']) for r in RUNS)}  surplus {'/'.join(format(runs[r]['surplusPct'], '.2f') for r in RUNS)}  "
              f"balance {'/'.join(str(runs[r]['balance']) for r in RUNS)}  short {'/'.join(str(runs[r]['roundsShort']) for r in RUNS)}  left out {row['casesLeftOut']}")
    print("calls", result["calls"], "cost", result["costUsd"], "rows of run-1 compared", seen)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
