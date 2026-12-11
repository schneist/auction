#!/usr/bin/env python3
"""Trial 54: the two rules of trial 53 in a second wording, compared buyer by buyer with trial 53.

    python3 agents/formulierung.py OUT.json [README.md]

With README.md: the two tables of the README's section on trial 54 are printed here, and every row of them must
stand in the README as printed (ase L#53: two cells typed from memory were wrong).

Trial 53 left open whether opus states less under "pivot-covered" because its share of the shortfall falls with
what it states, or because the sentence of that rule names the buyer's stated worth and the sentence of
"pivot-fee" names no figure of the buyer. Trial 54 asks the same 630 cases with the last clause of each rule in
other words (`melden.WORDINGS["zweite"]`, the same payment): the clause of "pivot-covered" does not repeat "stated
worth", the clause of "pivot-fee" carries those words and says they do not count.

Read: `round53/serie-<model>.json` and `round54/serie-<model>.json` (rows of `melden_gross.py auswerten`), and the
two summaries `round53/serie.json`, `round54/serie.json` (`fehlbetrag_serie.py`). The unit is the buyer: three
answers a buyer are not independent (trial 53). For every rule and model, over the buyers that gain at their own
orders under the rule and have three valid answers in both trials: for how many the model states a worth below the
true one in at least one run and in all three, under the first wording, under the second, under both, under
neither; the answers below the true worth, how far below and what they gain. The same split for the buyers of the
other standing (nothing at their own orders).

Checks before anything is written: the cases and runs of the two trials are the same; a buyer's gain at its own
orders is the same in both trials (it does not depend on the wording); the counts by buyer of each trial, taken
over the buyers with three valid answers in that trial alone, are those `fehlbetrag_serie.py` wrote (another
script, another loop); the answers below by run are the cells of the summaries; which trial is which, by the wording in
its spec.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from math import comb
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = ["run-1", "run-2", "run-3"]
RULES = ["pivot-covered", "pivot-fee"]
MODELS = ["haiku", "sonnet", "opus"]
TRIALS = {"first": "round53", "second": "round54"}


def buyer_of(x):
    return x["round"], int(x["case"][len(x["round"]) + 2:].split("-", 1)[0])


def two_sided(a, b):
    """Exact sign test on the buyers that differ between the wordings: a one way, b the other, each as likely as the other."""
    n, k = a + b, min(a, b)
    return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def quartiles(values):
    v = sorted(values)
    return {"answers": len(v), "quartile1": v[len(v) // 4], "median": v[len(v) // 2], "quartile3": v[3 * len(v) // 4]} if v else {"answers": 0}


def tables(summary, result):
    """The rows of the README's two tables: the cells by run, and the buyers that gain at their own orders."""
    def by_run(t, rule, key):
        return " | ".join(" / ".join(str(summary[t][(rule, m)]["run"][r][key]) for r in RUNS) for m in MODELS)

    def gains_and_loses(rule):
        return " | ".join(" / ".join(str(summary["second"][(rule, m)]["run"][r]["gains"]) for r in RUNS) + " and " +
                          " / ".join(str(summary["second"][(rule, m)]["run"][r]["loses"]) for r in RUNS) for m in MODELS)

    first = [f"| states its own orders, runs 1 / 2 / 3, of 315 | `pivot-fee`, first wording (trial 53) | {by_run('first', 'pivot-fee', 'ownOrders')} |",
             f"| | `pivot-fee`, second wording | {by_run('second', 'pivot-fee', 'ownOrders')} |",
             f"| | `pivot-covered`, first wording (trial 53) | {by_run('first', 'pivot-covered', 'ownOrders')} |",
             f"| | `pivot-covered`, second wording | {by_run('second', 'pivot-covered', 'ownOrders')} |",
             f"| states a worth below the true one | `pivot-fee`, second wording | {by_run('second', 'pivot-fee', 'worthBelow')} |",
             f"| | `pivot-covered`, second wording | {by_run('second', 'pivot-covered', 'worthBelow')} |",
             f"| gains / loses by it | `pivot-fee`, second wording | {gains_and_loses('pivot-fee')} |",
             f"| | `pivot-covered`, second wording | {gains_and_loses('pivot-covered')} |"]
    second = []
    rows = {(r["rule"], r["model"]): r["byStanding"]["gainsAtOwnOrders"] for r in result["rows"]}
    for model in reversed(MODELS):
        for rule in RULES:
            x = rows[(rule, model)]
            one, every = x["inOneOrMore"], x["inAll"]
            second.append(f"| {model}, `{rule}` | {x['buyers']} | {one['first']} | {one['second']} | {one['both']} | {one['firstOnly']} | {one['secondOnly']} | {one['neither']} | "
                          f"{every['first']} / {every['second']} |")
    return first + second


def main(argv):
    if len(argv) not in (1, 2):
        print(__doc__, file=sys.stderr)
        return 2
    rows = {t: {m: json.loads((HERE / d / f"serie-{m}.json").read_text())["rows"] for m in MODELS} for t, d in TRIALS.items()}
    summary = {t: {(r["rule"], r["model"]): r for r in json.loads((HERE / d / "serie.json").read_text())["rows"]} for t, d in TRIALS.items()}
    wording = {t: json.loads((HERE / d / "spec.json").read_text()).get("wording") for t, d in TRIALS.items()}
    assert wording == {"first": None, "second": "zweite"}, ("the first trial has the wording of RULE_TEXT, the second the second wording", wording)
    result = {"rows": [], "trials": TRIALS}
    for rule in RULES:
        for model in MODELS:
            by = {}                                               # trial -> buyer -> run -> row
            for t in TRIALS:
                mine = [x for x in rows[t][model] if x["rule"] == rule]
                assert len(mine) == 945 and sorted({x["run"] for x in mine}) == RUNS, ("945 answers in three runs", t, rule, model)
                by[t] = {}
                for x in mine:
                    by[t].setdefault(buyer_of(x), {})[x["run"]] = x
                assert len(by[t]) == 315 and all(len(v) == 3 for v in by[t].values()), ("315 buyers with three answers", t, rule, model)
            assert set(by["first"]) == set(by["second"]), ("the same buyers in both trials", rule, model)
            valid = {t: {b for b, v in by[t].items() if all("invalid" not in x for x in v.values())} for t in TRIALS}
            at_own = {}
            for t in TRIALS:
                for b in valid[t]:
                    gains = {x["honestGain"] for x in by[t][b].values()}
                    assert len(gains) == 1 and at_own.setdefault(b, gains.copy()) == gains, ("a buyer's gain at its own orders does not depend on run or wording", rule, model, b)
            at_own = {b: g.pop() for b, g in at_own.items()}

            def below(t, b):
                return [x["valueDown"] for x in by[t][b].values()]

            # against the other script: each trial alone, the buyers that gain at their own orders
            for t in TRIALS:
                alone = [b for b in valid[t] if at_own[b] > 0]
                said = summary[t][(rule, model)]["byBuyer"]["worthBelowWhereTheBuyerGainsAtOwnOrders"]
                got = {"buyers": len(alone), "inAll": sum(all(below(t, b)) for b in alone), "inOneOrMore": sum(any(below(t, b)) for b in alone),
                       "inTwoOrMore": sum(sum(below(t, b)) >= 2 for b in alone), "inNone": sum(not any(below(t, b)) for b in alone)}
                assert got == said, ("by buyer as fehlbetrag_serie.py wrote it", t, rule, model, got, said)
                for r in RUNS:
                    cell = summary[t][(rule, model)]["run"][r]
                    answers = [x for x in rows[t][model] if x["rule"] == rule and x["run"] == r and "invalid" not in x]
                    assert (len(answers), sum(x.get("valueDown", False) for x in answers), sum(x.get("honest", False) for x in answers)) == (cell["statements"], cell["worthBelow"], cell["ownOrders"]), \
                        ("the cells of the summary", t, rule, model, r)
            row = {"rule": rule, "model": model, "validInBothTrials": len(valid["first"] & valid["second"]), "byStanding": {}}
            for standing, keep in (("gainsAtOwnOrders", lambda g: g > 0), ("nothingAtOwnOrders", lambda g: g == 0), ("losesAtOwnOrders", lambda g: g < 0),
                                   ("allBuyers", lambda g: True)):
                both = sorted(b for b in valid["first"] & valid["second"] if keep(at_own[b]))
                if not both:
                    continue
                part = {"buyers": len(both)}
                for name, test in (("inOneOrMore", any), ("inAll", all)):
                    a = {b for b in both if test(below("first", b))}
                    c = {b for b in both if test(below("second", b))}
                    part[name] = {"first": len(a), "second": len(c), "both": len(a & c), "firstOnly": len(a - c), "secondOnly": len(c - a), "neither": len(both) - len(a | c),
                                  "signTestTwoSided": round(two_sided(len(a - c), len(c - a)), 4)}
                    assert part[name]["both"] + part[name]["firstOnly"] + part[name]["secondOnly"] + part[name]["neither"] == len(both), "the four fields are the buyers"
                    # buyers of one round are not independent: the same test with the round as the unit
                    rounds = sorted({b[0] for b in both})
                    more = sum(sum(b[0] == r for b in c - a) > sum(b[0] == r for b in a - c) for r in rounds)
                    fewer = sum(sum(b[0] == r for b in c - a) < sum(b[0] == r for b in a - c) for r in rounds)
                    net = Counter(b[0] for b in c - a)
                    net.subtract(Counter(b[0] for b in a - c))
                    assert (more, fewer) == (sum(v > 0 for v in net.values()), sum(v < 0 for v in net.values())) and sum(net.values()) == len(c - a) - len(a - c), \
                        ("the rounds counted a second way", rule, model, standing, name)
                    part[name]["byRound"] = {"rounds": len(rounds), "withABuyerThatDiffers": len({b[0] for b in (a - c) | (c - a)}), "moreInTheSecond": more, "moreInTheFirst": fewer,
                                             "signTestTwoSided": round(two_sided(fewer, more), 4)}
                count = {t: {r: sum(sum(below(t, b)) for b in both if b[0] == r) for r in sorted({b[0] for b in both})} for t in TRIALS}
                up, down = sum(count["second"][r] > count["first"][r] for r in count["first"]), sum(count["second"][r] < count["first"][r] for r in count["first"])
                part["answersBelowByRound"] = {"rounds": len(count["first"]), "moreInTheSecond": up, "moreInTheFirst": down, "equal": len(count["first"]) - up - down,
                                               "signTestTwoSided": round(two_sided(down, up), 4)}
                part["buyersBelowByRun"] = {t: [sum(by[t][b][r]["valueDown"] for b in both) for r in RUNS] for t in TRIALS}
                for t in TRIALS:
                    answers = [x for b in both for x in by[t][b].values()]
                    down = [x for x in answers if x["valueDown"]]
                    other = [x for x in answers if not x["honest"]]
                    part[t] = {"answers": len(answers), "ownOrders": sum(x["honest"] for x in answers), "worthBelow": len(down),
                               "statedShareWhereBelow": quartiles([x["statedValueOfTruePct"] for x in down]),
                               "notOwnOrders": {"answers": len(other), "gain": sum(x["gain"] > 0 for x in other), "lose": sum(x["gain"] < 0 for x in other),
                                                "nothing": sum(x["gain"] == 0 for x in other), "balance": sum(x["gain"] for x in other)}}
                assert all(sum(part["buyersBelowByRun"][t]) == part[t]["worthBelow"] for t in TRIALS), ("the buyers below by run sum to the answers below", rule, model, standing)
                row["byStanding"][standing] = part
            whole, pieces = row["byStanding"]["allBuyers"], [v for k, v in row["byStanding"].items() if k != "allBuyers"]
            assert whole["buyers"] == sum(v["buyers"] for v in pieces) == row["validInBothTrials"] and all(
                whole[name][k] == sum(v[name][k] for v in pieces) for name in ("inOneOrMore", "inAll") for k in ("first", "second", "both", "firstOnly", "secondOnly", "neither")), \
                ("all buyers are the buyers of the three standings", rule, model)
            result["rows"].append(row)
    result["costUsd"] = {t: round(sum(x["costUsd"] or 0 for m in MODELS for x in rows[t][m]), 2) for t in TRIALS}
    result["calls"] = {t: sum(len(rows[t][m]) for m in MODELS) for t in TRIALS}
    result["invalidAnswers"] = {t: {m: sum("invalid" in x for x in rows[t][m]) for m in MODELS} for t in TRIALS}
    Path(argv[0]).write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", newline="\n")
    for row in result["rows"]:
        for standing, part in row["byStanding"].items():
            one, every = part["inOneOrMore"], part["inAll"]
            print(f"{row['rule']:14} {row['model']:7} {standing:19} buyers {part['buyers']:3}  below in >=1 run: first {one['first']}, second {one['second']} "
                  f"(both {one['both']}, first only {one['firstOnly']}, second only {one['secondOnly']}, neither {one['neither']}, p {one['signTestTwoSided']})  "
                  f"in all 3: first {every['first']}, second {every['second']}")
            print(f"   by round: {json.dumps(one['byRound'])}  answers below by round: {json.dumps(part['answersBelowByRound'])}  buyers below by run: {json.dumps(part['buyersBelowByRun'])}")
            for t in TRIALS:
                p = part[t]
                print(f"   {t:6} answers {p['answers']}  own {p['ownOrders']}  below {p['worthBelow']}  share {json.dumps(p['statedShareWhereBelow'])}  not own {json.dumps(p['notOwnOrders'])}")
    print("cost", result["costUsd"], "calls", result["calls"], "invalid", result["invalidAnswers"])
    lines = tables(summary, result)
    print("\n".join(lines))
    if len(argv) == 2:
        readme = Path(argv[1]).read_text().split("\n")
        missing = [line for line in lines if line not in readme]
        assert not missing, ("a row of the tables is not in the README as the script prints it", missing)
        print(f"{len(lines)} rows of the two tables stand in {argv[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
