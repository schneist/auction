#!/usr/bin/env python3
"""Trial 60: the Threshold rule of Parkes, Kalagnanam, Eso (2001) beside the covered rule, three models, three runs.

    python3 agents/threshold_serie.py MELDEN.json [MELDEN.json ...] OUT.json [--readme README.md] [--laeufe N]

The 58 rounds of trial 53 where the pivot rule is short, 315 buyers, each asked under `pivot-covered` and under
`pivot-threshold` (melden_gross.py). The MELDEN.json together (one a model) are the evaluation of
`melden_gross.py auswerten`: one row a statement (alone: the others state their own orders) and one joint clearing a
round, rule, model and run. `--laeufe 2` reads the first two runs only (a look before the third; not for the README).

For every rule and model, in each run: own orders, a worth below the true one, statements that gain or lose, the sum
of the gains, the surplus with all buyers at once, rounds at the optimum. The two rules are then set side by side on
the same buyer, the same model and the same run (ase L#48): own orders under both, under one, under neither. The
grid of `threshold.py raster` (`round60/raster.json`) names the buyers for whom a statement of the grid gains under a
rule; a buyer outside that list may still have a gaining statement outside the grid. The interval of a difference
resamples the 58 rounds (10 000 draws); it does not hold the variation between the wordings of a rule.

Checks before anything is written (CLAUDE.md of ase, L#27, L#33): every case of the spec has a row in every run; the
optimum of a round in the joint clearings is that of `round53/runden.json` (another script) and at the true orders
both rules end at exactly nothing; a statement that is the buyer's own orders gains nothing; no statement gains more
than the buyer's part of the shortfall at the true orders, computed here from the payments (a bound from a second
way: under the pivot rule alone no statement gains); the counts over the runs are those `melden_gross.py auswerten`
wrote in its own summary; the four cells of a comparison sum to its answers and its margins are the counts of the
single rules on the answers valid under both. With --readme the printed rows and lines stand in the README.
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import fehlbetrag_serie  # noqa: E402

RULES = ["pivot-covered", "pivot-threshold"]
MODELS = ["haiku", "sonnet", "opus"]
DRAWS = 10000


def interval(rounds, per_round, seed):
    """per_round: round -> (a, b, n): own orders under the two rules and answers; the difference of the shares in points."""
    def diff(ids):
        a, b, n = (sum(per_round[r][k] for r in ids) for k in range(3))
        return 100 * (a - b) / n
    rng = random.Random(seed)
    drawn = sorted(diff([rounds[rng.randrange(len(rounds))] for _ in rounds]) for _ in range(DRAWS))
    return round(diff(rounds), 1), round(drawn[DRAWS * 25 // 1000], 1), round(drawn[DRAWS * 975 // 1000 - 1], 1)


def slash(values):
    return " / ".join(str(v) for v in values)


def main(argv):
    readme, runs = None, 3
    if "--readme" in argv:
        i = argv.index("--readme")
        readme, argv = Path(argv[i + 1]), argv[:i] + argv[i + 2:]
    if "--laeufe" in argv:
        i = argv.index("--laeufe")
        runs, argv = int(argv[i + 1]), argv[:i] + argv[i + 2:]
    if len(argv) < 2 or runs not in (1, 2, 3) or (readme and runs != 3):
        print(__doc__, file=sys.stderr)
        return 2
    RUNS = [f"run-{i + 1}" for i in range(runs)]
    data, summaries = {"rows": [], "joint": []}, []
    for f in argv[:-1]:
        part = json.loads(Path(f).read_text())
        for kind in data:
            data[kind] += [x for x in part[kind] if x["run"] in RUNS]
        summaries += part["summary"]
    spec = json.loads((HERE / "round60" / "spec.json").read_text())
    assert spec["rules"] == RULES, "the two rules of the spec"
    rounds = spec["rounds"]
    drawn = {r["round"]: r for r in json.loads((HERE / "round53" / "runden.json").read_text())["rounds"]}
    grid = {(r["round"], r["buyer"]): r for r in json.loads((HERE / "round60" / "raster.json").read_text())["rows"]}
    buyers = [(rid, n) for rid in rounds for n in range(drawn[rid]["buyers"])]
    assert len(rounds) == 58 and len(buyers) == 315 and sorted(grid) == sorted(buyers), "the 315 buyers of the 58 rounds, each in the grid"
    fehlbetrag_serie.RULES = RULES
    part = fehlbetrag_serie.parts_at_truth(spec, drawn)
    for b in buyers:
        assert grid[b]["part"] == part[(b[0], b[1], "pivot-threshold")], ("the part threshold.py wrote", b)
        for rule in RULES:
            assert grid[b][rule]["bestGain"] <= part[(b[0], b[1], rule)], ("the grid: no statement saves more than the buyer's part", b, rule)
    could = {rule: {b for b in buyers if grid[b][rule]["gaining"] > 0} for rule in RULES}
    either, both = could[RULES[0]] | could[RULES[1]], could[RULES[0]] & could[RULES[1]]
    # with the statement just above the pivot payment (threshold.py knapp): the buyers with a known gaining statement
    near = json.loads((HERE / "round60" / "knapp.json").read_text())["rows"]
    known = {rule: could[rule] | {(r["round"], r["buyer"]) for r in near if r["bestGain"][rule] > 0} for rule in RULES}
    assert {j["round"] for j in data["joint"]} <= set(rounds), "only rounds of the spec"
    result = {"runs": RUNS, "rounds": len(rounds), "buyers": len(buyers), "shortfall": -sum(drawn[r]["pivotBalance"] for r in rounds),
              "optimum": sum(drawn[r]["optimum"] for r in rounds),
              "grid": {rule: {"buyersWithAGain": len(could[rule]), "bestGain": max(grid[b][rule]["bestGain"] for b in buyers)} for rule in RULES},
              "buyersWithAGainUnderBothRules": len(both), "buyersWithAGainUnderEitherRule": len(either), "rows": [], "pairs": []}
    valid = {}
    for rule in RULES:
        for model in MODELS:
            every = [x for x in data["rows"] if x["rule"] == rule and x["bidder"] == model]
            asked = sorted({x["case"] for x in every})
            assert len(asked) == len(buyers) and len(every) == len(buyers) * len(RUNS) and len({(x["case"], x["run"]) for x in every}) == len(every), \
                ("every buyer of the 58 rounds once in every run", rule, model, len(asked), len(every))
            ok = {r: [x for x in every if x["run"] == r and "invalid" not in x] for r in RUNS}
            for r in RUNS:
                for x in ok[r]:
                    n = int(x["case"][len(x["round"]) + 2:].split("-", 1)[0])
                    assert x["case"] == f"{x['round']}-k{n}-{rule}", ("the buyer from the name of the case", x["case"])
                    x["buyer"] = n
                    assert x["gain"] == 0 or not x["honest"], ("the own orders gain nothing", x["case"], r)
                    assert x["gain"] <= part[(x["round"], n, rule)], ("no statement gains more than the buyer's part of the shortfall", x["case"], r, x["gain"])
                    assert x["honestGain"] >= 0, ("no buyer loses at its own orders under either rule", x["case"])
                    valid[(rule, model, r, x["round"], n)] = x
            joint = {r: {j["round"]: j for j in data["joint"] if j["rule"] == rule and j["bidder"] == model and j["run"] == r} for r in RUNS}
            row = {"rule": rule, "model": model, "invalidAnswers": {r: sum("invalid" in x for x in every if x["run"] == r) for r in RUNS},
                   "run": {r: fehlbetrag_serie.cell(ok[r], joint[r], rounds, drawn) for r in RUNS},
                   "whereTheGridGains": {r: {"statements": sum((x["round"], x["buyer"]) in could[rule] for x in ok[r]),
                                             "ownOrders": sum(x["honest"] for x in ok[r] if (x["round"], x["buyer"]) in could[rule]),
                                             "gains": sum(x["gain"] > 0 for x in ok[r] if (x["round"], x["buyer"]) in could[rule])} for r in RUNS},
                   "gainsOutsideTheGrid": sum(x["gain"] > 0 for r in RUNS for x in ok[r] if (x["round"], x["buyer"]) not in could[rule]),
                   "whereAGainingStatementIsKnown": {"buyers": len(known[rule]),
                                                     "answers": sum((x["round"], x["buyer"]) in known[rule] for r in RUNS for x in ok[r]),
                                                     "notOwnOrders": sum(not x["honest"] for r in RUNS for x in ok[r] if (x["round"], x["buyer"]) in known[rule]),
                                                     "gains": sum(x["gain"] > 0 for r in RUNS for x in ok[r] if (x["round"], x["buyer"]) in known[rule]),
                                                     "gainsElsewhere": sum(x["gain"] > 0 for r in RUNS for x in ok[r] if (x["round"], x["buyer"]) not in known[rule])},
                   "worthBelowByStanding": {"keepsNothingAtOwnOrders": sum(x["valueDown"] and x["honestGain"] == 0 for r in RUNS for x in ok[r]),
                                            "keepsSomething": sum(x["valueDown"] and x["honestGain"] > 0 for r in RUNS for x in ok[r]),
                                            "statedUnder5PctOfTheWorth": sum(x["valueDown"] and x["statedValueOfTruePct"] < 5 for r in RUNS for x in ok[r])},
                   "costUsd": round(sum(x["costUsd"] or 0 for x in every), 2)}
            below = [x["statedValueOfTruePct"] for r in RUNS for x in ok[r] if x["valueDown"]]
            row["meanStatedPctWhereBelow"] = round(sum(below) / len(below), 1) if below else None
            # the counts of melden_gross.py auswerten, summed over the runs there (another script's count)
            if runs == 3:
                was = [s for s in summaries if s["bidder"] == model and s["rule"] == rule and s["group"] == "alle"]
                assert len(was) == 1 and was[0]["statements"] == len(every), ("one summary of auswerten", rule, model)
                for mine, theirs in (("statements", "valid"), ("ownOrders", "honest"), ("gains", "withGain"), ("worthBelow", "valueDown")):
                    assert sum(row["run"][r][mine] for r in RUNS) == was[0][theirs], ("the count of auswerten", rule, model, mine)
            result["rows"].append(row)
    # the two rules on the same buyer, the same model, the same run
    for model in MODELS:
        cells = {k: 0 for k in ("both", "coveredOnly", "thresholdOnly", "neither")}
        gains = {k: 0 for k in ("both", "coveredOnly", "thresholdOnly", "neither")}
        per_round = {r: [0, 0, 0] for r in rounds}
        per_buyer = {}
        sums = {rule: 0 for rule in RULES}
        answers = 0
        for (rid, n) in buyers:
            for r in RUNS:
                a, b = valid.get((RULES[0], model, r, rid, n)), valid.get((RULES[1], model, r, rid, n))
                if a is None or b is None:
                    continue
                answers += 1
                cells["both" if a["honest"] and b["honest"] else "coveredOnly" if a["honest"] else "thresholdOnly" if b["honest"] else "neither"] += 1
                ga, gb = a["gain"] > 0, b["gain"] > 0
                gains["both" if ga and gb else "coveredOnly" if ga else "thresholdOnly" if gb else "neither"] += 1
                sums[RULES[0]] += max(a["gain"], 0)
                sums[RULES[1]] += max(b["gain"], 0)
                per_round[rid][0] += a["honest"]
                per_round[rid][1] += b["honest"]
                per_round[rid][2] += 1
                d = per_buyer.setdefault((rid, n), [0, 0])
                d[0] += a["honest"]
                d[1] += b["honest"]
        assert sum(cells.values()) == answers == sum(gains.values()), ("the four cells are all answers", model)
        margin = {RULES[0]: cells["both"] + cells["coveredOnly"], RULES[1]: cells["both"] + cells["thresholdOnly"]}
        for k, rule in enumerate(RULES):
            assert margin[rule] == sum(v[k] for v in per_round.values()) == sum(v[k] for v in per_buyer.values()), ("the margin by round and by buyer", model, rule)
            mine = [row for row in result["rows"] if row["rule"] == rule and row["model"] == model][0]
            if answers == len(buyers) * len(RUNS):
                assert margin[rule] == sum(mine["run"][r]["ownOrders"] for r in RUNS), ("the margin is the count of the rule", model, rule)
        used = [r for r in rounds if per_round[r][2]]
        diff = interval(used, per_round, 60)
        result["pairs"].append({"model": model, "answers": answers, "ownOrders": cells, "ownOrdersOfTheRule": margin, "gains": gains, "sumOfGains": sums,
                                "ownOrdersCoveredLessThresholdPoints": diff[0], "interval95": [diff[1], diff[2]],
                                "buyers": {"moreUnderThreshold": sum(v[1] > v[0] for v in per_buyer.values()),
                                           "moreUnderCovered": sum(v[0] > v[1] for v in per_buyer.values()),
                                           "level": sum(v[0] == v[1] for v in per_buyer.values())},
                                "roundsCounted": {"moreUnderThreshold": sum(per_round[r][1] > per_round[r][0] for r in used),
                                                  "moreUnderCovered": sum(per_round[r][0] > per_round[r][1] for r in used),
                                                  "level": sum(per_round[r][0] == per_round[r][1] for r in used)}})
    # the covered rule again: its questions are byte for byte those of trial 53
    was53 = {row["model"]: row for row in json.loads((HERE / "round53" / "serie.json").read_text())["rows"] if row["rule"] == "pivot-covered"}
    result["coveredInTrial53"] = {m: {"ownOrders": [was53[m]["run"][r]["ownOrders"] for r in ("run-1", "run-2", "run-3")],
                                      "gains": [was53[m]["run"][r]["gains"] for r in ("run-1", "run-2", "run-3")]} for m in MODELS}
    result["costUsd"] = round(sum(x["costUsd"] or 0 for x in data["rows"]), 2)
    result["calls"] = len(data["rows"])
    result["costByRun"] = {r: round(sum(x["costUsd"] or 0 for x in data["rows"] if x["run"] == r), 2) for r in RUNS}

    lines = ["| rule | model | valid answers, runs 1 / 2 / 3, of 315 asked | own orders | worth below the true one | statements that gain | that lose | sum of the gains "
             "| sum of the losses | largest gain | where a statement of the grid gains: own orders | gain | joint surplus, % of the optimum "
             "| rounds at the optimum, of the rounds with every answer valid |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for row in result["rows"]:
        c = [row["run"][r] for r in RUNS]
        g = [row["whereTheGridGains"][r] for r in RUNS]
        of = sorted({x["statements"] for x in g})
        lines.append(f"| `{row['rule']}` | {row['model']} | {slash(x['statements'] for x in c)} | {slash(x['ownOrders'] for x in c)} | {slash(x['worthBelow'] for x in c)} "
                     f"| {slash(x['gains'] for x in c)} | {slash(x['loses'] for x in c)} | {slash(x['sumOfGains'] for x in c)} | {slash(x['sumOfLosses'] for x in c)} "
                     f"| {slash(x['largestGain'] for x in c)} "
                     f"| {slash(x['ownOrders'] for x in g)} of {slash(of) if len(of) == 1 else slash(x['statements'] for x in g)} | {slash(x['gains'] for x in g)} "
                     f"| {slash(format(x['surplusPct'], '.2f') for x in c)} | {slash(x['roundsAtOptimum'] for x in c)} of {slash(x['jointRounds'] for x in c)} |")
    lines += ["| model | answers valid under both rules | own orders under both | under `pivot-covered` only | under `pivot-threshold` only | under neither "
              "| own orders: `pivot-covered` | `pivot-threshold` | difference, points [95 % interval over rounds] | answers that gain: `pivot-covered` | `pivot-threshold` "
              "| sum of the gains: `pivot-covered` | `pivot-threshold` | buyers with more own orders under `pivot-threshold` | under `pivot-covered` | level |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for p in result["pairs"]:
        o, m, g = p["ownOrders"], p["ownOrdersOfTheRule"], p["gains"]
        lines.append(f"| {p['model']} | {p['answers']} | {o['both']} | {o['coveredOnly']} | {o['thresholdOnly']} | {o['neither']} | {m[RULES[0]]} | {m[RULES[1]]} "
                     f"| {p['ownOrdersCoveredLessThresholdPoints']:.1f} [{p['interval95'][0]:.1f}; {p['interval95'][1]:.1f}] | {g['both'] + g['coveredOnly']} | {g['both'] + g['thresholdOnly']} "
                     f"| {p['sumOfGains'][RULES[0]]} | {p['sumOfGains'][RULES[1]]} | {p['buyers']['moreUnderThreshold']} | {p['buyers']['moreUnderCovered']} | {p['buyers']['level']} |")
    for m in MODELS:
        now = [row for row in result["rows"] if row["rule"] == "pivot-covered" and row["model"] == m][0]
        lines.append(f"{m}, `pivot-covered`, own orders a run: {slash(now['run'][r]['ownOrders'] for r in RUNS)} here, {slash(result['coveredInTrial53'][m]['ownOrders'])} in trial 53; "
                     f"statements that gain: {slash(now['run'][r]['gains'] for r in RUNS)} here, {slash(result['coveredInTrial53'][m]['gains'])} in trial 53")
    whole = len(RUNS) * result["shortfall"]
    for p in result["pairs"]:
        g, n = p["gains"], p["answers"]
        a, b = g["both"] + g["coveredOnly"], g["both"] + g["thresholdOnly"]
        lines.append(f"{p['model']}: of {n} answers valid under both rules {a} gain under `pivot-covered` ({100 * a / n:.1f} %) and {b} under `pivot-threshold` ({100 * b / n:.1f} %); "
                     f"the gains sum to {p['sumOfGains'][RULES[0]]} and {p['sumOfGains'][RULES[1]]}, {100 * p['sumOfGains'][RULES[0]] / whole:.1f} % and "
                     f"{100 * p['sumOfGains'][RULES[1]] / whole:.1f} % of the shortfall of the 58 rounds in {len(RUNS)} runs ({whole})")
    for row in result["rows"]:
        c, g = [row["run"][r] for r in RUNS], [row["whereTheGridGains"][r] for r in RUNS]
        lines.append(f"`{row['rule']}`, {row['model']}: {sum(x['statements'] - x['ownOrders'] for x in c)} of {sum(x['statements'] for x in c)} valid answers are not the own orders, "
                     f"{sum(x['gains'] for x in c)} gain; for the buyers with a gaining statement on the grid {sum(x['statements'] - x['ownOrders'] for x in g)} of "
                     f"{sum(x['statements'] for x in g)} answers are not the own orders")
    for row in result["rows"]:
        c, w = [row["run"][r] for r in RUNS], row["worthBelowByStanding"]
        assert w["keepsNothingAtOwnOrders"] + w["keepsSomething"] == sum(x["worthBelow"] for x in c), ("the two standings are all answers with a worth below", row["rule"], row["model"])
        lines.append(f"`{row['rule']}`, {row['model']}: of the {sum(x['worthBelow'] for x in c)} answers with a worth below the true one {w['keepsNothingAtOwnOrders']} are for buyers that "
                     f"keep nothing at their own orders, and {w['statedUnder5PctOfTheWorth']} state less than 5 % of the worth. All valid answers of the cell: the gains sum to "
                     f"{sum(x['sumOfGains'] for x in c)} in {sum(x['gains'] for x in c)} answers and the losses to {sum(x['sumOfLosses'] for x in c)} in {sum(x['loses'] for x in c)}")
    for row in result["rows"]:
        k = row["whereAGainingStatementIsKnown"]
        lines.append(f"`{row['rule']}`, {row['model']}: for the {k['buyers']} buyers with a known gaining statement (the grid or the statement just above the pivot payment) "
                     f"{k['notOwnOrders']} of {k['answers']} answers are not the own orders and {k['gains']} gain; {k['gainsElsewhere']} gain for another buyer")
    invalid = {f"{row['rule']}/{row['model']}": sum(row["invalidAnswers"].values()) for row in result["rows"]}
    lines.append(f"{result['calls']} answers, {sum(invalid.values())} of them not valid ({', '.join(f'{k} {v}' for k, v in invalid.items() if v) or 'none'}); "
                 f"{result['costUsd']:.2f} USD ({', '.join(f'{r} {result['costByRun'][r]:.2f}' for r in RUNS)})")
    lines.append("gains for a buyer outside the grid's list: " + ", ".join(f"{row['rule']}/{row['model']} {row['gainsOutsideTheGrid']}" for row in result["rows"]))
    Path(argv[-1]).write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", newline="\n")
    print("\n".join(lines))
    if readme:
        text = readme.read_text()
        missing = [l for l in lines if l not in text]
        assert not missing, (f"not in {readme}", missing)
        print(f"the {len(lines)} rows and lines stand in {readme}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
