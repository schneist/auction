"""Sealed submission (auction/sealed.py) and the tie rule of a sealed round (winner._break_ties):
commit, receipt log, seal, reveal at close, the earliest bidder wins among equally cheap awards."""
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from auction import cli, sealed, winner  # noqa: E402
from test_tight import HAVE_HIGHS  # noqa: E402

AUCTION = {"id": "tie", "title": "ties", "currency": "EUR", "minorUnits": 2,
           "items": [{"id": "a", "name": "A", "unit": "u", "quantity": 10},
                     {"id": "b", "name": "B", "unit": "u", "quantity": 5}],
           "rules": {"maxRules": 16, "maxConditions": 4}}


def bid(bidder: str, fee: int) -> dict:
    """The same prices for everyone; with a fee (a lump sum as soon as anything is bought) exactly one
    supplier wins, without it any split costs the same."""
    rules = []
    if fee:
        rules.append({"id": "fee", "if": [{"type": "MinQuantity", "items": ["a", "b"], "atLeast": 1}],
                      "then": {"type": "LumpSumMarkup", "amount": fee}})
    return {"auction": "tie", "bidder": bidder, "items": {"a": {"price": 1000, "max": 10}, "b": {"price": 700, "max": 5}},
            "rules": rules, "exclusive": []}


def run(*argv) -> tuple[int, str]:
    out = io.StringIO()
    code = cli.main([str(a) for a in argv], out=out, err=out)
    return code, out.getvalue()


class Round:
    """A sealed round in a temporary folder: bidders commit in `order`, then reveal."""

    def __init__(self, test, order, fee, change=None, no_nonce=None):
        self.dir = Path(tempfile.mkdtemp())
        d = self.dir
        (d / "auction.json").write_text(json.dumps(AUCTION))
        self.log, self.receipts = d / "log.json", {}
        for b in order:
            bd = d / "bids" / b
            bd.mkdir(parents=True)
            (bd / "bid.json").write_text(json.dumps(bid(b, fee)))
            test.assertEqual(run("confirm", d / "auction.json", bd / "bid.json", bd / "confirm.txt")[0], 0)
            code, text = run("commit", d / "auction.json", bd / "bid.json", d / "out" / b)
            test.assertEqual(code, 0, text)
            code, text = run("receive", d / "auction.json", self.log, d / "out" / b / "commit.json", d / "out" / b / "receipt.json")
            test.assertEqual(code, 0, text)
            self.receipts[b] = d / "out" / b / "receipt.json"
            if b != no_nonce:
                (bd / "nonce.txt").write_text((d / "out" / b / "nonce.txt").read_text())
        if change is not None:  # changed after the commitment, confirmed again
            bd = d / "bids" / change
            (bd / "bid.json").write_text(json.dumps(dict(bid(change, fee), items={"a": {"price": 999, "max": 10},
                                                                                    "b": {"price": 700, "max": 5}})))
            test.assertEqual(run("confirm", d / "auction.json", bd / "bid.json", bd / "confirm.txt")[0], 0)

    def path(self, name):
        return self.dir / name


@unittest.skipUnless(HAVE_HIGHS, "highspy not installed")
class TieRuleTest(unittest.TestCase):
    def solve(self, r: Round) -> dict:
        self.assertEqual(run("seal-log", r.path("auction.json"), r.log)[0], 0)
        code, text = run("close", r.path("auction.json"), r.path("bids"), r.path("round.json"), r.log)
        self.assertEqual(code, 0, text)
        code, text = run("solve", r.path("auction.json"), r.path("round.json"), r.path("award.json"))
        self.assertEqual(code, 0, text)
        self.assertEqual(run("check-award", r.path("auction.json"), r.path("round.json"), r.path("award.json"))[0], 0)
        return json.loads(r.path("award.json").read_text())

    def test_earliest_wins_a_tie(self):
        for order in (["b1", "b2", "b0"], ["b0", "b1", "b2"], ["b2", "b0", "b1"]):
            r = Round(self, order, fee=5000)
            award = self.solve(r)
            self.assertEqual([w["bidder"] for w in award["winners"]], [order[0]], order)
            self.assertEqual(award["ties"], {"rule": "earliest submission", "order": order})
            self.assertEqual(award["total"], 10 * 1000 + 5 * 700 + 5000)

    def test_without_fee_every_bidder_can_win(self):
        award = self.solve(Round(self, ["b2", "b0", "b1"], fee=0))
        self.assertEqual(sorted(w["bidder"] for w in award["winners"]), ["b0", "b1", "b2"])
        self.assertEqual(award["total"], 10 * 1000 + 5 * 700)

    def test_tie_decisions(self):
        """The decisions themselves: by the Benders master's bound, by Benders, or by the MIP."""
        r = Round(self, ["b1", "b2", "b0"], fee=5000)
        self.assertEqual(run("seal-log", r.path("auction.json"), r.log)[0], 0)
        self.assertEqual(run("close", r.path("auction.json"), r.path("bids"), r.path("round.json"), r.log)[0], 0)
        a, _, _, _ = cli._load(str(r.path("auction.json")), None)
        data = json.loads(r.path("round.json").read_text())
        bids, _ = winner.load_bids(data, a, "round.json")
        info = {}
        got = winner.award(a, bids, winner.round_hash(data), info=info, order=winner.round_order(data))
        self.assertEqual([w["bidder"] for w in got["winners"]], ["b1"])
        self.assertEqual([(c["bidder"], c["wins"]) for c in info["tieChecks"]], [("b1", True), ("b2", False), ("b0", False)])
        for e, _ in bids:  # the MIP agrees: b1 can win at that total, b2 and b0 only without b1
            alone = winner.solve(a, bids, "r", must_win=frozenset({e.bidder}), cutoff=got["total"] + 0.5)
            self.assertEqual(alone["status"], "optimal")
            if e.bidder != "b1":
                both = winner.solve(a, bids, "r", must_win=frozenset({"b1", e.bidder}), cutoff=got["total"] + 0.5)
                self.assertEqual(both["status"], "infeasible")

    def test_tie_decisions_without_fee_by_items(self):
        """Without a charge the Benders set may hold a supplier that delivers nothing; the items then
        decide (benders.forced_cover), not the MIP."""
        r = Round(self, ["b2", "b0", "b1"], fee=0)
        self.assertEqual(run("seal-log", r.path("auction.json"), r.log)[0], 0)
        self.assertEqual(run("close", r.path("auction.json"), r.path("bids"), r.path("round.json"), r.log)[0], 0)
        a, _, _, _ = cli._load(str(r.path("auction.json")), None)
        data = json.loads(r.path("round.json").read_text())
        bids, _ = winner.load_bids(data, a, "round.json")
        info = {}
        got = winner.award(a, bids, winner.round_hash(data), info=info, order=winner.round_order(data))
        self.assertEqual(sorted(w["bidder"] for w in got["winners"]), ["b0", "b1", "b2"])
        self.assertNotIn("mip", {c["by"] for c in info["tieChecks"]})

    def test_forced_cover_refuses_what_costs_more(self):
        from auction import benders
        r = Round(self, ["b0", "b1"], fee=0)
        a, _, _, _ = cli._load(str(r.path("auction.json")), None)
        bids = [(winner.Entry(b, "h", bid(b, 0)), winner.parse_bid(bid(b, 0), a)[0]) for b in ("b0", "b1")]
        T = 10 * 1000 + 5 * 700
        self.assertIsNotNone(benders.forced_cover(a, bids, {"b0", "b1"}, {"b0", "b1"}, T))
        cheap = dict(bid("b1", 0), items={"a": {"price": 900, "max": 10}, "b": {"price": 600, "max": 5}})
        bids[1] = (winner.Entry("b1", "h", cheap), winner.parse_bid(cheap, a)[0])
        self.assertIsNone(benders.forced_cover(a, bids, {"b0", "b1"}, {"b0", "b1"}, 10 * 900 + 5 * 600))

    def test_check_award_wants_every_bidder_in_the_order(self):
        r = Round(self, ["b1", "b2", "b0"], fee=5000)
        award = self.solve(r)
        award["ties"]["order"] = ["b1", "b2"]
        r.path("award.json").write_text(json.dumps(award))
        code, text = run("check-award", r.path("auction.json"), r.path("round.json"), r.path("award.json"))
        self.assertEqual(code, 1, text)
        self.assertIn("ties", text)

    def test_publish_and_verify_receipts(self):
        r = Round(self, ["b1", "b2", "b0"], fee=5000)
        self.solve(r)
        args = (r.path("auction.json"), r.path("round.json"), r.path("award.json"), r.path("public.json"))
        self.assertEqual(run("publish", *args)[0], 1)  # a sealed round only with its log
        code, text = run("publish", *args, r.log)
        self.assertEqual(code, 0, text)
        public = json.loads(r.path("public.json").read_text())
        names = {k for e in public["commitments"]["entries"] for k in e} | set(public["commitments"])
        self.assertEqual(names, {"auction", "sealed", "entries", "n", "commitment", "prev", "hash"})  # no names
        won = {w["bidder"] for w in public["award"]["winners"]}
        self.assertEqual(public["award"]["ties"], {"rule": "earliest submission", "of": 3, "places": {"b1": 1}})
        for b in {"b1", "b2", "b0"} - won:  # a losing bidder is named nowhere, not in the order either
            self.assertNotIn(f'"{b}"', r.path("public.json").read_text())
        for k, b in enumerate(["b1", "b2", "b0"]):
            code, text = run("verify-receipt", r.path("public.json"), r.receipts[b])
            self.assertEqual(code, 0, text)
            self.assertIn(f"entry {k + 1} of 3", text)


class SealedTest(unittest.TestCase):
    def test_reveal_must_match_the_commitment(self):
        r = Round(self, ["b0", "b1", "b2"], fee=5000, change="b1", no_nonce="b2")
        self.assertEqual(run("seal-log", r.path("auction.json"), r.log)[0], 0)
        code, text = run("close", r.path("auction.json"), r.path("bids"), r.path("round.json"), r.log)
        self.assertEqual(code, 0, text)
        self.assertIn("rejected b1: no commitment for this bid", text)
        self.assertIn("rejected b2: nonce.txt missing", text)
        data = json.loads(r.path("round.json").read_text())
        self.assertEqual(data["order"], ["b0"])

    def test_no_reveal_before_the_deadline_and_no_commitment_after(self):
        r = Round(self, ["b0", "b1"], fee=5000)
        code, text = run("close", r.path("auction.json"), r.path("bids"), r.path("round.json"), r.log)
        self.assertEqual(code, 1, text)
        self.assertIn("LogNotSealed", text)
        self.assertEqual(run("seal-log", r.path("auction.json"), r.log)[0], 0)
        late = {"auction": "tie", "commitment": "sha256:" + "0" * 64}
        r.path("late.json").write_text(json.dumps(late))
        code, text = run("receive", r.path("auction.json"), r.log, r.path("late.json"), r.path("late-receipt.json"))
        self.assertEqual(code, 1, text)
        self.assertIn("LogSealed", text)

    def test_a_reordered_log_is_detected(self):
        r = Round(self, ["b0", "b1", "b2"], fee=5000)
        self.assertEqual(run("seal-log", r.path("auction.json"), r.log)[0], 0)
        log = json.loads(r.log.read_text())
        self.assertEqual(sealed.log_issues(log, "tie", "log"), [])
        c = [e["commitment"] for e in log["entries"]]
        rebuilt = sealed.new_log("tie")  # the auctioneer moves b2 to the front and rebuilds the chain
        for x in (c[2], c[0], c[1]):
            sealed.receive(rebuilt, {"auction": "tie", "commitment": x}, "x")
        rebuilt["sealed"] = True
        self.assertEqual(sealed.log_issues(rebuilt, "tie", "log"), [])  # a valid chain, but
        r.log.write_text(json.dumps(rebuilt))
        code, text = run("verify-receipt", r.log, r.receipts["b0"])  # b0's receipt no longer matches
        self.assertEqual(code, 1, text)
        self.assertIn("ReceiptMismatch", text)
        swapped = json.loads(json.dumps(log))  # swapping entries without rebuilding breaks the chain
        swapped["entries"][0]["commitment"], swapped["entries"][1]["commitment"] = c[1], c[0]
        self.assertNotEqual(sealed.log_issues(swapped, "tie", "log"), [])

    def test_commitment_hides_the_bid_and_binds_the_bidder(self):
        n = sealed.new_nonce()
        b = bid("b0", 5000)
        c = sealed.commit_file("tie", b, n)["commitment"]
        self.assertRegex(c, r"^sha256:[0-9a-f]{64}$")
        self.assertNotEqual(c, sealed.commit_file("tie", dict(b, bidder="b1"), n)["commitment"])
        self.assertNotEqual(c, sealed.commit_file("tie", b, sealed.new_nonce())["commitment"])


if __name__ == "__main__":
    unittest.main()
