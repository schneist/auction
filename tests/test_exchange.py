import copy
import io
import itertools
import json
import random
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from auction import exchange, winner  # noqa: E402
from auction.canonical import bid_hash  # noqa: E402
from auction.cli import main  # noqa: E402
from auction.less import best_price  # noqa: E402
from auction.model import PPM, parse_auction, parse_bid  # noqa: E402
from auction.order import parse_order, waiting_cost  # noqa: E402

EX = ROOT / "examples" / "agents"
AUCTION = json.loads((EX / "auction.json").read_text())
BIDS = [json.loads((EX / "bids" / b / "bid.json").read_text()) for b in ("gross", "klein")]
ORDERS = [json.loads((EX / "orders" / b / "order.json").read_text()) for b in ("kunde-a", "kunde-b")]


def load(auction_data, bid_data, order_data):
    auction, issues = parse_auction(auction_data)
    assert not issues, issues
    bids = []
    for d in bid_data:
        bid, issues = parse_bid(d, auction)
        assert not issues, issues
        bids.append((winner.Entry(bid.bidder, bid_hash(d), d), bid))
    orders = []
    for d in order_data:
        order, issues = parse_order(d, auction)
        assert not issues, issues
        orders.append((exchange.OrderEntry(order.buyer, bid_hash(d), d), order))
    return auction, bids, orders


def brute_force(auction, bids, orders):
    """The largest surplus by trying every way: each order undone, or each of its stages at one supplier.
    Prices come from less.best_price, a way of its own next to the programme of the solver."""
    by = {e.bidder: b for e, b in bids}
    flat = [o for _, bo in orders for o in bo.orders]
    choices = []
    for o in flat:
        stages = auction.workflow(o.workflow).stages
        ways = [None] + [dict(zip(stages, c)) for c in itertools.product(*[[b for b in sorted(by) if by[b].offer(s)] for s in stages])]
        choices.append(ways)
    best = None
    for combo in itertools.product(*choices):
        q: dict = {}
        surplus, ok = 0, True
        for o, way in zip(flat, combo):
            if way is None:
                continue
            rate = Fraction(1)
            for s, b in way.items():
                q.setdefault(b, {})
                q[b][s] = q[b].get(s, 0) + 1
                rate *= Fraction(by[b].offer(s).attribute("success-ppm"), PPM)
            if o.min_success is not None and rate < Fraction(o.min_success, PPM):
                ok = False
            surplus += o.value - waiting_cost(o, exchange.order_millis(o, way, by))
        for b, x in q.items():
            if any(n > by[b].offer(i).max for i, n in x.items()) or any(sum(n for i, n in x.items() if i in c.items) > c.max for c in by[b].capacity):
                ok = False
        if not ok:
            continue
        surplus -= sum(best_price(by[b], x)[0] for b, x in q.items())
        best = surplus if best is None else max(best, surplus)
    return best


class ClearingTest(unittest.TestCase):
    def clear(self, auction_data=AUCTION, bid_data=BIDS, order_data=ORDERS):
        auction, bids, orders = load(auction_data, bid_data, order_data)
        award = exchange.clear(auction, bids, orders, "r", "o")
        return auction, bids, orders, award

    def test_example_by_hand(self):
        auction, bids, orders, award = self.clear()
        self.assertEqual(exchange.check_clearing(auction, bids, orders, "r", "o", award, "award"), [])
        rows = {(r["buyer"], r["order"]): r for r in award["orders"]}
        # gross repairs in 30000 ms at 990000: until accepted 30304; klein reports in 30000 ms at 980000: 30613
        self.assertEqual(rows[("kunde-a", "a")]["millis"], 30304 + 30613)
        self.assertEqual(rows[("kunde-a", "a")]["waiting"], 61 * 2)        # 61 started seconds at 2
        self.assertEqual(rows[("kunde-b", "eilig")]["waiting"], 61 * 20)
        self.assertFalse(rows[("kunde-b", "zu-billig")]["accepted"])        # worth 5, a report costs 10 even with the discount
        pay = {w["bidder"]: w["payment"] for w in award["winners"]}
        self.assertEqual(pay, {"gross": 2 * 400, "klein": 4 * 15 + 40 - 5 * 5})  # five units, 5 off each from four on
        self.assertEqual(award["surplus"], (2500 + 400 + 5000 + 60) - 875 - (122 + 1220))

    def test_example_against_trying_every_way(self):
        auction, bids, orders, award = self.clear()
        self.assertEqual(award["surplus"], brute_force(auction, bids, orders))

    def test_random_rounds_against_trying_every_way(self):
        rng = random.Random(7)
        for case in range(25):
            bid_data = copy.deepcopy(BIDS)
            for d in bid_data:
                for offer in d["items"].values():
                    offer["price"] = rng.randint(5, 500)
                    offer["attributes"] = {"millis": rng.randint(5, 120) * 1000, "success-ppm": rng.randint(600, 1000) * 1000}
            bid_data[0]["capacity"][0]["max"] = rng.randint(1, 3)
            bid_data[1]["rules"][0]["then"]["perUnit"] = rng.randint(1, 4)
            orders = []
            for k in range(rng.randint(2, 4)):
                o = {"id": f"o{k}", "workflow": rng.choice(["reparatur-bericht", "nur-bericht"]), "value": rng.randint(1, 1500)}
                kind = rng.randint(0, 2)
                if kind == 0:
                    o["waiting"] = {"per": rng.choice([1000, 7000]), "amount": rng.randint(1, 30)}
                elif kind == 1:
                    o["deadline"] = {"max": rng.randint(20, 150) * 1000, "lateCost": rng.randint(1, 400)}
                if rng.random() < 0.4:
                    o["minSuccess"] = rng.randint(500, 990) * 1000
                if rng.random() < 0.5:
                    o["untilAccepted"] = True
                orders.append(o)
            order_data = [{"auction": AUCTION["id"], "buyer": "kunde-a", "orders": orders}]
            with self.subTest(case=case):
                auction, bids, parsed, award = self.clear(AUCTION, bid_data, order_data)
                self.assertEqual(award["status"], "optimal")
                self.assertEqual(exchange.check_clearing(auction, bids, parsed, "r", "o", award, "award"), [])
                self.assertEqual(award["surplus"], brute_force(auction, bids, parsed))

    def test_long_times_against_trying_every_way(self):
        # runs of hours, waiting by the minute, discounts within an item: with the time rows in milliseconds the
        # solver called clearings optimal that were not (trial 29); the rows are in steps since
        rng = random.Random(29)
        for case in range(30):
            bid_data = copy.deepcopy(BIDS)
            for d in bid_data:
                for item, offer in d["items"].items():
                    offer["price"] = rng.randint(20, 4000)
                    offer["attributes"] = {"millis": rng.randint(400, 46000) * 1000, "success-ppm": rng.randint(130, 970) * 1000}
            bid_data[0]["capacity"][0]["max"] = rng.randint(1, 3)
            for d in bid_data:
                d["rules"] = [{"id": f"menge-{i}", "if": [{"type": "MinQuantity", "items": [i], "atLeast": rng.randint(2, 3)}],
                               "then": {"type": "TotalQuantityDiscount", "items": [i], "perUnit": d["items"][i]["price"] * rng.randint(5, 30) // 100 + 1}}
                              for i in ("reparatur", "bericht")]
            orders = []
            for k in range(rng.randint(4, 6)):
                o = {"id": f"o{k}", "workflow": rng.choice(["reparatur-bericht", "nur-bericht"]), "value": rng.randint(100, 20000), "untilAccepted": True}
                if rng.random() < 0.7:
                    o["waiting"] = {"per": 60000, "amount": rng.choice([1, 3, 10, 30, 100])}
                else:
                    o["deadline"] = {"max": rng.randint(600, 90000) * 1000, "lateCost": rng.randint(1, 5000)}
                orders.append(o)
            order_data = [{"auction": AUCTION["id"], "buyer": "kunde-a", "orders": orders}]
            with self.subTest(case=case):
                auction, bids, parsed, award = self.clear(AUCTION, bid_data, order_data)
                self.assertEqual(award["status"], "optimal")
                self.assertEqual(exchange.check_clearing(auction, bids, parsed, "r", "o", award, "award"), [])
                self.assertEqual(award["surplus"], brute_force(auction, bids, parsed))

    def test_orders_worth_a_lot_are_the_procurement_auction(self):
        # every order must be done and nobody minds when: the payments are those of the auction with that demand
        orders = [{"id": f"o{k}", "workflow": "reparatur-bericht", "value": 10**7} for k in range(5)]
        auction, bids, parsed, award = self.clear(order_data=[{"auction": AUCTION["id"], "buyer": "kunde-a", "orders": orders}])
        plain = copy.deepcopy(AUCTION)
        del plain["workflows"]
        for item in plain["items"]:
            item["quantity"] = 5
        plain["requirements"] = [{"id": "zeit", "attribute": "millis", "combine": "sum", "max": 10**9, "items": ["reparatur", "bericht"]},
                                 {"id": "quote", "attribute": "success-ppm", "combine": "product", "min": 1, "items": ["reparatur", "bericht"]}]
        bid_data = copy.deepcopy(BIDS)
        for d in bid_data:
            for offer in d["items"].values():
                offer["max"] = 5
            for c in d.get("capacity", []):
                c["max"] = 2
        p_auction, p_bids, _ = load(plain, bid_data, [])
        procurement = winner.solve(p_auction, p_bids, "r")
        self.assertEqual((procurement["status"], award["total"]), ("optimal", procurement["total"]))
        self.assertTrue(all(r["accepted"] for r in award["orders"]))

    def test_no_orders_nothing_awarded(self):
        auction, bids, _, _ = self.clear()
        award = exchange.clear(auction, bids, [], "r", "o")
        self.assertEqual((award["winners"], award["surplus"], award["status"]), ([], 0, "optimal"))

    def test_check_refuses_what_does_not_add_up(self):
        auction, bids, orders, award = self.clear()

        def codes(change):
            a = copy.deepcopy(award)
            change(a)
            return sorted({i.code for i in exchange.check_clearing(auction, bids, orders, "r", "o", a, "award")})

        row = lambda a, name: next(r for r in a["orders"] if r["order"] == name)  # noqa: E731
        self.assertEqual(codes(lambda a: None), [])
        self.assertEqual(codes(lambda a: row(a, "a").update(waiting=0)), ["WrongTotal"])
        self.assertEqual(codes(lambda a: row(a, "a").update(millis=1)), ["WrongTotal"])
        self.assertEqual(codes(lambda a: a.update(surplus=a["surplus"] + 1)), ["WrongTotal"])
        self.assertEqual(codes(lambda a: a["winners"][0].update(payment=1)), ["WrongTotal"])
        self.assertEqual(codes(lambda a: row(a, "billig")["stages"].update(reparatur="gross")), ["WrongTotal"])  # quantities no longer match
        self.assertEqual(codes(lambda a: a["orders"].pop()), ["InvalidAward"])
        self.assertEqual(codes(lambda a: row(a, "zu-billig").update(value=5)), ["InvalidAward"])
        self.assertEqual(codes(lambda a: a.update(status="time-limit")), ["NotSolved"])
        self.assertEqual(codes(lambda a: a.update(ordersRound="x")), ["AwardMismatch"])

        def low_rate(a):  # a's repair to klein: 0.8 x 0.98 is below the 0.95 the order asks for
            row(a, "a")["stages"]["reparatur"] = "klein"
        self.assertIn("RequirementNotMet", codes(low_rate))

        def over_capacity(a):  # a third unit for gross, whose capacity is 2
            row(a, "billig")["stages"]["reparatur"] = "gross"
            row(a, "billig")["millis"] = 30304 + 30613
            a["winners"][0].update(quantities={"reparatur": 3}, payment=1200)
            a["winners"][1].update(quantities={"bericht": 4}, payment=4 * 15 - 4 * 5)
        self.assertIn("CapacityExceeded", codes(over_capacity))


class ExchangeCommandsTest(unittest.TestCase):
    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        return main(list(args), out, err), out.getvalue()

    def test_close_clear_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            a = str(EX / "auction.json")
            self.assertEqual(self.cli("close", a, str(EX / "bids"), str(t / "round.json"))[0], 0)
            code, out = self.cli("close-orders", a, str(EX / "orders"), str(t / "orders.json"))
            self.assertEqual((code, "ok closed 2 buyers, 0 rejected" in out), (0, True))
            code, out = self.cli("clear", a, str(t / "round.json"), str(t / "orders.json"), str(t / "clearing.json"))
            self.assertEqual((code, out.startswith("ok cleared 4 of 5 orders, surplus 57.43 USD")), (0, True))
            self.assertEqual(self.cli("check-clearing", a, str(t / "round.json"), str(t / "orders.json"), str(t / "clearing.json"))[0], 0)
            award = json.loads((t / "clearing.json").read_text())
            award["total"] -= 1
            (t / "clearing.json").write_text(json.dumps(award))
            code, out = self.cli("check-clearing", a, str(t / "round.json"), str(t / "orders.json"), str(t / "clearing.json"))
            self.assertEqual((code, "WrongTotal" in out), (1, True))

    def test_an_order_changed_after_confirmation_is_rejected_at_closing(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            for buyer in ("kunde-a", "kunde-b"):
                (t / buyer).mkdir()
                for name in ("order.json", "confirm.txt"):
                    (t / buyer / name).write_text((EX / "orders" / buyer / name).read_text())
            changed = json.loads((t / "kunde-b" / "order.json").read_text())
            changed["orders"][0]["value"] += 1
            (t / "kunde-b" / "order.json").write_text(json.dumps(changed))
            code, out = self.cli("close-orders", str(EX / "auction.json"), str(t), str(t / "out.json"))
            self.assertEqual(code, 0)
            self.assertIn("rejected kunde-b: confirm.txt does not match the order", out)
            self.assertEqual([o["buyer"] for o in json.loads((t / "out.json").read_text())["orders"]], ["kunde-a"])


class ExchangeAnnouncementTest(unittest.TestCase):
    def test_stages_state_time_and_rate_and_requirements_do_not_mix(self):
        auction, _ = parse_auction(AUCTION)
        bare = copy.deepcopy(BIDS[0])
        del bare["items"]["bericht"]["attributes"]
        self.assertEqual(sorted({i.code for i in parse_bid(bare, auction)[1]}), ["MissingAttribute"])
        both = copy.deepcopy(AUCTION)
        both["requirements"] = [{"id": "zeit", "attribute": "millis", "combine": "sum", "max": 5, "items": ["bericht"]}]
        self.assertEqual(sorted({i.code for i in parse_auction(both)[1]}), ["NotTogether"])


if __name__ == "__main__":
    unittest.main()
