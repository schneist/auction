"""Measurements of the auctioneer: requirements count the worse of claim and measurement (auction/admit.py)."""
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from auction import winner  # noqa: E402
from auction.admit import admitted, parse_measured  # noqa: E402
from auction.cli import main  # noqa: E402
from test_requirements import AUCTION, HAVE_HIGHS, auction, bid, entries  # noqa: E402

# "boast" is cheap and states times that meet the deadline of 60 s; "plain" is dearer and states what it does.
BOAST = bid("boast", (59, 30000, 1000000), (26, 20000, 1000000))
PLAIN = bid("plain", (704, 25400, 1000000), (212, 8300, 1000000))
SLOWER = {"boast": {"fix": {"millis": 47100}}}             # measured: boast's fix takes 47.1 s, not 30 s
FLAKY = {"boast": {"report": {"success-ppm": 400000}}}      # measured: boast's report passes 40 %, not 100 %


def who(award):
    return {i: w["bidder"] for w in award["winners"] for i in w["quantities"]}


@unittest.skipUnless(HAVE_HIGHS, "highspy not installed")
class Admitted(unittest.TestCase):
    def setUp(self):
        self.a = auction()
        self.bids = entries(self.a, BOAST, PLAIN)

    def test_without_a_measurement_the_claim_stands(self):
        award = winner.solve(self.a, self.bids, "r")
        self.assertEqual(who(award), {"fix": "boast", "report": "boast"})
        self.assertNotIn("measured", award)

    def test_a_claim_better_than_the_measurement_gains_nothing(self):
        award = winner.solve(self.a, self.bids, "r", measured=SLOWER)
        # 47.1 s + 20 s misses 60 s: boast keeps the fix only next to plain's report (47.1 + 8.3)
        self.assertEqual(who(award), {"fix": "boast", "report": "plain"})
        self.assertEqual(award["measured"], SLOWER)
        self.assertEqual(winner.check_award(self.a, self.bids, "r", award, "award"), [])

    def test_a_measured_rate_counts_when_it_is_lower(self):
        award = winner.solve(self.a, self.bids, "r", measured=FLAKY)
        self.assertEqual(who(award)["report"], "plain")
        self.assertEqual(winner.check_award(self.a, self.bids, "r", award, "award"), [])

    def test_a_claim_worse_than_the_measurement_binds_the_bidder(self):
        modest = bid("boast", (59, 47100, 1000000), (26, 20000, 1000000))
        bids = entries(self.a, modest, PLAIN)
        award = winner.solve(self.a, bids, "r", measured={"boast": {"fix": {"millis": 30000}}})
        self.assertEqual(who(award), {"fix": "boast", "report": "plain"})  # as stated, not as measured

    def test_the_bid_and_its_payment_are_untouched(self):
        counted = admitted(self.a, self.bids, SLOWER)
        self.assertEqual(counted[0][0], self.bids[0][0])
        self.assertEqual(counted[0][1].offer("fix").price, 59)
        self.assertEqual(counted[0][1].offer("fix").attribute("millis"), 47100)
        self.assertEqual(self.bids[0][1].offer("fix").attribute("millis"), 30000)

    def test_check_rejects_an_award_that_only_holds_on_the_claims(self):
        on_claims = winner.solve(self.a, self.bids, "r")
        forged = dict(copy.deepcopy(on_claims), measured=SLOWER)
        issues = winner.check_award(self.a, self.bids, "r", forged, "award")
        self.assertEqual([i.code for i in issues], ["RequirementNotMet"])

    def test_measurements_are_checked(self):
        by = {e.bidder: b for e, b in self.bids}
        for bad, code in (({"nobody": {}}, "UnknownBidder"), ({"boast": {"lunch": {}}}, "UnknownItem"),
                          ({"boast": {"fix": {"colour": 1}}}, "UnknownAttribute"), ({"boast": {"fix": {"millis": -1}}}, "WrongType"),
                          ({"boast": {"fix": {"success-ppm": 0}}}, "OutOfRange"), ([], "WrongType")):
            self.assertEqual([i.code for i in parse_measured(bad, self.a, by)], [code], bad)

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "auction.json").write_text(json.dumps(AUCTION))
            for b in (BOAST, PLAIN):
                (d / "bids" / b["bidder"]).mkdir(parents=True)
                (d / "bids" / b["bidder"] / "bid.json").write_text(json.dumps(b))
                self.assertEqual(main(["confirm", str(d / "auction.json"), str(d / "bids" / b["bidder"] / "bid.json"),
                                       str(d / "bids" / b["bidder"] / "confirm.txt")], io.StringIO(), io.StringIO()), 0)
            (d / "measured.json").write_text(json.dumps(SLOWER))
            args = [str(d / "auction.json"), str(d / "round.json")]
            self.assertEqual(main(["close", args[0], str(d / "bids"), args[1]], io.StringIO(), io.StringIO()), 0)
            out = io.StringIO()
            self.assertEqual(main(["solve", *args, str(d / "award.json"), str(d / "measured.json")], out, io.StringIO()), 0, out.getvalue())
            self.assertEqual(who(json.loads((d / "award.json").read_text())), {"fix": "boast", "report": "plain"})
            self.assertEqual(main(["check-award", *args, str(d / "award.json")], io.StringIO(), io.StringIO()), 0)
            out = io.StringIO()
            self.assertEqual(main(["report", *args, str(d / "award.json")], out, io.StringIO()), 0)
            self.assertIn("measured  boast [fix] millis: stated 30000, measured 47100, counted 47100", out.getvalue())
            (d / "measured.json").write_text(json.dumps({"nobody": {}}))
            out = io.StringIO()
            self.assertEqual(main(["solve", *args, str(d / "award2.json"), str(d / "measured.json")], out, io.StringIO()), 1)
            self.assertIn("UnknownBidder", out.getvalue())
            self.assertFalse((d / "award2.json").exists())


if __name__ == "__main__":
    unittest.main()
