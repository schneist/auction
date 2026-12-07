#!/usr/bin/env python3
"""Trial 34: the exchange clears in sequence. A calculation, no runs.

    python3 agents/anwendung_folge.py agents/round34/spec.json agents/round34/folge.json

The orders, arrivals, bids and the queue of trial 33 (same seed, same draws). New: the exchange does not collect
for the whole window but clears every T minutes, at 0, T, 2T, ...: an order that arrives at minute a is in the
clearing at the next of these times and has waited until then (sunk, counted against the exchange). An order a
clearing does not accept leaves. The places of the large model carry over: what a clearing put on a place makes
it busy for the next (`busyUntil` in the bid, exchange.busy_after). A supplier's discount counts within one
clearing. The surplus of the exchange for a window and a period is the sum over its clearings less all waiting
before them.

The queue serves on arrival at list prices as in trial 33; it is given twice: with the suppliers paid as their
bids ask for the quantities of the whole window (discount over the window, as in trial 33), and paid list prices
(no discount). The choices of the orders are the same in both.

Checks before anything is written (L#27, L#33): every clearing is optimal, passes check_clearing and is at least
as good as the queue on its own orders with all there at once and the same busy places; collecting once until
the end of the window gives the exchange of trial 33 for every setting and window; the queue with discount is
the queue of trial 33; with a period of one minute and no two orders in a minute every clearing has one order.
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
import anwendung_ablauf as ablauf  # noqa: E402
from auction import exchange, settle  # noqa: E402

PER = base.PER


def sequence(table, assumed, offer, data, arrive, times, places, discount, n_stages, rule):
    """times: (buyer, order) -> the minute of its clearing. Returns (surplus less waiting before the clearings,
    orders done, clearings, clearings short under the rule, balance under the rule, payments to the suppliers,
    orders in the largest clearing)."""
    free = [0] * places                                   # absolute milliseconds
    surplus = done = count = short = balance = paid = largest = 0
    for t in sorted(set(times.values())):
        part = [{**d, "orders": [o for o in d["orders"] if times[(d["buyer"], o["id"])] == t]} for d in data]
        part = [d for d in part if d["orders"]]
        bids_data = ablauf.bids(offer, n_stages, places, discount, assumed)
        bids_data[0]["capacity"][0]["busyUntil"] = [max(0, f - t * PER) for f in free]
        auction, bid_list, orders = base.load(ablauf.announcement(table, n_stages), bids_data, part)
        award = exchange.clear(auction, bid_list, orders, "r", "o")
        assert award["status"] == "optimal", award["status"]
        assert exchange.check_clearing(auction, bid_list, orders, "r", "o", award, "award") == []
        flat = [(e.buyer, o) for e, bo in orders for o in bo.orders]
        bound = ablauf.queue(auction, bid_list, orders, places, [(0, b, o) for b, o in flat], bids_data[0]["capacity"][0]["busyUntil"])
        assert award["surplus"] >= bound[0], ("a clearing is at least as good as the queue on its orders", award["surplus"], bound[0])
        s = settle.settle(auction, bid_list, orders, award, rule)
        assert s["status"] == "optimal", s["status"]
        free = [f + t * PER for f in exchange.busy_after(auction, bid_list, orders, award, 0)["gross"]["plaetze"]]
        surplus += award["surplus"] - sum((t - arrive[(b, o.id)]) * o.waiting[1] for b, o in flat)
        done += sum(r["accepted"] for r in award["orders"])
        count += 1
        short += s["balance"] < 0
        balance += s["balance"]
        paid += award["total"]
        largest = max(largest, len(flat))
    return surplus, done, count, short, balance, paid, largest


def run(spec, here):
    table = json.loads((here / spec["table"]).read_text())
    assumed = spec["assumed"]
    offer = base.offers(table, assumed)
    n = assumed["buyers"] * assumed["ordersPerBuyer"]
    before = {(c["waiting"], c["places"], str(c["discountPct"])): c for c in json.loads((here / spec["crossCheck"]).read_text())["configs"]}
    out = {"spec": spec, "tableSha256": table["sha256"], "configs": []}
    for waiting in spec["waiting"]:
        for places in spec["placesOfGross"]:
            for discount in spec["discountPct"]:
                rng = random.Random(f"{spec['seed']}-{waiting}-{places}-{discount}")
                cells = {f"{w}/{t}": {"window": w, "period": t, "exchange": 0, "done": 0, "clearings": 0, "short": 0, "balance": 0, "suppliers": 0, "ahead": 0, "aheadOfList": 0}
                         for w in spec["windowMinutes"] for t in spec["periodMinutes"] if t <= w}
                row = {"waiting": waiting, "places": places, "discountPct": discount, "rounds": spec["rounds"], "orders": spec["rounds"] * n,
                       "once": {str(w): 0 for w in spec["windowMinutes"]}, "queue": {str(w): 0 for w in spec["windowMinutes"]},
                       "queueList": {str(w): 0 for w in spec["windowMinutes"]}, "queueDone": {str(w): 0 for w in spec["windowMinutes"]}, "cells": cells}
                for _ in range(spec["rounds"]):
                    data, share = ablauf.draw_orders(rng, table, assumed, waiting)
                    auction, bid_list, orders = base.load(ablauf.announcement(table, 2 * n), ablauf.bids(offer, 2 * n, places, discount, assumed), data)
                    _, list_bids, _ = base.load(ablauf.announcement(table, 2 * n), ablauf.bids(offer, 2 * n, places, 0, assumed), data)
                    flat = [(e.buyer, o) for e, bo in orders for o in bo.orders]
                    random.Random(rng.random()).shuffle(flat)
                    for w in spec["windowMinutes"]:
                        arrive = {(b, o.id): int(share[(b, o.id)] * w) for b, o in flat}
                        arrivals = sorted(((arrive[(b, o.id)] * PER, b, o) for b, o in flat), key=lambda x: x[0])
                        turn = ablauf.queue(auction, bid_list, orders, places, arrivals)
                        at_list = ablauf.queue(auction, list_bids, orders, places, arrivals)
                        assert (turn[1], turn[2]) == (at_list[1], at_list[2]) and turn[0] >= at_list[0], "the queue chooses at list prices"
                        row["queue"][str(w)] += turn[0]
                        row["queueList"][str(w)] += at_list[0]
                        row["queueDone"][str(w)] += turn[1]
                        row["once"][str(w)] += sequence(table, assumed, offer, data, arrive, {k: w for k in arrive}, places, discount, 2 * n, spec["rule"])[0]
                        for t in spec["periodMinutes"]:
                            if t > w:
                                continue
                            times = {k: -(-a // t) * t for k, a in arrive.items()}
                            got = sequence(table, assumed, offer, data, arrive, times, places, discount, 2 * n, spec["rule"])
                            if t == 1 and len(set(arrive.values())) == len(arrive):
                                assert got[6] == 1, "probe: one order a clearing"
                            cell = cells[f"{w}/{t}"]
                            for key, v in zip(("exchange", "done", "clearings", "short", "balance", "suppliers"), got):
                                cell[key] += v
                            cell["ahead"] += got[0] > turn[0]
                            cell["aheadOfList"] += got[0] > at_list[0]
                old = before[(waiting, places, str(discount))]
                for w in spec["windowMinutes"]:
                    assert row["once"][str(w)] == old["windows"][str(w)]["exchange"], ("collecting once is trial 33", w, row["once"][str(w)], old["windows"][str(w)]["exchange"])
                    assert row["queue"][str(w)] == old["windows"][str(w)]["queue"], ("the queue is that of trial 33", w)
                for cell in cells.values():
                    w = str(cell["window"])
                    cell["gainPct"] = base.pct(cell["exchange"] - row["queue"][w], row["queue"][w])
                    cell["gainOverListPct"] = base.pct(cell["exchange"] - row["queueList"][w], row["queueList"][w])
                    cell["balanceOfSuppliersPct"] = base.pct(cell["balance"], cell["suppliers"])
                out["configs"].append(row)
                print(f"{waiting:4} places {places} discount {discount}: " + "  ".join(
                    f"W{c['window']}/T{c['period']}: {c['gainPct']} % (list {c['gainOverListPct']} %) done {c['done']} clearings {c['clearings']} short {c['short']} balance {c['balanceOfSuppliersPct']} %"
                    for c in cells.values()) + "  queue done " + str(row["queueDone"]), flush=True)
    return out


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    spec_path = Path(argv[0])
    result = run(json.loads(spec_path.read_text()), spec_path.parent)
    result["solver"] = dict(exchange.STATS)        # clearings solved (also those of the payment rule) and how many needed a third run
    Path(argv[1]).write_text(json.dumps(result, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
    print("solver:", result["solver"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
