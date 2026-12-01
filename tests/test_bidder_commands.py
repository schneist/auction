import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from auction.canonical import bid_hash  # noqa: E402
from auction.cli import main  # noqa: E402

EX = ROOT / "examples" / "lanes"
BID = json.loads((EX / "bids" / "acme" / "bid.json").read_text())


class BidderCommandsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.auction = str(EX / "auction.json")

    def tearDown(self):
        self._tmp.cleanup()

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        return main(list(args), out, err), out.getvalue()

    def put(self, name, text):
        (self.dir / name).write_text(text)
        return str(self.dir / name)

    # check-draft

    def test_draft_valid_bid(self):
        shutil.copy(EX / "bids/acme/bid.json", self.dir / "bid.json")
        code, out = self.cli("check-draft", self.auction, str(self.dir))
        self.assertEqual((code, out.strip()), (0, "ok bid " + bid_hash(BID)))

    def test_draft_questions(self):
        self.put("questions.md", "1. Is the price per load or per week?\n")
        code, out = self.cli("check-draft", self.auction, str(self.dir))
        self.assertEqual(code, 0)
        self.assertIn("ok questions", out)

    def test_draft_nothing(self):
        code, out = self.cli("check-draft", self.auction, str(self.dir))
        self.assertEqual(code, 1)
        self.assertIn("NoDraft", out)

    def test_draft_both(self):
        shutil.copy(EX / "bids/acme/bid.json", self.dir / "bid.json")
        self.put("questions.md", "1. ?\n")
        code, out = self.cli("check-draft", self.auction, str(self.dir))
        self.assertEqual(code, 1)
        self.assertIn("AmbiguousDraft", out)

    def test_draft_empty_questions(self):
        self.put("questions.md", "  \n")
        code, out = self.cli("check-draft", self.auction, str(self.dir))
        self.assertEqual(code, 1)
        self.assertIn("EmptyQuestions", out)

    def test_draft_invalid_bid(self):
        bad = dict(BID, bidder="Acme!")
        self.put("bid.json", json.dumps(bad))
        code, out = self.cli("check-draft", self.auction, str(self.dir))
        self.assertEqual(code, 1)
        self.assertIn("InvalidValue", out)

    # confirm / check-confirm

    def test_confirm_roundtrip(self):
        bid = str(EX / "bids/acme/bid.json")
        conf = str(self.dir / "confirm.txt")
        code, _ = self.cli("confirm", self.auction, bid, conf)
        self.assertEqual(code, 0)
        self.assertEqual(Path(conf).read_text(), f"auction lanes-2027-q1\nbidder acme\nhash {bid_hash(BID)}\n")
        code, out = self.cli("check-confirm", self.auction, bid, conf)
        self.assertEqual((code, out.strip()), (0, "ok sealed " + bid_hash(BID)))

    def test_changed_bid_is_not_sealed(self):
        bid = str(EX / "bids/acme/bid.json")
        conf = str(self.dir / "confirm.txt")
        self.cli("confirm", self.auction, bid, conf)
        changed = json.loads(json.dumps(BID))
        changed["items"]["muc-vie"]["price"] = 94999
        changed_path = self.put("bid.json", json.dumps(changed))
        code, out = self.cli("check-confirm", self.auction, changed_path, conf)
        self.assertEqual(code, 1)
        self.assertIn("ConfirmationMismatch", out)
        self.assertIn(":hash", out)

    def test_confirmation_for_other_bidder(self):
        conf = self.put("confirm.txt", f"auction lanes-2027-q1\nbidder other\nhash {bid_hash(BID)}\n")
        code, out = self.cli("check-confirm", self.auction, str(EX / "bids/acme/bid.json"), conf)
        self.assertEqual(code, 1)
        self.assertIn(":bidder", out)

    def test_malformed_confirmation(self):
        conf = self.put("confirm.txt", f"hash {bid_hash(BID)}\n")
        code, out = self.cli("check-confirm", self.auction, str(EX / "bids/acme/bid.json"), conf)
        self.assertEqual(code, 1)
        self.assertIn("InvalidConfirmation", out)

    def test_confirm_refuses_invalid_bid(self):
        bad = self.put("bid.json", json.dumps(dict(BID, auction="other")))
        conf = self.dir / "confirm.txt"
        code, out = self.cli("confirm", self.auction, bad, str(conf))
        self.assertEqual(code, 1)
        self.assertFalse(conf.exists())


class FlowFileTest(unittest.TestCase):
    """Static properties of the bidder flow that ase does not know about."""

    def setUp(self):
        self.flow = json.loads((ROOT / "ase" / "bid.flow.json").read_text())

    def walk(self, t):
        yield t
        for key in ("steps",):
            for s in t.get(key, []):
                yield from self.walk(s)
        for key in ("thenT", "elseT", "body"):
            if key in t:
                yield from self.walk(t[key])

    def test_one_agent_step_that_writes_only_into_the_bid_folder(self):
        holes = [t for t in self.walk(self.flow["term"]) if t["type"] == "Hole"]
        self.assertEqual(len(holes), 1)
        env = holes[0]["envelope"]
        self.assertEqual(env["pathPrefix"], "auctions/${auction}/bid/")
        self.assertNotIn("Shell", env["allowedOps"])
        self.assertEqual(holes[0]["verify"]["args"][:2], ["bin/auction.py", "check-draft"])

    def test_flow_never_confirms(self):
        """Signing is a human action outside the flow (GUI button or bin/bid), never a step of it."""
        steps = list(self.walk(self.flow["term"]))
        self.assertFalse([t for t in steps if t["type"] == "Shell" and t["args"][1:2] == ["confirm"]])
        self.assertFalse([t for t in steps if t["type"] == "Ask"])

    def test_programs_cover_every_shell_call(self):
        cfg = json.loads((ROOT / "ase" / "runner.json").read_text())
        allowed = {tuple(p["args"]) for p in cfg["programs"]}
        calls = [t for t in self.walk(self.flow["term"]) if t["type"] == "Shell"]
        holes = [t for t in self.walk(self.flow["term"]) if t["type"] == "Hole"]
        for c in calls:
            self.assertIn(tuple(c["args"][:2]), allowed, c["args"])
        for h in holes:
            self.assertIn(tuple(h["verify"]["args"][:2]), allowed)


if __name__ == "__main__":
    unittest.main()
