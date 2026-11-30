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
from auction.cli import confirmation, main  # noqa: E402
from auction.model import parse_auction  # noqa: E402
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


class TreeTest(unittest.TestCase):
    def test_atom_labels_match_explain(self):
        a = auction()
        (_, expr), = [b for b in bids_of(ROUND, a) if b[0].bidder == "acme"]
        self.assertEqual([l for l, _ in winner.atoms(expr)], ["1.1", "1.2", "2"])

    def test_xor_and_or(self):
        a = auction()
        (_, expr), = [b for b in bids_of(ROUND, a) if b[0].bidder == "acme"]
        self.assertTrue(winner.respects_tree(expr, {"1.2", "2"}))
        self.assertTrue(winner.respects_tree(expr, set()))
        self.assertFalse(winner.respects_tree(expr, {"1.1", "1.2"}))


class CloseTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.bids = Path(self._tmp.name) / "bids"
        shutil.copytree(EX / "round" / "bids", self.bids)

    def tearDown(self):
        self._tmp.cleanup()

    def test_example_round(self):
        data, issues = winner.close(auction(), str(self.bids))
        self.assertEqual(issues, [])
        self.assertEqual(data, ROUND)

    def test_bid_changed_after_confirmation_is_rejected(self):
        p = self.bids / "bora" / "bid.json"
        p.write_text(p.read_text().replace("1650000", "1550000"))
        data, _ = winner.close(auction(), str(self.bids))
        self.assertEqual([b["bidder"] for b in data["bids"]], ["acme", "carla"])
        self.assertEqual(data["rejected"][0]["folder"], "bora")
        self.assertIn("changed after confirmation", data["rejected"][0]["reason"])

    def test_bid_in_someone_elses_folder_is_rejected(self):
        shutil.rmtree(self.bids / "carla")
        shutil.copytree(self.bids / "bora", self.bids / "carla")
        data, _ = winner.close(auction(), str(self.bids))
        self.assertIn("submitted in folder 'carla'", data["rejected"][0]["reason"])

    def test_missing_confirmation_is_rejected(self):
        (self.bids / "acme" / "confirm.txt").unlink()
        data, _ = winner.close(auction(), str(self.bids))
        self.assertEqual(data["rejected"], [{"folder": "acme", "reason": "bid.json or confirm.txt missing"}])


class LoadBidsTest(unittest.TestCase):
    def test_tampered_round_file(self):
        bad = copy.deepcopy(ROUND)
        bad["bids"][1]["bid"]["bid"]["bids"][0]["price"] = 1
        _, issues = winner.load_bids(bad, auction(), "round.json")
        self.assertEqual(codes(issues), ["InvalidRound"])

    def test_two_bids_of_one_bidder(self):
        bad = copy.deepcopy(ROUND)
        bad["bids"].append(bad["bids"][0])
        _, issues = winner.load_bids(bad, auction(), "round.json")
        self.assertEqual(codes(issues), ["InvalidRound"])


@unittest.skipUnless(HAVE_HIGHS, "highspy not installed (pip install -r requirements.txt)")
class SolveTest(unittest.TestCase):
    def test_example_round(self):
        a = auction()
        award = winner.solve(a, bids_of(ROUND, a), winner.round_hash(ROUND))
        self.assertEqual(award["status"], "optimal")
        self.assertEqual(award["total"], 3730000)
        self.assertEqual({w["bidder"]: [x["atom"] for x in w["atoms"]] for w in award["winners"]},
                         {"acme": ["1.2"], "bora": ["2"], "carla": ["2"]})
        self.assertEqual(award, json.loads((EX / "round" / "award.json").read_text()))

    def test_infeasible(self):
        data = copy.deepcopy(AUCTION_DATA)
        data["items"][2]["quantity"] = 10
        data["items"][0]["quantity"] = 20
        a = auction(data)
        only_acme = dict(ROUND, bids=ROUND["bids"][:1])
        award = winner.solve(a, bids_of(only_acme, a), "r")
        self.assertEqual((award["status"], award["winners"], award["total"]), ("infeasible", [], 0))
        self.assertEqual(winner.check_award(a, bids_of(only_acme, a), "r", award, "award.json"), [])

    def test_matches_brute_force_on_random_rounds(self):
        rng = random.Random(20261130)
        for case in range(60):
            kind = "procurement" if case % 2 == 0 else "sale"
            a, round_data = random_round(rng, kind)
            bids = bids_of(round_data, a)
            award = winner.solve(a, bids, "r")
            best = brute_force(a, bids)
            if best is None:
                self.assertEqual(award["status"], "infeasible", case)
            else:
                self.assertEqual(award["status"], "optimal", case)
                self.assertEqual(award["total"], best, case)
                self.assertEqual(winner.check_award(a, bids, "r", award, "award.json"), [], case)


def random_round(rng, kind):
    items = [{"id": f"i{k}", "name": f"Item {k}", "unit": "units", "quantity": rng.randint(2, 6)} for k in range(3)]
    data = {"id": "rnd", "title": "random", "kind": kind, "currency": "EUR", "minorUnits": 2,
            "items": items, "rules": {"maxDepth": 2, "maxAtoms": 50, "operators": ["Or", "Xor"]}}
    a = auction(data)

    def atom():
        chosen = rng.sample(items, rng.randint(1, 2))
        return {"type": "Atomic", "bundle": {it["id"]: rng.randint(1, it["quantity"]) for it in chosen},
                "price": rng.randint(1, 5000)}

    def expr(depth):
        if depth == 0 or rng.random() < 0.4:
            return atom()
        return {"type": rng.choice(["Or", "Xor"]), "bids": [expr(depth - 1) for _ in range(rng.randint(2, 3))]}

    entries = []
    for b in range(rng.randint(1, 4)):
        bid = {"auction": "rnd", "bidder": f"b{b}", "bid": expr(2)}
        entries.append({"bidder": f"b{b}", "hash": bid_hash(bid), "bid": bid})
    return a, {"auction": "rnd", "bids": entries, "rejected": []}


def brute_force(a, bids):
    """Best total over every combination of atoms, by enumeration (small rounds only)."""
    labelled = [(e.bidder, expr, label, at) for e, expr in bids for label, at in winner.atoms(expr)]
    best = None
    for mask in itertools.product((0, 1), repeat=len(labelled)):
        chosen = {}
        used = {it.id: 0 for it in a.items}
        total = 0
        for on, (bidder, _, label, at) in zip(mask, labelled):
            if on:
                chosen.setdefault(bidder, set()).add(label)
                total += at.price
                for i, q in at.bundle:
                    used[i] += q
        if not all(winner.respects_tree(expr, chosen.get(e.bidder, set())) for e, expr in bids):
            continue
        if a.kind == "procurement":
            if any(used[it.id] < it.quantity for it in a.items):
                continue
            best = total if best is None else min(best, total)
        else:
            if any(used[it.id] > it.quantity for it in a.items):
                continue
            best = total if best is None else max(best, total)
    return best


class CheckAwardTest(unittest.TestCase):
    def setUp(self):
        self.a = auction()
        self.bids = bids_of(ROUND, self.a)
        self.rh = winner.round_hash(ROUND)
        self.award = json.loads((EX / "round" / "award.json").read_text())

    def check(self, award):
        return codes(winner.check_award(self.a, self.bids, self.rh, award, "award.json"))

    def test_example_passes(self):
        self.assertEqual(self.check(self.award), [])

    def test_two_xor_options_of_one_bidder(self):
        bad = copy.deepcopy(self.award)
        acme = bad["winners"][0]
        acme["atoms"].append({"atom": "1.1", "bundle": {"muc-vie": 10}, "price": 950000})
        acme["total"] += 950000
        bad["total"] += 950000
        self.assertEqual(self.check(bad), ["TreeViolated"])

    def test_demand_not_covered(self):
        bad = copy.deepcopy(self.award)
        carla = bad["winners"][2]
        bad["total"] -= carla["total"]
        del bad["winners"][2]
        self.assertEqual(self.check(bad), ["NotCovered"])

    def test_wrong_total(self):
        bad = copy.deepcopy(self.award)
        bad["total"] += 1
        self.assertEqual(self.check(bad), ["WrongTotal"])

    def test_price_not_as_bid(self):
        bad = copy.deepcopy(self.award)
        bad["winners"][1]["atoms"][0]["price"] = 1700000
        self.assertIn("UnknownAtom", self.check(bad))

    def test_other_round(self):
        bad = dict(self.award, round="sha256:0")
        self.assertEqual(self.check(bad), ["AwardMismatch"])

    def test_unknown_winner(self):
        bad = copy.deepcopy(self.award)
        bad["winners"][0]["bidder"] = "mallory"
        self.assertIn("UnknownWinner", self.check(bad))


@unittest.skipUnless(HAVE_HIGHS, "highspy not installed")
class RoundCliTest(unittest.TestCase):
    def test_report_matches_committed_example(self):
        out, err = io.StringIO(), io.StringIO()
        code = main(["report", str(EX / "auction.json"), str(EX / "round/round.json"), str(EX / "round/award.json")], out, err)
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue(), (EX / "round" / "report.md").read_text())


if __name__ == "__main__":
    unittest.main()
