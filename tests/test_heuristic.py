"""The greedy start (auction/heuristic.py): a valid cover, and a start never changes the optimum."""
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from auction.canonical import bid_hash  # noqa: E402
from auction.heuristic import INF, _charge_and_prices, _item_cost, _split, greedy_start  # noqa: E402
from auction import winner  # noqa: E402
from test_tight import make_auction, random_bid, HAVE_HIGHS  # noqa: E402


@unittest.skipUnless(HAVE_HIGHS, "highspy not installed")
class GreedyStartTest(unittest.TestCase):
    def test_cover_and_same_optimum(self):
        rng = random.Random(7)
        started = 0
        for case in range(120):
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
            start = greedy_start(a, [(e.bidder, b) for e, b in bids])
            if start is None:
                continue
            offers = {e.bidder: dict(b.offers) for e, b in bids}
            for it in a.items:
                self.assertEqual(sum(q.get(it.id, 0) for q in start.values()), it.quantity, case)
            for bidder, q in start.items():
                for item, n in q.items():
                    self.assertLessEqual(n, offers[bidder][item].max, case)
            plain = winner.solve(a, bids, "r")
            info = {}
            with_start = winner.solve(a, bids, "r", start_quantities=start, info=info)
            self.assertEqual(plain["status"], with_start["status"], case)
            if plain["status"] == "optimal":
                self.assertEqual(plain["total"], with_start["total"], case)
                self.assertEqual(winner.check_award(a, bids, "r", with_start, "award.json"), [], case)
                started += info.get("start") == "optimal"
        self.assertGreater(started, 40)


def reference_start(auction, bids):
    """The plain drop/add search, every set priced from scratch (the first version, kept as reference
    for the faster prefix/suffix one)."""
    names = [b for b, _ in bids]
    charge, price = _charge_and_prices(auction, bids)

    def total(open_):
        cost = sum(charge[b] for b in open_)
        for it in auction.items:
            cost += _item_cost([price[(b, it.id)] for b in names if b in open_], it.quantity)
        return cost

    open_ = set(names)
    best = total(open_)
    if best == INF:
        return None
    improved = True
    while improved:
        improved = False
        for move in ("drop", "add"):
            candidates = sorted(open_) if move == "drop" else [b for b in names if b not in open_]
            scored = [(total(t), b) for b in candidates
                      for t in [open_ - {b} if move == "drop" else open_ | {b}] if t]
            if scored:
                cost, b = min(scored)
                if cost < best - 0.5:
                    best, open_, improved = cost, (open_ - {b} if move == "drop" else open_ | {b}), True
                    break
    out = {}
    for it in auction.items:
        for b, q in _split([(b, price[(b, it.id)]) for b in names if b in open_], it.quantity).items():
            out.setdefault(b, {})[it.id] = q
    return out


class SameAsReferenceTest(unittest.TestCase):
    def test_same_start_as_plain_search(self):
        rng = random.Random(11)
        compared = 0
        for case in range(150):
            quantity = rng.randint(5, 25)
            a = make_auction(rng.randint(2, 4), quantity)
            bids = []
            for s in range(rng.randint(2, 7)):
                got = random_bid(rng, a, f"b{s}", len(a.items), quantity)
                if got is not None:
                    bids.append((f"b{s}", got[1]))
            if not bids:
                continue
            self.assertEqual(greedy_start(a, bids), reference_start(a, bids), case)
            compared += 1
        self.assertGreater(compared, 100)

    def test_same_start_on_pilot_rounds(self):
        """Small pilot rounds with a per-supplier overhead (variant B), where dropping and adding
        suppliers matters."""
        from pilot import run_multi
        moved = 0
        for seed in range(1, 9):
            for n_sup, n_items in ((4, 3), (6, 4), (8, 5)):
                for policy in ("total", "incremental"):
                    a, bids, _, _ = run_multi.instance(seed, n_sup, n_items, policy, "B", 5, 5000.0)
                    named = [(e.bidder, b) for e, b in bids]
                    got = greedy_start(a, named)
                    self.assertEqual(got, reference_start(a, named), (seed, n_sup, n_items, policy))
                    moved += len(got) < n_sup
        self.assertGreater(moved, 10)


if __name__ == "__main__":
    unittest.main()
