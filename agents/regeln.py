#!/usr/bin/env python3
"""Trial 28: three payment rules on the same clearings of the exchange. A calculation, no runs.

    python3 agents/regeln.py agents/round28/spec.json agents/round28/regeln.json

For every random round (two suppliers of examples/agents with prices, times, rates, places and a quantity discount
drawn anew; two or three buyers with one or two orders) and every rule of auction/settle.py: what is left to the
exchange, and for every buyer whether another statement than its own leaves it better off. The other statements
are a grid: all its worths times valueTenths/10, and all its costs of waiting or of being late times
waitingTenths/10. A gain is measured with the buyer's own worth and own cost of waiting at the times of the
clearing its statement brings about. One buyer deviates at a time; what happens when all do is not calculated.

Checks before anything is written (CLAUDE.md of ase, L#27): under "pivot" no statement gains (known from
tests/test_settle.py, another search); a buyer alone with one report worth 500 at a price of 100 gains 350 under
"pay-as-bid" by stating 150; "pivot-covered" ends at exactly nothing wherever "pivot" is short.
"""

from __future__ import annotations

import copy
import json
import random
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from auction import exchange, settle, winner  # noqa: E402
from auction.canonical import bid_hash  # noqa: E402
from auction.model import parse_auction, parse_bid  # noqa: E402
from auction.order import parse_order, waiting_cost  # noqa: E402

EX = ROOT / "examples" / "agents"
AUCTION = json.loads((EX / "auction.json").read_text())
BIDS = [json.loads((EX / "bids" / b / "bid.json").read_text()) for b in ("gross", "klein")]


def load(bid_data, order_data):
    auction, issues = parse_auction(AUCTION)
    assert not issues, issues
    bids, orders = [], []
    for d in bid_data:
        bid, issues = parse_bid(d, auction)
        assert not issues, issues
        bids.append((winner.Entry(bid.bidder, bid_hash(d), d), bid))
    for d in order_data:
        order, issues = parse_order(d, auction)
        assert not issues, issues
        orders.append((exchange.OrderEntry(order.buyer, bid_hash(d), d), order))
    return auction, bids, orders


def random_round(rng, discount, buyers=(2, 3)):
    """discount: [low, high]. Up to 4 it is minor units off each unit; above, per cent of the cheaper price of
    the supplier with the rule. [0, 0] leaves the rule out."""
    bid_data = copy.deepcopy(BIDS)
    for d in bid_data:
        for offer in d["items"].values():
            offer["price"] = rng.randint(5, 500)
            offer["attributes"] = {"millis": rng.randint(5, 120) * 1000, "success-ppm": rng.randint(600, 1000) * 1000}
    bid_data[0]["capacity"][0]["max"] = rng.randint(1, 3)
    rule = bid_data[1]["rules"][0]
    rule["if"][0]["atLeast"] = rng.randint(2, 4)
    drawn = rng.randint(discount[0], discount[1]) if discount[1] else 0
    cheaper = min(o["price"] for o in bid_data[1]["items"].values())
    rule["then"]["perUnit"] = drawn if discount[1] <= 4 else max(1, cheaper * drawn // 100)
    if not drawn:
        bid_data[1]["rules"] = []
    order_data = []
    for b in range(rng.randint(*buyers)):
        orders = []
        for k in range(rng.randint(1, 2)):
            o = {"id": f"o{k}", "workflow": rng.choice(["reparatur-bericht", "nur-bericht"]), "value": rng.randint(1, 1500)}
            kind = rng.randint(0, 2)
            if kind == 0:
                o["waiting"] = {"per": rng.choice([1000, 7000]), "amount": rng.randint(1, 30)}
            elif kind == 1:
                o["deadline"] = {"max": rng.randint(20, 150) * 1000, "lateCost": rng.randint(1, 400)}
            if rng.random() < 0.5:
                o["untilAccepted"] = True
            orders.append(o)
        order_data.append({"auction": AUCTION["id"], "buyer": f"kunde-{b}", "orders": orders})
    return bid_data, order_data


def statements(orders, value_tenths, waiting_tenths):
    for t in value_tenths:
        yield [dict(o, value=max(1, o["value"] * t // 10)) for o in orders]
    if any("waiting" in o or "deadline" in o for o in orders):
        for t in waiting_tenths:
            other = []
            for o in orders:
                o = dict(o)
                if "waiting" in o:
                    amount = o["waiting"]["amount"] * t // 10
                    if amount:
                        o["waiting"] = dict(o["waiting"], amount=amount)
                    else:
                        del o["waiting"]
                if "deadline" in o:
                    late = o["deadline"]["lateCost"] * t // 10
                    if late:
                        o["deadline"] = dict(o["deadline"], lateCost=late)
                    else:
                        del o["deadline"]
                other.append(o)
            yield other


def cleared(bid_data, order_data):
    auction, bids, orders = load(bid_data, order_data)
    award = exchange.clear(auction, bids, orders, "r", "o")
    assert award["status"] == "optimal", award["status"]
    issues = exchange.check_clearing(auction, bids, orders, "r", "o", award, "award")   # calls no solver (since 23 December, ase L#117)
    assert not issues, ("the award passes the check without the solver", [i.render() for i in issues])
    return auction, bids, orders, award


def own_gain(buyer, true_orders, award, paid):
    true = {o.id: o for o in true_orders.orders}
    return sum(true[r["order"]].value - waiting_cost(true[r["order"]], r["millis"]) for r in award["orders"] if r["buyer"] == buyer and r["accepted"]) - paid


def pct(a, b):
    return f"{float(Fraction(a, b) * 100):.1f}" if b else "-"


def probes(rules):
    bid = copy.deepcopy(BIDS[1])
    bid["rules"] = []
    bid["items"]["bericht"]["price"] = 100

    def alone(value):
        data = [{"auction": AUCTION["id"], "buyer": "kunde-a", "orders": [{"id": "o", "workflow": "nur-bericht", "value": value}]}]
        auction, bids, orders, award = cleared([bid], data)
        return orders, award, settle.settle(auction, bids, orders, award, "pay-as-bid")
    orders, award, s = alone(500)
    assert own_gain("kunde-a", orders[0][1], award, s["buyers"][0]["payment"]) == 0
    _, award, s = alone(150)
    assert own_gain("kunde-a", orders[0][1], award, s["buyers"][0]["payment"]) == 350, "probe pay-as-bid"
    assert list(rules) == [r for r in settle.RULES if r in rules], "rules in the order of settle.RULES"


def run(spec):
    probes(spec["rules"])
    out = {"spec": spec, "configs": []}
    for config in spec["configs"]:
        rng = random.Random(config["seed"])
        rows = {rule: {"rule": rule, "rounds": 0, "short": 0, "balance": 0, "suppliers": 0, "surplus": 0, "buyers": 0, "buyersWithGain": 0,
                       "statements": 0, "statementsWithGain": 0, "bestGains": 0, "honestGains": 0, "largestGain": 0, "surplusLostAtBest": 0} for rule in spec["rules"]}
        discounted = 0
        for _ in range(spec["rounds"]):
            bid_data, order_data = random_round(rng, config["discount"])
            auction, bids, orders, award = cleared(bid_data, order_data)
            if not award["total"]:
                continue
            discounted += any(w["rules"] for w in award["winners"])
            honest = {rule: settle.settle(auction, bids, orders, award, rule) for rule in spec["rules"]}
            if honest["pivot"]["balance"] < 0:
                assert honest["pivot-covered"]["balance"] == 0, "probe pivot-covered"
            for rule in spec["rules"]:
                row, s = rows[rule], honest[rule]
                row["rounds"] += 1
                row["short"] += s["balance"] < 0
                row["balance"] += s["balance"]
                row["suppliers"] += s["suppliers"]
                row["surplus"] += s["surplus"]
            for n, (entry, true_orders) in enumerate(orders):
                others = []
                for other in statements(order_data[n]["orders"], spec["valueTenths"], spec["waitingTenths"]):
                    stated = copy.deepcopy(order_data)
                    stated[n]["orders"] = other
                    a2, b2, o2, award2 = cleared(bid_data, stated)
                    true_surplus = sum(own_gain(e.buyer, t, award2, 0) for e, t in orders) - award2["total"]
                    others.append((a2, b2, o2, award2, true_surplus))
                for rule in spec["rules"]:
                    row = rows[rule]
                    mine = own_gain(entry.buyer, true_orders, award, honest[rule]["buyers"][n]["payment"])
                    best, lost = 0, 0
                    for a2, b2, o2, award2, true_surplus in others:
                        s2 = settle.settle(a2, b2, o2, award2, rule)
                        gain = own_gain(entry.buyer, true_orders, award2, s2["buyers"][n]["payment"]) - mine
                        row["statements"] += 1
                        row["statementsWithGain"] += gain > 0
                        if gain > best:
                            best, lost = gain, award["surplus"] - true_surplus
                    row["buyers"] += 1
                    row["buyersWithGain"] += best > 0
                    row["bestGains"] += best
                    row["honestGains"] += mine
                    row["largestGain"] = max(row["largestGain"], best)
                    row["surplusLostAtBest"] += lost
        assert rows["pivot"]["statementsWithGain"] == 0, "probe pivot"
        for row in rows.values():
            row["balanceOfSuppliersPct"] = pct(row["balance"], row["suppliers"])
            row["bestGainsOfSurplusPct"] = pct(row["bestGains"], row["surplus"])
            row["surplusLostAtBestPct"] = pct(row["surplusLostAtBest"], row["surplus"])
        out["configs"].append({"id": config["id"], "roundsWithDiscount": discounted, "rules": [rows[rule] for rule in spec["rules"]]})
    return out


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    result = run(json.loads(Path(argv[0]).read_text()))
    Path(argv[1]).write_text(json.dumps(result, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
    for c in result["configs"]:
        print(f"{c['id']}: {c['rules'][0]['rounds']} rounds, discount applied in {c['roundsWithDiscount']}")
        for r in c["rules"]:
            print(f"  {r['rule']:14} short {r['short']:3}  balance {r['balanceOfSuppliersPct']:>7} % of suppliers  buyers with gain {r['buyersWithGain']:3} of {r['buyers']}"
                  f"  statements {r['statementsWithGain']} of {r['statements']}  best gains {r['bestGainsOfSurplusPct']} % of surplus, largest {r['largestGain']}"
                  f"  surplus lost {r['surplusLostAtBestPct']} %")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
