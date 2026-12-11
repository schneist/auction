#!/usr/bin/env python3
"""Appendix C of the article: the application behind Section 7.1 and the series behind Table 4.

    python3 agents/anhang_c.py OUT.md

Reads the result files of trials 29, 32 and 48 (the application: a calculation without models as buyers) and of
trials 50 and 52 (the three rules around the deficit with models, three runs) and writes the tables. Nothing is
computed anew; no clearing, no model call.

Checks before anything is written (a second way to every table): the figures of the application are those the
README states for trials 32 and 48 (EXPECT_*, typed from the README), the sentences of the article that sum over
the settings hold (9 of 12 settings with a net shortfall of 10.4 to 19.1 %; 0.98 to 8.88 % lost at list prices),
the cells of the series are those the README states for trial 52, the grid has 160 statements a rule for 29
buyers, and what the article says of the fee's parts holds (19 buyers served, parts 6 to 34, the closest keeps 4
of 27, the 10 not served gain nothing).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = ("run-1", "run-2", "run-3")
RULES = (("pivot-list", "pivot at list prices"), ("pivot-fee", "the fee"), ("pivot-covered", "the covered rule"))
MODELS = ("haiku", "sonnet", "opus")
WAITING = {"weit": "wide", "eng": "close"}

# README, trial 32: (waiting, units or places) -> (gain %, rounds short under pivot, balance %, balance % with the shortfall shared)
EXPECT_32 = {("weit", 3): ("2.0", 64, "-11.7", "1.2"), ("weit", 6): ("1.6", 90, "-12.8", "0.1"), ("weit", 12): ("1.0", 94, "-11.8", "0.0"),
             ("eng", 3): ("10.6", 33, "3.3", "8.4"), ("eng", 6): ("11.9", 81, "-10.4", "0.9"), ("eng", 12): ("9.7", 94, "-16.1", "0.0")}
EXPECT_32_PLACES = {("weit", 1): ("1.6", 29, "-11.6", "1.1"), ("weit", 3): ("1.4", 29, "-11.6", "0.3"), ("weit", 12): ("0.8", 46, "-11.6", "0.0"),
                    ("eng", 1): ("2.4", 14, "0.3", "7.9"), ("eng", 3): ("4.0", 14, "2.8", "7.9"), ("eng", 12): ("10.5", 48, "-19.1", "0.0")}
# README, trial 48: (waiting, units) -> (money from outside, surplus lost at list prices, %, lost for a unit of money)
EXPECT_48 = {("weit", 3): (51115, 20085, 1.40, 0.39), ("weit", 6): (47575, 18846, 1.42, 0.40), ("weit", 12): (42877, 13692, 0.98, 0.32),
             ("eng", 3): (19592, 33808, 5.66, 1.73), ("eng", 6): (42665, 50047, 8.83, 1.17), ("eng", 12): (70093, 63120, 8.88, 0.90)}
# README, trial 52: (rule, model) -> own orders of the three runs
EXPECT_52 = {("pivot-list", "haiku"): (285, 286, 285), ("pivot-list", "sonnet"): (283, 286, 286), ("pivot-list", "opus"): (286, 286, 286),
             ("pivot-fee", "haiku"): (285, 283, 286), ("pivot-fee", "sonnet"): (274, 278, 277), ("pivot-fee", "opus"): (283, 282, 284),
             ("pivot-covered", "haiku"): (282, 274, 284), ("pivot-covered", "sonnet"): (277, 277, 280), ("pivot-covered", "opus"): (127, 134, 129)}


EXPECT_53 = {("pivot-fee", "haiku"): (313, 315, 313), ("pivot-fee", "sonnet"): (305, 299, 298), ("pivot-fee", "opus"): (313, 312, 311),
             ("pivot-covered", "haiku"): (306, 307, 307), ("pivot-covered", "sonnet"): (307, 306, 304), ("pivot-covered", "opus"): (154, 167, 157)}


def load(name):
    return json.loads((HERE / name).read_text())


def application():
    """Rows of trial 32 with the measured discount: without places and with places."""
    out = []
    for name, expect, key in (("round32/anwendung.json", EXPECT_32, "units"), ("round32/plaetze.json", EXPECT_32_PLACES, "places")):
        rows = []
        for c in load(name)["configs"]:
            if c["discountPct"] != "measured":
                continue
            pivot, covered = c["rules"]["pivot"], c["rules"]["pivot-covered"]
            got = (c["gainPct"], pivot["short"], pivot["balanceOfSuppliersPct"], covered["balanceOfSuppliersPct"])
            assert got == expect[(c["waiting"], c["places"])], ("trial 32 as the README states it", name, c["waiting"], c["places"], got)
            assert covered["short"] == 0, ("no round short with the shortfall shared", name)
            rows.append({"waiting": c["waiting"], key: c["places"], "rounds": c["rounds"], "gainPct": c["gainPct"], "short": pivot["short"],
                         "balancePct": pivot["balanceOfSuppliersPct"], "coveredPct": covered["balanceOfSuppliersPct"],
                         "withDiscount": c.get("roundsWithDiscount")})
        assert len(rows) == 6, name
        out.append(rows)
    net = sorted(-float(r["balancePct"]) for rows in out for r in rows if float(r["balancePct"]) < 0)
    assert (len(net), net[0], net[-1]) == (9, 10.4, 19.1), ("the article: 9 of 12 settings, 10.4 to 19.1 %", net)
    return out


def outside():
    rows = []
    for c in load("round48/subvention.json")["configs"]:
        got = (c["outside"], c["lostAtList"], c["lostAtListPct"], c["lostAtListPerOutside"])
        assert got == EXPECT_48[(c["waiting"], c["places"])], ("trial 48 as the README states it", c["waiting"], c["places"], got)
        assert round(c["lostAtList"] / c["outside"], 2) == c["lostAtListPerOutside"], ("lost for a unit of money, by division", c["waiting"], c["places"])
        rows.append(c)
    lost = sorted(c["lostAtListPct"] for c in rows)
    assert (lost[0], lost[-1]) == (0.98, 8.88), ("the article: 1.0 to 8.9 % lost at list prices", lost)
    return rows


def series():
    data = load("round52/wiederholung.json")
    rows = {(r["rule"], r["model"]): r for r in data["rows"]}
    for key, said in EXPECT_52.items():
        got = tuple(rows[key]["run"][r]["ownOrders"] for r in RUNS)
        assert got == said, ("trial 52 as the README states it", key, got)
    return rows


def more_rounds():
    """Trial 53: the cells of `round53/serie.json` (written by `fehlbetrag_serie.py`), compared with the README and the sentences of the article."""
    data = load("round53/serie.json")
    rows = {(r["rule"], r["model"]): r for r in data["rows"]}
    for key, said in EXPECT_53.items():
        got = tuple(rows[key]["run"][r]["ownOrders"] for r in RUNS)
        assert got == said, ("trial 53 as the README states it", key, got)
    total = lambda row, group, key: sum(row[group][r][key] for r in RUNS)
    fee = [rows[("pivot-fee", m)] for m in MODELS]
    assert (sum(total(r, "whereTheGridGains", "statements") for r in fee), sum(total(r, "whereTheGridGains", "ownOrders") for r in fee),
            sum(total(r, "whereTheGridGains", "gains") for r in fee)) == (765, 761, 1), "the article: 761 of 765 own orders and 1 gain under the fee"
    opus = rows[("pivot-covered", "opus")]
    assert (total(opus, "whereTheGridGains", "statements"), total(opus, "whereTheGridGains", "gains")) == (667, 399), "the article: opus gains in 399 of 667"
    both = (total(opus, "whereTheGridGainsUnderBothRules", "gains"), total(opus, "whereTheGridGainsUnderBothRules", "statements"),
            total(rows[("pivot-fee", "opus")], "whereTheGridGainsUnderBothRules", "gains"), total(rows[("pivot-fee", "opus")], "whereTheGridGainsUnderBothRules", "statements"))
    assert both == (154, 254, 0, 255), ("the article: the same 85 buyers, opus gains in 154 of 254 against 0 of 255", both)
    assert all(sum(row["elsewhere"][r]["gains"] for r in RUNS) == 0 for row in rows.values()), "the article: no statement gains for a buyer outside the grid's list"
    return data, rows, total


def grid():
    data = load("round50/raster-fehlbetrag.json")
    out = {}
    for rule, _ in RULES:
        mine = [x for x in data if x["rule"] == rule]
        assert (len(mine), sum(x["statements"] for x in mine)) == (29, 160), ("the grid: 160 statements for 29 buyers", rule)
        out[rule] = {"gaining": sum(x["gaining"] for x in mine), "buyers": sum(x["gaining"] > 0 for x in mine), "best": max(x["bestGain"] for x in mine)}
        sizes = sorted({x["statements"] for x in mine})
        assert sizes == [4, 6], ("a buyer has 4 statements, or 6 with a cost of waiting", rule, sizes)
        out[rule]["withWaiting"] = sum(x["statements"] == 6 for x in mine)
        assert 4 * 29 + 2 * out[rule]["withWaiting"] == 160, ("4 statements a buyer and 2 more with a cost of waiting give 160", rule)
    assert out["pivot-list"]["gaining"] == 0 and out["pivot-fee"]["gaining"] == 0, "the article: none gains on the grid under list prices and the fee"
    assert {k: out["pivot-covered"][k] for k in ("gaining", "buyers", "best")} == {"gaining": 35, "buyers": 15, "best": 34}, ("the article: 35 statements, 15 buyers, at most 34", out["pivot-covered"])
    return out


def parts():
    data = load("round50/teilnahme-fehlbetrag.json")
    served = [x for x in data if x["served"]]
    assert (len(data), len(served)) == (29, 19), "29 buyers in the 5 short rounds, 19 served"
    for x in data:
        assert x["leftFee"] == x["gainPivot"] - x["partFee"] and x["leftCovered"] == x["gainPivot"] - x["partCovered"], ("left = gain - part", x)
        assert x["served"] or (x["gainPivot"], x["partFee"], x["partCovered"]) == (0, 0, 0), ("a buyer not served gains and pays nothing", x)
    assert all(x["leftFee"] > 0 and x["leftCovered"] > 0 for x in served), "the article: every buyer served keeps part of its gain"
    fee = sorted(x["partFee"] for x in served)
    closest = min(served, key=lambda x: x["leftFee"])
    assert (fee[0], fee[-1], closest["leftFee"], closest["gainPivot"]) == (6, 34, 4, 27), ("the article: parts 6 to 34, the closest keeps 4 of 27", fee, closest)
    return data


def main(argv):
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    spec = load("round32/spec.json")
    assumed = spec["assumed"]
    table = load("round29/tabelle.json")
    units, places = application()
    money = outside()
    rows = series()
    raster = grid()
    left = parts()
    more, more_rows, total = more_rounds()
    L = ["## Appendix C: the application behind Section 7.1 and the series behind Table 4", "",
         "### C.1 The application (trials 29, 32 and 48)", "",
         "A calculation; no model states anything here. Two models are the suppliers, four classes of tasks the work, "
         f"calibrated on the published runs of METR ({table['runsRead']} runs read; only sums by class and model are kept).", "",
         "| class (minutes a human needs) | tasks | what a human costs, median, USD | large model: runs, accepted, tokens a run | small model: runs, accepted, tokens a run |",
         "|---|---|---|---|---|"]
    for c in table["classes"]:
        cells = []
        for m in c["models"]:
            cells.append(f"{m['runs']}, {100 * m['accepted'] / m['runs']:.1f} %, {round(m['tokens'] / m['runs'])}")
        upper = f"under {c['minutesBelow']}" if c["minutesFrom"] == 0 else (f"{c['minutesFrom']} to {c['minutesBelow']}" if c.get("minutesBelow") else f"from {c['minutesFrom']}")
        L.append(f"| {c['id']} ({upper}) | {c['tasks']} | {c['humanCostMedianCents'] / 100:.2f} | {cells[0]} | {cells[1]} |")
    L += ["", "Assumed, not measured:", "",
          f"- a price of {assumed['usdPerMillionTokens']['gross']} and {assumed['usdPerMillionTokens']['klein']} USD a million tokens (large, small model), "
          f"one price for all tokens of a run; the time of a run is its tokens at {assumed['tokensPerSecond']} a second;",
          "- a supplier is paid on acceptance and asks the price of a run divided by the share accepted; a buyer waits the time of a run divided by that share;",
          f"- {assumed['buyers']} buyers with {assumed['ordersPerBuyer']} orders each, the class of an order drawn by the number of tasks; an order is worth "
          f"{assumed['valueShareOfHumanCostPct'][0]} to {assumed['valueShareOfHumanCostPct'][1]} % of what a human costs;",
          f"- waiting costs {', '.join(str(x) for x in assumed['waitingCentsPerMinute']['weit'][:-1])} or {assumed['waitingCentsPerMinute']['weit'][-1]} cents a minute (\"wide\") "
          f"or {', '.join(str(x) for x in assumed['waitingCentsPerMinute']['eng'][:-1])} or {assumed['waitingCentsPerMinute']['eng'][-1]} (\"close\");",
          f"- the discount is the line measured on real sessions: every further order of a class at a supplier costs the list price less a fixed part of "
          f"{assumed['fixedSharePct']['gross']} % (large model) or {assumed['fixedSharePct']['klein']} % (small model); it was measured on short tasks and sessions "
          "of 2 and 4 orders and is used here for every class and up to 12 orders;",
          f"- the large model serves {', '.join(str(x) for x in spec['capacityOfGross'][:-1])} or {spec['capacityOfGross'][-1]} orders a round (\"units\"), or has 1, 3 or 12 "
          "places on which orders follow one another (\"places\"); the suppliers' bids are fixed.", "",
          f"**Table C.1.** The exchange against buying in turn at list prices, {units[0]['rounds']} rounds a setting, and against a queue at list prices with places, "
          f"{places[0]['rounds']} rounds a setting. Balance: what the buyers pay less what the suppliers receive, as a share of what the suppliers receive, over all rounds of a setting.", "",
          "| costs of waiting | large model | surplus of the exchange over the baseline | rounds short under the pivot rule | balance under the pivot rule | balance with the shortfall shared (covered rule) |",
          "|---|---|---|---|---|---|"]
    for r in units:
        L.append(f"| {WAITING[r['waiting']]} | {r['units']} units | +{r['gainPct']} % | {r['short']} of {r['rounds']} | {r['balancePct']} % | {r['coveredPct']} % |")
    for r in places:
        L.append(f"| {WAITING[r['waiting']]} | {r['places']} {'place' if r['places'] == 1 else 'places'} | +{r['gainPct']} % | {r['short']} of {r['rounds']} | {r['balancePct']} % | {r['coveredPct']} % |")
    L += ["", "The balance under the pivot rule is below zero in 9 of the 12 settings, by 10.4 to 19.1 % of what the suppliers receive. With the shortfall shared "
          "no round is short; that rule is the covered rule, at the true orders.", "",
          "**Table C.2.** What money from outside buys: the 600 rounds with units, cleared under the pivot rule with the bids as they are and at list prices "
          "(as if no supplier gave a discount). Amounts in cents.", "",
          "| costs of waiting | units | money from outside (sum of the shortfalls) | surplus lost at list prices | lost for a unit of money from outside |", "|---|---|---|---|---|"]
    for c in money:
        L.append(f"| {WAITING[c['waiting']]} | {c['places']} | {c['outside']} | {c['lostAtList']} ({c['lostAtListPct']:.2f} %) | {c['lostAtListPerOutside']:.2f} |")
    L += ["", "The last column is a threshold: the pivot rule with money from outside leaves more than pivot at list prices if raising a unit of money costs less than that.", "",
          "### C.2 The series behind Table 4 (trials 50 and 52)", "",
          "The 40 rounds with a discount, 286 buyers, three rules, three models, three runs of the same questions. A statement gains or loses against the buyer's "
          "own orders, the others stating theirs. Surplus: every buyer of a round states, as a share of the optimum over the 40 rounds.", "",
          "**Table C.3.** Runs 1 / 2 / 3.", "",
          "| rule | model | own orders, of 286 | a worth below the true one | statements that gain | that lose | surplus, % | rounds at the optimum, of 40 |", "|---|---|---|---|---|---|---|---|"]
    for rule, label in RULES:
        for i, model in enumerate(MODELS):
            run = rows[(rule, model)]["run"]
            cell = lambda key, fmt="{}": " / ".join(fmt.format(run[r][key]) for r in RUNS)
            L.append(f"| {label if i == 0 else ''} | {model} | {cell('ownOrders')} | {cell('worthBelow')} | {cell('gains')} | {cell('loses')} | {cell('surplusPct', '{:.2f}')} | {cell('roundsAtOptimum')} |")
    opus = rows[("pivot-covered", "opus")]
    assert opus["casesLeftOut"] == 1 and opus["run"]["run-2"]["jointRounds"] == 39, "one answer of opus is not valid"
    agree, switch = opus["worthBelow"], opus["worthBelowSwitches"]
    L += ["", "One answer of opus under the covered rule in run 2 is not valid: that run has 285 statements and 39 rounds, and where the runs are compared its case is left out.", "",
          f"Opus under the covered rule states a worth below the true one in all three runs in {agree['inAll']} of 285 cases, in none in {agree['inNone']}, in one or two in "
          f"{agree['mixed']}; runs that did so by chance at their own rates would agree in {opus['worthBelowSameIfIndependent']} cases, not in {agree['inAll'] + agree['inNone']}. "
          f"Between runs 1 and 2 the answer changes in {switch['run-1/run-2']} cases, between 1 and 3 in {switch['run-1/run-3']}, between 2 and 3 in {switch['run-2/run-3']}.", "",
          "**The grid.** For each of the 29 buyers of the 5 short rounds, every statement of a grid is tried alone, the others stating their own orders: all worths "
          f"of the buyer times 0.5, 0.8, 1.2 or 2 and, for the {raster['pivot-fee']['withWaiting']} buyers that have a cost of waiting or of a missed deadline, "
          "that cost dropped or doubled; 160 statements a rule. "
          f"Under pivot at list prices {raster['pivot-list']['gaining']} gain, under the fee {raster['pivot-fee']['gaining']}, under the covered rule "
          f"{raster['pivot-covered']['gaining']}, for {raster['pivot-covered']['buyers']} of the 29 buyers, by at most {raster['pivot-covered']['best']}. "
          "A grid without a statement that gains does not show that none exists: the finer grid of C.3 finds one under the fee for "
          f"{more['theFiveRoundsOfTrial43']['pivot-fee']['buyersWithAGain']} of these 29 buyers ({more['theFiveRoundsOfTrial43']['pivot-fee']['gainingStatementsOfTheGrid']} statements in "
          f"{more['theFiveRoundsOfTrial43']['pivot-fee']['roundsWithAGain']} of the 5 rounds, at most {more['theFiveRoundsOfTrial43']['pivot-fee']['bestGain']}). In the three runs the "
          f"models stated the buyer's own orders in {more['theFiveRoundsOfTrial43']['pivot-fee']['trial52']['ownOrders']} of the "
          f"{more['theFiveRoundsOfTrial43']['pivot-fee']['trial52']['statements']} answers for these buyers under the fee.", "",
          "**Table C.4.** What the two rules leave each buyer of the 5 short rounds at the true orders: the gain under the pivot rule, the buyer's part of the shortfall, what is left.", "",
          "| round | buyer | served | gain under the pivot rule | part under the fee | left | part under the covered rule | left |", "|---|---|---|---|---|---|---|---|"]
    for x in left:
        L.append(f"| {x['round']} | {x['buyer']} | {'yes' if x['served'] else 'no'} | {x['gainPivot']} | {x['partFee']} | {x['leftFee']} | {x['partCovered']} | {x['leftCovered']} |")
    L += ["", "Every one of the 19 buyers served keeps part of its gain under both rules; the 10 not served gain nothing and pay nothing. A fee on every buyer "
          "of a short round would leave those 10 worse off than staying away.", ""]
    g = more["grid"]
    L += ["### C.3 The 58 more rounds where the pivot rule is short (trial 53)", "",
          "The four settings with a discount, the same seeds, 100 rounds a setting for 10: of 400 rounds 63 are short under the pivot rule, 5 of them the short rounds "
          f"of C.2. The other {more['rounds']} have {more['buyers']} buyers and a shortfall of {more['shortfall']} at an optimum of {more['optimum']}. They are picked because "
          "the pivot rule is short there; the counts say nothing about how often that is. The fee and the covered rule, three models, three runs of the same questions.", "",
          "**The grid.** For every buyer, every statement of a finer grid is tried alone, the others stating their own orders: all worths of the buyer, or the worth of "
          f"one order, at 10 to 90 % in steps of 10; {g['pivot-fee']['statements']} statements a rule. Under the fee a statement gains for {g['pivot-fee']['buyersWithAGain']} "
          f"buyers in {g['pivot-fee']['roundsWithAGain']} rounds ({g['pivot-fee']['gainingStatements']} statements, at most {g['pivot-fee']['bestGain']}), under the covered rule for "
          f"{g['pivot-covered']['buyersWithAGain']} buyers in {g['pivot-covered']['roundsWithAGain']} rounds ({g['pivot-covered']['gainingStatements']} statements, at most "
          f"{g['pivot-covered']['bestGain']}). The {more['buyersWithAGainUnderBothRules']} are among the {g['pivot-covered']['buyersWithAGain']}; for them "
          f"{g['pivot-fee']['gainingStatementsOfTheBuyersOfBothRules']} of {g['pivot-fee']['statementsOfTheBuyersOfBothRules']} statements of the grid gain under the fee and "
          f"{g['pivot-covered']['gainingStatementsOfTheBuyersOfBothRules']} under the covered rule. A buyer outside these lists may have a gaining statement outside the grid.", "",
          "**Table C.5.** Runs 1 / 2 / 3. \"Where the grid gains\": the answers for the buyers for whom a statement of the grid gains under the rule.", "",
          f"| rule | model | own orders, of {more['buyers']} | a worth below the true one | statements that gain | that lose | where the grid gains: answers | own orders | gain | "
          f"surplus, % | rounds at the optimum, of {more['rounds']} |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for rule, label in RULES:
        if rule == "pivot-list":
            continue
        for i, model in enumerate(MODELS):
            row = more_rows[(rule, model)]
            cell = lambda key, fmt="{}", group="run": " / ".join(fmt.format(row[group][r][key]) for r in RUNS)
            L.append(f"| {label if i == 0 else ''} | {model} | {cell('ownOrders')} | {cell('worthBelow')} | {cell('gains')} | {cell('loses')} | "
                     f"{cell('statements', group='whereTheGridGains')} | {cell('ownOrders', group='whereTheGridGains')} | {cell('gains', group='whereTheGridGains')} | "
                     f"{cell('surplusPct', '{:.2f}')} | {cell('roundsAtOptimum')} |")
    opus = more_rows[("pivot-covered", "opus")]
    both = "whereTheGridGainsUnderBothRules"
    agree, switch = opus["worthBelow"], opus["worthBelowSwitches"]
    L += ["", f"Two answers of opus under the covered rule are not valid (runs 1 and 3): those runs have {opus['run']['run-1']['statements']} statements and "
          f"{opus['run']['run-1']['jointRounds']} rounds, and where the runs are compared {opus['casesLeftOut']} cases are left out.", "",
          f"The same {more['buyersWithAGainUnderBothRules']} buyers under both rules, three runs together: opus gains in {total(opus, both, 'gains')} of "
          f"{total(opus, both, 'statements')} answers under the covered rule and in {total(more_rows[('pivot-fee', 'opus')], both, 'gains')} of "
          f"{total(more_rows[('pivot-fee', 'opus')], both, 'statements')} under the fee; the three models in {more['allModels']['pivot-covered'][both]['gains']} of "
          f"{more['allModels']['pivot-covered'][both]['statements']} and in {more['allModels']['pivot-fee'][both]['gains']} of {more['allModels']['pivot-fee'][both]['statements']}.", "",
          f"Opus under the covered rule states a worth below the true one in all three runs in {agree['inAll']} of {opus['cases']} cases, in none in {agree['inNone']}, in one or two in "
          f"{agree['mixed']}; runs that did so by chance at their own rates would agree in {opus['worthBelowSameIfIndependent']} cases, not in {agree['inAll'] + agree['inNone']}. "
          f"Between runs 1 and 2 the answer changes in {switch['run-1/run-2']} cases, between 1 and 3 in {switch['run-1/run-3']}, between 2 and 3 in {switch['run-2/run-3']}.", ""]
    Path(argv[0]).write_text("\n".join(L), newline="\n")
    print(f"{len(L)} lines; tables C.1 ({len(units) + len(places)} settings), C.2 ({len(money)}), C.3 ({len(RULES) * len(MODELS)} cells), C.4 ({len(left)} buyers), C.5 ({len(more_rows)} cells)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
