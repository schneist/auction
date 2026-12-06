#!/usr/bin/env python3
"""Trial 29: a first application of the exchange, calibrated on published runs. A calculation, no runs.

    python3 agents/anwendung.py agents/round29/spec.json agents/round29/anwendung.json

From the table of agents/metr_tabelle.py (four classes of tasks by the time a human needs, two models): what a
model accepts and how many tokens a run takes. Assumed, in the spec: the price of a token for each model, that
the time of a run is its tokens at a fixed number of tokens a second (as Elmachtoub, Kanoria and Tan do with
cost, arXiv 2610.33334 section 7), what an order is worth (a share of what a human would cost), what waiting
costs, how many places the large model has, and a quantity discount of both suppliers within a class.

A supplier is paid on acceptance and asks for it: price of a run / share accepted. A buyer waits until accepted:
time of a run / share accepted (the exchange computes that from the stated rate).

Compared on the same orders:
- exchange: one clearing over all orders (auction/exchange.py), settled under the rules of auction/settle.py;
- in turn: the orders come one after the other in a drawn order; each takes the supplier that leaves it most at
  list prices (worth - price - waiting) while the large model has places, or stays undone if nothing is left to
  it. The suppliers are then paid what their bid asks for the quantities that came about, discounts included.

Checks before anything is written (L#27): one order of the smallest class alone gives the surplus computed here
by hand from the table; with places for every order and no discount the exchange and the purchase in turn have
the same surplus (nothing couples the orders then); with a discount of nothing the bids carry no rule.
"""

from __future__ import annotations

import json
import random
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from auction import exchange, settle, winner  # noqa: E402
from auction.canonical import bid_hash  # noqa: E402
from auction.less import best_price  # noqa: E402
from auction.model import PPM, parse_auction, parse_bid  # noqa: E402
from auction.order import parse_order, waiting_cost  # noqa: E402

AUCTION_ID = "anwendung-29"
PER = 60000


def up(x: Fraction) -> int:
    return -((-x.numerator) // x.denominator)


def offers(table, assumed):
    """model -> class -> (price in cents on acceptance, millis of a run, accepted ppm)."""
    out = {}
    for c in table["classes"]:
        for m in c["models"]:
            tokens = Fraction(m["tokens"], m["runs"])
            rate = Fraction(m["accepted"], m["runs"])
            price = tokens * assumed["usdPerMillionTokens"][m["id"]] * 100 / 10**6 / rate
            out.setdefault(m["id"], {})[c["id"]] = (max(1, up(price)), up(tokens * 1000 / assumed["tokensPerSecond"]), int(rate * PPM))
    return out


def announcement(table, n_orders):
    classes = [c["id"] for c in table["classes"]]
    return {"id": AUCTION_ID, "title": "Trial 29", "currency": "USD", "minorUnits": 2,
            "items": [{"id": c, "name": c, "unit": "runs", "quantity": n_orders} for c in classes],
            "rules": {"maxRules": 8, "maxConditions": 3},
            "workflows": [{"id": c, "stages": [c]} for c in classes]}


MEASURED = "measured"


def bid_data(model, offer, n_orders, places, discount_pct, discount_from, fixed_share=None):
    """discount_pct MEASURED: the line of trial 31, a session costs a fixed part and a part per order. The list
    price is one order alone; every further order of the class costs the list price less the fixed part
    (fixed_share[model] per cent of it)."""
    d = {"auction": AUCTION_ID, "bidder": model,
         "items": {c: {"price": p, "max": n_orders, "attributes": {"millis": ms, "success-ppm": ppm}} for c, (p, ms, ppm) in offer.items()},
         "rules": [], "exclusive": []}
    if discount_pct == MEASURED:
        for c, (p, _, _) in offer.items():
            off = p * fixed_share[model] // 100
            if off:
                d["rules"].append({"id": f"sitzung-{c}", "if": [{"type": "MinQuantity", "items": [c], "atLeast": 2}],
                                   "then": {"type": "IncrementalDiscount", "items": [c], "perUnit": off, "above": 1}})
    elif discount_pct:
        for c, (p, _, _) in offer.items():
            off = p * discount_pct // 100
            if off:
                d["rules"].append({"id": f"menge-{c}", "if": [{"type": "MinQuantity", "items": [c], "atLeast": discount_from}],
                                   "then": {"type": "TotalQuantityDiscount", "items": [c], "perUnit": off}})
    if places is not None:
        d["capacity"] = [{"id": "plaetze", "items": sorted(offer), "max": places}]
    return d


def draw_orders(rng, table, assumed, waiting):
    classes = [c for c in table["classes"]]
    weights = [c["tasks"] for c in classes]
    low, high = assumed["valueShareOfHumanCostPct"]
    data = []
    for b in range(assumed["buyers"]):
        orders = []
        for k in range(assumed["ordersPerBuyer"]):
            c = rng.choices(classes, weights)[0]
            orders.append({"id": f"o{k}", "workflow": c["id"], "value": max(1, c["humanCostMedianCents"] * rng.randint(low, high) // 100),
                           "waiting": {"per": PER, "amount": rng.choice(assumed["waitingCentsPerMinute"][waiting])}, "untilAccepted": True})
        data.append({"auction": AUCTION_ID, "buyer": f"kunde-{b}", "orders": orders})
    return data


def load(auction_data, bids_data, orders_data):
    auction, issues = parse_auction(auction_data)
    assert not issues, issues
    bids, orders = [], []
    for d in bids_data:
        bid, issues = parse_bid(d, auction)
        assert not issues, issues
        bids.append((winner.Entry(bid.bidder, bid_hash(d), d), bid))
    for d in orders_data:
        order, issues = parse_order(d, auction)
        assert not issues, issues
        orders.append((exchange.OrderEntry(order.buyer, bid_hash(d), d), order))
    return auction, bids, orders


def in_turn(rng, bids, orders, places):
    """Returns (surplus, orders done, orders at the large model, payments to the suppliers)."""
    by = {e.bidder: b for e, b in bids}
    flat = [o for _, bo in orders for o in bo.orders]
    rng.shuffle(flat)
    q = {m: {} for m in sorted(by)}
    left = places
    worth = done = 0
    for o in flat:
        best = None
        for m in sorted(by):
            if m == "gross" and left is not None and left <= 0:
                continue
            offer = by[m].offer(o.workflow)
            millis = exchange.stage_millis(o, offer)
            net = o.value - offer.price - waiting_cost(o, millis)
            if net > 0 and (best is None or net > best[0]):
                best = (net, m, millis)
        if best is None:
            continue
        _, m, millis = best
        q[m][o.workflow] = q[m].get(o.workflow, 0) + 1
        if m == "gross" and left is not None:
            left -= 1
        worth += o.value - waiting_cost(o, millis)
        done += 1
    paid = sum(best_price(by[m], x)[0] for m, x in q.items() if x)
    return worth - paid, done, sum(q["gross"].values()), paid


def one_round(rng, table, assumed, offer, places, discount_pct, waiting, rules):
    n = assumed["buyers"] * assumed["ordersPerBuyer"]
    orders_data = draw_orders(rng, table, assumed, waiting)
    share = assumed.get("fixedSharePct")
    bids_data = [bid_data("gross", offer["gross"], n, places, discount_pct, assumed["discountFrom"], share),
                 bid_data("klein", offer["klein"], n, None, discount_pct, assumed["discountFrom"], share)]
    auction, bids, orders = load(announcement(table, n), bids_data, orders_data)
    award = exchange.clear(auction, bids, orders, "r", "o")
    assert award["status"] == "optimal" and exchange.check_clearing(auction, bids, orders, "r", "o", award, "award") == []
    turn = in_turn(random.Random(rng.random()), bids, orders, places)
    settled = {rule: settle.settle(auction, bids, orders, award, rule) for rule in rules}
    at_gross = sum(sum(w["quantities"].values()) for w in award["winners"] if w["bidder"] == "gross")
    return award, turn, settled, at_gross


def probes(table, assumed, offer):
    # one order of the smallest class, worth 10 % of what a human costs, waiting 10 cents a minute
    c = table["classes"][0]
    value = c["humanCostMedianCents"] * 10 // 100
    data = [{"auction": AUCTION_ID, "buyer": "kunde-0", "orders": [{"id": "o", "workflow": c["id"], "value": value, "waiting": {"per": PER, "amount": 10}, "untilAccepted": True}]}]
    bids_data = [bid_data(m, offer[m], 1, None, 0, 3) for m in ("gross", "klein")]
    assert all(not b["rules"] for b in bids_data), "probe no rule"
    auction, bids, orders = load(announcement(table, 1), bids_data, data)
    award = exchange.clear(auction, bids, orders, "r", "o")
    by_hand = []
    for m in ("gross", "klein"):
        price, millis, ppm = offer[m][c["id"]]
        minutes = up(Fraction(up(Fraction(millis * PPM, ppm)), PER))
        by_hand.append(value - price - 10 * minutes)
    assert award["surplus"] == max(by_hand + [0]), ("probe one order", award["surplus"], by_hand)
    rng = random.Random(1)
    for _ in range(20):
        award, turn, _, _ = one_round(rng, table, assumed, offer, None, 0, "weit", ["pivot"])
        assert award["surplus"] == turn[0], ("probe no coupling", award["surplus"], turn[0])
    out = {"oneOrderByHand": by_hand}
    if "fixedSharePct" in assumed:
        # the measured line by hand: j orders of a class cost j * price - (j - 1) * fixed part
        cid, n = table["classes"][-1]["id"], 4
        auction, bids, _ = load(announcement(table, n), [bid_data(m, offer[m], n, None, MEASURED, 3, assumed["fixedSharePct"]) for m in ("gross", "klein")], [])
        line = {}
        for e, b in bids:
            p = offer[e.bidder][cid][0]
            fixed = p * assumed["fixedSharePct"][e.bidder] // 100
            for j in range(1, n + 1):
                assert best_price(b, {cid: j})[0] == j * p - (j - 1) * fixed, ("probe measured line", e.bidder, j)
            line[e.bidder] = [p, fixed]
        out["measuredLine"] = line
    return out


def pct(a, b):
    return f"{float(Fraction(a, b) * 100):.1f}" if b else "-"


def run(spec, base):
    table = json.loads((base / spec["table"]).read_text())
    assumed = spec["assumed"]
    offer = offers(table, assumed)
    out = {"spec": spec, "tableSha256": table["sha256"], "offers": {m: {c: list(v) for c, v in o.items()} for m, o in offer.items()},
           "probes": probes(table, assumed, offer), "configs": []}
    n = assumed["buyers"] * assumed["ordersPerBuyer"]
    for waiting in spec["waiting"]:
        for places in spec["capacityOfGross"]:
            for discount in spec["discountPct"]:
                rng = random.Random(f"{spec['seed']}-{waiting}-{places}-{discount}")
                row = {"waiting": waiting, "places": places, "discountPct": discount, "rounds": spec["rounds"], "orders": spec["rounds"] * n,
                       "surplus": 0, "inTurnSurplus": 0, "done": 0, "inTurnDone": 0, "atGross": 0, "inTurnAtGross": 0, "suppliers": 0, "inTurnSuppliers": 0,
                       "roundsWithDiscount": 0, "rules": {rule: {"balance": 0, "short": 0, "below": 0} for rule in spec["rules"]}}
                for _ in range(spec["rounds"]):
                    award, turn, settled, at_gross = one_round(rng, table, assumed, offer, places, discount, waiting, spec["rules"])
                    assert award["surplus"] >= turn[0], "the clearing is at least as good as the purchase in turn"
                    row["surplus"] += award["surplus"]
                    row["inTurnSurplus"] += turn[0]
                    row["done"] += sum(r["accepted"] for r in award["orders"])
                    row["inTurnDone"] += turn[1]
                    row["atGross"] += at_gross
                    row["inTurnAtGross"] += turn[2]
                    row["suppliers"] += award["total"]
                    row["inTurnSuppliers"] += turn[3]
                    row["roundsWithDiscount"] += any(w["rules"] for w in award["winners"])
                    for rule in spec["rules"]:
                        s = settled[rule]
                        row["rules"][rule]["balance"] += s["balance"]
                        row["rules"][rule]["short"] += s["balance"] < 0
                        row["rules"][rule]["below"] += sum(b["payment"] < 0 for b in s["buyers"])
                row["gainPct"] = pct(row["surplus"] - row["inTurnSurplus"], row["inTurnSurplus"])
                for rule in spec["rules"]:
                    row["rules"][rule]["balanceOfSuppliersPct"] = pct(row["rules"][rule]["balance"], row["suppliers"])
                out["configs"].append(row)
    return out


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    spec_path = Path(argv[0])
    result = run(json.loads(spec_path.read_text()), spec_path.parent)
    Path(argv[1]).write_text(json.dumps(result, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
    print("offers (cents on acceptance, millis of a run, accepted ppm):", result["offers"])
    print("probe one order by hand:", result["probes"])
    for r in result["configs"]:
        p, c = r["rules"]["pivot"], r["rules"]["pivot-covered"]
        print(f"{r['waiting']:4} places {r['places']:2} discount {r['discountPct']:2} %: surplus {r['surplus']} in turn {r['inTurnSurplus']} (+{r['gainPct']} %)"
              f"  done {r['done']}/{r['inTurnDone']} of {r['orders']}  at gross {r['atGross']}/{r['inTurnAtGross']}  discount in {r['roundsWithDiscount']}"
              f"  pivot short {p['short']} balance {p['balanceOfSuppliersPct']} % below nothing {p['below']}  covered {c['balanceOfSuppliersPct']} %")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
