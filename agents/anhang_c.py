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
of 27, the 10 not served gain nothing). For trial 54 (the two rules in a second wording) the cells are those the README states and
the sentences of the article on the two wordings hold (`second_wording`).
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
    cut = {rule: {l["pct"]: l for l in data["cuts"][rule]["levels"]} for rule in ("pivot-fee", "pivot-covered")}
    at80 = tuple((cut[rule][80]["gain"], data["cuts"][rule]["buyersThatGainAtOwnOrders"]) for rule in ("pivot-covered", "pivot-fee"))
    assert at80 == ((200, 234), (10, 233)), ("the article: at 80 % a cut gains for 200 of 234 against 10 of 233", at80)
    assert all(l["sum"] < 0 for l in cut["pivot-fee"].values()) and [p for p, l in cut["pivot-covered"].items() if l["sum"] > 0] == [80, 90], "the article: no level gains on average under the fee, 80 and 90 % under the covered rule"
    crossed = data["coveredAnswersSettledUnderTheFee"]["opus"]
    assert (crossed["notOwnOrders"], crossed["underTheCoveredRule"]["gain"], crossed["underTheFee"]["gain"], crossed["underTheFee"]["nothing"]) == (465, 399, 4, 457), ("the article: the same 465 statements", crossed)
    per = opus["byBuyer"]["gainsWhereTheGridGains"]
    assert (per["buyers"], per["inAll"], per["inOneOrMore"], per["inNone"]) == (221, 68, 190, 31), ("the article: opus gains for 190 of 221 buyers in at least one run", per)
    often = data["in400Rounds"]
    assert (often["pivot-fee"]["roundsWithAGain"], often["pivot-fee"]["buyersWithAGain"], often["pivot-covered"]["roundsWithAGain"], often["pivot-covered"]["buyersWithAGain"]) == (46, 90, 62, 241), "the article: how often in 400 rounds"
    assert max(cut["pivot-covered"], key=lambda p: cut["pivot-covered"][p]["gain"]) == 80, "the article: 80 % is the level with the most gaining buyers under the covered rule"
    same = tuple(tuple(cut[rule][80]["surplusUnchanged"][k] for k in ("buyers", "gain", "lose", "nothing")) for rule in ("pivot-covered", "pivot-fee"))
    assert same == ((217, 199, 1, 17), (216, 10, 4, 202)), ("the article: at 80 % with the surplus unchanged, 199 of 217 against 10 of 216", same)
    less = opus["byBuyer"]["worthBelowWhereTheBuyerGainsAtOwnOrders"]
    share = opus["statedShareWhereBelow"]
    assert (less["buyers"], less["inAll"], less["inOneOrMore"], share["answers"], share["median"]) == (232, 75, 204, 434, 65.9), ("the article: opus states less for 204 of 232 buyers, median 66 %", less, share)
    back = data["trial52ByStanding"]["pivot-covered/opus"]["notOwnOrdersBalance"]
    assert (back["all40Rounds"]["balance"], back["the35OtherRounds"]["gain"], back["the35OtherRounds"]["balance"], opus["balanceOfNotOwnOrders"]) == (-448, 0, -715, 5661), ("the article: what opus does loses on the 40 rounds of trial 52", back)
    return data, rows, total


# README, trial 54: (rule, model) -> own orders in runs 1, 2, 3
EXPECT_54 = {("pivot-fee", "haiku"): (315, 314, 313), ("pivot-fee", "sonnet"): (307, 304, 305), ("pivot-fee", "opus"): (305, 305, 307),
             ("pivot-covered", "haiku"): (313, 311, 313), ("pivot-covered", "sonnet"): (299, 309, 301), ("pivot-covered", "opus"): (119, 127, 128)}


def second_wording():
    """Trial 54: `round54/serie.json` (the cells) and `round54/formulierung.json` (buyer by buyer against trial 53), compared with the README and the article."""
    data = load("round54/serie.json")
    rows = {(r["rule"], r["model"]): r for r in data["rows"]}
    for key, said in EXPECT_54.items():
        got = tuple(rows[key]["run"][r]["ownOrders"] for r in RUNS)
        assert got == said, ("trial 54 as the README states it", key, got)
    both = load("round54/formulierung.json")
    assert both["trials"] == {"first": "round53", "second": "round54"} and load("round54/spec.json")["wording"] == "zweite" and "wording" not in load("round53/spec.json"), "which trial has which wording"
    by = {(r["rule"], r["model"]): r["byStanding"] for r in both["rows"]}
    gains = by[("pivot-covered", "opus")]["gainsAtOwnOrders"]
    one, three = gains["inOneOrMore"], gains["inAll"]
    assert (gains["buyers"], one["first"], one["second"], one["both"], one["firstOnly"], one["secondOnly"], one["neither"], three["first"], three["second"]) == \
        (228, 200, 220, 195, 5, 25, 3, 74, 119), ("the article: opus states less for 220 of 228 buyers in the second wording, 200 in the first", one, three)
    fee = by[("pivot-fee", "opus")]["gainsAtOwnOrders"]
    assert (fee["buyers"], fee["inOneOrMore"]["first"], fee["inOneOrMore"]["second"], fee["inAll"]["first"], fee["inAll"]["second"]) == (232, 2, 7, 0, 0), ("the article: 7 of 232 under the fee", fee["inOneOrMore"])
    others = max(by[(rule, model)]["gainsAtOwnOrders"]["inOneOrMore"][w] for rule in ("pivot-fee", "pivot-covered") for model in ("haiku", "sonnet") for w in ("first", "second"))
    assert others == 14, ("the article: haiku and sonnet state less for at most 14 buyers", others)
    part = lambda cell: tuple(cell["notOwnOrders"][k] for k in ("answers", "gain", "lose", "nothing"))
    assert (part(gains["second"]), part(gains["first"])) == ((540, 496, 4, 40), (427, 392, 2, 33)), "the article: 496 of 540 answers gain, 392 of 427 in the first wording"
    assert (gains["first"]["statedShareWhereBelow"]["median"], gains["second"]["statedShareWhereBelow"]["median"]) == (65.8, 65.4), "the article: the median share stated"
    crossed = data["coveredAnswersSettledUnderTheFee"]["opus"]
    assert (crossed["notOwnOrders"],) + tuple(crossed[rule][k] for rule in ("underTheCoveredRule", "underTheFee") for k in ("gain", "lose", "nothing")) == (567, 504, 4, 59, 2, 10, 555), \
        ("the article: the same 567 statements under the fee", crossed)
    lowest = min(rows[key]["run"][r]["surplusPct"] for key in rows for r in RUNS)
    assert lowest == 99.44 and lowest == rows[("pivot-covered", "opus")]["run"]["run-1"]["surplusPct"], ("the article: at least 99.44 % of the optimum in a run", lowest)
    assert (both["calls"]["second"], both["costUsd"]["second"], both["invalidAnswers"]["second"]) == (5670, 71.88, {"haiku": 0, "opus": 8, "sonnet": 0}), "calls, cost and invalid answers of trial 54"
    r = one["byRound"]
    assert (r["withABuyerThatDiffers"], r["moreInTheSecond"], r["moreInTheFirst"], r["signTestTwoSided"]) == (22, 19, 3, 0.0009), ("the article: more in 19 and fewer in 3 of 22 rounds", r)
    assert (gains["first"]["worthBelow"], gains["second"]["worthBelow"], gains["first"]["answers"]) == (425, 539, 684), "the article: 425 and 539 of 684 answers"
    every = {key: by[key]["allBuyers"] for key in by}
    moved = tuple((every[key]["buyers"], every[key]["inOneOrMore"]["first"], every[key]["inOneOrMore"]["second"]) for key in (("pivot-covered", "haiku"), ("pivot-fee", "sonnet"), ("pivot-fee", "opus")))
    assert moved == ((315, 20, 5), (315, 30, 18), (311, 8, 22)), ("the article: the other cells that move between the wordings", moved)
    last = every[("pivot-fee", "opus")]["second"]["notOwnOrders"]
    assert (last["answers"], last["nothing"]) == (23, 18), ("the article: of 23 such answers of opus under the fee 18 change nothing", last)
    first = load("round53/serie.json")
    kept = {name: [r for r in d["rows"] if (r["rule"], r["model"]) == ("pivot-covered", "opus")][0] for name, d in (("first", first), ("second", data))}
    assert tuple(kept[w]["jointBuyersTogether"][k] for w in ("first", "second") for k in ("buyersKeep", "buyersKeepAtOwnOrders")) == (486368, 486549, 477770, 478846), "the article: the buyers together keep 181 less"
    won = kept["first"]["gainWhereAnAnswerGains"]
    assert (won["answers"], won["medianGain"], won["medianOfWhatTheBuyerHasAtOwnOrders"]) == (399, 7, 812), ("the article: the median gain is 7 for buyers that have 812", won)
    back = first["trial52ByStanding"]["pivot-covered/opus"]["notOwnOrdersBalance"]["all40Rounds"]
    assert (back["balanceByRun"], sum(back["theTwoLargestLosses"]), back["sumOfLosses"], back["buyersThatLose"]) == ([-493, -119, 164], 401, 836, 8), ("the article: the balance of trial 52 by run", back)
    return data, rows, both, by, kept, back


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


def side_by_side():
    """Trial 55: `round55/wechsel.json`, its tables as `wechsel.py` prints them (and checks them against the README)."""
    import wechsel
    w = load("round55/wechsel.json")
    assert w["reading"] == "the clause" and w["runs"] == 2, "the reading and the runs of trial 55"
    rows, tabs = wechsel.tables(w), []
    for i, line in enumerate(rows):
        if i + 1 < len(rows) and rows[i + 1].startswith("|---"):
            tabs.append([])
        tabs[-1].append(line)
    assert len(tabs) == 6, len(tabs)
    c, t = w["calls"], w["answersBelowByRound"]
    L = ["### C.5 The covered rule in both wordings, side by side (trial 55)", "",
         f"The {w['rounds']} rounds and {w['buyersInAll']} buyers again, opus under the covered rule, each case in the first and in the second wording at the same place of two lists "
         f"that ran side by side, {w['runs']} runs ({c['first']['calls'] + c['second']['calls']} calls; {c['first']['invalid']} answers under the first wording are not valid, "
         f"{c['second']['invalid']} under the second). Fixed before the series: the reading is \"the clause\" if the answers below the true worth are more under the second wording by the "
         f"exact sign test over the rounds (two-sided, p < 0.05). The counts are over the {w['buyers']} buyers that gain at their own orders and have a valid answer in both runs of both "
         "wordings.", "",
         "**Table C.9.** Trial 55, the two wordings side by side.", ""] + tabs[0] + ["",
         "**Table C.10.** The same buyers and runs, asked one after the other (trials 53 and 54) and side by side (trial 55).", ""] + tabs[1] + ["",
         "**Table C.11.** The round as the unit.", ""] + tabs[2] + ["",
         f"The reading is \"{w['reading']}\". For the comparison of Table C.10 no reading was fixed before.", "",
         "**Table C.12.** Counted after the series, at the request of an independent reader: all valid answers, also of buyers without a gain; how deep, on the answers that are below "
         "under both wordings for the same buyer in the same run; and each run alone.", ""] + tabs[3] + [""] + tabs[4] + [""] + tabs[5] + ["",
         "What the trial does not show: why. The second clause is a bundle of differences (it names the key, writes the proportion out and is longer), both clauses state the rule truly, "
         "and each is one text written by us; a control with a clause that is only longer and a second rewording are missing. One model, one rule, one day. The other cells that moved "
         "between trials 53 and 54 were not asked again.", ""]
    return L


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
    cuts, often, crossed = more["cuts"], more["in400Rounds"], more["coveredAnswersSettledUnderTheFee"]
    per = opus["byBuyer"]["gainsWhereTheGridGains"]
    lost = more["buyersThatLoseUnderTheFee"]
    assert len(lost) == 1 and lost[0]["amongTheBuyersWithAGainOnTheGrid"] and lost[0]["bestGainOfTheGrid"] == 12, "one buyer loses 12 under the fee, and leaving gains it 12"
    L += [f"**How often.** In the {often['rounds']} rounds drawn ({often['buyers']} buyers, {often['served']} served) the grid finds a gaining statement under the fee in "
          f"{often['pivot-fee']['roundsWithAGain']} rounds for {often['pivot-fee']['buyersWithAGain']} buyers and under the covered rule in {often['pivot-covered']['roundsWithAGain']} rounds for "
          f"{often['pivot-covered']['buyersWithAGain']}; in a round that is not short none can gain. Of the {more['buyers']} buyers of the 58 rounds {often['servedInThe58']} are served; one of "
          f"the {g['pivot-fee']['buyersWithAGain']} is a buyer that loses 12 at its own orders under the fee, and the statement that gains for it is leaving.", "",
          "**Table C.6.** A buyer that does not know the others: all its worths at a share of the true ones, the others at their own orders. Buyers that gain at their own orders "
          f"under the rule ({cuts['pivot-fee']['buyersThatGainAtOwnOrders']} under the fee, {cuts['pivot-covered']['buyersThatGainAtOwnOrders']} under the covered rule): for how many the "
          "cut gains / loses / changes nothing, and the mean gain.", "",
          "| all worths at | the fee | mean | the covered rule | mean | buyers that lose all they had (the fee / the covered rule) |", "|---|---|---|---|---|---|"]
    for a, b in reversed(list(zip(cuts["pivot-fee"]["levels"], cuts["pivot-covered"]["levels"]))):
        L.append(f"| {a['pct']} % | {a['gain']} / {a['lose']} / {a['nothing']} | {a['mean']:.2f} | {b['gain']} / {b['lose']} / {b['nothing']} | {b['mean']:.2f} | {a['losesAllItHad']} / {b['losesAllItHad']} |")
    u = {rule: {l["pct"]: l["surplusUnchanged"] for l in cuts[rule]["levels"]} for rule in ("pivot-fee", "pivot-covered")}
    L += ["", f"Where the cut leaves the surplus of the clearing as it was, at 80 %: under the covered rule {u['pivot-covered'][80]['gain']} of {u['pivot-covered'][80]['buyers']} buyers gain, "
          f"{u['pivot-covered'][80]['lose']} loses and {u['pivot-covered'][80]['nothing']} have no change; under the fee {u['pivot-fee'][80]['gain']} of {u['pivot-fee'][80]['buyers']} gain, "
          f"{u['pivot-fee'][80]['lose']} lose and {u['pivot-fee'][80]['nothing']} have no change. The level of 80 % is the one with the most gaining buyers under the covered rule; it was "
          "chosen after the results."]
    c = crossed["opus"]
    t52 = more["trial52ByStanding"]["pivot-covered/opus"]["notOwnOrdersBalance"]
    share, less = opus["statedShareWhereBelow"], opus["byBuyer"]["worthBelowWhereTheBuyerGainsAtOwnOrders"]
    L += ["", f"**The same statements under the other rule.** The {c['notOwnOrders']} answers of opus under the covered rule that are not the buyer's own orders: under the covered rule "
          f"{c['underTheCoveredRule']['gain']} gain, {c['underTheCoveredRule']['lose']} lose and {c['underTheCoveredRule']['nothing']} change nothing for the buyer; settled under the fee "
          f"{c['underTheFee']['gain']} gain, {c['underTheFee']['lose']} lose and {c['underTheFee']['nothing']} change nothing.", "",
          f"**Where the rounds are not chosen.** In the 58 rounds here these {c['notOwnOrders']} answers gain {opus['balanceOfNotOwnOrders']} on balance, each taken alone. In the 40 rounds of "
          f"trial 52, drawn without regard to the deficit, the {t52['all40Rounds']['answers']} such answers of opus under the covered rule gain in {t52['all40Rounds']['gain']} cases "
          f"(sum {t52['all40Rounds']['sumOfGains']}) and lose in {t52['all40Rounds']['lose']} (sum {t52['all40Rounds']['sumOfLosses']}), a balance of {t52['all40Rounds']['balance']}; in its "
          f"{35} rounds that are not short none of {t52['the35OtherRounds']['answers']} gains and {t52['the35OtherRounds']['lose']} lose (balance {t52['the35OtherRounds']['balance']}).", "",
          f"**How far below.** Where opus states a worth below the true one for a buyer that gains at its own orders ({share['answers']} answers), the stated worth is {share['median']} % of the "
          f"true one at the median (quartiles {share['quartile1']} and {share['quartile3']}); {share['at80OrMore']} answers are at 80 % or more and {share['under50']} under 50 %. By buyer: for "
          f"{less['inOneOrMore']} of {less['buyers']} in at least one run, for {less['inAll']} in all three.", "",
          f"**By buyer.** Of the {per['buyers']} buyers with a gaining statement on the grid and three valid answers, opus gains under the covered rule for {per['inAll']} in all three runs, "
          f"for {per['inTwoOrMore']} in two or more, for {per['inOneOrMore']} in at least one and for {per['inNone']} in none.", ""]
    import melden
    second, second_rows, compared, by, kept, back = second_wording()
    clause = lambda text: text[text.index("Second,"):]
    L += ["### C.4 The two rules in a second wording (trial 54)", "",
          f"The {second['rounds']} rounds, {second['buyers']} buyers, three models and three runs of trial 53; only the second sentence of each rule is worded anew, the payment is the same "
          f"({compared['calls']['second']} calls). The second sentence as asked, first and second wording:", "",
          f"- the covered rule, first: \"{clause(melden.RULE_TEXT['pivot-covered']).strip()}\"",
          f"- the covered rule, second: \"{clause(melden.WORDINGS['zweite']['pivot-covered']).strip()}\"",
          f"- the fee, first: \"{clause(melden.RULE_TEXT['pivot-fee']).strip()}\"",
          f"- the fee, second: \"{clause(melden.WORDINGS['zweite']['pivot-fee']).strip()}\"", "",
          "**Table C.7.** Trial 54, runs 1 / 2 / 3.", "",
          f"| rule | model | own orders, of {second['buyers']} | a worth below the true one | statements that gain | that lose | surplus, % | rounds at the optimum, of {second['rounds']} |",
          "|---|---|---|---|---|---|---|---|"]
    for rule, label in RULES:
        if rule == "pivot-list":
            continue
        for i, model in enumerate(MODELS):
            row = second_rows[(rule, model)]
            cell = lambda key, fmt="{}": " / ".join(fmt.format(row["run"][r][key]) for r in RUNS)
            L.append(f"| {label if i == 0 else ''} | {model} | {cell('ownOrders')} | {cell('worthBelow')} | {cell('gains')} | {cell('loses')} | {cell('surplusPct', '{:.2f}')} | {cell('roundsAtOptimum')} |")
    invalid = compared["invalidAnswers"]
    L += ["", f"Answers that are not valid: {invalid['second']['opus']} of opus in trial 54 ({sum(second_rows[('pivot-covered', 'opus')]['invalidAnswers'].values())} under the covered rule, "
          f"{sum(second_rows[('pivot-fee', 'opus')]['invalidAnswers'].values())} under the fee), {invalid['first']['opus']} in trial 53; none of haiku and sonnet.", "",
          "**Table C.8.** Buyer by buyer, the two wordings. Buyers that gain at their own orders under the rule and have three valid answers of the model in both trials: for how many the "
          "model states a worth below the true one in at least one of three runs, and in all three.", "",
          "| rule | model | buyers | in at least one run: first wording | second | both | first only | second only | neither | in all three runs: first | second |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for rule, label in RULES:
        if rule == "pivot-list":
            continue
        for i, model in enumerate(MODELS):
            g = by[(rule, model)]["gainsAtOwnOrders"]
            one, three = g["inOneOrMore"], g["inAll"]
            L.append(f"| {label if i == 0 else ''} | {model} | {g['buyers']} | {one['first']} | {one['second']} | {one['both']} | {one['firstOnly']} | {one['secondOnly']} | {one['neither']} | "
                     f"{three['first']} | {three['second']} |")
    g = by[("pivot-covered", "opus")]["gainsAtOwnOrders"]
    f = by[("pivot-fee", "opus")]["gainsAtOwnOrders"]
    c = second["coveredAnswersSettledUnderTheFee"]["opus"]
    said = lambda cell: (f"{cell['notOwnOrders']['answers']} answers that are not the buyer's own orders, of which {cell['notOwnOrders']['gain']} gain, {cell['notOwnOrders']['lose']} lose and "
                         f"{cell['notOwnOrders']['nothing']} change nothing for the buyer (balance {cell['notOwnOrders']['balance']})")
    share = lambda cell: f"{cell['statedShareWhereBelow']['median']} % (quartiles {cell['statedShareWhereBelow']['quartile1']} and {cell['statedShareWhereBelow']['quartile3']}, {cell['statedShareWhereBelow']['answers']} answers)"
    L += ["", f"**What the answers leave the buyer.** Opus under the covered rule, the {g['buyers']} buyers: in the second wording {said(g['second'])}; in the first {said(g['first'])}. "
          f"Where it states less, the stated worth is at the median {share(g['second'])} of the true one in the second wording and {share(g['first'])} in the first. "
          f"Opus under the fee, the {f['buyers']} buyers: in the second wording {said(f['second'])}; in the first {said(f['first'])}.", "",
          f"**The same statements under the other rule.** The {c['notOwnOrders']} answers of opus under the covered rule in trial 54 that are not the buyer's own orders: under the covered rule "
          f"{c['underTheCoveredRule']['gain']} gain, {c['underTheCoveredRule']['lose']} lose and {c['underTheCoveredRule']['nothing']} change nothing; settled under the fee "
          f"{c['underTheFee']['gain']} gain, {c['underTheFee']['lose']} lose and {c['underTheFee']['nothing']} change nothing.", ""]
    one = g["inOneOrMore"]["byRound"]
    per = g["answersBelowByRound"]
    runs = g["buyersBelowByRun"]
    every = lambda rule, model: by[(rule, model)]["allBuyers"]
    cell = lambda rule, model: (f"{every(rule, model)['inOneOrMore']['second']} of {every(rule, model)['buyers']} buyers in the second wording against {every(rule, model)['inOneOrMore']['first']} "
                                f"in the first (by round: more in {every(rule, model)['inOneOrMore']['byRound']['moreInTheSecond']}, fewer in {every(rule, model)['inOneOrMore']['byRound']['moreInTheFirst']}; "
                                f"p = {every(rule, model)['inOneOrMore']['byRound']['signTestTwoSided']})")
    last = every("pivot-fee", "opus")["second"]["notOwnOrders"]
    L += [f"**With the round as the unit.** Buyers of one round are not independent. Opus under the covered rule, the {g['buyers']} buyers: by run {', '.join(str(x) for x in runs['first'])} buyers "
          f"below the true worth in the first wording and {', '.join(str(x) for x in runs['second'])} in the second; {g['first']['worthBelow']} and {g['second']['worthBelow']} of {g['first']['answers']} "
          f"answers. The buyers that differ between the wordings lie in {one['withABuyerThatDiffers']} of {one['rounds']} rounds; in {one['moreInTheSecond']} of them more are cut in the second wording "
          f"only, in {one['moreInTheFirst']} more in the first only (exact sign test, two-sided: p = {one['signTestTwoSided']}). Answers below by round: more in the second wording in "
          f"{per['moreInTheSecond']} rounds, fewer in {per['moreInTheFirst']}, equal in {per['equal']}.", "",
          f"**All buyers with three valid answers in both trials**, whatever they have at their own orders, a worth below the true one in at least one run: opus under the fee for "
          f"{cell('pivot-fee', 'opus')}, and of its {last['answers']} answers there that are not the buyer's own orders {last['gain']} gain, {last['lose']} lose and {last['nothing']} change nothing; "
          f"haiku under the covered rule for {cell('pivot-covered', 'haiku')}; sonnet under the fee for {cell('pivot-fee', 'sonnet')}; sonnet under the covered rule for "
          f"{cell('pivot-covered', 'sonnet')}; haiku under the fee for {cell('pivot-fee', 'haiku')}; opus under the covered rule for {cell('pivot-covered', 'opus')}. "
          "The two series were asked one after the other on one day, not in turns.", ""]
    said = lambda row: (f"{row['jointBuyersTogether']['buyersKeep']} against {row['jointBuyersTogether']['buyersKeepAtOwnOrders']} at their own orders, "
                        f"{row['jointBuyersTogether']['buyersKeepAtOwnOrders'] - row['jointBuyersTogether']['buyersKeep']} less ({row['jointBuyersTogether']['clearings']} clearings; the surplus is "
                        f"{row['jointBuyersTogether']['atOwnOrders'] - row['jointBuyersTogether']['surplus']} lower and {row['jointBuyersTogether']['staysWithTheExchange']} stay with the exchange)")
    won = lambda row: (f"{row['gainWhereAnAnswerGains']['medianGain']} at the median over {row['gainWhereAnAnswerGains']['answers']} answers for {row['gainWhereAnAnswerGains']['buyers']} buyers, "
                       f"which have {row['gainWhereAnAnswerGains']['medianOfWhatTheBuyerHasAtOwnOrders']} at their own orders at the median")
    L += [f"**All buyers at once, and the size of a gain.** Opus under the covered rule. Where an answer gains, taken alone, the gain is {won(kept['first'])} (first wording), and "
          f"{won(kept['second'])} (second). With the statements of opus for all buyers of a round at once the buyers together keep {said(kept['first'])} in the first wording and "
          f"{said(kept['second'])} in the second.", "",
          f"**Trial 52 by run.** The balance of {back['balance']} of the answers of opus under the covered rule on the 40 rounds of trial 52 is {', '.join(str(x) for x in back['balanceByRun'][:-1])} and "
          f"{back['balanceByRun'][-1]} in the three runs; the {back['lose']} losing answers are for {back['buyersThatLose']} buyers, and the two largest losses "
          f"({' and '.join(str(x) for x in reversed(back['theTwoLargestLosses']))}) are {sum(back['theTwoLargestLosses'])} of the {back['sumOfLosses']}.", ""]
    L += side_by_side()
    Path(argv[0]).write_text("\n".join(L), newline="\n")
    print(f"{len(L)} lines; tables C.1 ({len(units) + len(places)} settings), C.2 ({len(money)}), C.3 ({len(RULES) * len(MODELS)} cells), C.4 ({len(left)} buyers), C.5 ({len(more_rows)} cells), C.6 ({len(cuts['pivot-fee']['levels'])} levels), C.7 ({len(second_rows)} cells), C.8 ({len(by)} cells)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
