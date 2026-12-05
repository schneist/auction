"""The tighter formulation (winner._tighten): same integer solutions, exact item prices."""
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from auction.canonical import bid_hash  # noqa: E402
from auction.less import best_price  # noqa: E402
from auction.model import parse_auction, parse_bid  # noqa: E402
from auction import winner  # noqa: E402

try:
    import highspy  # noqa: F401
    HAVE_HIGHS = True
except ImportError:
    HAVE_HIGHS = False


def make_auction(n_items, quantity):
    a, issues = parse_auction({"id": "t", "title": "tight", "currency": "EUR", "minorUnits": 2,
                               "items": [{"id": f"i{k}", "name": f"Item {k}", "unit": "u", "quantity": quantity}
                                         for k in range(n_items)],
                               "rules": {"maxRules": 16, "maxConditions": 4}})
    assert not issues, issues
    return a


def random_bid(rng, a, bidder, n_items, cap):
    """Mostly single-item rules (the ones the tightening covers), some across items, some exclusive."""
    names = [f"i{k}" for k in range(n_items)]
    offers = {i: {"price": rng.randint(200, 900), "max": rng.randint(max(1, cap // 2), cap)} for i in names}
    rules = []
    for r in range(rng.randint(1, 8)):
        sub = [rng.choice(names)] if rng.random() < 0.75 else sorted(rng.sample(names, 2))
        top = sum(offers[i]["max"] for i in sub)
        conds = [{"type": "MinQuantity", "items": sub, "atLeast": rng.randint(1, top)}
                 for _ in range(rng.randint(1, 2))]
        kind = rng.choice(["TotalQuantityDiscount", "IncrementalDiscount", "Markup", "LumpSumDiscount", "LumpSumMarkup"])
        if kind == "TotalQuantityDiscount":
            then = {"type": kind, "items": sub, "perUnit": rng.randint(1, 30)}
        elif kind == "IncrementalDiscount":
            then = {"type": kind, "items": sub, "perUnit": rng.randint(1, 30), "above": rng.randint(0, top)}
        elif kind == "Markup":
            then = {"type": kind, "items": sub, "perUnit": rng.randint(1, 60), "above": rng.randint(0, top)}
        else:
            then = {"type": kind, "amount": rng.randint(1, 3000)}
        rules.append({"id": f"r{r}", "if": conds, "then": then})
    discounts = [r["id"] for r in rules if r["then"]["type"] in ("TotalQuantityDiscount", "IncrementalDiscount", "LumpSumDiscount")]
    exclusive = [discounts[:2]] if len(discounts) >= 2 and rng.random() < 0.3 else []
    data = {"auction": "t", "bidder": bidder, "items": offers, "rules": rules, "exclusive": exclusive}
    b, issues = parse_bid(data, a)
    if issues:
        return None
    return data, b


class SegmentsTest(unittest.TestCase):
    def test_pieces_equal_the_best_price_of_the_local_rules(self):
        rng = random.Random(20261205)
        checked = 0
        for case in range(300):
            a = make_auction(2, 30)
            got = random_bid(rng, a, "b", 2, 30)
            if got is None:
                continue
            _, b = got
            for item, o in b.offers:
                pieces = winner.item_segments(b, item)
                if pieces is None:
                    continue
                local = winner._local_rules(b, item)
                sub = b.__class__(**{**b.__dict__, "rules": local, "exclusive": ()})
                covered = []
                for lo, hi, a0, slope in pieces:
                    for q in range(lo, hi + 1):
                        self.assertEqual(a0 + slope * q, best_price(sub, {item: q})[0], (case, item, q))
                        covered.append(q)
                self.assertEqual(covered, list(range(1, o.max + 1)))
                checked += 1
        self.assertGreater(checked, 200)


@unittest.skipUnless(HAVE_HIGHS, "highspy not installed")
class SameOptimumTest(unittest.TestCase):
    def test_tight_and_basic_formulation_agree(self):
        rng = random.Random(4)
        solved = 0
        for case in range(150):
            quantity = rng.randint(5, 25)
            a = make_auction(3, quantity)
            bids = []
            for s in range(rng.randint(2, 4)):
                got = random_bid(rng, a, f"b{s}", 3, quantity)
                if got is not None:
                    data, b = got
                    bids.append((winner.Entry(f"b{s}", bid_hash(data), data), b))
            if not bids:
                continue
            tight = winner.solve(a, bids, "r", tight=True)
            basic = winner.solve(a, bids, "r", tight=False)
            self.assertEqual(tight["status"], basic["status"], case)
            if tight["status"] == "optimal":
                self.assertEqual(tight["total"], basic["total"], case)
                self.assertEqual(winner.check_award(a, bids, "r", tight, "award.json"), [], case)
                solved += 1
        self.assertGreater(solved, 60)


if __name__ == "__main__":
    unittest.main()


def lp_bound(a, bids, tight):
    """Optimum of the LP relaxation of the winner determination model."""
    import highspy
    m = winner._Model()
    xs = {}
    for e, b in bids:
        xs[e.bidder] = winner._build_bidder(m, b, tight)[0]
    for item in a.items:
        m.row({xs[b][item.id]: 1.0 for b in xs if item.id in xs[b]}, lo=item.quantity)
    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    for j in range(len(m.lb)):
        h.addVar(m.lb[j], m.ub[j])
        h.changeColCost(j, m.cost[j])
    for lo, hi, terms in m.rows:
        idx = list(terms)
        h.addRow(lo, hi, len(idx), idx, [terms[i] for i in idx])
    h.run()
    return h.getInfo().objective_function_value


@unittest.skipUnless(HAVE_HIGHS, "highspy not installed")
class BoundTest(unittest.TestCase):
    def test_interval_bids_get_the_exact_lp_bound(self):
        """Pilot bids (variant B: fixed cost as lump-sum markup, 5 intervals), one item, three suppliers:
        the tight LP reaches the integer optimum, the big-M LP stays far below it."""
        from auction.model import Auction, Item, Rules
        from pilot import multi
        for policy in ("total", "incremental"):
            a = Auction("multi", "P", "USD", 2, (Item("i00", "Item", "units", multi.W),), Rules(10_000, 1))
            bids = []
            for k, s in enumerate(multi.suppliers(1, 1, 3, 5000.0)):
                data = multi.bid(s, f"s{k}", policy, 5, "B")
                b, issues = parse_bid(data, a)
                self.assertEqual(issues, [])
                bids.append((winner.Entry(data["bidder"], bid_hash(data), data), b))
            best = winner.solve(a, bids, "r")["total"]
            tight, basic = lp_bound(a, bids, True), lp_bound(a, bids, False)
            self.assertLess(basic, 0.5 * best, policy)
            self.assertGreater(tight, 0.999 * best, policy)
            self.assertLessEqual(tight, best + 1e-6, policy)
