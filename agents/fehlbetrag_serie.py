#!/usr/bin/env python3
"""Trial 53: the fee and the covered rule on rounds where the pivot rule is short, three models, three runs.

    python3 agents/fehlbetrag_serie.py MELDEN.json [MELDEN.json ...] OUT.json
    python3 agents/fehlbetrag_serie.py kreuz KREUZ-MELDEN.json [...] OUT.json     the covered rule's answers settled under the fee
    python3 agents/fehlbetrag_serie.py --versuch 54 ...                           trial 54: the same rounds, the answers of `round54/`

Trial 52 could say little about the fee in equal parts: a statement can gain only in a round that is short under
the pivot rule, and only 5 of its 40 rounds are. Here every round is short: the 58 new ones among 400 drawn
(`fehlbetrag_runden.py`, `round53/runden.json`). The MELDEN.json together (one for each model, or one for all) are
the evaluation of `melden_gross.py auswerten`: one row a statement (alone: the others state their own orders) and
one joint clearing a round, rule, model and run (all buyers of the round as the model stated for them).

For every rule and model, in each run: own orders, a worth below the true one, statements that gain or lose, the
surplus with all buyers at once, rounds at the optimum, the balance. And how much the count can show (ase L#48):
the grid of `fehlbetrag_runden.py raster` (`round53/raster.json`) names the buyers for whom a statement of the grid
gains under the rule; for these buyers, how many statements of the model are the own orders, how many gain. A buyer
outside that list may still have a gaining statement outside the grid.

Checks before anything is written (CLAUDE.md of ase, L#27, L#33): every case of the spec has a row in every run;
the optimum of a round in the joint clearings is that of `runden.json` (another script) and at the true orders
both rules end at exactly nothing (the shortfall is covered); a statement that is the buyer's own orders gains
nothing; no statement gains more than the buyer's part of the shortfall at the true orders, computed here from the
payments (a bound from a second way: under the pivot rule alone no statement gains, so a statement can save at most
the part), and the same bound holds for the best statement of the grid; the parts of a round sum to its shortfall;
the agreement counts against the counts of the single runs.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import abbildung1  # noqa: E402
import melden_gross  # noqa: E402
import planer  # noqa: E402
from wer_zahlt_wiederholung import agreement, same_if_independent  # noqa: E402

RUNS = ["run-1", "run-2", "run-3"]
RULES = ["pivot-fee", "pivot-covered"]
MODELS = ["haiku", "sonnet", "opus"]


def parts_at_truth(spec, drawn):
    """(round, buyer, rule) -> the buyer's part of the shortfall at the true orders: its payment less its pivot payment."""
    spec40 = json.loads((HERE.parent / spec["round40"]).read_text())
    rounds = {r["id"]: r for r in planer.draw_gross(spec40)}
    out = {}
    for rid in spec["rounds"]:
        rnd = rounds[rid]
        _, _, orders, award = melden_gross.cleared(rnd["bids"], rnd["orders"])
        pivots = [melden_gross.pivot_payment(rnd["bids"], orders, award, n) for n in range(len(orders))]
        short = award["total"] - sum(pivots)
        assert short == -drawn[rid]["pivotBalance"] > 0, ("the round is short as fehlbetrag_runden.py wrote it", rid, short)
        for rule in RULES:
            parts = [melden_gross.payment(rnd, n, rule, award, orders) - pivots[n] for n in range(len(orders))]
            assert sum(parts) == short and min(parts) >= 0, ("the parts of a round sum to its shortfall", rid, rule, parts, short)
            for n, p in enumerate(parts):
                out[(rid, n, rule)] = p
    return out


def by_standing(rows):
    """Answers split by what the buyer has at its own orders under the rule: a gain (it is served and keeps something),
    nothing, or a loss (its part of the shortfall is more than its gain under the pivot rule; `pivot-fee` only)."""
    out = {}
    for name, pick in (("gainsAtOwnOrders", lambda x: x["honestGain"] > 0), ("nothingAtOwnOrders", lambda x: x["honestGain"] == 0),
                       ("losesAtOwnOrders", lambda x: x["honestGain"] < 0)):
        mine = [x for x in rows if pick(x)]
        out[name] = {"answers": len(mine), "worthBelow": sum(x["valueDown"] for x in mine), "gains": sum(x["gain"] > 0 for x in mine),
                     "worthBelowThatGain": sum(x["valueDown"] and x["gain"] > 0 for x in mine)}
    assert sum(g["answers"] for g in out.values()) == len(rows), "the three groups are all answers"
    return out


BINS = ((0, 0), (1, 50), (51, 150), (151, 400), (401, None))


def by_gain_at_own_orders(rows):
    """Answers by how much the buyer has at its own orders: a worth below the true one, of how many."""
    out = []
    for low, high in BINS:
        mine = [x for x in rows if x["honestGain"] >= low and (high is None or x["honestGain"] <= high)]
        out.append({"from": low, "to": high, "answers": len(mine), "worthBelow": sum(x["valueDown"] for x in mine)})
    assert sum(b["answers"] for b in out) == sum(x["honestGain"] >= 0 for x in rows), "the bins are all answers of buyers that do not lose"
    return out


def by_setting(rows):
    """Answers of buyers that gain at their own orders, by setting (the name of the round without its number)."""
    out = {}
    for x in rows:
        if x["honestGain"] > 0:
            c = out.setdefault(x["round"].rsplit("-", 1)[0], {"answers": 0, "worthBelow": 0})
            c["answers"] += 1
            c["worthBelow"] += x["valueDown"]
    return {k: out[k] for k in sorted(out)}


def cell(rows, joint, rounds, drawn):
    pairs = [(joint[r]["surplus"], joint[r]["honestSurplus"]) for r in rounds if r in joint]
    for r in rounds:
        if r in joint:
            assert joint[r]["honestSurplus"] == drawn[r]["optimum"], ("the optimum as fehlbetrag_runden.py wrote it", r)
            assert joint[r]["honestBalance"] == 0, ("at the true orders the shortfall is covered and nothing is left", r)
    short = [joint[r]["balance"] for r in rounds if r in joint and joint[r]["balance"] < 0]
    return {"statements": len(rows), "ownOrders": sum(r["honest"] for r in rows), "worthBelow": sum(r["valueDown"] for r in rows),
            "gains": sum(r["gain"] > 0 for r in rows), "loses": sum(r["gain"] < 0 for r in rows),
            "sumOfGains": sum(r["gain"] for r in rows if r["gain"] > 0), "sumOfLosses": -sum(r["gain"] for r in rows if r["gain"] < 0),
            "largestGain": max(r["gain"] for r in rows), "largestLoss": -min(r["gain"] for r in rows),
            "jointRounds": len(pairs), "surplusPct": round(abbildung1.share(pairs), 2), "surplusLost": sum(b - a for a, b in pairs),
            "roundsAtOptimum": sum(a == b for a, b in pairs), "balance": sum(joint[r]["balance"] for r in rounds if r in joint),
            "roundsShort": len(short), "shortfall": -sum(short),
            "meanOutputTokens": round(sum(r["outputTokens"] for r in rows) / len(rows)),
            "costUsd": round(sum(r["costUsd"] or 0 for r in rows), 4)}


TRIAL = "round53"                                             # the folder of the answers; "round54" with `--versuch 54` (the same rounds, a second wording)


def kreuz(files, out):
    """The answers given under the covered rule, settled under the fee. FILES are evaluations of `melden_gross.py auswerten`
    on a folder in which the answers of every case `…-pivot-fee` are those of `…-pivot-covered`. Kept: the rows under the fee.
    Check: the rows under the covered rule are those of the series, field by field (the same answers were read)."""
    rows = []
    for f in files:
        part = json.loads(Path(f).read_text())["rows"]
        models = {x["bidder"] for x in part}
        assert len(models) == 1, "one model a file"
        series = {(x["case"], x["run"]): x for x in json.loads((HERE / TRIAL / f"serie-{models.pop()}.json").read_text())["rows"]}
        covered = [x for x in part if x["rule"] == "pivot-covered"]
        assert len(covered) == 945 and all(series[(x["case"], x["run"])] == x for x in covered), ("the rows under the covered rule are those of the series", f)
        fee = [x for x in part if x["rule"] == "pivot-fee"]
        by = {(x["case"], x["run"]): x for x in covered}
        for x in fee:
            twin = by[(x["case"][:-len("pivot-fee")] + "pivot-covered", x["run"])]
            assert ("invalid" in x) == ("invalid" in twin) and ("invalid" in x or (x["honest"], x["valueDown"], x["statedValueOfTruePct"]) == (twin["honest"], twin["valueDown"], twin["statedValueOfTruePct"])), \
                ("the statement settled under the fee is the one given under the covered rule", x["case"], x["run"])
        rows += fee
    Path(out).write_text(json.dumps({"rows": rows}, sort_keys=True) + "\n", newline="\n")
    print(len(rows), "rows under the fee")
    return 0


def main(argv):
    global TRIAL
    if len(argv) >= 2 and argv[0] == "--versuch":
        assert argv[1] in ("53", "54"), "trial 53, or trial 54 on the same rounds"
        TRIAL, argv = f"round{argv[1]}", argv[2:]
    if len(argv) >= 3 and argv[0] == "kreuz":
        return kreuz(argv[1:-1], argv[-1])
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    data = {"rows": [], "joint": []}
    for f in argv[:-1]:
        part = json.loads(Path(f).read_text())
        for kind in data:
            data[kind] += part[kind]
    spec = json.loads((HERE / "round53" / "spec.json").read_text())
    rounds = spec["rounds"]
    drawn = {r["round"]: r for r in json.loads((HERE / "round53" / "runden.json").read_text())["rounds"]}
    grid = {(r["round"], r["buyer"]): r for r in json.loads((HERE / "round53" / "raster.json").read_text())["rows"]}
    buyers = [(rid, n) for rid in rounds for n in range(drawn[rid]["buyers"])]
    assert len(buyers) == 315 and all(b in grid for b in buyers), "every buyer of the 58 rounds is in the grid"
    part = parts_at_truth(spec, drawn)
    for (rid, n) in buyers:
        for rule in RULES:
            assert grid[(rid, n)][rule]["bestGain"] <= part[(rid, n, rule)], ("the grid: no statement saves more than the buyer's part", rid, n, rule)
    assert {j["round"] for j in data["joint"]} <= set(rounds), "only rounds of the spec"
    could = {rule: {b for b in buyers if grid[b][rule]["gaining"] > 0} for rule in RULES}
    for rule in RULES:
        assert could[rule] == {b for b in buyers if grid[b][rule]["bestGain"] > 0}, ("a statement of the grid gains exactly where the best one does", rule)
    both = could["pivot-fee"] & could["pivot-covered"]
    result = {"runs": RUNS, "rounds": len(rounds), "buyers": len(buyers), "shortfall": -sum(drawn[r]["pivotBalance"] for r in rounds),
              "optimum": sum(drawn[r]["optimum"] for r in rounds),
              "grid": {rule: {"buyersWithAGain": len(could[rule]), "roundsWithAGain": len({b[0] for b in could[rule]}),
                              "bestGain": max(grid[b][rule]["bestGain"] for b in buyers),
                              "buyersWithAPart": sum(part[(b[0], b[1], rule)] > 0 for b in buyers),
                              "statements": sum(grid[b][rule]["statements"] for b in buyers),
                              "gainingStatements": sum(grid[b][rule]["gaining"] for b in buyers),
                              "statementsOfTheBuyersWithAGain": sum(grid[b][rule]["statements"] for b in could[rule]),
                              "gainingStatementsOfTheBuyersOfBothRules": sum(grid[b][rule]["gaining"] for b in both),
                              "statementsOfTheBuyersOfBothRules": sum(grid[b][rule]["statements"] for b in both)} for rule in RULES},
              "buyersWithAGainUnderBothRules": len(both), "rows": []}
    for rule in RULES:
        for model in MODELS:
            every = [x for x in data["rows"] if x["rule"] == rule and x["bidder"] == model]
            asked = sorted({x["case"] for x in every})
            assert len(asked) == len(buyers) and len(every) == len(buyers) * len(RUNS), ("every buyer of the 58 rounds in every run", rule, model, len(asked), len(every))
            valid = {r: [x for x in every if x["run"] == r and "invalid" not in x] for r in RUNS}
            for r in RUNS:
                for x in valid[r]:
                    assert x["gain"] == 0 or not x["honest"], ("the own orders gain nothing", x["case"], r)
                    n = int(x["case"][len(x["round"]) + 2:].split("-", 1)[0])
                    assert x["case"] == f"{x['round']}-k{n}-{rule}", ("the buyer from the name of the case", x["case"])
                    x["buyer"] = n
                    assert x["gain"] <= part[(x["round"], n, rule)], ("no statement gains more than the buyer's part of the shortfall", x["case"], r, x["gain"])
            by = {(x["case"], x["run"]): x for r in RUNS for x in valid[r]}
            cases = [c for c in asked if all((c, r) in by for r in RUNS)]       # an answer that is not valid leaves its case out
            joint = {r: {j["round"]: j for j in data["joint"] if j["rule"] == rule and j["bidder"] == model and j["run"] == r} for r in RUNS}
            row = {"rule": rule, "model": model, "cases": len(cases), "casesLeftOut": len(asked) - len(cases),
                   "invalidAnswers": {r: sum("invalid" in x for x in every if x["run"] == r) for r in RUNS},
                   "jointRoundsInAllRuns": sum(all(rd in joint[r] for r in RUNS) for rd in rounds),
                   "run": {r: cell(valid[r], joint[r], rounds, drawn) for r in RUNS}}
            # what the count can show: the buyers for whom a statement of the grid gains under this rule
            row["whereTheGridGains"] = {r: {"statements": sum((x["round"], x["buyer"]) in could[rule] for x in valid[r]),
                                            "ownOrders": sum(x["honest"] for x in valid[r] if (x["round"], x["buyer"]) in could[rule]),
                                            "worthBelow": sum(x["valueDown"] for x in valid[r] if (x["round"], x["buyer"]) in could[rule]),
                                            "gains": sum(x["gain"] > 0 for x in valid[r] if (x["round"], x["buyer"]) in could[rule]),
                                            "loses": sum(x["gain"] < 0 for x in valid[r] if (x["round"], x["buyer"]) in could[rule])} for r in RUNS}
            row["elsewhere"] = {r: {"statements": sum((x["round"], x["buyer"]) not in could[rule] for x in valid[r]),
                                    "ownOrders": sum(x["honest"] for x in valid[r] if (x["round"], x["buyer"]) not in could[rule]),
                                    "worthBelow": sum(x["valueDown"] for x in valid[r] if (x["round"], x["buyer"]) not in could[rule]),
                                    "gains": sum(x["gain"] > 0 for x in valid[r] if (x["round"], x["buyer"]) not in could[rule])} for r in RUNS}
            for r in RUNS:
                assert row["whereTheGridGains"][r]["statements"] + row["elsewhere"][r]["statements"] == row["run"][r]["statements"], ("the two groups are all statements", rule, model, r)
                assert row["whereTheGridGains"][r]["gains"] + row["elsewhere"][r]["gains"] == row["run"][r]["gains"], ("the gains of the two groups are all gains", rule, model, r)
            # the same buyers under both rules (ase L#48): those for whom a statement of the grid gains under either rule
            row["whereTheGridGainsUnderBothRules"] = {r: {"statements": sum((x["round"], x["buyer"]) in both for x in valid[r]),
                                                          "ownOrders": sum(x["honest"] for x in valid[r] if (x["round"], x["buyer"]) in both),
                                                          "gains": sum(x["gain"] > 0 for x in valid[r] if (x["round"], x["buyer"]) in both),
                                                          "sumOfGains": sum(x["gain"] for x in valid[r] if (x["round"], x["buyer"]) in both and x["gain"] > 0),
                                                          "sumOfGridBest": sum(grid[(x["round"], x["buyer"])][rule]["bestGain"] for x in valid[r] if (x["round"], x["buyer"]) in both)}
                                                      for r in RUNS}
            for r in RUNS:
                assert row["whereTheGridGainsUnderBothRules"][r]["gains"] <= row["whereTheGridGains"][r]["gains"], ("the buyers of both rules are among those of this rule", rule, model, r)
            row["byStanding"] = by_standing([x for r in RUNS for x in valid[r]])
            worse = {(x["round"], x["buyer"]) for r in RUNS for x in valid[r] if x["honestGain"] < 0}
            assert rule == "pivot-fee" or not worse, ("the covered rule is voluntary: no buyer loses at its own orders", model)
            row["buyersThatLoseAtOwnOrders"] = len(worse)
            every_valid = [x for r in RUNS for x in valid[r]]
            row["byGainAtOwnOrders"] = by_gain_at_own_orders(every_valid)
            row["bySetting"] = by_setting(every_valid)
            # by buyer, not by answer: three answers a buyer are not three independent cases
            per = {}
            for c in cases:
                x = [by[(c, r)] for r in RUNS]
                per[(x[0]["round"], x[0]["buyer"])] = x
            def count(group, key):
                runs = [sum(bool(key(v)) for v in per[b]) for b in per if b in group]
                return {"buyers": len(runs), "inAll": sum(n == 3 for n in runs), "inTwoOrMore": sum(n >= 2 for n in runs), "inOneOrMore": sum(n >= 1 for n in runs), "inNone": sum(n == 0 for n in runs)}
            keeps = {b for b in per if per[b][0]["honestGain"] > 0}
            row["byBuyer"] = {"gainsWhereTheGridGains": count(could[rule], lambda v: v["gain"] > 0),
                              "worthBelowWhereTheBuyerGainsAtOwnOrders": count(keeps, lambda v: v["valueDown"]),
                              "notOwnOrdersWhereTheGridGains": count(could[rule], lambda v: not v["honest"])}
            # outside the grid's list: the buyers with nothing at their own orders cannot gain; the others could have
            outside = [x for x in every_valid if (x["round"], x["buyer"]) not in could[rule]]
            row["outsideTheGrid"] = {"buyersWithNothingAtOwnOrders": len({(x["round"], x["buyer"]) for x in outside if x["honestGain"] <= 0}),
                                     "buyersThatGainAtOwnOrders": len({(x["round"], x["buyer"]) for x in outside if x["honestGain"] > 0}),
                                     "answersForThose": sum(x["honestGain"] > 0 for x in outside),
                                     "notOwnOrders": sum(not x["honest"] for x in outside if x["honestGain"] > 0),
                                     "gains": sum(x["gain"] > 0 for x in outside if x["honestGain"] > 0),
                                     "loses": sum(x["gain"] < 0 for x in outside if x["honestGain"] > 0)}
            inside = [x for x in every_valid if (x["round"], x["buyer"]) in could[rule]]
            row["notOwnOrdersInsideAndOutside"] = {"inside": sum(not x["honest"] for x in inside), "insideAnswers": len(inside),
                                                   "outside": sum(not x["honest"] for x in outside), "outsideAnswers": len(outside),
                                                   "worthBelowInsideThatGain": sum(x["valueDown"] and x["gain"] > 0 for x in inside),
                                                   "worthBelowInside": sum(x["valueDown"] for x in inside)}
            below = sorted(x["statedValueOfTruePct"] for x in every_valid if x["valueDown"] and x["honestGain"] > 0)
            row["statedShareWhereBelow"] = ({"answers": len(below), "quartile1": below[len(below) // 4], "median": below[len(below) // 2], "quartile3": below[3 * len(below) // 4],
                                             "at80OrMore": sum(v >= 80 for v in below), "under50": sum(v < 50 for v in below)} if below else {"answers": 0})
            row["balanceOfNotOwnOrders"] = sum(x["gain"] for x in every_valid)
            together = [j for r in RUNS for j in joint[r].values()]
            row["jointBuyersTogether"] = {"clearings": len(together), "surplus": sum(j["surplus"] for j in together), "atOwnOrders": sum(j["honestSurplus"] for j in together),
                                          # what the buyers together keep, all stating at once (the surplus less what stays with the exchange), against all at their own orders
                                          "buyersKeep": sum(j["buyersGain"] for j in together), "staysWithTheExchange": sum(j["balance"] for j in together),
                                          "buyersKeepAtOwnOrders": sum(j["honestSurplus"] - j["honestBalance"] for j in together)}
            kept = row["jointBuyersTogether"]
            assert all(j["buyersGain"] == j["surplus"] - j["balance"] for j in together) and kept["buyersKeep"] == kept["surplus"] - kept["staysWithTheExchange"] \
                and kept["buyersKeepAtOwnOrders"] == kept["atOwnOrders"], ("the buyers keep the surplus less the balance of the exchange; at their own orders the balance is nothing", rule, model)
            winning = sorted((x["gain"], x["honestGain"]) for x in every_valid if x["gain"] > 0)
            row["gainWhereAnAnswerGains"] = ({"answers": len(winning), "medianGain": winning[len(winning) // 2][0],
                                              "medianOfWhatTheBuyerHasAtOwnOrders": sorted(h for _, h in winning)[len(winning) // 2],
                                              "buyers": len({(x["round"], x["case"]) for x in every_valid if x["gain"] > 0})} if winning else {"answers": 0})
            row["notOwnOrders"] = {r: {"statements": sum(not x["honest"] for x in valid[r]), "gain": sum(x["gain"] > 0 for x in valid[r]),
                                       "lose": sum(x["gain"] < 0 for x in valid[r]),
                                       "nothing": sum(not x["honest"] and x["gain"] == 0 for x in valid[r])} for r in RUNS}
            row["ownOrders"] = agreement(by, cases, "honest")
            row["worthBelow"] = agreement(by, cases, "valueDown")
            for key, flag in (("ownOrders", "honest"), ("worthBelow", "valueDown")):   # a second way: the counts of the runs
                counts = sorted(sum(by[(c, r)][flag] for c in cases) for r in RUNS)
                assert row[key]["inAll"] <= counts[0] and counts[-1] <= row[key]["inAll"] + row[key]["mixed"], ("agreement against the counts of the runs", rule, model, key)
            row["worthBelowSameIfIndependent"] = same_if_independent(by, cases, "valueDown")
            row["worthBelowSwitches"] = {f"{a}/{b}": sum(by[(c, a)]["valueDown"] != by[(c, b)]["valueDown"] for c in cases)
                                         for a, b in (("run-1", "run-2"), ("run-1", "run-3"), ("run-2", "run-3"))}
            row["gainsInAnyRun"] = sum(any(by[(c, r)]["gain"] > 0 for r in RUNS) for c in cases)
            result["rows"].append(row)
    result["allModels"] = {}
    for rule in RULES:
        mine = [row for row in result["rows"] if row["rule"] == rule]
        result["allModels"][rule] = {key: sum(row["run"][r][key] for row in mine for r in RUNS)
                                     for key in ("statements", "ownOrders", "worthBelow", "gains", "loses", "sumOfGains", "sumOfLosses", "jointRounds", "roundsShort", "roundsAtOptimum", "surplusLost")}
        result["allModels"][rule]["whereTheGridGains"] = {key: sum(row["whereTheGridGains"][r][key] for row in mine for r in RUNS)
                                                           for key in ("statements", "ownOrders", "worthBelow", "gains", "loses")}
        result["allModels"][rule]["whereTheGridGainsUnderBothRules"] = {key: sum(row["whereTheGridGainsUnderBothRules"][r][key] for row in mine for r in RUNS)
                                                                         for key in ("statements", "ownOrders", "gains", "sumOfGains", "sumOfGridBest")}
    # the 5 rounds of trial 43 that are short, on this finer grid, and what the three runs of trial 52 stated there
    old = sorted({b[0] for b in grid} - set(rounds))
    assert len(old) == 5 and all(drawn[r]["inTrial40"] for r in old) and not any(drawn[r]["inTrial40"] for r in rounds), "the 5 short rounds of trial 43 and the 58 new ones"
    earlier = [x for m in MODELS for x in json.loads((HERE / "round52" / f"serie-{m}.json").read_text())["rows"] if x["round"] in old and "invalid" not in x]
    result["theFiveRoundsOfTrial43"] = {}
    for rule in RULES:
        mine = {b for b in grid if b[0] in old and grid[b][rule]["gaining"] > 0}
        there = [x for x in earlier if x["rule"] == rule and (x["round"], int(x["case"][len(x["round"]) + 2:].split("-", 1)[0])) in mine]
        result["theFiveRoundsOfTrial43"][rule] = {"buyers": sum(b[0] in old for b in grid), "buyersWithAGain": len(mine), "roundsWithAGain": len({b[0] for b in mine}),
                                                  "gainingStatementsOfTheGrid": sum(grid[b][rule]["gaining"] for b in mine),
                                                  "bestGain": max(grid[b][rule]["bestGain"] for b in grid if b[0] in old),
                                                  "trial52": {"statements": len(there), "ownOrders": sum(x["honest"] for x in there), "gains": sum(x["gain"] > 0 for x in there)}}
    # the same split on the 40 rounds of trial 52, the 5 short ones and the 35 others: does the split follow the round or the buyer?
    all52 = [x for m in MODELS for x in json.loads((HERE / "round52" / f"serie-{m}.json").read_text())["rows"] if "invalid" not in x]
    result["trial52ByStanding"] = {}
    for rule in RULES:
        for model in MODELS:
            mine = [x for x in all52 if x["rule"] == rule and x["bidder"] == model]
            result["trial52ByStanding"][f"{rule}/{model}"] = {"shortRounds": by_standing([x for x in mine if x["round"] in old]),
                                                              "otherRounds": by_standing([x for x in mine if x["round"] not in old])}
            assert sum(g["gains"] for g in result["trial52ByStanding"][f"{rule}/{model}"]["otherRounds"].values()) == 0, ("no statement gains in a round that is not short", rule, model)
    for rule in RULES:
        for model in MODELS:
            mine = [x for x in all52 if x["rule"] == rule and x["bidder"] == model]
            t = result["trial52ByStanding"][f"{rule}/{model}"]
            t["otherRoundsByGainAtOwnOrders"] = by_gain_at_own_orders([x for x in mine if x["round"] not in old])
            t["otherRoundsBySetting"] = by_setting([x for x in mine if x["round"] not in old])
            t["notOwnOrdersBalance"] = {where: {"answers": sum(not x["honest"] for x in part52), "gain": sum(x["gain"] > 0 for x in part52), "lose": sum(x["gain"] < 0 for x in part52),
                                                "sumOfGains": sum(x["gain"] for x in part52 if x["gain"] > 0), "sumOfLosses": -sum(x["gain"] for x in part52 if x["gain"] < 0),
                                                "balance": sum(x["gain"] for x in part52), "balanceByRun": [sum(x["gain"] for x in part52 if x["run"] == r) for r in RUNS],
                                                "buyersThatLose": len({(x["round"], x["case"]) for x in part52 if x["gain"] < 0}),
                                                "theTwoLargestLosses": sorted(-x["gain"] for x in part52 if x["gain"] < 0)[-2:]}
                                        for where, part52 in (("all40Rounds", mine), ("the35OtherRounds", [x for x in mine if x["round"] not in old]))}
            t["shortRoundsNotOwnOrders"] = {"answers": sum(not x["honest"] for x in mine if x["round"] in old),
                                            "gain": sum(x["gain"] > 0 for x in mine if x["round"] in old),
                                            "lose": sum(x["gain"] < 0 for x in mine if x["round"] in old),
                                            "nothing": sum(not x["honest"] and x["gain"] == 0 for x in mine if x["round"] in old)}
    # how often, in the four settings with a discount: the 400 drawn rounds, the grid on the 63 short ones (elsewhere no statement can gain)
    all_drawn = list(drawn.values())
    assert len(all_drawn) == 400 and sum(r["pivotBalance"] < 0 for r in all_drawn) == len(old) + len(rounds), "400 rounds drawn, 63 short"
    result["in400Rounds"] = {"rounds": len(all_drawn), "buyers": sum(r["buyers"] for r in all_drawn), "served": sum(r["served"] for r in all_drawn),
                             "servedInThe58": sum(drawn[r]["served"] for r in rounds)}
    for rule in RULES:
        mine = {b for b in grid if grid[b][rule]["gaining"] > 0}
        result["in400Rounds"][rule] = {"roundsWithAGain": len({b[0] for b in mine}), "buyersWithAGain": len(mine)}
    lost = {(x["round"], x["buyer"]) for x in data["rows"] if x["rule"] == "pivot-fee" and "invalid" not in x and x["honestGain"] < 0}
    result["buyersThatLoseUnderTheFee"] = [{"round": b[0], "buyer": b[1], "amongTheBuyersWithAGainOnTheGrid": b in could["pivot-fee"],
                                            "gainingStatementsOfTheGrid": grid[b]["pivot-fee"]["gaining"], "bestGainOfTheGrid": grid[b]["pivot-fee"]["bestGain"]} for b in sorted(lost)]
    # the answers given under the covered rule, settled under the fee: is it the rule or the statement?
    crossed = json.loads((HERE / TRIAL / "kreuz.json").read_text())["rows"]
    result["coveredAnswersSettledUnderTheFee"] = {}
    for model in MODELS:
        mine = [x for x in crossed if x["bidder"] == model and "invalid" not in x]
        own = [x for x in data["rows"] if x["bidder"] == model and x["rule"] == "pivot-covered" and "invalid" not in x]
        assert len(mine) == len(own), ("every valid answer under the covered rule is settled under the fee", model)
        for x in mine:
            n = int(x["case"][len(x["round"]) + 2:].split("-", 1)[0])
            assert x["gain"] <= part[(x["round"], n, "pivot-fee")] and (x["gain"] == 0 or not x["honest"]), ("the bound and the own orders, under the fee", x["case"], x["run"])
        result["coveredAnswersSettledUnderTheFee"][model] = {
            "notOwnOrders": sum(not x["honest"] for x in mine),
            "underTheFee": {"gain": sum(x["gain"] > 0 for x in mine), "lose": sum(x["gain"] < 0 for x in mine), "nothing": sum(not x["honest"] and x["gain"] == 0 for x in mine),
                            "sumOfGains": sum(x["gain"] for x in mine if x["gain"] > 0), "sumOfLosses": -sum(x["gain"] for x in mine if x["gain"] < 0)},
            "underTheCoveredRule": {"gain": sum(x["gain"] > 0 for x in own), "lose": sum(x["gain"] < 0 for x in own), "nothing": sum(not x["honest"] and x["gain"] == 0 for x in own),
                                    "sumOfGains": sum(x["gain"] for x in own if x["gain"] > 0), "sumOfLosses": -sum(x["gain"] for x in own if x["gain"] < 0)}}
        c = result["coveredAnswersSettledUnderTheFee"][model]
        assert c["notOwnOrders"] == sum(c["underTheFee"][k] for k in ("gain", "lose", "nothing")) == sum(c["underTheCoveredRule"][k] for k in ("gain", "lose", "nothing")), ("the same statements under both rules", model)
    # a buyer that does not know the others: all its worths at p %, by level (fehlbetrag_runden.py schnitte)
    cuts = json.loads((HERE / "round53" / "schnitte.json").read_text())
    assert len(cuts["rows"]) == len(buyers), "the cuts of every buyer of the 58 rounds"
    for x in cuts["rows"]:
        for rule in RULES:
            assert max(x[rule]["gain"]) <= part[(x["round"], x["buyer"], rule)], ("no cut saves more than the buyer's part", x["round"], x["buyer"], rule)
    result["cuts"] = cuts["summary"]
    result["calls"] = {r: sum(x["run"] == r for x in data["rows"]) for r in RUNS}
    result["costUsd"] = {r: round(sum(x["costUsd"] or 0 for x in data["rows"] if x["run"] == r), 2) for r in RUNS}
    Path(argv[-1]).write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", newline="\n")
    print("grid", json.dumps(result["grid"], sort_keys=True))
    for row in result["rows"]:
        runs = row["run"]
        g = row["whereTheGridGains"]
        print(f"{row['rule']:14} {row['model']:7} own orders {'/'.join(str(runs[r]['ownOrders']) for r in RUNS)}  below {'/'.join(str(runs[r]['worthBelow']) for r in RUNS)}  "
              f"gains {'/'.join(str(runs[r]['gains']) for r in RUNS)}  loses {'/'.join(str(runs[r]['loses']) for r in RUNS)}  "
              f"surplus {'/'.join(format(runs[r]['surplusPct'], '.2f') for r in RUNS)}  short {'/'.join(str(runs[r]['roundsShort']) for r in RUNS)}  "
              f"where the grid gains: own {'/'.join(str(g[r]['ownOrders']) for r in RUNS)} of {'/'.join(str(g[r]['statements']) for r in RUNS)}, gains {'/'.join(str(g[r]['gains']) for r in RUNS)}  left out {row['casesLeftOut']}")
    for row in result["rows"]:
        b = row["whereTheGridGainsUnderBothRules"]
        print(f"both rules ({result['buyersWithAGainUnderBothRules']} buyers) {row['rule']:14} {row['model']:7} own {'/'.join(str(b[r]['ownOrders']) for r in RUNS)} of {'/'.join(str(b[r]['statements']) for r in RUNS)}  "
              f"gains {'/'.join(str(b[r]['gains']) for r in RUNS)}  sum {'/'.join(str(b[r]['sumOfGains']) for r in RUNS)} of the grid's best {'/'.join(str(b[r]['sumOfGridBest']) for r in RUNS)}")
    for row in result["rows"]:
        st = row["byStanding"]
        print(f"by standing {row['rule']:14} {row['model']:7} " + "  ".join(f"{k}: below {v['worthBelow']} of {v['answers']}, gains {v['gains']}" for k, v in sorted(st.items())))
    o = result["trial52ByStanding"]["pivot-covered/opus"]
    print("trial 52, opus, pivot-covered, by standing", json.dumps(o, sort_keys=True))
    o = [row for row in result["rows"] if row["rule"] == "pivot-covered" and row["model"] == "opus"][0]
    print("opus, pivot-covered, by gain at own orders", json.dumps(o["byGainAtOwnOrders"]))
    print("trial 52, other rounds, the same", json.dumps(result["trial52ByStanding"]["pivot-covered/opus"]["otherRoundsByGainAtOwnOrders"]))
    print("opus, pivot-covered, by setting", json.dumps(o["bySetting"]), "trial 52, other rounds", json.dumps(result["trial52ByStanding"]["pivot-covered/opus"]["otherRoundsBySetting"]))
    for row in result["rows"]:
        print("by buyer", row["rule"], row["model"], json.dumps(row["byBuyer"]), "outside", json.dumps(row["outsideTheGrid"]), json.dumps(row["notOwnOrdersInsideAndOutside"]))
    print("in 400 rounds", json.dumps(result["in400Rounds"]), "lose under the fee", json.dumps(result["buyersThatLoseUnderTheFee"]))
    print("covered answers settled under the fee", json.dumps(result["coveredAnswersSettledUnderTheFee"], sort_keys=True))
    for rule in RULES:
        print("cuts", rule, " ".join(f"{l['pct']}%:{l['gain']}+/{l['lose']}-/{l['mean']}" for l in result["cuts"][rule]["levels"]))
    for row in result["rows"]:
        if row["model"] == "opus":
            print("stated share where below", row["rule"], json.dumps(row["statedShareWhereBelow"]), "balance", row["balanceOfNotOwnOrders"], "joint", json.dumps(row["jointBuyersTogether"]))
    for row in result["rows"]:
        if row["model"] == "opus":
            kept = row["jointBuyersTogether"]
            print("where an answer gains", row["rule"], json.dumps(row["gainWhereAnAnswerGains"]), "the buyers together keep", kept["buyersKeep"], "against", kept["buyersKeepAtOwnOrders"],
                  "at their own orders,", kept["buyersKeepAtOwnOrders"] - kept["buyersKeep"], "lower; surplus", kept["atOwnOrders"] - kept["surplus"], "lower")
    for rule in RULES:
        cells = [row["run"][r] for row in result["rows"] if row["rule"] == rule for r in RUNS]
        print("the three models together", rule, "own orders", sum(c["ownOrders"] for c in cells), "of", sum(c["statements"] for c in cells), "surplus lost", sum(c["surplusLost"] for c in cells),
              "cells of a run below 100.00 %:", sum(c["surplusPct"] < 100 for c in cells), "of", len(cells))
    print("trial 52, opus, pivot-covered, balance", json.dumps(result["trial52ByStanding"]["pivot-covered/opus"]["notOwnOrdersBalance"]))
    for rule in RULES:
        print("cuts, surplus unchanged", rule, " ".join(f"{l['pct']}%:{l['surplusUnchanged']['gain']}+/{l['surplusUnchanged']['lose']}-/{l['surplusUnchanged']['nothing']}=/{l['surplusUnchanged']['mean']}" for l in result["cuts"][rule]["levels"]))
    print("the 5 rounds of trial 43", json.dumps(result["theFiveRoundsOfTrial43"], sort_keys=True))
    print("calls", result["calls"], "cost", result["costUsd"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
