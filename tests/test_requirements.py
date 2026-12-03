"""Requirements of the buyer (auction.json) over attributes the bids state per item."""
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from auction.canonical import bid_hash  # noqa: E402
from auction.cli import main  # noqa: E402
from auction.model import parse_auction, parse_bid  # noqa: E402
from auction import winner  # noqa: E402

try:
    import highspy  # noqa: F401
    HAVE_HIGHS = True
except ImportError:
    HAVE_HIGHS = False

AUCTION = {
    "id": "flow", "title": "Two stages of one flow", "currency": "USD", "minorUnits": 4,
    "items": [{"id": "fix", "name": "Fix", "unit": "runs", "quantity": 1},
              {"id": "report", "name": "Report", "unit": "runs", "quantity": 1}],
    "rules": {"maxRules": 0, "maxConditions": 1},
    "requirements": [
        {"id": "deadline", "attribute": "millis", "combine": "sum", "max": 60000, "items": ["fix", "report"]},
        {"id": "reliable", "attribute": "success-ppm", "combine": "product", "min": 500000, "items": ["fix", "report"]},
    ],
}


def bid(bidder, fix, report):
    def offer(price, millis, ppm):
        return {"price": price, "max": 1, "attributes": {"millis": millis, "success-ppm": ppm}}
    return {"auction": "flow", "bidder": bidder, "items": {"fix": offer(*fix), "report": offer(*report)}, "rules": [], "exclusive": []}


SLOW = bid("slow", (59, 47100, 1000000), (26, 21400, 900000))
FAST = bid("fast", (704, 25400, 1000000), (212, 8300, 1000000))


def auction(data=AUCTION):
    a, issues = parse_auction(data)
    assert not issues, [i.render() for i in issues]
    return a


def entries(a, *bids):
    out = []
    for b in bids:
        parsed, issues = parse_bid(b, a)
        assert not issues, [i.render() for i in issues]
        out.append((winner.Entry(b["bidder"], bid_hash(b), b), parsed))
    return out


def codes(issues):
    return sorted(i.code for i in issues)


def changed(data, **kw):
    d = copy.deepcopy(data)
    for path, value in kw.items():
        keys = path.split("__")
        node = d
        for k in keys[:-1]:
            node = node[int(k)] if isinstance(node, list) else node[k]
        if value is None:
            del node[keys[-1]]
        else:
            node[keys[-1]] = value
    return d


class LanguageTest(unittest.TestCase):
    def test_requirements_are_optional_and_old_bids_keep_their_hash(self):
        plain = changed(AUCTION, requirements=None)
        a = auction(plain)
        self.assertEqual(a.requirements, ())
        old = {"auction": "flow", "bidder": "slow", "items": {"fix": {"price": 59, "max": 1}}, "rules": [], "exclusive": []}
        parsed, issues = parse_bid(old, a)
        self.assertEqual((issues, parsed.offer("fix").attributes), ([], ()))

    def test_a_bid_states_exactly_the_required_attributes(self):
        a = auction()
        self.assertEqual(codes(parse_bid(changed(SLOW, items__fix__attributes__millis=None), a)[1]), ["MissingAttribute"])
        self.assertEqual(codes(parse_bid(changed(SLOW, items__fix__attributes=None), a)[1]), ["MissingAttribute", "MissingAttribute"])
        self.assertEqual(codes(parse_bid(changed(SLOW, items__fix__attributes__colour=3), a)[1]), ["UnknownAttribute"])
        self.assertEqual(codes(parse_bid(SLOW, auction(changed(AUCTION, requirements=None)))[1]), ["UnknownAttribute"] * 4)
        self.assertEqual(codes(parse_bid(changed(SLOW, **{"items__fix__attributes__success-ppm": 1000001}), a)[1]), ["OutOfRange"])
        self.assertEqual(codes(parse_bid(changed(SLOW, **{"items__fix__attributes__success-ppm": 0}), a)[1]), ["OutOfRange"])

    def test_requirements_are_checked(self):
        for kw, code in (({"requirements__0__items": ["fix", "nope"]}, "UnknownItem"),
                         ({"requirements__0__combine": "max"}, "InvalidValue"),
                         ({"requirements__1__min": 1000001}, "OutOfRange"),
                         ({"requirements__1__id": "deadline"}, "DuplicateRequirement"),
                         ({"requirements__1__attribute": "millis"}, "InvalidValue"),
                         ({"requirements__0__min": 5}, "UnknownField")):
            self.assertIn(code, codes(parse_auction(changed(AUCTION, **kw))[1]), kw)


@unittest.skipUnless(HAVE_HIGHS, "highspy not installed (pip install -r requirements.txt)")
class AwardTest(unittest.TestCase):
    def assignment(self, award):
        who = {i: w["bidder"] for w in award["winners"] for i in w["quantities"]}
        return who.get("fix"), who.get("report")

    def solve(self, **kw):
        a = auction(changed(AUCTION, **kw))
        bids = entries(a, SLOW, FAST)
        award = winner.solve(a, bids, "r")
        self.assertEqual(winner.check_award(a, bids, "r", award, "award"), [])
        return award

    def test_the_deadline_decides(self):
        self.assertEqual(self.assignment(self.solve(requirements__0__max=70000)), ("slow", "slow"))
        self.assertEqual(self.assignment(self.solve()), ("slow", "fast"))                     # 55400 <= 60000
        self.assertEqual(self.assignment(self.solve(requirements__0__max=55400)), ("slow", "fast"))  # the bound itself is allowed
        self.assertEqual(self.assignment(self.solve(requirements__0__max=50000)), ("fast", "slow"))
        self.assertEqual(self.assignment(self.solve(requirements__0__max=40000)), ("fast", "fast"))
        self.assertEqual(self.solve(requirements__0__max=30000)["status"], "infeasible")

    def test_the_success_floor_decides(self):
        self.assertEqual(self.assignment(self.solve(requirements__0__max=70000, requirements__1__min=900000)), ("slow", "slow"))
        self.assertEqual(self.assignment(self.solve(requirements__0__max=70000, requirements__1__min=900001)), ("slow", "fast"))

    def test_the_check_rejects_an_award_that_misses_a_requirement(self):
        loose = auction(changed(AUCTION, requirements__0__max=70000))
        award = winner.solve(loose, entries(loose, SLOW, FAST), "r")                           # slow-slow, 68500 ms, 0.9
        tight = auction()
        self.assertEqual(codes(winner.check_award(tight, entries(tight, SLOW, FAST), "r", award, "award")), ["RequirementNotMet"])
        floor = auction(changed(AUCTION, requirements__0__max=70000, requirements__1__min=950000))
        self.assertEqual(codes(winner.check_award(floor, entries(floor, SLOW, FAST), "r", award, "award")), ["RequirementNotMet"])

    def test_a_requirement_with_miss_cost_is_missed_when_that_is_cheaper(self):
        # tight deadline 40000: fast-fast costs 916, slow-slow 85. Missing is cheaper up to a missCost of 830.
        cheap = self.solve(requirements__0__max=40000, requirements__0__missCost=830)
        self.assertEqual((self.assignment(cheap), cheap["missed"], cheap["total"]), (("slow", "slow"), ["deadline"], 85))
        dear = self.solve(requirements__0__max=40000, requirements__0__missCost=832)
        self.assertEqual((self.assignment(dear), dear["missed"], dear["total"]), (("fast", "fast"), [], 916))
        impossible = self.solve(requirements__0__max=30000, requirements__0__missCost=5)   # without missCost: infeasible
        self.assertEqual((impossible["status"], impossible["missed"]), ("optimal", ["deadline"]))
        self.assertNotIn("missed", self.solve())                                            # no missCost anywhere: award as before

    def test_the_check_compares_missed_with_the_award(self):
        a = auction(changed(AUCTION, requirements__0__max=40000, requirements__0__missCost=830))
        bids = entries(a, SLOW, FAST)
        award = winner.solve(a, bids, "r")
        self.assertEqual(codes(winner.check_award(a, bids, "r", dict(award, missed=[]), "award")), ["InvalidAward"])
        hard = auction(changed(AUCTION, requirements__0__max=40000))
        self.assertEqual(codes(winner.check_award(hard, entries(hard, SLOW, FAST), "r", award, "award")), ["InvalidAward", "RequirementNotMet"])

    def test_capacity_of_a_bidder(self):
        a = auction(changed(AUCTION, requirements__0__max=40000))                            # needs fast-fast
        cap = dict(FAST, capacity=[{"id": "slots", "items": ["fix", "report"], "max": 1}])
        self.assertEqual(winner.solve(a, entries(a, SLOW, cap), "r")["status"], "infeasible")
        free = winner.solve(a, entries(a, SLOW, FAST), "r")
        self.assertEqual(codes(winner.check_award(a, entries(a, SLOW, cap), "r",
                                                  dict(free, winners=[dict(w, hash=bid_hash(cap)) for w in free["winners"]]), "award")),
                         ["CapacityExceeded"])
        loose = auction(changed(AUCTION, requirements__0__max=50000))                        # fast-slow fits one slot
        award = winner.solve(loose, entries(loose, SLOW, cap), "r")
        self.assertEqual(self.assignment(award), ("fast", "slow"))
        self.assertEqual(winner.check_award(loose, entries(loose, SLOW, cap), "r", award, "award"), [])
        self.assertEqual(codes(parse_bid(dict(FAST, capacity=[{"id": "slots", "items": ["fix", "nope"], "max": 1}]), a)[1]), ["UnknownItem"])
        plain, _ = parse_bid(FAST, a)
        self.assertEqual(plain.capacity, ())

    def test_through_the_command_line(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "auction.json").write_text(json.dumps(AUCTION))
            for b in (SLOW, FAST):
                (d / "bids" / b["bidder"]).mkdir(parents=True)
                (d / "bids" / b["bidder"] / "bid.json").write_text(json.dumps(b))
                self.assertEqual(main(["confirm", str(d / "auction.json"), str(d / "bids" / b["bidder"] / "bid.json"),
                                       str(d / "bids" / b["bidder"] / "confirm.txt")], io.StringIO(), io.StringIO()), 0)
            steps = (["close", "auction.json", "bids", "round.json"], ["solve", "auction.json", "round.json", "award.json"],
                     ["check-award", "auction.json", "round.json", "award.json"], ["report", "auction.json", "round.json", "award.json", "report.md"])
            for cmd, *paths in steps:
                out = io.StringIO()
                self.assertEqual(main([cmd] + [str(d / p) for p in paths], out, io.StringIO()), 0, out.getvalue())
            self.assertEqual(self.assignment(json.loads((d / "award.json").read_text())), ("slow", "fast"))
            report = (d / "report.md").read_text()
            self.assertIn("requirement deadline: millis (sum over fix, report) at most 60000, met", report)
            self.assertIn("requirement reliable: success-ppm (product over fix, report) at least 500000 of 1000000, met", report)


if __name__ == "__main__":
    unittest.main()
