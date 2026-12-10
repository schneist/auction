#!/usr/bin/env python3
"""Trial 50: the table "who pays where the pivot rule is short", from the series on the 40 rounds with a discount.

    python3 agents/wer_zahlt.py OUT.json

Reads round50/serie.json (rules pivot-list, pivot-fee, pivot-covered), round42/serie.json (the pivot rule on the same
rounds) and round43/listenpreis.json (the figures at the true orders, calculated without a model). A row is one rule
and one model: how many of the buyers state their own orders, state a worth below the true one, gain or lose by their
statement alone; all buyers of a round at once, the surplus of the optimum with the 2.5 % and 97.5 % point of 10 000
draws of the rounds with replacement (`abbildung1.interval`); what the buyers pay minus what the suppliers are paid,
at the orders as stated, summed over the rounds, the rounds where it is negative and the sum of those.

Checks, each against trial 43: the optimum of every round; at the true orders the balance under pivot-fee and
pivot-covered is that of the pivot rule where it is not short and 0 where it is, under pivot-list the payments at
list prices less the suppliers' real pay; the plan of pivot-list is worth what trial 43 measured. Every cell has all
buyers of the 40 rounds, all valid; no share is above 100 %; the cost is that of the summary of the evaluation.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import abbildung1  # noqa: E402

MODELS = ("haiku", "sonnet", "opus")
RULES = ("pivot", "pivot-list", "pivot-fee", "pivot-covered")
SEED = 50


def table():
    new = json.loads((HERE / "round50" / "serie.json").read_text())
    old = json.loads((HERE / "round42" / "serie.json").read_text())
    rounds = json.loads((HERE / "round50" / "spec.json").read_text())["rounds"]
    was = {r["round"]: r for r in json.loads((HERE / "round43" / "listenpreis.json").read_text())["rounds"]}
    out = []
    for rule in RULES:
        src = old if rule == "pivot" else new
        for model in MODELS:
            mine = [r for r in src["rows"] if r["bidder"] == model and r["rule"] == rule and r["round"] in rounds]
            joint = {j["round"]: j for j in src["joint"] if j["bidder"] == model and j["rule"] == rule and j["round"] in rounds}
            assert len(mine) == 286 and not any("invalid" in r for r in mine), ("every buyer of the 40 rounds, valid", rule, model, len(mine))
            assert sorted(joint) == sorted(rounds), ("every round at once", rule, model, len(joint))
            for rid, j in joint.items():
                assert j["honestSurplus"] == was[rid]["optimum"], ("the optimum as trial 43", rid)
                if rule == "pivot":           # all state their orders (asserted below), so the balance is that of trial 43
                    j = joint[rid] = dict(j, balance=was[rid]["pivotBalance"], honestBalance=was[rid]["pivotBalance"])
                elif rule == "pivot-list":
                    assert j["honestBalance"] == was[rid]["listPay"] - was[rid]["listSuppliersReal"], ("balance at list prices as trial 43", rid)
                    assert j["ruleSurplus"] == was[rid]["listSurplus"], ("the plan at list prices as trial 43", rid)
                else:
                    assert j["honestBalance"] == max(was[rid]["pivotBalance"], 0), ("the shortfall covered, the rest as pivot", rule, rid)
            if rule == "pivot":
                assert all(r["honest"] for r in mine), "trial 42: every statement under pivot on these rounds is the own orders"
            pairs = [(joint[r]["surplus"], joint[r]["honestSurplus"]) for r in rounds]
            pct = abbildung1.share(pairs)
            low, high = abbildung1.interval(pairs, SEED)
            assert low <= pct <= high <= 100, ("a share of the optimum", rule, model, low, pct, high)
            cost = round(sum(r["costUsd"] for r in mine), 4)
            if rule != "pivot":
                said = [s for s in new["summary"] if s["bidder"] == model and s["rule"] == rule and s["group"] == "alle"][0]
                assert abs(cost - said["costUsd"]) < 0.0001 and said["honest"] == sum(r["honest"] for r in mine), ("as the summary", rule, model)
            short = [joint[r]["balance"] for r in rounds if joint[r]["balance"] < 0]
            out.append({"rule": rule, "model": model, "trial": 42 if rule == "pivot" else 50, "statements": len(mine),
                        "ownOrders": sum(r["honest"] for r in mine),
                        "worthBelow": sum(r["valueDown"] for r in mine) if rule != "pivot" else 0,
                        "gains": sum(r["gain"] > 0 for r in mine), "loses": sum(r["gain"] < 0 for r in mine),
                        "largestGain": max(r["gain"] for r in mine),
                        "surplus": sum(a for a, _ in pairs), "optimum": sum(b for _, b in pairs),
                        "surplusPct": round(pct, 2), "low": round(low, 2), "high": round(high, 2),
                        "roundsAtOptimum": sum(a == b for a, b in pairs),
                        "ruleSurplusPct": round(abbildung1.share([(joint[r]["ruleSurplus"], joint[r]["honestSurplus"]) for r in rounds]), 2) if rule == "pivot-list" else 100.0,
                        "balance": sum(joint[r]["balance"] for r in rounds), "roundsShort": len(short), "shortfall": -sum(short),
                        "meanOutputTokens": round(sum(r["outputTokens"] for r in mine) / len(mine)), "costUsd": cost})
    return out


def main(argv):
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    rows = table()
    Path(argv[0]).write_text(json.dumps({"draws": abbildung1.DRAWS, "seed": SEED, "rows": rows}, indent=1, sort_keys=True) + "\n")
    for r in rows:
        print(f"{r['rule']:14} {r['model']:7} own orders {r['ownOrders']:3} of {r['statements']}  below {r['worthBelow']:3}  gains {r['gains']:2} loses {r['loses']:2}  "
              f"surplus {r['surplusPct']:6.2f} % [{r['low']:.2f}; {r['high']:.2f}]  at optimum {r['roundsAtOptimum']:2}  balance {r['balance']:6}  "
              f"short in {r['roundsShort']} rounds by {r['shortfall']}  tokens {r['meanOutputTokens']:4}  cost {r['costUsd']}")
    print("cost of trial 50:", round(sum(r["costUsd"] for r in rows if r["trial"] == 50), 4))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
