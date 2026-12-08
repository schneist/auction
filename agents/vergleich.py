#!/usr/bin/env python3
"""Trial 39: the rounds of trial 35 coordinated without an exchange. A calculation, no model calls.

    python3 agents/vergleich.py agents/round35/spec.json agents/round39/vergleich.json

Two ways from the literature on coordinating agents, both without anybody stating a worth to anybody:

- queue: first come, first served at list prices. The orders come one by one; each takes the suppliers for its
  stages that leave it the most (worth - list prices - waiting) among those with capacity left, and is done if
  that is above nothing.
- contract net with marginal costs (Smith 1980; Sandholm 1993, from memory, not read at the source): the same,
  but each supplier asks for an order what its load costs more with it than without it (its LESS price of the
  quantities with the order minus the price without), so a supplier near a quantity discount bids low.

In both the suppliers are paid at the end their LESS price of all they did (the discount applies to the whole
quantity), and the surplus is the true worth of the orders done less their waiting less these payments, the
surplus of the exchange at true statements (`regeln.cleared`). The order of arrival is unknown, so every order of
the orders of a round is taken once and the mean is given (at most 6 orders, 720 orders of arrival).

Checks before anything is written (CLAUDE.md of ase, L#27, L#33): neither way is ever above the exchange in a round
(the exchange is the optimum); by hand one supplier at 100 a report and 60 off each from two on, two buyers with a
report worth 90 each: the exchange does both (surplus 2 x 90 - 80 = 100), queue and contract net do none (100 > 90
for the first); every round with its capacity bounds lifted and its discounts taken out: both ways reach the
exchange in every order of arrival; in the rounds without a discount the two ways are the same in every respect.
"""

from __future__ import annotations

import copy
import itertools
import json
import sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import melden  # noqa: E402
import regeln  # noqa: E402
from auction import exchange  # noqa: E402
from auction.less import best_price  # noqa: E402
from auction.order import waiting_cost  # noqa: E402

WAYS = ("queue", "contract-net")


def price(bid, q):
    return best_price(bid, q)[0] if any(q.values()) else 0


def fits(data, q):
    """q: quantities of one supplier; within the max of each item and of each capacity of its bid."""
    if any(q.get(i, 0) > o["max"] for i, o in data["items"].items()):
        return False
    return all(sum(q.get(i, 0) for i in c["items"]) <= c["max"] for c in data.get("capacity", []))


def places_of(data):
    """Places of the supplier's capacity, or None when its stages do not wait for each other."""
    return next((c["places"] for c in data.get("capacity", []) if "places" in c), None)


def serve(auction, bids, bid_data, arrivals, way):
    """arrivals: [Order] in the order served, all there from the start (as in one clearing). A supplier with places
    runs the stages on the place free first, one after the other (as `ways` of anwendung_ablauf.py, trial 30); an
    order's time is the end of its last stage. Returns (surplus, orders done)."""
    by = {e.bidder: b for e, b in bids}
    data = {d["bidder"]: d for d in bid_data}
    q = {m: {} for m in sorted(by)}
    free = {m: [0] * places_of(data[m]) for m in sorted(by) if places_of(data[m])}
    worth = done = 0
    for o in arrivals:
        stages = next(w.stages for w in auction.workflows if w.id == o.workflow)
        best = None
        for who in itertools.product(sorted(by), repeat=len(stages)):
            after = copy.deepcopy(q)
            for stage, m in zip(stages, who):
                after[m][stage] = after[m].get(stage, 0) + 1
            if not all(fits(data[m], after[m]) for m in who):
                continue
            now, slots = 0, copy.deepcopy(free)
            for stage, m in zip(stages, who):
                d = exchange.stage_millis(o, by[m].offer(stage))
                if m in slots:
                    k = slots[m].index(min(slots[m]))
                    now = max(now, slots[m][k]) + d
                    slots[m][k] = now
                else:
                    now += d
            millis = now
            if way == "queue":
                cost = sum(by[m].offer(stage).price for stage, m in zip(stages, who))
            else:
                cost = sum(price(by[m], after[m]) - price(by[m], q[m]) for m in set(who))
            net = o.value - cost - waiting_cost(o, millis)
            if best is None or net > best[0]:
                best = (net, after, o.value - waiting_cost(o, millis), slots)
        if best is None or best[0] <= 0:
            continue
        q, worth, done, free = best[1], worth + best[2], done + 1, best[3]
    return worth - sum(price(by[m], x) for m, x in q.items()), done


def round_result(bid_data, order_data, samples=None):
    """samples: None takes every order of arrival; else a random.Random and a number, and that many drawn orders."""
    auction, bids, orders, award = regeln.cleared(bid_data, order_data)
    flat = [o for _, bo in orders for o in bo.orders]
    out = {"orders": len(flat), "exchange": award["surplus"], "exchangeDone": sum(r["accepted"] for r in award["orders"])}
    if samples is None:
        arrivals = [list(p) for p in itertools.permutations(flat)]
    else:
        rng, n = samples
        arrivals = [rng.sample(flat, len(flat)) for _ in range(n)]
    for way in WAYS:
        results = [serve(auction, bids, bid_data, list(p), way) for p in arrivals]
        assert all(s <= award["surplus"] for s, _ in results), ("the exchange is the optimum", way, award["surplus"], max(results))
        out[way] = {"mean": Fraction(sum(s for s, _ in results), len(results)), "worst": min(s for s, _ in results),
                    "best": max(s for s, _ in results), "meanDone": Fraction(sum(d for _, d in results), len(results)),
                    "orders of arrival": len(results), "atOptimum": sum(s == award["surplus"] for s, _ in results)}
    return out


def probes():
    bid = copy.deepcopy(regeln.BIDS[1])
    bid["items"]["bericht"]["price"] = 100
    bid["rules"] = [{"id": "menge", "if": [{"type": "MinQuantity", "items": ["bericht"], "atLeast": 2}],
                     "then": {"type": "TotalQuantityDiscount", "items": ["bericht"], "perUnit": 60}}]
    data = [{"auction": regeln.AUCTION["id"], "buyer": f"kunde-{k}", "orders": [{"id": "o", "workflow": "nur-bericht", "value": 90}]} for k in "ab"]
    r = round_result([bid], data)
    assert (r["exchange"], r["queue"]["mean"], r["contract-net"]["mean"]) == (100, 0, 0), ("probe by hand", r)


def run(spec):
    probes()
    rows = []
    for rnd in melden.draw(spec):
        r = round_result(rnd["bids"], rnd["orders"])
        if not any(d.get("rules") for d in rnd["bids"]):
            assert r["queue"] == r["contract-net"], ("probe: without a discount the marginal cost is the list price", rnd["id"])
        # probe on every round: without capacity bounds and without discounts every order is best served alone
        free = copy.deepcopy(rnd["bids"])
        for d in free:
            d["rules"] = []
            for c in d.get("capacity", []):
                c["max"] = 99
                c.pop("places", None)
        f = round_result(free, rnd["orders"])
        assert all(f[w]["worst"] == f["exchange"] for w in WAYS), ("probe: no capacity bound and no discount", rnd["id"], f)
        r.update({"round": rnd["id"]})
        rows.append(r)
    summary = []
    for group in ("kein-rabatt", "grosser-rabatt", ""):
        mine = [r for r in rows if r["round"].startswith(group)]
        ex = sum(r["exchange"] for r in mine)
        s = {"group": group or "alle", "rounds": len(mine), "exchange": ex,
             "exchangeDone": sum(r["exchangeDone"] for r in mine), "orders": sum(r["orders"] for r in mine)}
        for w in WAYS:
            mean = sum(r[w]["mean"] for r in mine)
            s[w] = {"mean": float(mean), "meanPct": round(float(100 * mean / ex), 1), "worstPct": round(100 * sum(r[w]["worst"] for r in mine) / ex, 1),
                    "roundsBelowAlways": sum(r[w]["best"] < r["exchange"] for r in mine), "roundsBelowSometimes": sum(r[w]["worst"] < r["exchange"] for r in mine),
                    "meanDone": round(float(sum(r[w]["meanDone"] for r in mine)), 2)}
        summary.append(s)
    for r in rows:
        for w in WAYS:
            r[w]["mean"], r[w]["meanDone"] = str(r[w]["mean"]), str(r[w]["meanDone"])
    return {"spec": spec, "rounds": rows, "summary": summary}


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    out = run(json.loads(Path(argv[0]).read_text()))
    Path(argv[1]).parent.mkdir(parents=True, exist_ok=True)
    Path(argv[1]).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    for s in out["summary"]:
        print(f"{s['group']:15} rounds {s['rounds']:2}  exchange {s['exchange']} done {s['exchangeDone']} of {s['orders']}", end="")
        for w in WAYS:
            x = s[w]
            print(f"  | {w}: {x['meanPct']} % (worst order {x['worstPct']} %), done {x['meanDone']}, rounds below in every order {x['roundsBelowAlways']}, in some {x['roundsBelowSometimes']}", end="")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
