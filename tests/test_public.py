import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from auction.canonical import bid_hash  # noqa: E402
from auction.model import parse_auction  # noqa: E402
from auction import public  # noqa: E402

EX = ROOT / "examples" / "lanes"
ANN = json.loads((EX / "auction.json").read_text())
ROUND = json.loads((EX / "round" / "round.json").read_text())
AWARD = json.loads((EX / "round" / "award.json").read_text())
BIDS = {b: json.loads((EX / "round" / "bids" / b / "bid.json").read_text()) for b in ("acme", "bora", "carla")}


def published():
    doc, issues = public.publish(parse_auction(ANN)[0], ANN, ROUND, AWARD)
    assert not issues, issues
    return doc


def codes(issues):
    return sorted(i.code for i in issues)


class PublishTest(unittest.TestCase):
    def test_matches_committed_example(self):
        self.assertEqual(published(), json.loads((EX / "round" / "public.json").read_text()))

    def test_nothing_of_a_losing_bid_but_its_hash(self):
        text = json.dumps(published())
        self.assertIn(bid_hash(BIDS["bora"]), text)
        self.assertNotIn("bora", text)
        self.assertNotIn("big-volume", text)          # bora's rule
        self.assertNotIn("92000", text)               # bora's base price

    def test_no_rule_text_or_prices_of_winning_bids(self):
        text = json.dumps(published())
        for b in ("acme", "carla"):
            for item in BIDS[b]["items"].values():
                self.assertNotIn(f'"price": {item["price"]}', text)
        self.assertNotIn("TotalQuantityDiscount", text)
        self.assertNotIn("atLeast", text)

    def test_refuses_an_award_that_fails_the_check(self):
        bad = copy.deepcopy(AWARD)
        bad["winners"][0]["payment"] -= 1
        bad["total"] -= 1
        doc, issues = public.publish(parse_auction(ANN)[0], ANN, ROUND, bad)
        self.assertIsNone(doc)
        self.assertEqual(codes(issues), ["WrongTotal"])


    def test_an_award_not_proven_optimal_carries_its_bound(self):
        """Past the time budget (pilot P11) the award states a lower bound of the optimum; it is
        published with it, so that anyone sees how far above the optimum the total can be at most."""
        bounded = dict(copy.deepcopy(AWARD), status="time-limit", bound=AWARD["total"] - 100)
        doc, issues = public.publish(parse_auction(ANN)[0], ANN, ROUND, bounded)
        self.assertEqual(issues, [])
        self.assertEqual((doc["award"]["status"], doc["award"]["bound"]), ("time-limit", AWARD["total"] - 100))
        self.assertNotIn("bound", published()["award"])
        doc, issues = public.publish(parse_auction(ANN)[0], ANN, ROUND, dict(bounded, bound=AWARD["total"] + 1))
        self.assertIsNone(doc)


class VerifyOwnTest(unittest.TestCase):
    def verify(self, doc, bidder, ann=None):
        return public.verify_own(ann or ANN, doc, BIDS[bidder])

    def test_winner_and_loser(self):
        doc = published()
        lines, issues = self.verify(doc, "acme")
        self.assertEqual(issues, [])
        self.assertIn("wins 20 muc-vie, 10 vie-muc", lines[0])
        lines, issues = self.verify(doc, "bora")
        self.assertEqual((issues, "did not win" in lines[0]), ([], True))

    def test_payment_changed_after_publishing(self):
        doc = published()
        doc["award"]["winners"][0]["payment"] += 100
        self.assertEqual(codes(self.verify(doc, "acme")[1]), ["WrongPayment"])

    def test_rule_applied_that_does_not_hold(self):
        doc = published()
        w = doc["award"]["winners"][0]
        w["quantities"]["muc-vie"] = 9  # volume-mv needs 10
        self.assertIn("RuleViolated", codes(self.verify(doc, "acme")[1]))

    def test_bid_left_out(self):
        doc = published()
        doc["considered"] = [c for c in doc["considered"] if c["hash"] != bid_hash(BIDS["bora"])]
        self.assertEqual(codes(self.verify(doc, "bora")[1]), ["NotConsidered"])

    def test_award_given_to_someone_else(self):
        doc = published()
        doc["award"]["winners"][0]["bidder"] = "mallory"
        self.assertIn("WrongBidder", codes(self.verify(doc, "acme")[1]))

    def test_other_announcement(self):
        other = copy.deepcopy(ANN)
        other["title"] = "another auction"
        self.assertIn("AnnouncementMismatch", codes(self.verify(published(), "bora", ann=other)[1]))

    def test_published_announcement_altered(self):
        doc = published()
        doc["announcement"]["title"] = "edited after publishing"
        self.assertIn("AnnouncementMismatch", codes(self.verify(doc, "bora")[1]))


if __name__ == "__main__":
    unittest.main()
