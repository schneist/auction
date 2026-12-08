#!/usr/bin/env python3
"""Trial 43: give up efficiency instead of money. The exchange clears and settles as if no supplier gave a discount
(pivot at list prices), pays the suppliers what their bids ask for the runs they do (discount included) and keeps
the difference. A calculation on the 80 rounds of trial 40, no model calls.

    python3 agents/listenpreis.py agents/round40/spec.json agents/round43/listenpreis.json

Why this rule: with additive prices the pivot payments cover what the suppliers ask at list prices (B3), the true
statement is best whatever the others state (B1) and nobody pays more than its orders are worth to it (B2); the
discount only lowers what the exchange pays, so there is never a deficit. What it costs is surplus: the clearing does
not see the discount. McAfee's trade reduction gives up efficiency for the same end in a double auction for one good;
it does not carry over to stages, discounts and places as it stands, so it is not computed here.

Checks (L#27, L#33): the true surplus of the clearing at list prices, measured as a plan with the real bids
(planer.measure, left_shift) and by a second way (planer.simulate), is at most the exchange's optimum and equal to it
in rounds without a discount; the buyers' payments cover the suppliers at list prices (B3) and so at their real
prices; on the first round of every setting no statement of the grid gains under pivot at list prices.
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
import regeln  # noqa: E402
import vergleich  # noqa: E402
from auction import settle  # noqa: E402

GRID = {"valueTenths": [5, 8, 12, 20], "waitingTenths": [0, 20]}


def at_list(rnd):
    listed = copy.deepcopy(rnd)
    for d in listed["bids"]:
        d["rules"] = []
    return listed


def round_result(rnd):
    auction, bids, orders, award = regeln.cleared(rnd["bids"], rnd["orders"])
    listed = at_list(rnd)
    la, lb, lo, laward = regeln.cleared(listed["bids"], listed["orders"])
    s = settle.settle(la, lb, lo, laward, "pivot")
    plan, places = planer.as_plan(listed, laward)
    got = planer.measure(rnd, plan, places)
    assert not isinstance(got, str), ("the list-price clearing is feasible with the real bids", rnd["id"], got)
    true_surplus = got[0]
    assert planer.simulate(rnd, plan, places) == true_surplus, ("second way", rnd["id"])
    assert true_surplus <= award["surplus"], ("no clearing above the optimum", rnd["id"], true_surplus, award["surplus"])
    if not any(d.get("rules") for d in rnd["bids"]):
        assert true_surplus == award["surplus"] == laward["surplus"], ("without a discount nothing changes", rnd["id"])
    by = {e.bidder: b for e, b in bids}
    q = {m: {} for m in by}
    for r in laward["orders"]:
        if r["accepted"]:
            for stage, m in r["stages"].items():
                q[m][stage] = q[m].get(stage, 0) + 1
    real_cost = sum(vergleich.price(by[m], x) for m, x in q.items())
    assert s["buyersPay"] >= laward["total"] >= real_cost, ("B3 and the discount", rnd["id"], s["buyersPay"], laward["total"], real_cost)
    pivot = settle.settle(auction, bids, orders, award, "pivot")
    return {"round": rnd["id"], "config": rnd["config"], "orders": sum(len(b["orders"]) for b in rnd["orders"]),
            "optimum": award["surplus"], "listSurplus": true_surplus, "listPay": s["buyersPay"], "listSuppliersAtList": laward["total"],
            "listSuppliersReal": real_cost, "listBalance": s["buyersPay"] - real_cost,
            "pivotBalance": pivot["balance"], "pivotSuppliers": pivot["suppliers"],
            "listDone": sum(r["accepted"] for r in laward["orders"]), "optimumDone": sum(r["accepted"] for r in award["orders"])}


def run(spec40):
    rounds = planer.draw_gross(spec40)
    firsts = {}
    for rnd in rounds:
        firsts.setdefault(rnd["config"], rnd)
    for rnd in firsts.values():                                   # pivot at list prices is truthful (B1), on a grid
        listed = at_list(rnd)
        for n, buyer in enumerate(listed["orders"]):
            for other in regeln.statements(buyer["orders"], GRID["valueTenths"], GRID["waitingTenths"]):
                g = melden_gross.gain(listed, n, "pivot", other)[0]
                assert g <= 0, ("probe: a statement gains under pivot at list prices", rnd["id"], n, g)
    rows = []
    for rnd in rounds:
        rows.append(round_result(rnd))
        r = rows[-1]
        print(f"{r['round']:28} optimum {r['optimum']:6} at list {r['listSurplus']:6} balance {r['listBalance']:6} (pivot {r['pivotBalance']})", flush=True)
    summary = []
    for config in [c["id"] for c in spec40["configs"]] + [""]:
        mine = [r for r in rows if not config or r["config"] == config]
        opt = sum(r["optimum"] for r in mine)
        summary.append({"config": config or "alle", "rounds": len(mine), "optimum": opt,
                        "listSurplusPct": round(100 * sum(r["listSurplus"] for r in mine) / opt, 2),
                        "roundsBelowOptimum": sum(r["listSurplus"] < r["optimum"] for r in mine),
                        "listBalancePct": round(100 * sum(r["listBalance"] for r in mine) / opt, 2),
                        "pivotBalancePct": round(100 * sum(r["pivotBalance"] for r in mine) / opt, 2),
                        "pivotDeficitRounds": sum(r["pivotBalance"] < 0 for r in mine)})
    return {"spec": spec40, "grid": GRID, "rounds": rows, "summary": summary}


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    out = run(json.loads(Path(argv[0]).read_text()))
    Path(argv[1]).parent.mkdir(parents=True, exist_ok=True)
    Path(argv[1]).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    for s in out["summary"]:
        print(s)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
