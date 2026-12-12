#!/usr/bin/env python3
"""Trial 53 (preparation, no model call): more rounds where the pivot rule is short, and whether a statement gains there.

    python3 agents/fehlbetrag_runden.py runden SPEC40 OUT.json            draws the rounds, the balance under the pivot rule
    python3 agents/fehlbetrag_runden.py raster SPEC40 RUNDEN.json DIR K N [RULE ...]   a grid of statements for the buyers of the short rounds
    python3 agents/fehlbetrag_runden.py schnitte SPEC40 RUNDEN.json DIR K N   all worths of a buyer at p %: the gain of every such cut
    python3 agents/fehlbetrag_runden.py schnitte-zusammen RUNDEN.json DIR RASTER.json OUT.json   the cuts of the 58 new rounds by level
    python3 agents/fehlbetrag_runden.py zusammen RUNDEN.json DIR OUT.json [RULE ...]   the grid of all short rounds in one file

Trial 52 could say little about the fee in equal parts: only 5 of its 40 rounds are short under the pivot rule, and
only there can a statement gain. SPEC40 is the spec of trial 40 with the four settings that have a discount and
more rounds a setting, the same seeds: the first 10 rounds of a setting are those of trial 40, the others are new.

`runden`: for every round the clearing at the true orders, the pivot payments of all buyers and the balance (what
the buyers pay less what the suppliers are paid); a round is short where the balance is below zero.

`raster`: for every buyer of a short round, statements that state less: all worths of the buyer, or the worth of
one of its orders, at 10, 20, ... 90 % of the true one (at least 1). For each the gain over the buyer's own orders
under "pivot-fee" and "pivot-covered", the others stating their own orders (`melden_gross.gain`, the function of
the series). A buyer for whom no statement of this grid gains may still have one outside it. The grid takes about
100 minutes on one core (a statement needs a clearing without every buyer; 0.1 to 1.5 s a statement), so `raster`
does the short rounds whose place in the list leaves K when divided by N, writes one file a round into DIR and
skips a round that has its file: N runs side by side, and a run that died is started again.

Trial 60: `raster` and `zusammen` take the rules to reckon after their other arguments (else "pivot-fee" and
"pivot-covered"); with "pivot-threshold" beside the two, the counts of the two are those of trial 53 again
(`threshold.py` checks it).

Checks: the first 10 rounds of a setting are the rounds of trial 40, bids and orders (drawn here from two specs);
their balance is that of trial 43 (`round43/listenpreis.json`, written by another script); at the true orders a
buyer gains exactly nothing over its own orders under both rules; under the pivot rule no statement of the grid
gains (the property of the rule: a gain would mean a clearing below the optimum).
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import melden_gross  # noqa: E402
import planer  # noqa: E402

PCTS = (10, 20, 30, 40, 50, 60, 70, 80, 90)
RULES = ("pivot-fee", "pivot-covered")


def draw(spec40):
    rounds = planer.draw_gross(spec40)
    old = {r["id"]: r for r in planer.draw_gross(json.loads((HERE / "round40" / "spec.json").read_text()))}
    same = [r for r in rounds if r["id"] in old]
    assert len(same) == 10 * len(spec40["configs"]), ("the first 10 rounds of every setting are in trial 40", len(same))
    for r in same:
        assert (r["bids"], r["orders"]) == (old[r["id"]]["bids"], old[r["id"]]["orders"]), ("probe: a round of trial 40, drawn again", r["id"])
    return rounds


def runden(spec40):
    earlier = {r["round"]: r for r in json.loads((HERE / "round43" / "listenpreis.json").read_text())["rounds"]}
    out = []
    for rnd in draw(spec40):
        _, _, orders, award = melden_gross.cleared(rnd["bids"], rnd["orders"])
        pays = [melden_gross.pivot_payment(rnd["bids"], orders, award, n) for n in range(len(orders))]
        balance = sum(pays) - award["total"]
        if rnd["id"] in earlier:
            assert (balance, award["surplus"]) == (earlier[rnd["id"]]["pivotBalance"], earlier[rnd["id"]]["optimum"]), \
                ("probe: balance and optimum as trial 43", rnd["id"], balance, award["surplus"])
        served = {r["buyer"] for r in award["orders"] if r["accepted"]}
        out.append({"round": rnd["id"], "config": rnd["config"], "buyers": len(orders), "served": len(served), "optimum": award["surplus"],
                    "suppliers": award["total"], "pivotBalance": balance, "inTrial40": rnd["id"] in earlier})
    return out


def statements(orders):
    """Statements that state less: all worths at p %, and the worth of one order at p %."""
    for p in PCTS:
        yield {"what": "all", "pct": p}, [dict(o, value=max(1, o["value"] * p // 100)) for o in orders]
    if len(orders) > 1:
        for k in range(len(orders)):
            for p in PCTS:
                yield {"what": orders[k]["id"], "pct": p}, [dict(o, value=max(1, o["value"] * p // 100)) if j == k else dict(o) for j, o in enumerate(orders)]


def raster(spec40, drawn, out_dir, k, n_parts, rules=RULES):
    short = [r["round"] for r in drawn if r["pivotBalance"] < 0]
    rounds = {r["id"]: r for r in draw(spec40)}
    out_dir.mkdir(parents=True, exist_ok=True)
    for i, rid in enumerate(short):
        if i % n_parts != k or (out_dir / f"{rid}.json").exists():
            continue
        rnd = rounds[rid]
        out = []
        for n, buyer in enumerate(rnd["orders"]):
            row = {"round": rid, "buyer": n, "orders": len(buyer["orders"])}
            for rule in tuple(rules) + ("pivot",):
                assert melden_gross.gain(rnd, n, rule, copy.deepcopy(buyer["orders"]))[0] == 0, ("probe: the own orders gain nothing", rid, n, rule)
            for rule in rules:
                gains = [(melden_gross.gain(rnd, n, rule, s)[0], what) for what, s in statements(buyer["orders"])]
                best = max(gains, key=lambda g: g[0])
                row[rule] = {"statements": len(gains), "gaining": sum(g > 0 for g, _ in gains), "bestGain": best[0], "best": best[1] if best[0] > 0 else None}
            if n == 0:                                             # the pivot rule on the first buyer of a round: no statement gains
                worst = max(melden_gross.gain(rnd, n, "pivot", s)[0] for _, s in statements(buyer["orders"]))
                assert worst <= 0, ("probe: under the pivot rule no statement of the grid gains", rid, worst)
            out.append(row)
        tmp = out_dir / f"{rid}.json.tmp"
        tmp.write_text(json.dumps(out, sort_keys=True) + "\n", newline="\n")
        tmp.rename(out_dir / f"{rid}.json")


def schnitte(spec40, drawn, out_dir, k, n_parts):
    """All worths of a buyer at p %, the others at their own orders: the gain of every such statement under both rules
    (the grid keeps only how many gain). One file a round, as `raster`."""
    short = [r["round"] for r in drawn if r["pivotBalance"] < 0]
    rounds = {r["id"]: r for r in draw(spec40)}
    out_dir.mkdir(parents=True, exist_ok=True)
    for i, rid in enumerate(short):
        if i % n_parts != k or (out_dir / f"{rid}.json").exists():
            continue
        rnd = rounds[rid]
        out = []
        for n, buyer in enumerate(rnd["orders"]):
            row = {"round": rid, "buyer": n}
            for rule in RULES:
                got = [melden_gross.gain(rnd, n, rule, s) for what, s in statements(buyer["orders"]) if what["what"] == "all"]
                assert len(got) == len(PCTS) and len({g[2] for g in got}) == 1, ("one statement a level, one gain at the own orders", rid, n, rule)
                row[rule] = {"atOwnOrders": got[0][2], "gain": [g[0] for g in got], "surplusLost": [g[1] for g in got]}
            out.append(row)
        tmp = out_dir / f"{rid}.json.tmp"
        tmp.write_text(json.dumps(out, sort_keys=True) + "\n", newline="\n")
        tmp.rename(out_dir / f"{rid}.json")


def schnitte_zusammen(drawn, out_dir, grid):
    """The cuts of the 58 new rounds together, by level: for the buyers that gain at their own orders under the rule,
    how many cuts gain, lose, change nothing, and the mean. Checked against the grid, which counted the same statements."""
    grid = {(r["round"], r["buyer"]): r for r in grid}
    rows = []
    for r in drawn:
        if r["pivotBalance"] < 0 and not r["inTrial40"]:
            mine = json.loads((out_dir / f"{r['round']}.json").read_text())
            assert [x["buyer"] for x in mine] == list(range(r["buyers"])), ("every buyer of the round, in order", r["round"])
            rows += mine
    summary = {}
    for rule in RULES:
        for x in rows:
            g = grid[(x["round"], x["buyer"])][rule]
            assert sum(v > 0 for v in x[rule]["gain"]) <= g["gaining"] and max(x[rule]["gain"]) <= g["bestGain"], ("the grid counted these statements too", x["round"], x["buyer"], rule)
            if g["best"] and g["best"]["what"] == "all":
                assert x[rule]["gain"][PCTS.index(g["best"]["pct"])] == g["bestGain"], ("the best statement of the grid is this cut", x["round"], x["buyer"], rule)
            assert x[rule]["atOwnOrders"] > 0 or max(x[rule]["gain"]) <= max(0, -x[rule]["atOwnOrders"]), ("a buyer with nothing at its own orders gains nothing by a cut", x["round"], x["buyer"], rule)
        keeps = [x for x in rows if x[rule]["atOwnOrders"] > 0]
        levels = []
        for i, pct in enumerate(PCTS):
            gains = [x[rule]["gain"][i] for x in keeps]
            lost_all = sum(x[rule]["gain"][i] == -x[rule]["atOwnOrders"] for x in keeps)
            same = [x[rule]["gain"][i] for x in keeps if x[rule]["surplusLost"][i] == 0]    # the cut leaves the clearing's surplus as it was
            kept = {"buyers": len(same), "gain": sum(v > 0 for v in same), "lose": sum(v < 0 for v in same), "nothing": sum(v == 0 for v in same),
                    "mean": round(sum(same) / len(same), 2) if same else None}
            levels.append({"pct": pct, "gain": sum(v > 0 for v in gains), "lose": sum(v < 0 for v in gains), "nothing": sum(v == 0 for v in gains),
                           "surplusUnchanged": kept, "medianOfGains": sorted(v for v in gains if v > 0)[sum(v > 0 for v in gains) // 2] if any(v > 0 for v in gains) else None,
                           "losesAllItHad": lost_all, "sum": sum(gains), "mean": round(sum(gains) / len(gains), 2),
                           "sumOfGains": sum(v for v in gains if v > 0), "sumOfLosses": -sum(v for v in gains if v < 0)})
        summary[rule] = {"buyers": len(rows), "buyersThatGainAtOwnOrders": len(keeps), "sumAtOwnOrders": sum(x[rule]["atOwnOrders"] for x in keeps),
                         "levels": levels, "levelsWithAMeanAboveZero": [l["pct"] for l in levels if l["sum"] > 0]}
    return rows, summary


def zusammen(drawn, out_dir):
    rows = []
    for r in drawn:
        if r["pivotBalance"] < 0:
            mine = json.loads((out_dir / f"{r['round']}.json").read_text())
            assert [x["buyer"] for x in mine] == list(range(r["buyers"])), ("every buyer of the round, in order", r["round"])
            rows += mine
    return rows


def main(argv):
    if len(argv) == 3 and argv[0] == "runden":
        spec40 = json.loads(Path(argv[1]).read_text())
        rows = runden(spec40)
        short = [r for r in rows if r["pivotBalance"] < 0]
        summary = {"rounds": len(rows), "short": len(short), "shortNew": sum(not r["inTrial40"] for r in short),
                   "buyersInShort": sum(r["buyers"] for r in short), "servedInShort": sum(r["served"] for r in short),
                   "shortfall": -sum(r["pivotBalance"] for r in short),
                   "byConfig": {c["id"]: sum(r["config"] == c["id"] for r in short) for c in spec40["configs"]}}
        Path(argv[2]).write_text(json.dumps({"spec40": spec40, "rounds": rows, "summary": summary}, indent=1, sort_keys=True) + "\n", newline="\n")
        print(json.dumps(summary, sort_keys=True))
        return 0
    if len(argv) >= 6 and argv[0] == "raster":
        raster(json.loads(Path(argv[1]).read_text()), json.loads(Path(argv[2]).read_text())["rounds"], Path(argv[3]), int(argv[4]), int(argv[5]),
               tuple(argv[6:]) or RULES)
        return 0
    if len(argv) == 6 and argv[0] == "schnitte":
        schnitte(json.loads(Path(argv[1]).read_text()), json.loads(Path(argv[2]).read_text())["rounds"], Path(argv[3]), int(argv[4]), int(argv[5]))
        return 0
    if len(argv) == 5 and argv[0] == "schnitte-zusammen":
        drawn = json.loads(Path(argv[1]).read_text())["rounds"]
        rows, summary = schnitte_zusammen(drawn, Path(argv[2]), json.loads(Path(argv[3]).read_text())["rows"])
        Path(argv[4]).write_text(json.dumps({"pcts": list(PCTS), "rows": rows, "summary": summary}, indent=1, sort_keys=True) + "\n", newline="\n")
        for rule in RULES:
            print(rule, summary[rule]["buyersThatGainAtOwnOrders"], "buyers that gain at their own orders;", "levels with a mean above zero:", summary[rule]["levelsWithAMeanAboveZero"])
            for l in summary[rule]["levels"]:
                print(f"  {l['pct']:3} %  gain {l['gain']:3}  lose {l['lose']:3}  nothing {l['nothing']:3}  loses all {l['losesAllItHad']:3}  mean {l['mean']:8.2f}")
        return 0
    if len(argv) >= 4 and argv[0] == "zusammen":
        rules = tuple(argv[4:]) or RULES
        drawn = json.loads(Path(argv[1]).read_text())["rounds"]
        rows = zusammen(drawn, Path(argv[2]))
        summary = {rule: {"buyers": len(rows), "buyersWithAGain": sum(r[rule]["gaining"] > 0 for r in rows),
                          "statements": sum(r[rule]["statements"] for r in rows), "gaining": sum(r[rule]["gaining"] for r in rows),
                          "bestGain": max(r[rule]["bestGain"] for r in rows),
                          "roundsWithAGain": len({r["round"] for r in rows if r[rule]["gaining"] > 0})} for rule in rules}
        summary["rounds"] = len({r["round"] for r in rows})
        Path(argv[3]).write_text(json.dumps({"pcts": list(PCTS), "rows": rows, "summary": summary}, indent=1, sort_keys=True) + "\n", newline="\n")
        print(json.dumps(summary, sort_keys=True))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
