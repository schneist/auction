#!/usr/bin/env python3
"""Trial 60 (preparation, no model call): the Threshold rule of Parkes, Kalagnanam, Eso (2001) for the buyers.

    python3 agents/threshold.py beispiel OUT.json                         the examples X and Y of trial 50 under the rule
    python3 agents/threshold.py raster GRID.json OUT.json [--readme README.md]   where a statement of the grid gains
    python3 agents/threshold.py knapp OUT.json [--readme README.md]              the statement just above the pivot payment

"pivot-threshold" (melden_gross.py): the pivot payments, and where they do not cover the suppliers, the same amount
on top for every buyer, at most what the pivot payment leaves it of its stated worth; the amount is the smallest
that covers the shortfall. It is the fee in equal parts ("pivot-fee") with a ceiling: nobody pays more than it
stated. In the words of the source a buyer's discount is max(0, its Vickrey discount - C).

`beispiel`: one supplier, the first run of a session 100, every further one 60, one order of one run a buyer
(gebuehr_beispiel.py). X, two orders worth 500: each pays 60 and 20 of the shortfall of 40, as under the fee. A
buyer that states 61 pays 61 instead of 80 and gains 19 (the other's pivot payment rises to 99, the shortfall is 1,
and the one unit goes to the first buyer): truth is not a best answer under the rule. Every statement from 61 to 98
gains what it gains under the fee. Y, a third order worth 61: its buyer pays 61, the two others 80 and 79; under
the fee it pays 73. Every figure is asserted against this hand calculation.

`raster`: GRID.json is the grid of fehlbetrag_runden.py (`zusammen` with the rules pivot-fee, pivot-covered and
pivot-threshold) on the 63 short rounds of trial 53. Checks: for every buyer the counts under pivot-fee and
pivot-covered are those of `round53/raster.json` (written on 2026-12-11 by the same function before the rule was
added: the two rules are untouched); a statement can gain under pivot-threshold only if the buyer's part of the
shortfall at its own orders is above nothing, and gains at most that part (under the pivot rule alone no statement
gains). Prints, for the 58 rounds of the series, for how many buyers a statement of the grid gains under each rule.
With --readme the printed lines stand in the README.

`knapp` (after the independent reader of the article, 2026-12-13): the grid moves in steps of 10 % and can miss the
statements that gain under pivot-threshold and pivot-fee, which lie just above what keeps the order done, as in
example X (61 for 500). For every buyer of the 58 rounds whose part of the shortfall under pivot-threshold is 2 or
more: state the done orders so low that the stated own part is the pivot payment plus 1 or plus 2 (one order: its
worth less what the pivot payment leaves, plus 1 or 2; several done orders: the cut spread over them, a crude way),
the others at their own orders, and settle under the three rules (`melden_gross.gain`). Prints, for each rule, for
how many of the 315 buyers a gaining statement is then known: on the grid, by this statement, by either. A lower
bound: other statements were not tried. Checks: on example X the statement is 61; no statement gains more than the
buyer's part of the shortfall under the rule; the part under pivot-threshold is that of `round60/raster.json`.
"""
from __future__ import annotations

import copy
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import gebuehr_beispiel  # noqa: E402
import melden_gross  # noqa: E402
import planer  # noqa: E402
import regeln  # noqa: E402

RULES = ("pivot-fee", "pivot-covered", "pivot-threshold")


def settle(true, stated):
    _, _, true_orders, _ = regeln.cleared(gebuehr_beispiel.bids(), gebuehr_beispiel.data(true))
    _, _, orders, award = regeln.cleared(gebuehr_beispiel.bids(), gebuehr_beispiel.data(stated))
    rnd = {"bids": gebuehr_beispiel.bids(), "orders": gebuehr_beispiel.data(stated)}
    out = {"true": list(true), "stated": list(stated), "done": sum(r["accepted"] for r in award["orders"]), "suppliers": award["total"]}
    for rule in ("pivot",) + RULES:
        pays = [melden_gross.payment(rnd, n, rule, award, orders) for n in range(len(orders))]
        out[rule] = {"payments": pays, "gains": [regeln.own_gain(e.buyer, t, award, pays[n]) for n, (e, t) in enumerate(true_orders)],
                     "balance": sum(pays) - award["total"]}
    return out


def zufall(n=20000, seed=60):
    """melden_gross.capped_parts on drawn cases against two other ways: the amount in exact fractions
    (`level_second_way`) and the smallest whole amount found by trying every one."""
    rng, seen = random.Random(seed), 0
    for _ in range(n):
        left = [rng.randrange(0, 30) for _ in range(rng.randrange(1, 6))]
        if not sum(left):
            continue
        short = rng.randrange(1, sum(left) + 1)
        parts, level = melden_gross.capped_parts(short, left), melden_gross.level_second_way(short, left)
        assert sum(parts) == short and all(0 <= p <= c for p, c in zip(parts, left)), ("parts cover the shortfall below the ceilings", short, left, parts)
        assert all(p == c if level is None else abs(p - min(c, level)) < 1 for p, c in zip(parts, left)), ("the second way", short, left, parts, level)
        whole = next(c for c in range(max(left) + 1) if sum(min(x, c) for x in left) >= short)
        assert all(min(x, whole) - 1 <= p <= min(x, whole) for p, x in zip(parts, left)), ("every whole amount tried", short, left, parts, whole)
        seen += 1
    return seen


def beispiel():
    seen = zufall()
    x0, x1, y = settle((500, 500), (500, 500)), settle((500, 500), (61, 500)), settle((500, 500, 61), (500, 500, 61))
    assert x0["pivot"] == {"payments": [60, 60], "gains": [440, 440], "balance": -40}, x0
    assert x0["pivot-threshold"] == {"payments": [80, 80], "gains": [420, 420], "balance": 0} == x0["pivot-fee"], x0
    assert x1["pivot"]["payments"] == [60, 99] and x1["pivot-threshold"]["payments"] == [61, 99] == x1["pivot-fee"]["payments"], x1
    assert x1["pivot-threshold"]["gains"][0] - x0["pivot-threshold"]["gains"][0] == 19, x1
    more = {s: settle((500, 500), (s, 500)) for s in list(range(61, 101)) + [250]}
    more = {s: {r: m[r]["gains"][0] - x0[r]["gains"][0] for r in ("pivot-fee", "pivot-threshold")} for s, m in more.items()}
    assert all(more[s]["pivot-threshold"] == more[s]["pivot-fee"] == 20 - (s - 59) // 2 for s in range(61, 100)), more
    assert all(more[s]["pivot-threshold"] > 0 for s in range(61, 99)) and all(more[s]["pivot-threshold"] == 0 for s in (99, 100, 250)), more
    assert y["pivot"] == {"payments": [60, 60, 60], "gains": [440, 440, 1], "balance": -40}, y
    assert y["pivot-threshold"] == {"payments": [80, 79, 61], "gains": [420, 421, 0], "balance": 0}, y
    assert y["pivot-fee"]["payments"] == [74, 73, 73] and y["pivot-fee"]["gains"][2] == -12, y
    for case in (x0, x1, y):                                      # nobody pays more than it stated, and the suppliers are covered
        assert all(p <= s for p, s in zip(case["pivot-threshold"]["payments"], case["stated"])) and case["pivot-threshold"]["balance"] == 0, case
    lines = [f"{seen} drawn cases: the parts by three ways agree",
             f"X: at the true orders a buyer pays {x0['pivot-threshold']['payments'][0]} under pivot-threshold and gains {x0['pivot-threshold']['gains'][0]}; "
             f"stating 61 it pays {x1['pivot-threshold']['payments'][0]} and gains {x1['pivot-threshold']['gains'][0]}, "
             f"{x1['pivot-threshold']['gains'][0] - x0['pivot-threshold']['gains'][0]} more; statements from 61 to 98 gain as under pivot-fee",
             f"Y: the buyer with an order worth 61 pays {y['pivot-threshold']['payments'][2]} under pivot-threshold, gain {y['pivot-threshold']['gains'][2]} "
             f"(pivot-fee: {y['pivot-fee']['payments'][2]}, gain {y['pivot-fee']['gains'][2]}); the others pay {y['pivot-threshold']['payments'][0]} and {y['pivot-threshold']['payments'][1]}"]
    return {"X": {"truth": x0, "buyer0States61": x1, "gainOfBuyer0ByStatement": {str(s): g for s, g in more.items()}}, "Y": y}, lines


def parts_at_truth(rids):
    """(round, buyer) -> the buyer's part of the shortfall at the true orders under pivot-threshold."""
    spec40 = json.loads((HERE / "round53" / "spec40.json").read_text())
    rounds = {r["id"]: r for r in planer.draw_gross(spec40)}
    out = {}
    for rid in rids:
        rnd = rounds[rid]
        _, _, orders, award = melden_gross.cleared(rnd["bids"], rnd["orders"])
        pivots = [melden_gross.pivot_payment(rnd["bids"], orders, award, n) for n in range(len(orders))]
        assert melden_gross.probe_threshold(rnd, orders, award, pivots) == 1, ("the round is short", rid)
        for n in range(len(orders)):
            out[(rid, n)] = melden_gross.payment(rnd, n, "pivot-threshold", award, orders) - pivots[n]
    return out


def raster(grid):
    earlier = {(r["round"], r["buyer"]): r for r in json.loads((HERE / "round53" / "raster.json").read_text())["rows"]}
    drawn = {r["round"]: r for r in json.loads((HERE / "round53" / "runden.json").read_text())["rounds"]}
    rows = grid["rows"]
    assert sorted(earlier) == sorted((r["round"], r["buyer"]) for r in rows) and len(rows) == len(earlier), "the buyers of the grid of trial 53"
    for r in rows:
        for rule in ("pivot-fee", "pivot-covered"):
            assert r[rule] == earlier[(r["round"], r["buyer"])][rule], ("the grid of trial 53 again", r["round"], r["buyer"], rule)
    parts = parts_at_truth(sorted({r["round"] for r in rows}))
    for r in rows:
        t = r["pivot-threshold"]
        assert t["statements"] == r["pivot-fee"]["statements"] and t["bestGain"] <= parts[(r["round"], r["buyer"])], \
            ("no statement gains more than the buyer's part of the shortfall", r["round"], r["buyer"], t, parts[(r["round"], r["buyer"])])
    new = [r for r in rows if not drawn[r["round"]]["inTrial40"]]
    assert len({r["round"] for r in new}) == 58 and len(new) == 315, "the 58 rounds and 315 buyers of the series"
    summary, lines = {}, []
    for rule in RULES:
        mine = [r for r in new if r[rule]["gaining"] > 0]
        summary[rule] = {"buyers": len(new), "buyersWithAGain": len(mine), "statements": sum(r[rule]["statements"] for r in new),
                         "gaining": sum(r[rule]["gaining"] for r in new), "bestGain": max(r[rule]["bestGain"] for r in new),
                         "roundsWithAGain": len({r["round"] for r in mine})}
        s = summary[rule]
        lines.append(f"{rule}: a statement of the grid gains for {s['buyersWithAGain']} of {s['buyers']} buyers in {s['roundsWithAGain']} of 58 rounds; "
                     f"{s['gaining']} of {s['statements']} statements gain, the best by {s['bestGain']}")
    who = {rule: {(r["round"], r["buyer"]) for r in new if r[rule]["gaining"] > 0} for rule in RULES}
    summary["overlap"] = {"thresholdAndFee": len(who["pivot-threshold"] & who["pivot-fee"]), "thresholdAndCovered": len(who["pivot-threshold"] & who["pivot-covered"]),
                          "thresholdOnly": len(who["pivot-threshold"] - who["pivot-fee"] - who["pivot-covered"])}
    summary["partsAtOwnOrders"] = {"buyersWithAPart": sum(parts[(r["round"], r["buyer"])] > 0 for r in new), "shortfall": sum(parts[(r["round"], r["buyer"])] for r in new)}
    assert summary["partsAtOwnOrders"]["shortfall"] == -sum(d["pivotBalance"] for d in drawn.values() if d["pivotBalance"] < 0 and not d["inTrial40"]), "the parts are the shortfall of the 58 rounds"
    o = summary["overlap"]
    lines.append(f"of the {len(who['pivot-threshold'])} buyers under pivot-threshold {o['thresholdAndFee']} also gain under pivot-fee and {o['thresholdAndCovered']} under pivot-covered; "
                 f"{summary['partsAtOwnOrders']['buyersWithAPart']} of {len(new)} buyers bear a part of the shortfall of {summary['partsAtOwnOrders']['shortfall']} at their own orders")
    return {"summary": summary, "rows": [{"round": r["round"], "buyer": r["buyer"], "part": parts[(r["round"], r["buyer"])], **{rule: r[rule] for rule in RULES}} for r in new]}, lines


def near(true, done, left, extra):
    """The buyer's orders with the done ones cut by `left - extra` in all, so that the stated own part is the pivot
    payment plus `extra`; None if an order would fall below 1."""
    stated, cut = copy.deepcopy(true), left - extra
    k = len(done)
    for o in stated:
        if o["id"] in done:
            o["value"] -= min(cut // k + (1 if cut % k and o["id"] == done[0] else 0), o["value"] - 1) if k > 1 else cut
    return stated if all(o["value"] >= 1 for o in stated) else None


def knapp():
    x = gebuehr_beispiel.data((500, 500))[0]["orders"]
    assert [o["value"] for o in near(x, ["o0"], 500 - 60, 1)] == [61], "example X: the statement just above the pivot payment is 61"
    grid = json.loads((HERE / "round60" / "raster.json").read_text())["rows"]
    spec40 = json.loads((HERE / "round53" / "spec40.json").read_text())
    rounds = {r["id"]: r for r in planer.draw_gross(spec40)}
    assert len(grid) == 315, "the 315 buyers of the 58 rounds"
    rows, cleared = [], {}
    for g in grid:
        rid, n = g["round"], g["buyer"]
        if g["part"] < 2:
            continue
        rnd = rounds[rid]
        if rid not in cleared:
            cleared[rid] = melden_gross.cleared(rnd["bids"], rnd["orders"])
        _, _, orders, award = cleared[rid]
        pivot = melden_gross.pivot_payment(rnd["bids"], orders, award, n)
        parts = {rule: melden_gross.payment(rnd, n, rule, award, orders) - pivot for rule in RULES}
        assert parts["pivot-threshold"] == g["part"], ("the part threshold.py raster wrote", rid, n)
        left = regeln.own_gain(orders[n][0].buyer, orders[n][1], award, 0) - pivot
        true = rnd["orders"][n]["orders"]
        done = [r["order"] for r in award["orders"] if r["buyer"] == orders[n][0].buyer and r["accepted"]]
        best, formed = {rule: 0 for rule in RULES}, 0
        for extra in (1, 2):
            stated = near(true, done, left, extra)
            if stated is None:
                continue
            formed += 1
            for rule in RULES:
                gain = melden_gross.gain(rnd, n, rule, stated)[0]
                assert gain <= parts[rule], ("no statement gains more than the buyer's part of the shortfall", rid, n, rule, gain, parts[rule])
                best[rule] = max(best[rule], gain)
        rows.append({"round": rid, "buyer": n, "orders": len(true), "ordersDone": len(done), "parts": parts, "bestGain": best, "formed": formed, "pivot": pivot})
    tried = {(r["round"], r["buyer"]): r for r in rows}
    summary, lines = {"buyersTried": len(rows), "withOneOrder": sum(r["orders"] == 1 for r in rows), "formed": sum(r["formed"] > 0 for r in rows),
                      "notFormedPivotBelow0": sum(r["formed"] == 0 and r["pivot"] < 0 for r in rows)}, []
    assert all(r["bestGain"][rule] == 0 for r in rows if not r["formed"] for rule in RULES), "no gain is counted where no statement was formed"
    for rule in RULES:
        on_grid = {(g["round"], g["buyer"]) for g in grid if g[rule]["gaining"] > 0}
        here = {b for b, r in tried.items() if r["bestGain"][rule] > 0}
        summary[rule] = {"onTheGrid": len(on_grid), "byTheStatement": len(here), "both": len(on_grid & here), "either": len(on_grid | here),
                         "byTheStatementWithOneOrder": sum(tried[b]["orders"] == 1 for b in here)}
        s = summary[rule]
        lines.append(f"{rule}: a gaining statement is known for {s['either']} of 315 buyers: {s['onTheGrid']} on the grid, {s['byTheStatement']} by the statement "
                     f"just above the pivot payment ({s['byTheStatementWithOneOrder']} of them buyers with one order), {s['both']} by both")
    lines.append(f"the statement just above the pivot payment was formed for {summary['formed']} of the {summary['buyersTried']} buyers with a part of 2 or more under "
                 f"pivot-threshold (for {summary['buyersTried'] - summary['formed']} an order would fall below 1; {summary['notFormedPivotBelow0']} of them have a pivot payment "
                 f"below 0), {summary['withOneOrder']} of the {summary['buyersTried']} with one order")
    return {"summary": summary, "rows": rows}, lines


def main(argv):
    readme = None
    if "--readme" in argv:
        i = argv.index("--readme")
        readme, argv = Path(argv[i + 1]), argv[:i] + argv[i + 2:]
    if len(argv) == 2 and argv[0] == "beispiel":
        out, lines = beispiel()
    elif len(argv) == 2 and argv[0] == "knapp":
        out, lines = knapp()
    elif len(argv) == 3 and argv[0] == "raster":
        out, lines = raster(json.loads(Path(argv[1]).read_text()))
    else:
        print(__doc__, file=sys.stderr)
        return 2
    Path(argv[-1]).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", newline="\n")
    print("\n".join(lines))
    if readme:
        text = readme.read_text()
        missing = [l for l in lines if l not in text]
        assert not missing, (f"not in {readme}", missing)
        print(f"the {len(lines)} lines stand in {readme}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
