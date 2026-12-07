#!/usr/bin/env python3
"""Trial 33: the application with workflows of two stages and orders that arrive over time. A calculation, no runs.

    python3 agents/anwendung_ablauf.py agents/round33/spec.json agents/round33/ablauf.json

Table, prices, times and the measured line as in trials 29, 30 and 32. New:
- an order is a workflow of two stages, two different classes of the table one after the other (drawn by the
  number of tasks of a class); each stage can go to another supplier; the large model has places;
- the orders arrive within a window of W minutes (whole minutes, drawn once per order as a share of the window, so
  that the same orders are compared for every W).

Compared on the same orders:
- exchange: collects until the end of the window and clears once (auction/exchange.py). What an order waited before
  the clearing is sunk and does not change the clearing, so the clearing is the same for every W; the surplus of
  the exchange for a window is the surplus of the clearing less the waiting of every order from its arrival to the
  end of the window, whether it is served then or not;
- queue: every order is served on arrival at list prices: of the four ways to give its two stages to the two
  suppliers it takes the one that leaves it most (worth - prices - waiting from its arrival to its end), a stage at
  the large model starting when the stage before has ended and a place is free; or it leaves if nothing is left to
  it. The suppliers are paid what their bids ask for the quantities that came about, discounts included.

Checks before anything is written (L#27, L#33): one order alone gives the surplus computed here by hand over the
four ways; in every round the clearing is optimal, passes check_clearing and is at least as good as the queue with
all orders there at once (a schedule the clearing could have chosen: the bound from a second way); with a place
for every stage and no discount the two are equal.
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

PER = base.PER


def announcement(table, n_stages):
    classes = [c["id"] for c in table["classes"]]
    return {"id": base.AUCTION_ID, "title": "Trial 33", "currency": "USD", "minorUnits": 2,
            "items": [{"id": c, "name": c, "unit": "runs", "quantity": n_stages} for c in classes],
            "rules": {"maxRules": 8, "maxConditions": 3},
            "workflows": [{"id": f"{a}-{b}", "stages": [a, b]} for a in classes for b in classes if a != b]}


def draw_orders(rng, table, assumed, waiting):
    """Returns the orders and, per (buyer, order), the share of the window at which it arrives."""
    classes = table["classes"]
    low, high = assumed["valueShareOfHumanCostPct"]
    data, share = [], {}
    for b in range(assumed["buyers"]):
        orders = []
        for k in range(assumed["ordersPerBuyer"]):
            first = rng.choices(classes, [c["tasks"] for c in classes])[0]
            rest = [c for c in classes if c["id"] != first["id"]]
            second = rng.choices(rest, [c["tasks"] for c in rest])[0]
            human = first["humanCostMedianCents"] + second["humanCostMedianCents"]
            orders.append({"id": f"o{k}", "workflow": f"{first['id']}-{second['id']}", "value": max(1, human * rng.randint(low, high) // 100),
                           "waiting": {"per": PER, "amount": rng.choice(assumed["waitingCentsPerMinute"][waiting])}, "untilAccepted": True})
            share[(f"kunde-{b}", f"o{k}")] = rng.random()
        data.append({"auction": base.AUCTION_ID, "buyer": f"kunde-{b}", "orders": orders})
    return data, share


def bids(offer, n_stages, places, discount, assumed):
    gross = base.bid_data("gross", offer["gross"], n_stages, None, discount, assumed["discountFrom"], assumed.get("fixedSharePct"))
    gross["capacity"] = [{"id": "plaetze", "items": sorted(offer["gross"]), "max": n_stages, "places": places}]
    return [gross, base.bid_data("klein", offer["klein"], n_stages, None, discount, assumed["discountFrom"], assumed.get("fixedSharePct"))]


def ways(o, auction, by, arrival, free):
    """The four ways for one order: (net, suppliers of the stages, end, places after it)."""
    stages = next(w.stages for w in auction.workflows if w.id == o.workflow)
    out = []
    for first in sorted(by):
        for second in sorted(by):
            now, after, price = arrival, list(free), 0
            for stage, m in zip(stages, (first, second)):
                offer = by[m].offer(stage)
                if m == "gross":
                    k = after.index(min(after))
                    now = max(now, after[k])
                    after[k] = now + exchange.stage_millis(o, offer)
                    now = after[k]
                else:
                    now += exchange.stage_millis(o, offer)
                price += offer.price
            out.append((o.value - price - waiting_cost(o, now - arrival), (first, second), now, after))
    return stages, out


def queue(auction, bid_list, orders, places, arrivals, free=None):
    """arrivals: [(millis, buyer, Order)] in the order served. Returns (surplus, orders done, stages at the large
    model, payments to the suppliers)."""
    by = {e.bidder: b for e, b in bid_list}
    free = [0] * places if free is None else list(free)    # free: when each place is free, if not from the start
    q = {m: {} for m in sorted(by)}
    worth = done = 0
    for arrival, _, o in arrivals:
        stages, options = ways(o, auction, by, arrival, free)
        net, who, end, after = max(options, key=lambda x: x[0])
        if net <= 0:
            continue
        free = after
        for stage, m in zip(stages, who):
            q[m][stage] = q[m].get(stage, 0) + 1
        worth += o.value - waiting_cost(o, end - arrival)
        done += 1
    paid = sum(best_price(by[m], x)[0] for m, x in q.items() if x)
    return worth - paid, done, sum(q["gross"].values()), paid


def probes(table, assumed, offer):
    # one order alone, the two smallest classes, worth 10 % of what a human costs, waiting 10 cents a minute
    a, b = table["classes"][0], table["classes"][1]
    value = (a["humanCostMedianCents"] + b["humanCostMedianCents"]) * 10 // 100
    data = [{"auction": base.AUCTION_ID, "buyer": "kunde-0", "orders": [{"id": "o", "workflow": f"{a['id']}-{b['id']}", "value": value,
                                                                         "waiting": {"per": PER, "amount": 10}, "untilAccepted": True}]}]
    auction, bid_list, orders = base.load(announcement(table, 2), bids(offer, 2, 2, 0, assumed), data)
    award = exchange.clear(auction, bid_list, orders, "r", "o")
    by_hand = []
    for m1 in ("gross", "klein"):
        for m2 in ("gross", "klein"):
            (p1, ms1, ppm1), (p2, ms2, ppm2) = offer[m1][a["id"]], offer[m2][b["id"]]
            millis = base.up(base.Fraction(ms1 * base.PPM, ppm1)) + base.up(base.Fraction(ms2 * base.PPM, ppm2))
            by_hand.append(value - p1 - p2 - 10 * base.up(base.Fraction(millis, PER)))
    assert award["surplus"] == max(by_hand + [0]), ("probe one order", award["surplus"], by_hand)
    n = assumed["buyers"] * assumed["ordersPerBuyer"] * 2
    rng = random.Random(1)
    for _ in range(10):
        data, _ = draw_orders(rng, table, assumed, "weit")
        auction, bid_list, orders = base.load(announcement(table, n), bids(offer, n, n, 0, assumed), data)
        award = exchange.clear(auction, bid_list, orders, "r", "o")
        at_once = queue(auction, bid_list, orders, n, [(0, e.buyer, o) for e, bo in orders for o in bo.orders])
        assert award["surplus"] == at_once[0], ("probe no coupling", award["surplus"], at_once[0])
    return {"oneOrderByHand": by_hand}


def run(spec, here):
    table = json.loads((here / spec["table"]).read_text())
    assumed = spec["assumed"]
    offer = base.offers(table, assumed)
    n = assumed["buyers"] * assumed["ordersPerBuyer"]
    out = {"spec": spec, "tableSha256": table["sha256"], "probes": probes(table, assumed, offer), "configs": []}
    for waiting in spec["waiting"]:
        for places in spec["placesOfGross"]:
            for discount in spec["discountPct"]:
                rng = random.Random(f"{spec['seed']}-{waiting}-{places}-{discount}")
                row = {"waiting": waiting, "places": places, "discountPct": discount, "rounds": spec["rounds"], "orders": spec["rounds"] * n,
                       "clearing": 0, "done": 0, "atGross": 0, "suppliers": 0, "mixed": 0,
                       "rules": {rule: {"balance": 0, "short": 0} for rule in spec["rules"]},
                       "windows": {str(w): {"sunk": 0, "exchange": 0, "queue": 0, "queueDone": 0, "queueAtGross": 0, "exchangeAhead": 0} for w in spec["windowMinutes"]}}
                for _ in range(spec["rounds"]):
                    data, share = draw_orders(rng, table, assumed, waiting)
                    auction, bid_list, orders = base.load(announcement(table, 2 * n), bids(offer, 2 * n, places, discount, assumed), data)
                    award = exchange.clear(auction, bid_list, orders, "r", "o")
                    assert award["status"] == "optimal", award["status"]
                    assert exchange.check_clearing(auction, bid_list, orders, "r", "o", award, "award") == []
                    flat = [(e.buyer, o) for e, bo in orders for o in bo.orders]
                    random.Random(rng.random()).shuffle(flat)
                    bound = queue(auction, bid_list, orders, places, [(0, b, o) for b, o in flat])
                    assert award["surplus"] >= bound[0], ("the clearing is at least as good as the queue with all there at once", award["surplus"], bound[0])
                    row["clearing"] += award["surplus"]
                    row["done"] += sum(r["accepted"] for r in award["orders"])
                    row["atGross"] += sum(sum(w["quantities"].values()) for w in award["winners"] if w["bidder"] == "gross")
                    row["suppliers"] += award["total"]
                    row["mixed"] += sum(r["accepted"] and len(set(r["stages"].values())) == 2 for r in award["orders"])
                    for rule in spec["rules"]:
                        s = settle.settle(auction, bid_list, orders, award, rule)
                        assert s["status"] == "optimal", s["status"]
                        row["rules"][rule]["balance"] += s["balance"]
                        row["rules"][rule]["short"] += s["balance"] < 0
                    for w in spec["windowMinutes"]:
                        arrive = {(b, o.id): int(share[(b, o.id)] * w) for b, o in flat}       # whole minutes after the window opens
                        arrivals = sorted(((arrive[(b, o.id)] * PER, b, o) for b, o in flat), key=lambda x: x[0])   # stable: ties in the drawn order
                        turn = bound if w == 0 else queue(auction, bid_list, orders, places, arrivals)
                        sunk = sum((w - arrive[(b, o.id)]) * o.waiting[1] for b, o in flat)
                        assert all(waiting_cost(o, (w - arrive[(b, o.id)]) * PER) == (w - arrive[(b, o.id)]) * o.waiting[1] for b, o in flat)
                        cell = row["windows"][str(w)]
                        cell["sunk"] += sunk
                        cell["exchange"] += award["surplus"] - sunk
                        cell["queue"] += turn[0]
                        cell["queueDone"] += turn[1]
                        cell["queueAtGross"] += turn[2]
                        cell["exchangeAhead"] += award["surplus"] - sunk > turn[0]
                for w in spec["windowMinutes"]:
                    cell = row["windows"][str(w)]
                    cell["gainPct"] = base.pct(cell["exchange"] - cell["queue"], cell["queue"])
                for rule in spec["rules"]:
                    row["rules"][rule]["balanceOfSuppliersPct"] = base.pct(row["rules"][rule]["balance"], row["suppliers"])
                out["configs"].append(row)
                print(f"{waiting:4} places {places} discount {discount}: clearing {row['clearing']} done {row['done']} of {row['orders']} mixed {row['mixed']} at gross {row['atGross']}  "
                      + "  ".join(f"W{w}: exchange {c['exchange']} queue {c['queue']} ({c['gainPct']} %) ahead {c['exchangeAhead']} queue done {c['queueDone']}" for w, c in row["windows"].items())
                      + "  " + "  ".join(f"{rule} short {v['short']} balance {v['balanceOfSuppliersPct']} %" for rule, v in row["rules"].items()), flush=True)
    return out


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    spec_path = Path(argv[0])
    result = run(json.loads(spec_path.read_text()), spec_path.parent)
    Path(argv[1]).write_text(json.dumps(result, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
    print("probe one order by hand:", result["probes"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
