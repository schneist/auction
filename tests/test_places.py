import copy
import itertools
import random
import sys
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from auction import exchange  # noqa: E402
from auction.less import best_price  # noqa: E402
from auction.model import PPM, parse_auction, parse_bid  # noqa: E402
from auction.order import waiting_cost  # noqa: E402
from tests.test_exchange import AUCTION, BIDS, load  # noqa: E402


def with_places(bid_data, places, bidder=0):
    data = copy.deepcopy(bid_data)
    data[bidder]["capacity"][0].update(max=12, places=places)
    return data


def earliest(jobs, queues, floors=None):
    """jobs: name -> (duration, name of the stage before it in its order or None); queues: lists of names in the
    order they run on one place; floors: name -> the time its place is free. Returns the earliest starts, or None if the order goes in a circle. Written anew
    here, next to exchange.left_shift."""
    ahead = {b: a for q in queues for a, b in zip(q, q[1:])}
    starts = {}

    def start(j, seen=()):
        if j in seen:
            raise RecursionError
        if j not in starts:
            waits = [x for x in (jobs[j][1], ahead.get(j)) if x is not None]
            starts[j] = max([start(x, seen + (j,)) + jobs[x][0] for x in waits] + [(floors or {}).get(j, 0)])
        return starts[j]
    try:
        for j in jobs:
            start(j)
    except RecursionError:
        return None
    return starts


def brute_force(auction, bids, orders):
    """The largest surplus by trying every way: each order undone or each stage at one supplier, and for the stages
    at a capacity with places every place and every order on it."""
    by = {e.bidder: b for e, b in bids}
    flat = [o for _, bo in orders for o in bo.orders]
    choices = []
    for o in flat:
        stages = auction.workflow(o.workflow).stages
        choices.append([None] + [dict(zip(stages, c)) for c in itertools.product(*[[b for b in sorted(by) if by[b].offer(s)] for s in stages])])
    best = None
    for combo in itertools.product(*choices):
        q: dict = {}
        jobs, at_place, ok = {}, {}, True
        for o, way in zip(flat, combo):
            if way is None:
                continue
            rate, before = Fraction(1), None
            for s in auction.workflow(o.workflow).stages:
                b = way[s]
                q.setdefault(b, {})
                q[b][s] = q[b].get(s, 0) + 1
                rate *= Fraction(by[b].offer(s).attribute("success-ppm"), PPM)
                jobs[(o.id, s)] = (exchange.stage_millis(o, by[b].offer(s)), before)
                before = (o.id, s)
                for c in by[b].capacity:
                    if c.places is not None and s in c.items:
                        at_place.setdefault((b, c.id, c.places, c.busy_until), []).append((o.id, s))
            if o.min_success is not None and rate < Fraction(o.min_success, PPM):
                ok = False
        for b, x in q.items():
            if any(n > by[b].offer(i).max for i, n in x.items()) or any(sum(n for i, n in x.items() if i in c.items) > c.max for c in by[b].capacity):
                ok = False
        if not ok:
            continue
        paid = sum(best_price(by[b], x)[0] for b, x in q.items())
        groups = sorted(at_place.items())
        ways = []
        for (_, _, places, _), names in groups:
            ways.append([(perm, label) for perm in itertools.permutations(names) for label in itertools.product(range(places), repeat=len(names))])
        for pick in itertools.product(*ways):
            queues = [[n for n, k in zip(perm, label) if k == place] for perm, label in pick for place in set(label)]
            floors = {n: busy[k] for ((_, _, _, busy), _), (perm, label) in zip(groups, pick) if busy for n, k in zip(perm, label)}
            starts = earliest(jobs, queues, floors)
            if starts is None:
                continue
            surplus = -paid
            for o, way in zip(flat, combo):
                if way is not None:
                    last = auction.workflow(o.workflow).stages[-1]
                    surplus += o.value - waiting_cost(o, starts[(o.id, last)] + jobs[(o.id, last)][0])
            best = surplus if best is None else max(best, surplus)
    return best


def brute_force_many(auction, bids, orders):
    """brute_force for several buyers: the orders get ids that differ."""
    from dataclasses import replace
    flat = [replace(o, id=f"{e.buyer}/{o.id}") for e, bo in orders for o in bo.orders]
    return brute_force(auction, bids, [(None, type("B", (), {"orders": flat}))])


def clear(bid_data, order_data):
    auction, bids, orders = load(AUCTION, bid_data, order_data)
    return auction, bids, orders, exchange.clear(auction, bids, orders, "r", "o")


def one_buyer(orders):
    return [{"auction": AUCTION["id"], "buyer": "kunde-a", "orders": orders}]


class PlacesTest(unittest.TestCase):
    def test_two_orders_on_one_place_by_hand(self):
        # only gross, one place: a repair takes 30 s, a report 12 s (not until accepted). Two orders of repair and
        # report, waiting 1 a second for x and 5 a second for y: y first. y ends at 42, x repairs from 30 on at the
        # earliest, but the place is busy until 42 with y's report or x goes between: y repair 0-30, y report
        # 30-42, x repair 42-72, x report 72-84 costs 5*42 + 84 = 294; x repair between (30-60), y report 60-72,
        # x report 72-84 costs 5*72 + 84 = 444. So 294.
        bid = with_places(BIDS, 1)[:1]
        orders = [{"id": "x", "workflow": "reparatur-bericht", "value": 5000, "waiting": {"per": 1000, "amount": 1}},
                  {"id": "y", "workflow": "reparatur-bericht", "value": 5000, "waiting": {"per": 1000, "amount": 5}}]
        auction, bids, parsed, award = clear(bid, one_buyer(orders))
        self.assertEqual(award["status"], "optimal")
        self.assertEqual(exchange.check_clearing(auction, bids, parsed, "r", "o", award, "award"), [])
        rows = {r["order"]: r for r in award["orders"]}
        self.assertEqual((rows["y"]["starts"], rows["y"]["millis"]), ({"reparatur": 0, "bericht": 30000}, 42000))
        self.assertEqual((rows["x"]["starts"], rows["x"]["millis"]), ({"reparatur": 42000, "bericht": 72000}, 84000))
        self.assertEqual(award["waiting"], 294)
        self.assertEqual(award["surplus"], 10000 - 2 * (400 + 120) - 294)
        # with two places both run side by side: 42 s each
        auction, bids, parsed, award = clear(with_places(BIDS, 2)[:1], one_buyer(orders))
        self.assertEqual([r["millis"] for r in award["orders"]], [42000, 42000])
        self.assertEqual(exchange.check_clearing(auction, bids, parsed, "r", "o", award, "award"), [])

    def test_without_places_nothing_changes(self):
        orders = [{"id": "x", "workflow": "reparatur-bericht", "value": 5000, "waiting": {"per": 1000, "amount": 1}}]
        _, _, _, award = clear(BIDS, one_buyer(orders))
        self.assertEqual(set(award["orders"][0]), {"buyer", "order", "hash", "accepted", "stages", "millis", "waiting", "value"})

    def test_random_rounds_against_trying_every_way(self):
        rng = random.Random(6)
        waited = 0
        for case in range(40):
            bid_data = with_places(BIDS, rng.randint(1, 2))
            for d in bid_data:
                for offer in d["items"].values():
                    offer["price"] = rng.randint(5, 500)
                    offer["attributes"] = {"millis": rng.randint(5, 120) * 1000, "success-ppm": rng.randint(600, 1000) * 1000}
            bid_data[1]["rules"][0]["then"]["perUnit"] = rng.randint(1, 4)
            if rng.random() < 0.3:                      # long runs as in trial 29
                for d in bid_data:
                    for offer in d["items"].values():
                        offer["attributes"]["millis"] *= 700
            orders = []
            for k, workflow in enumerate(rng.choice([("reparatur-bericht", "reparatur-bericht"), ("reparatur-bericht", "nur-bericht", "nur-bericht"),
                                                     ("nur-bericht", "nur-bericht", "nur-bericht"), ("reparatur-bericht", "nur-bericht")])):   # at most four stages
                o = {"id": f"o{k}", "workflow": workflow, "value": rng.randint(200, 3000)}
                kind = rng.randint(0, 3)
                if kind <= 1:
                    o["waiting"] = {"per": rng.choice([1000, 7000, 60000]), "amount": rng.randint(1, 30)}
                elif kind == 2:
                    o["deadline"] = {"max": rng.randint(20, 250) * 1000, "lateCost": rng.randint(1, 400)}
                if rng.random() < 0.5:
                    o["untilAccepted"] = True
                orders.append(o)
            with self.subTest(case=case):
                auction, bids, parsed, award = clear(bid_data, one_buyer(orders))
                self.assertEqual(award["status"], "optimal")
                self.assertEqual(exchange.check_clearing(auction, bids, parsed, "r", "o", award, "award"), [])
                self.assertEqual(award["surplus"], brute_force(auction, bids, parsed))
                by = {e.bidder: b for e, b in bids}
                o_by = {o.id: o for o in parsed[0][1].orders}
                waited += any(r["accepted"] and r["millis"] > exchange.order_millis(o_by[r["order"]], r["stages"], by) for r in award["orders"])
        self.assertGreater(waited, 5)                   # the place makes somebody wait in some of these rounds

    def test_check_refuses_overlap_and_wrong_order(self):
        bid = with_places(BIDS, 1)[:1]
        orders = [{"id": "x", "workflow": "reparatur-bericht", "value": 5000, "waiting": {"per": 1000, "amount": 1}},
                  {"id": "y", "workflow": "reparatur-bericht", "value": 5000, "waiting": {"per": 1000, "amount": 5}}]
        auction, bids, parsed, award = clear(bid, one_buyer(orders))

        def codes(change):
            a = copy.deepcopy(award)
            change({r["order"]: r for r in a["orders"]})
            exchange._totals(a)
            return [i.code for i in exchange.check_clearing(auction, bids, parsed, "r", "o", a, "award")]

        def overlap(rows):          # x pretends to run next to y
            rows["x"].update(starts={"reparatur": 0, "bericht": 30000}, millis=42000, waiting=42)
        self.assertEqual(codes(overlap), ["CapacityExceeded", "CapacityExceeded"])

        def early(rows):            # the report before the repair has ended
            rows["x"].update(starts={"reparatur": 42000, "bericht": 60000}, millis=72000, waiting=72)
        self.assertIn("RuleViolated", codes(early))
        self.assertIn("InvalidAward", codes(lambda rows: rows["x"].update(places={"reparatur": 1, "bericht": 0})))
        self.assertIn("InvalidAward", codes(lambda rows: rows["x"].pop("starts")))
        self.assertIn("WrongTotal", codes(lambda rows: rows["x"].update(millis=83000, waiting=83)))

    def test_places_are_checked_in_the_bid(self):
        auction, _ = parse_auction(AUCTION)
        bid = with_places(BIDS, 1)[0]
        self.assertEqual(parse_bid(bid, auction)[1], [])
        bid["capacity"][0]["places"] = 0
        self.assertEqual([i.code for i in parse_bid(bid, auction)[1]], ["OutOfRange"])
        bid["capacity"][0]["places"] = 1
        bid["capacity"].append({"id": "noch", "items": ["bericht"], "max": 3, "places": 1})
        self.assertEqual([i.code for i in parse_bid(bid, auction)[1]], ["TwoPlaces"])
        auction2, issues = parse_auction({k: v for k, v in AUCTION.items() if k != "workflows"})
        self.assertEqual(issues, [])
        bid = with_places(BIDS, 1)[0]
        for offer in bid["items"].values():
            del offer["attributes"]
        self.assertEqual([i.code for i in parse_bid(bid, auction2)[1]], ["NoWorkflows"])

    def test_a_busy_place_by_hand(self):
        # as test_two_orders_on_one_place_by_hand, but the place is busy for 10 s: y repair 10-40, report 40-52,
        # x repair 52-82, report 82-94: waiting 5*52 + 94 = 354
        bid = with_places(BIDS, 1)[:1]
        bid[0]["capacity"][0]["busyUntil"] = [10000]
        orders = [{"id": "x", "workflow": "reparatur-bericht", "value": 5000, "waiting": {"per": 1000, "amount": 1}},
                  {"id": "y", "workflow": "reparatur-bericht", "value": 5000, "waiting": {"per": 1000, "amount": 5}}]
        auction, bids, parsed, award = clear(bid, one_buyer(orders))
        self.assertEqual(award["status"], "optimal")
        self.assertEqual(exchange.check_clearing(auction, bids, parsed, "r", "o", award, "award"), [])
        rows = {r["order"]: r for r in award["orders"]}
        self.assertEqual(rows["y"]["starts"], {"reparatur": 10000, "bericht": 40000})
        self.assertEqual(rows["x"]["starts"], {"reparatur": 52000, "bericht": 82000})
        self.assertEqual(award["waiting"], 354)
        # what the place is busy with 60 s later: until 94 s, so 34 s more; 100 s later it is free
        self.assertEqual(exchange.busy_after(auction, bids, parsed, award, 60000), {"gross": {"plaetze": [34000]}})
        self.assertEqual(exchange.busy_after(auction, bids, parsed, award, 100000), {"gross": {"plaetze": [0]}})
        # the check refuses a start while the place is busy
        a = copy.deepcopy(award)
        r = {r["order"]: r for r in a["orders"]}
        r["y"].update(starts={"reparatur": 0, "bericht": 30000}, millis=42000, waiting=210)
        exchange._totals(a)
        self.assertIn("CapacityExceeded", [i.code for i in exchange.check_clearing(auction, bids, parsed, "r", "o", a, "award")])
        # two places, one busy for 100 s, one free: both orders run on the free one or wait, by hand 294 as with one place
        bid = with_places(BIDS, 2)[:1]
        bid[0]["capacity"][0]["busyUntil"] = [100000, 0]
        auction, bids, parsed, award = clear(bid, one_buyer(orders))
        self.assertEqual(exchange.check_clearing(auction, bids, parsed, "r", "o", award, "award"), [])
        self.assertEqual(award["waiting"], 294)
        self.assertEqual({k for r in award["orders"] for k in r["places"].values()}, {1})

    def test_busy_places_against_trying_every_way(self):
        rng = random.Random(7)
        late = 0
        for case in range(40):
            places = rng.randint(1, 2)
            bid_data = with_places(BIDS, places)
            for d in bid_data:
                for offer in d["items"].values():
                    offer["price"] = rng.randint(5, 500)
                    offer["attributes"] = {"millis": rng.randint(5, 120) * 1000, "success-ppm": rng.randint(600, 1000) * 1000}
            bid_data[1]["rules"][0]["then"]["perUnit"] = rng.randint(1, 4)
            bid_data[0]["capacity"][0]["busyUntil"] = [rng.choice([0, rng.randint(1, 150) * 1000]) for _ in range(places)]
            orders = []
            for k, workflow in enumerate(rng.choice([("reparatur-bericht", "reparatur-bericht"), ("reparatur-bericht", "nur-bericht", "nur-bericht"),
                                                     ("nur-bericht", "nur-bericht", "nur-bericht"), ("reparatur-bericht", "nur-bericht")])):
                o = {"id": f"o{k}", "workflow": workflow, "value": rng.randint(200, 3000)}
                kind = rng.randint(0, 2)
                if kind <= 1:
                    o["waiting"] = {"per": rng.choice([1000, 7000, 60000]), "amount": rng.randint(1, 30)}
                else:
                    o["deadline"] = {"max": rng.randint(20, 250) * 1000, "lateCost": rng.randint(1, 400)}
                orders.append(o)
            with self.subTest(case=case):
                auction, bids, parsed, award = clear(bid_data, one_buyer(orders))
                self.assertEqual(award["status"], "optimal")
                self.assertEqual(exchange.check_clearing(auction, bids, parsed, "r", "o", award, "award"), [])
                self.assertEqual(award["surplus"], brute_force(auction, bids, parsed))
                busy = bid_data[0]["capacity"][0]["busyUntil"]
                late += any(r["accepted"] and any(r["starts"][s] >= busy[k] > 0 for s, k in r["places"].items()) for r in award["orders"])
        self.assertGreater(late, 5)                     # in some rounds a stage runs on a place after its earlier work

    def test_busy_until_is_checked_in_the_bid(self):
        auction, _ = parse_auction(AUCTION)

        def codes(change):
            bid = with_places(BIDS, 2)[0]
            change(bid["capacity"][0])
            return [i.code for i in parse_bid(bid, auction)[1]]
        self.assertEqual(codes(lambda c: c.update(busyUntil=[0, 5000])), [])
        self.assertEqual(codes(lambda c: c.update(busyUntil=[5000])), ["InvalidValue"])
        self.assertEqual(codes(lambda c: c.update(busyUntil=[0, -1])), ["OutOfRange"])
        self.assertEqual(codes(lambda c: c.update(busyUntil=[0, 1.5])), ["WrongType"])
        self.assertEqual(codes(lambda c: (c.pop("places"), c.update(busyUntil=[0, 0]))), ["NoPlaces"])


    def test_a_clearing_the_solver_got_wrong_alone(self):
        # trial 34: with presolve and a feasibility tolerance of 1e-9 the solver called 14099 optimal here (one step
        # of waiting too many). With places the tolerance is 1e-7 now and the clearing is solved a second way.
        # 14100 is also what trying every way gives.
        import json
        d = json.loads((ROOT / "tests" / "data_presolve_case.json").read_text())
        auction, bids, orders = load(d["auction"], d["bids"], d["orders"])
        award = exchange.clear(auction, bids, orders, "r", "o")
        self.assertEqual((award["status"], award["surplus"]), ("optimal", 14100))
        self.assertEqual((award["solver"]["runs"], award["solver"]["agree"]), (2, 2))
        self.assertEqual(exchange.check_clearing(auction, bids, orders, "r", "o", award, "award"), [])
        self.assertEqual(brute_force_many(auction, bids, orders), 14100)


if __name__ == "__main__":
    unittest.main()
