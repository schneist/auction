import copy
import io
import json
import random
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from auction import exchange, settle  # noqa: E402
from auction.cli import main  # noqa: E402
from auction.order import waiting_cost  # noqa: E402
from tests.test_exchange import AUCTION, BIDS, EX, ORDERS, load  # noqa: E402


def settled(auction_data=AUCTION, bid_data=BIDS, order_data=ORDERS, rule="pivot"):
    auction, bids, orders = load(auction_data, bid_data, order_data)
    award = exchange.clear(auction, bids, orders, "r", "o")
    assert award["status"] == "optimal" and exchange.check_clearing(auction, bids, orders, "r", "o", award, "award") == []
    return auction, bids, orders, award, settle.settle(auction, bids, orders, award, rule)


def random_round(rng):
    """Two suppliers with prices, times, rates, places and a discount drawn anew; two or three buyers with one or two
    orders each."""
    bid_data = copy.deepcopy(BIDS)
    for d in bid_data:
        for offer in d["items"].values():
            offer["price"] = rng.randint(5, 500)
            offer["attributes"] = {"millis": rng.randint(5, 120) * 1000, "success-ppm": rng.randint(600, 1000) * 1000}
    bid_data[0]["capacity"][0]["max"] = rng.randint(1, 3)
    bid_data[1]["rules"][0]["if"][0]["atLeast"] = rng.randint(2, 4)
    bid_data[1]["rules"][0]["then"]["perUnit"] = rng.randint(1, 4)
    order_data = []
    for b in range(rng.randint(2, 3)):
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


def misreports(orders, rng):
    """Other statements of the same orders: worth and cost of waiting lower, higher, gone; an order left out."""
    for k, o in enumerate(orders):
        for value in (1, max(1, o["value"] // 2), o["value"] * 2, o["value"] + rng.randint(1, 300), max(1, o["value"] - rng.randint(1, 300))):
            yield [dict(o, value=value) if j == k else x for j, x in enumerate(orders)]
        if "waiting" in o:
            for amount in (1, o["waiting"]["amount"] * 3):
                yield [dict(o, waiting=dict(o["waiting"], amount=amount)) if j == k else x for j, x in enumerate(orders)]
            yield [{f: v for f, v in o.items() if f != "waiting"} if j == k else x for j, x in enumerate(orders)]
        if "deadline" in o:
            for late in (1, o["deadline"]["lateCost"] * 3):
                yield [dict(o, deadline=dict(o["deadline"], lateCost=late)) if j == k else x for j, x in enumerate(orders)]
            yield [dict(o, deadline=dict(o["deadline"], max=o["deadline"]["max"] * 2)) if j == k else x for j, x in enumerate(orders)]
        if len(orders) > 1:
            yield [x for j, x in enumerate(orders) if j != k]


def gain(buyer, true_orders, award, payment):
    """What the buyer has of a clearing: the worth of its accepted orders as they truly are - what it pays."""
    true = {o.id: o for o in true_orders.orders}
    worth = sum(true[r["order"]].value - waiting_cost(true[r["order"]], r["millis"]) for r in award["orders"] if r["buyer"] == buyer and r["accepted"])
    return worth - payment


class SettlementTest(unittest.TestCase):
    def test_example_by_hand(self):
        auction, bids, orders, award, s = settled()
        self.assertEqual(settle.check_settlement(auction, orders, award, s, "s"), [])
        rows = {b["buyer"]: b for b in s["buyers"]}
        # kunde-a: a is worth 2500 - 122 waiting, b 400
        self.assertEqual(rows["kunde-a"]["worth"], 2500 - 122 + 400)
        # without kunde-a both stages of eilig go to gross: 30304 + 12061 ms are 43 started seconds at 20, for 400 + 120;
        # billig stays at klein for 40 + 15 without the discount
        self.assertEqual(rows["kunde-a"]["surplusWithout"], (5000 - 43 * 20 - 520) + (60 - 55))
        self.assertEqual(rows["kunde-a"]["payment"], 3625 - (5743 - 2778))
        # without kunde-b: a as before (gross repairs, klein reports: 2500 - 122 - 415), b at klein for 15
        self.assertEqual(rows["kunde-b"]["worth"], 5000 - 1220 + 60)
        self.assertEqual(rows["kunde-b"]["surplusWithout"], (2500 - 122 - 415) + (400 - 15))
        self.assertEqual(rows["kunde-b"]["payment"], 2348 - (5743 - 3840))
        self.assertEqual((s["buyersPay"], s["suppliers"], s["balance"], s["payAsBidBalance"]), (660 + 445, 875, 230, 5743))

    def test_a_discount_pays_the_buyers_and_costs_the_exchange(self):
        # one supplier, 100 a report, 60 off each from two on: two reports cost 80, one costs 100
        bid = copy.deepcopy(BIDS[1])
        bid["items"]["bericht"]["price"] = 100
        bid["rules"][0]["if"][0].update(items=["bericht"], atLeast=2)
        bid["rules"][0]["then"].update(items=["bericht"], perUnit=60)
        order_data = [{"auction": AUCTION["id"], "buyer": b, "orders": [{"id": "o", "workflow": "nur-bericht", "value": 500}]} for b in ("kunde-a", "kunde-b")]
        auction, bids, orders, award, s = settled(bid_data=[bid], order_data=order_data)
        self.assertEqual((award["total"], award["surplus"]), (80, 920))
        self.assertEqual([(b["surplusWithout"], b["payment"]) for b in s["buyers"]], [(400, -20), (400, -20)])
        self.assertEqual((s["buyersPay"], s["balance"]), (-40, -120))
        self.assertEqual(settle.check_settlement(auction, orders, award, s, "s"), [])

    def test_the_other_rules_by_hand(self):
        # the example: pay-as-bid takes every buyer's worth; nothing is short, so pivot-covered is pivot
        auction, bids, orders, award, s = settled(rule="pay-as-bid")
        self.assertEqual(([b["payment"] for b in s["buyers"]], s["balance"]), ([2778, 3840], 5743))
        self.assertEqual(settle.check_settlement(auction, orders, award, s, "s"), [])
        self.assertEqual([b["payment"] for b in settled(rule="pivot-covered")[4]["buyers"]], [660, 445])
        # the discount of the test above, with worths 500 and 300: pivot pays each -20, 120 are short;
        # the rule leaves 520 and 320, so 120 * 520 / 840 = 74.3 and 45.7: 74 and 46 on top
        bid = copy.deepcopy(BIDS[1])
        bid["items"]["bericht"]["price"] = 100
        bid["rules"][0]["if"][0].update(items=["bericht"], atLeast=2)
        bid["rules"][0]["then"].update(items=["bericht"], perUnit=60)
        order_data = [{"auction": AUCTION["id"], "buyer": b, "orders": [{"id": "o", "workflow": "nur-bericht", "value": v}]} for b, v in (("kunde-a", 500), ("kunde-b", 300))]
        auction, bids, orders, award, s = settled(bid_data=[bid], order_data=order_data, rule="pivot-covered")
        self.assertEqual(([b["payment"] for b in s["buyers"]], s["balance"]), ([-20 + 74, -20 + 46], 0))
        self.assertEqual(settle.check_settlement(auction, orders, award, s, "s"), [])
        s["buyers"][0]["payment"], s["buyers"][1]["payment"] = 53, 27
        self.assertEqual([i.code for i in settle.check_settlement(auction, orders, award, s, "s")], ["WrongTotal", "WrongTotal"])
        self.assertEqual(settle.shares(7, [1, 1, 1]), [3, 2, 2])
        self.assertEqual(settle.shares(0, [5, 5]), [0, 0])

    def test_covered_ends_at_nothing_and_nobody_pays_more_than_its_worth(self):
        rng = random.Random(2026)
        short = 0
        for case in range(60):
            bid_data, order_data = random_round(rng)
            auction, bids, orders, award, s = settled(bid_data=bid_data, order_data=order_data, rule="pivot-covered")
            pivot = settle.settle(auction, bids, orders, award)
            with self.subTest(case=case):
                self.assertEqual(settle.check_settlement(auction, orders, award, s, "s"), [])
                self.assertEqual(s["balance"], max(0, pivot["balance"]))
                short += pivot["balance"] < 0
        self.assertGreater(short, 5)

    def test_a_buyer_with_nothing_done_pays_nothing(self):
        order_data = ORDERS + [{"auction": AUCTION["id"], "buyer": "kunde-c", "orders": [{"id": "o", "workflow": "nur-bericht", "value": 5}]}]
        _, _, _, _, s = settled(order_data=order_data)
        row = {b["buyer"]: b for b in s["buyers"]}["kunde-c"]
        self.assertEqual((row["worth"], row["payment"], row["surplusWithout"]), (0, 0, s["surplus"]))

    def test_no_other_statement_of_worth_or_waiting_gains(self):
        rng = random.Random(11)
        tried = 0
        for case in range(12):
            bid_data, order_data = random_round(rng)
            auction, bids, orders, award, s = settled(bid_data=bid_data, order_data=order_data)
            self.assertEqual(settle.check_settlement(auction, orders, award, s, "s"), [])
            for n, (entry, true_orders) in enumerate(orders):
                row = s["buyers"][n]
                self.assertEqual(row["buyer"], entry.buyer)
                self.assertLessEqual(row["payment"], row["worth"])
                honest = gain(entry.buyer, true_orders, award, row["payment"])
                self.assertEqual(honest, row["worth"] - row["payment"])
                without = exchange.clear(auction, bids, [x for x in orders if x[0].buyer != entry.buyer], "r", "o")["surplus"]
                self.assertEqual(without, row["surplusWithout"])
                for other in misreports(order_data[n]["orders"], rng):
                    stated = copy.deepcopy(order_data)
                    stated[n]["orders"] = other
                    _, _, lied, lied_award, lied_s = settled(bid_data=bid_data, order_data=stated)
                    with self.subTest(case=case, buyer=entry.buyer, other=other):
                        self.assertLessEqual(gain(entry.buyer, true_orders, lied_award, lied_s["buyers"][n]["payment"]), honest)
                    tried += 1
        self.assertGreater(tried, 150)

    def test_without_a_discount_the_exchange_is_never_short(self):
        # prices that add up: what a buyer's presence costs the others is at least what its own stages cost
        rng = random.Random(2026)
        plain = short = 0
        for case in range(60):
            bid_data, order_data = random_round(rng)
            _, _, _, award, s = settled(bid_data=bid_data, order_data=order_data)
            if any(w["rules"] for w in award["winners"]):
                short += s["balance"] < 0
                continue
            plain += 1
            with self.subTest(case=case):
                self.assertGreaterEqual(s["balance"], 0)
        self.assertGreater(plain, 20)
        self.assertGreater(short, 5)        # and with a discount it is, in some of these rounds

    def test_check_refuses_what_does_not_follow(self):
        auction, bids, orders, award, s = settled()

        def codes(change):
            t = copy.deepcopy(s)
            change(t)
            return [i.code for i in settle.check_settlement(auction, orders, award, t, "s")]

        self.assertEqual(codes(lambda t: t["buyers"][0].update(payment=659)), ["WrongTotal"])
        self.assertEqual(codes(lambda t: t["buyers"][0].update(worth=2779)), ["WrongTotal"])
        self.assertEqual(codes(lambda t: t["buyers"][0].update(surplusWithout=9000, payment=9000 - (5743 - 2778))), ["InvalidSettlement"])
        self.assertEqual(codes(lambda t: t.update(balance=231)), ["WrongTotal"])
        self.assertEqual(codes(lambda t: t.update(suppliers=874)), ["WrongTotal"])
        self.assertEqual(codes(lambda t: t["buyers"].pop()), ["InvalidSettlement"])
        self.assertEqual(codes(lambda t: t.update(rule="pay-as-bid")), ["WrongTotal", "WrongTotal"])
        self.assertEqual(codes(lambda t: t.update(rule="other")), ["AwardMismatch"])
        self.assertEqual(codes(lambda t: t.update(status="feasible")), ["NotSolved"])
        self.assertEqual(codes(lambda t: t.pop("balance")), ["InvalidSettlement"])


class SettleCommandsTest(unittest.TestCase):
    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        return main(list(args), out, err), out.getvalue()

    def test_settle_and_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            a, r, o, c, s = str(EX / "auction.json"), str(t / "round.json"), str(t / "orders.json"), str(t / "clearing.json"), str(t / "settlement.json")
            self.assertEqual(self.cli("close", a, str(EX / "bids"), r)[0], 0)
            self.assertEqual(self.cli("close-orders", a, str(EX / "orders"), o)[0], 0)
            self.assertEqual(self.cli("clear", a, r, o, c)[0], 0)
            code, out = self.cli("settle", a, r, o, c, s)
            self.assertEqual((code, out.startswith("ok settlement, buyers pay 11.05 USD, suppliers get 8.75 USD, left to the exchange 2.30 USD")), (0, True))
            self.assertEqual(self.cli("check-settlement", a, r, o, c, s)[0], 0)
            code, out = self.cli("settle", a, r, o, c, str(t / "bid.json"), "pay-as-bid")
            self.assertEqual((code, "left to the exchange 57.43 USD" in out), (0, True))
            self.assertEqual(self.cli("settle", a, r, o, c, str(t / "x.json"), "other")[0], 2)
            data = json.loads((t / "settlement.json").read_text())
            data["buyers"][1]["payment"] -= 1
            (t / "settlement.json").write_text(json.dumps(data))
            code, out = self.cli("check-settlement", a, r, o, c, s)
            self.assertEqual((code, "WrongTotal" in out), (1, True))


if __name__ == "__main__":
    unittest.main()
