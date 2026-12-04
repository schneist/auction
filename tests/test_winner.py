import copy
import io
import itertools
import json
import random
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from auction.canonical import bid_hash  # noqa: E402
from auction.cli import main  # noqa: E402
from auction.less import best_price  # noqa: E402
from auction.model import parse_auction, parse_bid  # noqa: E402
from auction import winner  # noqa: E402

try:
    import highspy  # noqa: F401
    HAVE_HIGHS = True
except ImportError:
    HAVE_HIGHS = False

EX = ROOT / "examples" / "lanes"
AUCTION_DATA = json.loads((EX / "auction.json").read_text())
ROUND = json.loads((EX / "round" / "round.json").read_text())


def auction(data=None):
    a, issues = parse_auction(data or AUCTION_DATA)
    assert not issues, issues
    return a


def bids_of(round_data, a):
    bids, issues = winner.load_bids(round_data, a, "round.json")
    assert not issues, issues
    return bids


def codes(issues):
    return sorted(i.code for i in issues)


def brute_force(a, bids):
    """Cheapest total over every integer allocation within the offers that covers demand."""
    per_bidder = []
    for _, b in bids:
        items = [i for i, _ in b.offers]
        ranges = [range(0, b.offer(i).max + 1) for i in items]
        per_bidder.append([(dict(zip(items, qs)), best_price(b, {i: q for i, q in zip(items, qs) if q})[0])
                           for qs in itertools.product(*ranges)])
    best = None
    for combo in itertools.product(*per_bidder):
        covered = {it.id: 0 for it in a.items}
        for x, _ in combo:
            for i, q in x.items():
                covered[i] += q
        if all(covered[it.id] >= it.quantity for it in a.items):
            total = sum(p for _, p in combo)
            best = total if best is None else min(best, total)
    return best


def random_round(rng):
    items = [{"id": f"i{k}", "name": f"Item {k}", "unit": "units", "quantity": rng.randint(1, 4)} for k in range(2)]
    a = auction({"id": "rnd", "title": "random", "currency": "EUR", "minorUnits": 2, "items": items,
                 "rules": {"maxRules": 4, "maxConditions": 2}})
    entries = []
    for s in range(rng.randint(1, 3)):
        offered = rng.sample([it["id"] for it in items], rng.randint(1, 2))
        offers = {i: {"price": rng.randint(50, 200), "max": rng.randint(1, a.item(i).quantity)} for i in offered}
        rules = []
        for r in range(rng.randint(0, 3)):
            sub = sorted(rng.sample(offered, rng.randint(1, len(offered))))
            kind = rng.choice(["TotalQuantityDiscount", "IncrementalDiscount", "Markup", "LumpSumDiscount", "LumpSumMarkup"])
            cap = sum(offers[i]["max"] for i in sub)
            if kind in ("Markup", "LumpSumMarkup") or rng.random() < 0.5:
                cond = {"type": "MinQuantity", "items": sub, "atLeast": rng.randint(1, cap)}
            else:
                cond = {"type": "MinSpend", "items": sub, "atLeast": rng.randint(100, 400)}
            if kind == "TotalQuantityDiscount":
                then = {"type": kind, "items": sub, "perUnit": rng.randint(1, 15)}
            elif kind == "IncrementalDiscount":
                then = {"type": kind, "items": sub, "perUnit": rng.randint(1, 15), "above": rng.randint(1, cap)}
            elif kind == "Markup":
                then = {"type": kind, "items": sub, "perUnit": rng.randint(1, 40), "above": rng.randint(0, cap)}
            elif kind == "LumpSumDiscount":
                cond = {"type": "MinSpend", "items": sub, "atLeast": rng.randint(200, 400)}
                then = {"type": kind, "amount": rng.randint(1, 40)}
            else:
                then = {"type": kind, "amount": rng.randint(1, 80)}
            rules.append({"id": f"r{r}", "if": [cond], "then": then})
        discounts = [r["id"] for r in rules if r["then"]["type"] in ("TotalQuantityDiscount", "IncrementalDiscount", "LumpSumDiscount")]
        exclusive = [discounts[:2]] if len(discounts) >= 2 and rng.random() < 0.5 else []
        data = {"auction": "rnd", "bidder": f"b{s}", "items": offers, "rules": rules, "exclusive": exclusive}
        b, issues = parse_bid(data, a)
        if issues:  # e.g. stacked discounts too high for a cheap item: leave this rule set out
            data["rules"], data["exclusive"] = [], []
        entries.append({"bidder": f"b{s}", "hash": bid_hash(data), "bid": data})
    return a, {"auction": "rnd", "bids": entries, "rejected": []}


class CloseTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.bids = Path(self._tmp.name) / "bids"
        shutil.copytree(EX / "round" / "bids", self.bids)

    def tearDown(self):
        self._tmp.cleanup()

    def test_example_round(self):
        data, issues = winner.close(auction(), str(self.bids))
        self.assertEqual((issues, data), ([], ROUND))

    def test_bid_changed_after_confirmation_is_rejected(self):
        p = self.bids / "bora" / "bid.json"
        p.write_text(p.read_text().replace("92000", "91000"))
        data, _ = winner.close(auction(), str(self.bids))
        self.assertEqual([b["bidder"] for b in data["bids"]], ["acme", "carla"])
        self.assertIn("changed after confirmation", data["rejected"][0]["reason"])

    def test_bid_in_someone_elses_folder_is_rejected(self):
        shutil.rmtree(self.bids / "carla")
        shutil.copytree(self.bids / "bora", self.bids / "carla")
        data, _ = winner.close(auction(), str(self.bids))
        self.assertIn("submitted in folder 'carla'", data["rejected"][0]["reason"])


@unittest.skipUnless(HAVE_HIGHS, "highspy not installed (pip install -r requirements.txt)")
class SolveTest(unittest.TestCase):
    def test_example_round(self):
        a = auction()
        award = winner.solve(a, bids_of(ROUND, a), winner.round_hash(ROUND))
        self.assertEqual((award["status"], award["total"]), ("optimal", 3820000))
        self.assertEqual(award, json.loads((EX / "round" / "award.json").read_text()))

    def test_example_round_matches_brute_force(self):
        a = auction()
        small = copy.deepcopy(AUCTION_DATA)
        for it in small["items"]:  # same bids, smaller demand keeps enumeration fast
            it["quantity"] = {"muc-vie": 12, "vie-muc": 6, "sbg-lnz": 9}[it["id"]]
        a = auction(small)
        r = copy.deepcopy(ROUND)
        for e in r["bids"]:
            for i, o in e["bid"]["items"].items():
                o["max"] = min(o["max"], a.item(i).quantity)
            e["hash"] = bid_hash(e["bid"])
        bids = bids_of(r, a)
        award = winner.solve(a, bids, "r")
        self.assertEqual(award["total"], brute_force(a, bids))
        self.assertEqual(winner.check_award(a, bids, "r", award, "award.json"), [])

    def test_side_constraint_of_the_buyer(self):
        a = auction()
        bids = bids_of(ROUND, a)
        free = winner.solve(a, bids, "r")
        cap = ({("acme", "muc-vie"): 1.0}, 5.0)  # at most 5 units of muc-vie from acme
        self.assertEqual(codes(winner.side_issues(free, (cap,))), ["SideConstraintViolated"])  # the free optimum takes 20
        award = winner.solve(a, bids, "r", side=(cap,))
        self.assertEqual(award["status"], "optimal")
        self.assertEqual(winner.side_issues(award, (cap,)), [])
        self.assertEqual(winner.check_award(a, bids, "r", award, "award.json"), [])
        self.assertGreater(award["total"], free["total"])  # the constraint binds, so it costs
        acme = [w for w in award["winners"] if w["bidder"] == "acme"]
        self.assertLessEqual(sum(w["quantities"].get("muc-vie", 0) for w in acme), 5)
        self.assertEqual(winner.solve(a, bids, "r", side=()), free)
        nobody = ({(e.bidder, "muc-vie"): 1.0 for e, _ in bids}, 0.0)  # no muc-vie from anyone: demand cannot be met
        self.assertEqual(winner.solve(a, bids, "r", side=(nobody,))["status"], "infeasible")

    def test_infeasible(self):
        a = auction()
        only_bora = dict(ROUND, bids=[e for e in ROUND["bids"] if e["bidder"] == "bora"])
        award = winner.solve(a, bids_of(only_bora, a), "r")
        self.assertEqual((award["status"], award["winners"]), ("infeasible", []))

    def test_matches_brute_force_on_random_rounds(self):
        rng = random.Random(20261201)
        statuses = {}
        for case in range(160):
            a, round_data = random_round(rng)
            bids = bids_of(round_data, a)
            award = winner.solve(a, bids, "r")
            best = brute_force(a, bids)
            statuses[award["status"]] = statuses.get(award["status"], 0) + 1
            if best is None:
                self.assertEqual(award["status"], "infeasible", case)
            else:
                self.assertEqual((award["status"], award["total"]), ("optimal", best), (case, round_data))
                self.assertEqual(winner.check_award(a, bids, "r", award, "award.json"), [], case)
        self.assertGreater(statuses.get("optimal", 0), 50)


class CheckAwardTest(unittest.TestCase):
    def setUp(self):
        self.a = auction()
        self.bids = bids_of(ROUND, self.a)
        self.rh = winner.round_hash(ROUND)
        self.award = json.loads((EX / "round" / "award.json").read_text())

    def check(self, award):
        return codes(winner.check_award(self.a, self.bids, self.rh, award, "award.json"))

    def winner(self, award, name):
        return next(w for w in award["winners"] if w["bidder"] == name)

    def test_example_passes(self):
        self.assertEqual(self.check(self.award), [])

    def test_discount_without_its_condition(self):
        bad = copy.deepcopy(self.award)
        w = self.winner(bad, "acme")
        w["quantities"]["muc-vie"] = 9
        w["quantities"]["vie-muc"] = 11
        self.assertIn("RuleViolated", self.check(bad))

    def test_both_exclusive_discounts(self):
        bad = copy.deepcopy(self.award)
        w = self.winner(bad, "carla")
        w["rules"] = ["linz-bonus", "linz-volume"]
        w["payment"] -= 20000
        bad["total"] -= 20000
        self.assertEqual(self.check(bad), ["RuleViolated"])

    def test_missing_markup(self):
        bad = copy.deepcopy(self.award)
        bad["winners"].append({"bidder": "bora", "hash": ROUND["bids"][1]["hash"], "quantities": {"muc-vie": 1},
                               "rules": [], "payment": 92000})
        bad["total"] += 92000
        self.assertEqual(self.check(bad), [])  # bora has no markup: fine
        acme = self.winner(bad, "acme")
        acme["quantities"]["sbg-lnz"] = 9  # subcontractor markup applies but is not listed
        acme["payment"] += 360000
        bad["total"] += 360000
        self.assertIn("RuleViolated", self.check(bad))

    def test_wrong_payment(self):
        bad = copy.deepcopy(self.award)
        self.winner(bad, "acme")["payment"] -= 1
        bad["total"] -= 1
        self.assertEqual(self.check(bad), ["WrongTotal"])

    def test_more_than_offered(self):
        bad = copy.deepcopy(self.award)
        self.winner(bad, "carla")["quantities"]["vie-muc"] = 11
        self.assertIn("OverOffer", self.check(bad))

    def test_demand_not_covered(self):
        bad = copy.deepcopy(self.award)
        bad["total"] -= self.winner(bad, "carla")["payment"]
        bad["winners"] = [w for w in bad["winners"] if w["bidder"] != "carla"]
        self.assertEqual(self.check(bad), ["NotCovered", "NotCovered"])

    def test_other_round(self):
        self.assertEqual(self.check(dict(self.award, round="sha256:0")), ["AwardMismatch"])


@unittest.skipUnless(HAVE_HIGHS, "highspy not installed")
class RoundCliTest(unittest.TestCase):
    def test_report_matches_committed_example(self):
        out, err = io.StringIO(), io.StringIO()
        code = main(["report", str(EX / "auction.json"), str(EX / "round/round.json"), str(EX / "round/award.json")], out, err)
        self.assertEqual((code, out.getvalue()), (0, (EX / "round" / "report.md").read_text()))


if __name__ == "__main__":
    unittest.main()
