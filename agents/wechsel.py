#!/usr/bin/env python3
"""Trial 55: the covered rule in its two wordings, asked side by side in one series (opus only).

    python3 agents/wechsel.py [--laeufe N] [--readme README.md] ERSTE.json ZWEITE.json OUT.json

Trials 53 and 54 asked the two wordings one after the other on one day. Opus stated less for more buyers under
the second wording, and other cells moved as well, so either the clause moves the counts or two series differ by
more than their runs do (ase `gegenpruefung-jaamas-wer-zahlt.md`, Teil 10, A109). Trial 55 asks both wordings of
"pivot-covered" in the same minutes: every case in the first and in the second wording at the same place of two
lists that run side by side. ERSTE.json and ZWEITE.json are the evaluations of `melden_gross.py auswerten` for the
answers to the first and to the second wording (rows of other rules or models are left out; of the runs the first
N, default 2).

The unit is the round: buyers of one round are not independent, and neither are the runs of one buyer. Over the
buyers that gain at their own orders under the rule and have a valid answer in every run of both wordings: the
answers below the true worth in a round under the second wording against the first, and an exact sign test over
the rounds where they differ. Beside it the buyers below by run, the buyers below in at least one run and in all,
how far below, and the same counts for the same buyers and runs of trials 53 and 54 (asked one after the other).

How the result is read was written down before the series (README, trial 55):
  "the clause"  more answers below under the second wording, sign test by round p < 0.05;
  "the series"  p >= 0.05 and the difference in the share of answers below under a third of that between trials
                53 and 54 for the same buyers and runs;
  "open"        anything else.

Checks before anything is written: both files hold the same cases and runs; a buyer's gain at its own orders is
the same under both wordings; the answers below are counted twice (by buyer and by round) and must agree; and
with `--gegen FORMULIERUNG.json` (the dry run on trials 53 and 54 with three runs) the counts must be those
`formulierung.py` wrote (another script). With `--readme README.md` the tables of the README's section on
trial 55 are printed here, and every row of them must stand in the README as printed (ase L#53).
"""
from __future__ import annotations

import json
import statistics
import sys
from collections import Counter
from pathlib import Path

from formulierung import buyer_of, quartiles, two_sided

HERE = Path(__file__).resolve().parent
RULE, MODEL = "pivot-covered", "opus"
SEQUENTIAL = {"first": "round53", "second": "round54"}


def answers(path, runs):
    """buyer -> run -> row, for the rule, the model and the first runs."""
    rows = [x for x in json.loads(Path(path).read_text())["rows"] if x["rule"] == RULE and x["bidder"] == MODEL and x["run"] in runs]
    by = {}
    for x in rows:
        assert x["run"] not in by.setdefault(buyer_of(x), {}), ("a case and run twice", path, x["case"], x["run"])
        by[buyer_of(x)][x["run"]] = x
    assert by and all(sorted(v) == runs for v in by.values()), ("every buyer has every run", path, len(by))
    return by


def compare(by, runs):
    """The counts over the buyers that gain at their own orders and are valid in every run of both wordings."""
    assert set(by["first"]) == set(by["second"]), "the same buyers under both wordings"
    valid = sorted(b for b in by["first"] if all("invalid" not in by[w][b][r] for w in by for r in runs))
    for b in valid:
        assert len({by[w][b][r]["honestGain"] for w in by for r in runs}) == 1, ("a buyer's gain at its own orders does not depend on run or wording", b)
    gain = [b for b in valid if by["first"][b][runs[0]]["honestGain"] > 0]
    rounds = sorted({b[0] for b in gain})
    out = {"buyers": len(gain), "buyersValidThroughout": len(valid), "buyersInAll": len(by["first"]), "rounds": len(rounds), "runs": len(runs)}
    below = {w: {b: [by[w][b][r]["valueDown"] for r in runs] for b in gain} for w in by}
    for w in by:
        down = [by[w][b][r] for b in gain for r in runs if by[w][b][r]["valueDown"]]
        out[w] = {"answers": len(gain) * len(runs), "below": len(down), "belowPct": round(100 * len(down) / (len(gain) * len(runs)), 1),
                  "buyersBelowByRun": [sum(below[w][b][i] for b in gain) for i in range(len(runs))],
                  "buyersInOneOrMore": sum(any(v) for v in below[w].values()), "buyersInAll": sum(all(v) for v in below[w].values()),
                  "statedShareWhereBelow": quartiles([x["statedValueOfTruePct"] for x in down]),
                  "ownOrders": sum(by[w][b][r]["honest"] for b in gain for r in runs)}
        assert sum(out[w]["buyersBelowByRun"]) == out[w]["below"], ("the buyers below by run sum to the answers below", w)
    # the round as the unit: the answers below in a round, the second wording against the first
    per = {w: Counter() for w in by}
    for w in by:
        for b in gain:
            per[w][b[0]] += sum(below[w][b])
        assert sum(per[w].values()) == out[w]["below"], ("the answers below counted by round", w)
    more, fewer = sum(per["second"][r] > per["first"][r] for r in rounds), sum(per["second"][r] < per["first"][r] for r in rounds)
    out["answersBelowByRound"] = {"rounds": len(rounds), "moreInTheSecond": more, "moreInTheFirst": fewer, "equal": len(rounds) - more - fewer,
                                  "signTestTwoSided": round(two_sided(fewer, more), 4)}
    a, c = {b for b in gain if any(below["first"][b])}, {b for b in gain if any(below["second"][b])}
    net = Counter(b[0] for b in c - a)
    net.subtract(Counter(b[0] for b in a - c))
    out["buyersInOneOrMoreByRound"] = {"both": len(a & c), "firstOnly": len(a - c), "secondOnly": len(c - a), "neither": len(gain) - len(a | c),
                                       "roundsWithABuyerThatDiffers": len({b[0] for b in (a - c) | (c - a)}),
                                       "moreInTheSecond": sum(v > 0 for v in net.values()), "moreInTheFirst": sum(v < 0 for v in net.values())}
    out["buyersInOneOrMoreByRound"]["signTestTwoSided"] = round(two_sided(out["buyersInOneOrMoreByRound"]["moreInTheFirst"], out["buyersInOneOrMoreByRound"]["moreInTheSecond"]), 4)
    out["differenceOfBelowPct"] = round(out["second"]["belowPct"] - out["first"]["belowPct"], 1)
    return out, gain


def further(by, gain, runs):
    """Counts an independent reader asked for after the series (2026-12-11); `compare` and the reading are unchanged.
    All valid answers, also of buyers without a gain; the round as the unit in each run alone; and how deep, on the
    answers that are below the true worth under both wordings for the same buyer in the same run."""
    out = {"allValidAnswers": {}}
    for w in by:
        rows = [by[w][b][r] for b in by[w] for r in runs if "invalid" not in by[w][b][r]]
        out["allValidAnswers"][w] = {"answers": len(rows), "below": sum(bool(x["valueDown"]) for x in rows)}
    out["answersBelowByRoundByRun"] = []
    for r in runs:
        per = {w: Counter() for w in by}
        for w in by:
            for b in gain:
                per[w][b[0]] += bool(by[w][b][r]["valueDown"])
        rounds = sorted({b[0] for b in gain})
        more, fewer = sum(per["second"][x] > per["first"][x] for x in rounds), sum(per["second"][x] < per["first"][x] for x in rounds)
        out["answersBelowByRoundByRun"].append({"run": r, "moreInTheSecond": more, "moreInTheFirst": fewer, "equal": len(rounds) - more - fewer})
    pairs = [(by["first"][b][r]["statedValueOfTruePct"], by["second"][b][r]["statedValueOfTruePct"]) for b in gain for r in runs
             if by["first"][b][r]["valueDown"] and by["second"][b][r]["valueDown"]]
    out["belowUnderBothInTheSameRun"] = {"answers": len(pairs), "medianFirst": round(statistics.median(x for x, _ in pairs), 2), "medianSecond": round(statistics.median(y for _, y in pairs), 2),
                                         "deeperInTheSecond": sum(y < x for x, y in pairs), "shallowerInTheSecond": sum(y > x for x, y in pairs), "equal": sum(y == x for x, y in pairs),
                                         "meanDifference": round(statistics.mean(y - x for x, y in pairs), 2)}
    return out


def tables(result):
    """The rows of the README's tables on trial 55."""
    runs = result["runs"]
    lines = ["| wording | answers below the true worth | buyers below, by run | in at least one run | in every run | the buyer's own orders stated | stated worth where below, median |",
             "|---|---|---|---|---|---|---|"]
    for w in ("first", "second"):
        c = result[w]
        lines.append(f"| {w} | {c['below']} of {c['answers']} ({c['belowPct']} %) | {' / '.join(str(x) for x in c['buyersBelowByRun'])} | {c['buyersInOneOrMore']} | "
                     f"{c['buyersInAll']} | {c['ownOrders']} | {c['statedShareWhereBelow']['median']} % |")
    s = result["theSameBuyersOneAfterTheOther"]
    lines += [f"| the same {s['buyers']} buyers, {runs} runs | first wording, answers below | second wording, answers below | difference of the shares, points |", "|---|---|---|---|"]
    for name, key, d in (("one after the other (trials 53 and 54)", "sequential", "differenceOfBelowPctSequential"), ("side by side (trial 55)", "sideBySide", "differenceOfBelowPctSideBySide")):
        lines.append(f"| {name} | {s[key]['first']['below']} of {s[key]['first']['answers']} | {s[key]['second']['below']} of {s[key]['second']['answers']} | {s[d]} |")
    t = result["answersBelowByRound"]
    exact = two_sided(t["moreInTheFirst"], t["moreInTheSecond"])
    lines += ["| rounds | more answers below under the second wording | fewer | as many | exact sign test, two-sided |", "|---|---|---|---|---|",
              f"| {t['rounds']} | {t['moreInTheSecond']} | {t['moreInTheFirst']} | {t['equal']} | {'p < 0.0001' if exact < 0.0001 else 'p = ' + str(round(exact, 4))} |"]
    f = result["further"]
    a, d = f["allValidAnswers"], f["belowUnderBothInTheSameRun"]
    lines += ["| counted after the series | first wording | second wording |", "|---|---|---|",
              f"| answers below the true worth, all valid answers | {a['first']['below']} of {a['first']['answers']} | {a['second']['below']} of {a['second']['answers']} |",
              f"| stated worth at the median, the {d['answers']} answers below under both wordings for the same buyer and run | {d['medianFirst']} % | {d['medianSecond']} % |",
              "| run | rounds with more answers below under the second wording | fewer | as many |", "|---|---|---|---|"]
    lines += [f"| {x['run'][4:]} | {x['moreInTheSecond']} | {x['moreInTheFirst']} | {x['equal']} |" for x in f["answersBelowByRoundByRun"]]
    lines += [f"| of the {d['answers']} answers | deeper under the second wording | less deep | the same | mean difference, points |", "|---|---|---|---|---|",
              f"| | {d['deeperInTheSecond']} | {d['shallowerInTheSecond']} | {d['equal']} | {d['meanDifference']} |"]
    return lines


def calls(path, runs):
    """Calls, invalid answers and cost of the rule's rows in an evaluation, by run."""
    rows = [x for x in json.loads(Path(path).read_text())["rows"] if x["rule"] == RULE and x["bidder"] == MODEL and x["run"] in runs]
    return {"calls": len(rows), "invalid": sum("invalid" in x for x in rows), "costUsd": round(sum(x["costUsd"] for x in rows), 2),
            "costUsdByRun": [round(sum(x["costUsd"] for x in rows if x["run"] == r), 2) for r in runs]}


def main(argv):
    args, n, against, readme = list(argv), 2, None, None
    if "--readme" in args:
        i = args.index("--readme")
        readme = args[i + 1]
        del args[i:i + 2]
    if "--laeufe" in args:
        i = args.index("--laeufe")
        n = int(args[i + 1])
        del args[i:i + 2]
    if "--gegen" in args:
        i = args.index("--gegen")
        against = args[i + 1]
        del args[i:i + 2]
    if len(args) != 3 or n < 1:
        print(__doc__, file=sys.stderr)
        return 2
    runs = [f"run-{i}" for i in range(1, n + 1)]
    side = {"first": answers(args[0], runs), "second": answers(args[1], runs)}
    result, gain = compare(side, runs)
    result["further"] = further(side, gain, runs)
    # the same buyers and runs where the wordings were asked one after the other (trials 53 and 54)
    seq = {w: answers(HERE / d / f"serie-{MODEL}.json", runs) for w, d in SEQUENTIAL.items()}
    assert set(seq["first"]) == set(side["first"]), "the buyers of trial 55 are those of trials 53 and 54"
    both = [b for b in gain if all("invalid" not in seq[w][b][r] for w in seq for r in runs)]
    again, _ = compare({w: {b: seq[w][b] for b in seq[w]} for w in seq}, runs)
    same = {w: {"answers": len(both) * n, "below": sum(seq[w][b][r]["valueDown"] for b in both for r in runs)} for w in seq}
    here = {w: {"answers": len(both) * n, "below": sum(side[w][b][r]["valueDown"] for b in both for r in runs)} for w in side}
    pct = lambda cell: round(100 * cell["below"] / cell["answers"], 1)
    result["theSameBuyersOneAfterTheOther"] = {"buyers": len(both), "trials": SEQUENTIAL, "sequential": same, "sideBySide": here,
                                               "differenceOfBelowPctSequential": round(pct(same["second"]) - pct(same["first"]), 1),
                                               "differenceOfBelowPctSideBySide": round(pct(here["second"]) - pct(here["first"]), 1),
                                               "sequentialAlone": {k: again[k] for k in ("buyers", "answersBelowByRound", "differenceOfBelowPct")}}
    t, d, s = result["answersBelowByRound"], result["theSameBuyersOneAfterTheOther"]["differenceOfBelowPctSideBySide"], result["theSameBuyersOneAfterTheOther"]["differenceOfBelowPctSequential"]
    result["reading"] = ("the clause" if t["signTestTwoSided"] < 0.05 and t["moreInTheSecond"] > t["moreInTheFirst"] else
                         "the series" if t["signTestTwoSided"] >= 0.05 and abs(d) * 3 < abs(s) else "open")
    if against:
        said = [r for r in json.loads(Path(against).read_text())["rows"] if (r["rule"], r["model"]) == (RULE, MODEL)][0]["byStanding"]["gainsAtOwnOrders"]
        got = (result["buyers"], result["first"]["buyersBelowByRun"], result["second"]["buyersBelowByRun"], result["first"]["below"], result["second"]["below"],
               result["first"]["buyersInOneOrMore"], result["second"]["buyersInOneOrMore"], result["first"]["buyersInAll"], result["second"]["buyersInAll"],
               result["answersBelowByRound"], {k: result["buyersInOneOrMoreByRound"][k] for k in ("moreInTheSecond", "moreInTheFirst", "signTestTwoSided")})
        want = (said["buyers"], said["buyersBelowByRun"]["first"], said["buyersBelowByRun"]["second"], said["first"]["worthBelow"], said["second"]["worthBelow"],
                said["inOneOrMore"]["first"], said["inOneOrMore"]["second"], said["inAll"]["first"], said["inAll"]["second"],
                said["answersBelowByRound"], {k: said["inOneOrMore"]["byRound"][k] for k in ("moreInTheSecond", "moreInTheFirst", "signTestTwoSided")})
        assert got == want, ("the counts as formulierung.py wrote them", got, want)
        print(f"as {against} has them: {result['buyers']} buyers, by run {got[1]} and {got[2]}, answers below by round {json.dumps(got[9])}")
    result["calls"] = {"first": calls(args[0], runs), "second": calls(args[1], runs)}
    result["calls"]["costUsd"] = round(result["calls"]["first"]["costUsd"] + result["calls"]["second"]["costUsd"], 2)
    result["answersBelowByRound"]["signTestTwoSidedExact"] = two_sided(result["answersBelowByRound"]["moreInTheFirst"], result["answersBelowByRound"]["moreInTheSecond"])
    Path(args[2]).write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", newline="\n")
    lines = tables(result)
    print("\n".join(lines))
    if readme:
        text = Path(readme).read_text().split("\n")
        missing = [line for line in lines if line not in text]
        assert not missing, ("a row of the tables is not in the README as the script prints it", missing)
        print(f"the {len(lines)} rows of the tables stand in {readme}")
    for w in ("first", "second"):
        c = result[w]
        print(f"{w:6} wording: {c['below']} of {c['answers']} answers below ({c['belowPct']} %), buyers by run {c['buyersBelowByRun']}, in at least one run {c['buyersInOneOrMore']}, "
              f"in all {c['buyersInAll']} of {result['buyers']}; own orders {c['ownOrders']}; share {json.dumps(c['statedShareWhereBelow'])}")
    print("answers below by round", json.dumps(result["answersBelowByRound"]), "buyers in at least one run by round", json.dumps(result["buyersInOneOrMoreByRound"]))
    print("the same buyers, one after the other and side by side", json.dumps(result["theSameBuyersOneAfterTheOther"]))
    print("calls", json.dumps(result["calls"]), "sign test by round, exact", result["answersBelowByRound"]["signTestTwoSidedExact"])
    print(f"buyers {result['buyers']} of {result['buyersValidThroughout']} valid throughout of {result['buyersInAll']}; runs {n}; difference of the share below {result['differenceOfBelowPct']} points; "
          f"reading: {result['reading']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
