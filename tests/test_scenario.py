import copy
import io
import itertools
import json
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from auction.cli import main  # noqa: E402
from auction.less import consistency_issues, forced_markups, payment, spend  # noqa: E402
from auction.scenario import parse_scenario  # noqa: E402
from auction import winner  # noqa: E402
import test_winner as tw  # noqa: E402

try:
    import highspy  # noqa: F401
    HAVE_HIGHS = True
except ImportError:
    HAVE_HIGHS = False

EX = ROOT / "examples" / "lanes"
ROUND = json.loads((EX / "round" / "round.json").read_text())


def options(bid, x):
    """Every allowed (payment, spend, quantity) for a supplier at x: each consistent choice of discounts."""
    markups = forced_markups(bid, x)
    discounts = [r.id for r in bid.rules if r.effect.is_discount]
    out = set()
    for k in range(len(discounts) + 1):
        for chosen in itertools.combinations(discounts, k):
            fired = markups | set(chosen)
            if not consistency_issues(bid, x, fired):
                out.add((payment(bid, x, fired), spend(bid, tuple(i for i, _ in bid.offers), x, fired)))
    return out


def brute_force(a, bids, sc):
    per = []
    for e, b in bids:
        items = [i for i, _ in b.offers]
        lim = sc.suppliers.get(e.bidder)
        rows = []
        for qs in itertools.product(*(range(b.offer(i).max + 1) for i in items)):
            x = {i: q for i, q in zip(items, qs) if q}
            q = sum(x.values())
            if lim:
                if lim.min_quantity is not None and q < lim.min_quantity:
                    continue
                if lim.max_quantity is not None and q > lim.max_quantity:
                    continue
                if any(not lo <= x.get(i, 0) <= hi for i, (lo, hi) in lim.items.items()):
                    continue
            for pay, sp in options(b, x):
                if lim and ((lim.min_spend is not None and sp < lim.min_spend) or (lim.max_spend is not None and sp > lim.max_spend)):
                    continue
                rows.append((x, pay))
        per.append(rows)
    best = None
    for combo in itertools.product(*per):
        if sc.max_winners is not None and sum(1 for x, _ in combo if x) > sc.max_winners:
            continue
        cov = {it.id: 0 for it in a.items}
        for x, _ in combo:
            for i, q in x.items():
                cov[i] += q
        if all(cov[it.id] >= it.quantity for it in a.items):
            total = sum(p for _, p in combo)
            best = total if best is None else min(best, total)
    return best


def random_scenario(rng, bids):
    sc = {}
    if rng.random() < 0.4:
        sc["maxWinners"] = rng.randint(1, max(1, len(bids)))
    sup = {}
    for e, b in bids:
        if rng.random() < 0.6:
            lim = {}
            cap = sum(o.max for _, o in b.offers)
            if rng.random() < 0.4:
                lim["minQuantity"] = rng.randint(0, cap)
            if rng.random() < 0.4:
                lim["maxQuantity"] = rng.randint(lim.get("minQuantity", 0), cap)
            if rng.random() < 0.4:
                lim["maxSpend"] = rng.randint(100, 1500)
            if rng.random() < 0.3:
                lim["minSpend"] = rng.randint(0, lim.get("maxSpend", 1500) // 2)
            if rng.random() < 0.3:
                i, o = rng.choice(list(b.offers))
                lo = rng.randint(0, o.max)
                lim["items"] = {i: {"min": lo, "max": rng.randint(lo, o.max)}}
            sup[e.bidder] = lim
    if sup:
        sc["suppliers"] = sup
    return sc


@unittest.skipUnless(HAVE_HIGHS, "highspy not installed")
class ScenarioSolveTest(unittest.TestCase):
    def test_matches_brute_force_on_random_rounds(self):
        rng = random.Random(20261203)
        seen = {"optimal": 0, "infeasible": 0}
        cases = 0
        while cases < 200:
            a, rd = tw.random_round(rng)
            bids = tw.bids_of(rd, a)
            if winner.solve(a, bids, "r")["status"] != "optimal":
                continue  # says nothing about scenarios
            cases += 1
            case = cases
            data = random_scenario(rng, bids)
            sc, issues = parse_scenario(data, {e.bidder: b for e, b in bids})
            self.assertEqual(issues, [], data)
            award = winner.solve(a, bids, "r", scenario_data=data)
            best = brute_force(a, bids, sc)
            seen[award["status"]] = seen.get(award["status"], 0) + 1
            if best is None:
                self.assertEqual(award["status"], "infeasible", (case, data))
            else:
                self.assertEqual((award["status"], award["total"]), ("optimal", best), (case, data, rd))
                self.assertEqual(winner.check_award(a, bids, "r", award, "award.json"), [], case)
        self.assertGreater(seen["optimal"], 100)
        self.assertGreater(seen["infeasible"], 20)
        print(f"\n  scenario rounds: {seen}", file=sys.stderr)

    def test_example_scenarios_by_hand(self):
        a = tw.auction()
        bids = tw.bids_of(ROUND, a)
        one = winner.solve(a, bids, "r", scenario_data={"maxWinners": 1})
        self.assertEqual((one["total"], [w["bidder"] for w in one["winners"]]), (3912000, ["acme"]))
        no_acme = winner.solve(a, bids, "r", scenario_data={"suppliers": {"acme": {"maxQuantity": 0}}})
        self.assertNotIn("acme", [w["bidder"] for w in no_acme["winners"]])
        self.assertEqual(winner.check_award(a, bids, "r", no_acme, "award.json"), [])

    def test_price_feedback_by_hand(self):
        a = tw.auction()
        bids = tw.bids_of(ROUND, a)
        r = winner.ask_price(a, bids, "r", "bora", {"muc-vie": 20})
        # bora 20 x 920 + carla 8,700 + 3,800 - 300 + acme 10 x 900 = 39,600; optimum 38,200
        self.assertEqual((r["totalWithWant"], r["ask"], r["theirPayment"]), (3960000, 140000, 1840000))
        r = winner.ask_price(a, bids, "r", "carla", {"vie-muc": 10, "sbg-lnz": 10})
        self.assertEqual(r["ask"], 0)  # carla wins exactly this already


class ScenarioCheckTest(unittest.TestCase):
    def setUp(self):
        self.a = tw.auction()
        self.bids = tw.bids_of(ROUND, self.a)
        self.award = json.loads((EX / "round" / "award.json").read_text())

    def check(self, scenario):
        aw = dict(copy.deepcopy(self.award), round="r", scenario=scenario)
        return tw.codes(winner.check_award(self.a, self.bids, "r", aw, "award.json"))

    def test_official_award_against_scenarios(self):
        self.assertEqual(self.check({"maxWinners": 2}), [])
        self.assertEqual(self.check({"maxWinners": 1}), ["ScenarioViolated"])
        self.assertEqual(self.check({"suppliers": {"acme": {"maxSpend": 2700000}}}), [])
        # acme's spend without the lump sum: 18,000 + 9,000 = 27,000
        self.assertEqual(self.check({"suppliers": {"acme": {"maxSpend": 2699999}}}), ["ScenarioViolated"])
        self.assertEqual(self.check({"suppliers": {"bora": {"minQuantity": 1}}}), ["ScenarioViolated"])
        self.assertEqual(self.check({"suppliers": {"carla": {"items": {"vie-muc": {"min": 0, "max": 9}}}}}), ["ScenarioViolated"])

    def test_scenario_is_checked_strictly(self):
        self.assertEqual(self.check({"suppliers": {"mallory": {}}}), ["UnknownBidder"])
        self.assertEqual(self.check({"maxWinner": 1}), ["UnknownField"])
        self.assertEqual(self.check({"suppliers": {"bora": {"items": {"sbg-lnz": {"min": 0, "max": 1}}}}}), ["UnknownItem"])
        self.assertEqual(self.check({"suppliers": {"acme": {"minQuantity": 5, "maxQuantity": 4}}}), ["OutOfRange"])


if __name__ == "__main__":
    unittest.main()
