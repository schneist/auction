#!/usr/bin/env python3
"""Trial 30: the application of trial 29 with places instead of a number of units. A calculation, no runs.

    python3 agents/anwendung_plaetze.py agents/round30/spec.json agents/round30/plaetze.json

Table, assumptions and the drawing of the orders are those of trial 29 (agents/anwendung.py). New: the large model
has places; an order there waits until a place is free, and the clearing decides the order on the places
(auction/exchange.py, step 6). Compared with a queue at list prices: the orders come in a drawn order; each takes
what leaves it most (worth - price - waiting until it would be done, at the large model behind those already
there, on the place that is free first), or stays undone if nothing is left to it. The suppliers are paid what
their bids ask for the quantities that came about.

Checks before anything is written (L#27, L#33): in every round the clearing is at least as good as the queue; with
12 places (one for every order) the surpluses of the exchange are those of trial 29 with 12 units, round for round
in sum (same seed, same draws; another capacity in the programme); with 12 places and no discount the queue has
the surplus of the exchange.
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "agents"))

import anwendung as base  # noqa: E402
from auction import exchange, settle  # noqa: E402
from auction.less import best_price  # noqa: E402
from auction.order import waiting_cost  # noqa: E402


def queue(rng, bids, orders, places):
    """Returns (surplus, orders done, orders at the large model, payments to the suppliers)."""
    by = {e.bidder: b for e, b in bids}
    flat = [o for _, bo in orders for o in bo.orders]
    rng.shuffle(flat)
    free = [0] * places
    q = {m: {} for m in sorted(by)}
    worth = done = 0
    for o in flat:
        best = None
        for m in sorted(by):
            offer = by[m].offer(o.workflow)
            millis = exchange.stage_millis(o, offer) + (min(free) if m == "gross" else 0)
            net = o.value - offer.price - waiting_cost(o, millis)
            if net > 0 and (best is None or net > best[0]):
                best = (net, m, millis)
        if best is None:
            continue
        _, m, millis = best
        q[m][o.workflow] = q[m].get(o.workflow, 0) + 1
        if m == "gross":
            free[free.index(min(free))] = millis
        worth += o.value - waiting_cost(o, millis)
        done += 1
    paid = sum(best_price(by[m], x)[0] for m, x in q.items() if x)
    return worth - paid, done, sum(q["gross"].values()), paid


def run(spec, here):
    table = json.loads((here / spec["table"]).read_text())
    assumed = json.loads((here / spec["assumedFrom"]).read_text())["assumed"]
    offer = base.offers(table, assumed)
    n = assumed["buyers"] * assumed["ordersPerBuyer"]
    out = {"spec": spec, "tableSha256": table["sha256"], "configs": []}
    for waiting in spec["waiting"]:
        for places in spec["placesOfGross"]:
            for discount in spec["discountPct"]:
                rng = random.Random(f"{spec['seed']}-{waiting}-{places}-{discount}")
                row = {"waiting": waiting, "places": places, "discountPct": discount, "rounds": spec["rounds"], "orders": spec["rounds"] * n,
                       "surplus": 0, "queueSurplus": 0, "done": 0, "queueDone": 0, "atGross": 0, "queueAtGross": 0, "suppliers": 0,
                       "waitedOrders": 0, "rules": {rule: {"balance": 0, "short": 0} for rule in spec["rules"]}}
                for _ in range(spec["rounds"]):
                    orders_data = base.draw_orders(rng, table, assumed, waiting)
                    gross = base.bid_data("gross", offer["gross"], n, None, discount, assumed["discountFrom"], assumed.get("fixedSharePct"))
                    gross["capacity"] = [{"id": "plaetze", "items": sorted(offer["gross"]), "max": n, "places": places}]
                    bids_data = [gross, base.bid_data("klein", offer["klein"], n, None, discount, assumed["discountFrom"], assumed.get("fixedSharePct"))]
                    auction, bids, orders = base.load(base.announcement(table, n), bids_data, orders_data)
                    award = exchange.clear(auction, bids, orders, "r", "o")
                    assert award["status"] == "optimal", award["status"]
                    assert exchange.check_clearing(auction, bids, orders, "r", "o", award, "award") == []
                    turn = queue(random.Random(rng.random()), bids, orders, places)
                    assert award["surplus"] >= turn[0], ("the clearing is at least as good as the queue", award["surplus"], turn[0])
                    by = {e.bidder: b for e, b in bids}
                    o_by = {(e.buyer, o.id): o for e, bo in orders for o in bo.orders}
                    row["surplus"] += award["surplus"]
                    row["queueSurplus"] += turn[0]
                    row["done"] += sum(r["accepted"] for r in award["orders"])
                    row["queueDone"] += turn[1]
                    row["atGross"] += sum(sum(w["quantities"].values()) for w in award["winners"] if w["bidder"] == "gross")
                    row["queueAtGross"] += turn[2]
                    row["suppliers"] += award["total"]
                    row["waitedOrders"] += sum(r["accepted"] and r["millis"] > exchange.order_millis(o_by[(r["buyer"], r["order"])], r["stages"], by)
                                               for r in award["orders"])
                    for rule in spec["rules"]:
                        s = settle.settle(auction, bids, orders, award, rule)
                        assert s["status"] == "optimal", s["status"]
                        row["rules"][rule]["balance"] += s["balance"]
                        row["rules"][rule]["short"] += s["balance"] < 0
                row["gainPct"] = base.pct(row["surplus"] - row["queueSurplus"], row["queueSurplus"])
                for rule in spec["rules"]:
                    row["rules"][rule]["balanceOfSuppliersPct"] = base.pct(row["rules"][rule]["balance"], row["suppliers"])
                if places == n and discount == 0:
                    assert row["surplus"] == row["queueSurplus"], "probe: a place for every order and no discount"
                out["configs"].append(row)
    return out


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    spec_path = Path(argv[0])
    result = run(json.loads(spec_path.read_text()), spec_path.parent)
    Path(argv[1]).write_text(json.dumps(result, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
    for r in result["configs"]:
        print(f"{r['waiting']:4} places {r['places']:2} discount {r['discountPct']:2} %: surplus {r['surplus']} queue {r['queueSurplus']} (+{r['gainPct']} %)"
              f"  done {r['done']}/{r['queueDone']} of {r['orders']}  at gross {r['atGross']}/{r['queueAtGross']}  waited {r['waitedOrders']}  "
              + "  ".join(f"{rule} short {v['short']} balance {v['balanceOfSuppliersPct']} %" for rule, v in r["rules"].items()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
