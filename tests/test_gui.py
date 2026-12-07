import http.client
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "gui"))

import server  # noqa: E402
from auction.canonical import bid_hash  # noqa: E402

EX = ROOT / "examples" / "lanes"
FAKE = ROOT / "tests" / "fake_ase.py"


def fake_ase(ws: Path) -> str:
    """The stand-in for ase as something subprocess can start, also on Windows (no shebangs there)."""
    if os.name != "nt":
        return str(FAKE)
    wrapper = ws / "fake_ase.cmd"
    wrapper.write_text(f'@"{sys.executable}" "{FAKE}" %*\r\n')
    return str(wrapper)


def prefix(digest: str) -> str:
    return digest.removeprefix("sha256:")[:8]


class GuiApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        ws = Path(cls._tmp.name)
        for d in ("auction", "bin", "docs", "ase"):
            shutil.copytree(ROOT / d, ws / d, ignore=shutil.ignore_patterns("__pycache__"))
        cls.ws = ws
        server.ROOT, server.AUCTIONS = ws, ws / "auctions"
        os.environ["ASE"] = fake_ase(ws)
        os.environ["ASE_RECORDS"] = tempfile.mkdtemp(prefix="gui-records-")  # outside the workspace, as ase requires
        os.environ["FAKE_ASE_BID"] = str(EX / "bids" / "acme" / "bid.json")
        os.environ["FAKE_ASE_GATE"] = str(ws / "gate")
        cls.httpd = server.serve(0)
        cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls._tmp.cleanup()

    def setUp(self):
        shutil.rmtree(self.ws / "auctions", ignore_errors=True)
        (self.ws / "gate").unlink(missing_ok=True)
        os.environ["FAKE_ASE_MODE"] = "bid"

    def call(self, method, path, body=None, headers=None, host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        h = {"Host": host or f"127.0.0.1:{self.port}"}
        if method == "POST":
            h.update({"Content-Type": "application/json", "X-Auction-Gui": "1"})
        h.update(headers or {})
        c.request(method, path, body=json.dumps(body or {}) if method == "POST" else None, headers=h)
        r = c.getresponse()
        data = r.read()
        ctype = r.getheader("Content-Type") or ""
        return r.status, (json.loads(data) if ctype.startswith("application/json") else data)

    def create(self, announcement=None):
        text = announcement if announcement is not None else (EX / "auction.json").read_text()
        status, body = self.call("POST", "/api/auctions", {"announcement": text})
        self.assertEqual(status, 201, body)
        return body["id"]

    def start(self, aid, bidder="acme"):
        self.call("POST", f"/api/auction/{aid}/request", {"request": "950 per load", "bidder": bidder})
        _, plan = self.call("POST", f"/api/auction/{aid}/plan", {"bidder": bidder})
        status, job = self.call("POST", f"/api/auction/{aid}/translate", {"bidder": bidder, "approvedHash": plan["hash"]})
        self.assertEqual(status, 200, job)
        return job["job"]

    def wait(self, job):
        for _ in range(200):
            _, j = self.call("GET", f"/api/job/{job}")
            if j["state"] != "running":
                return j
            time.sleep(0.1)
        self.fail("job did not finish")

    def translate(self, aid, bidder="acme"):
        return self.wait(self.start(aid, bidder))

    def bid_dir(self, aid):
        return self.ws / "auctions" / aid / "bid"

    def file_hash(self, aid):
        return bid_hash(json.loads((self.bid_dir(aid) / "bid.json").read_text()))

    # --- the happy path

    def test_bid_confirm_export(self):
        aid = self.create()
        self.assertEqual(self.translate(aid)["state"], "done")
        _, s = self.call("GET", f"/api/auction/{aid}")
        self.assertEqual(s["status"], "bid")
        expected = self.file_hash(aid)
        self.assertEqual(s["bid"]["hash"], expected)
        mv = next(o for o in s["bid"]["offers"] if o["item"] == "muc-vie")
        self.assertEqual(mv["curve"][10]["price"], 900000)  # 10 loads with the volume discount
        self.assertFalse(mv["sampled"])
        self.assertIn("50.00 EUR off EVERY unit", " ".join(r["then"] for r in s["bid"]["rules"]))
        # the same rule as data, for the German sentences
        volume = next(r for r in s["bid"]["rules"] if r["id"] == "volume-mv")
        # amounts as strings of digits: a JSON number above 2**53 would lose digits in the page
        self.assertEqual((volume["effect"]["kind"], volume["effect"]["perUnit"]), ("TotalQuantityDiscount", "5000"))
        self.assertEqual(volume["conditions"][0]["atLeast"], 10)
        status, s = self.call("POST", f"/api/auction/{aid}/confirm", {"hash": expected, "prefix": prefix(expected)})
        self.assertEqual((status, s["status"]), (200, "confirmed"))
        status, data = self.call("GET", f"/api/auction/{aid}/export")
        self.assertEqual(status, 200)
        names = sorted(zipfile.ZipFile(io.BytesIO(data)).namelist())
        self.assertEqual(names, ["acme/bid.json", "acme/confirm.txt"])

    def test_sealed_submission(self):
        """Seal the signed bid: commit.json to send, nonce.txt kept; the buyer's receipt is checked
        against the commitment; the export becomes the reveal, with nonce.txt. A new bid moves all of
        it into the history."""
        from auction import sealed
        aid = self.create()
        self.translate(aid)
        expected = self.file_hash(aid)
        self.assertEqual(self.call("POST", f"/api/auction/{aid}/seal", {})[0], 409)  # not signed yet
        self.call("POST", f"/api/auction/{aid}/confirm", {"hash": expected, "prefix": prefix(expected)})
        status, s = self.call("POST", f"/api/auction/{aid}/seal", {})
        self.assertEqual(status, 200, s)
        nonce = (self.bid_dir(aid) / "nonce.txt").read_text().strip()
        data = json.loads((self.bid_dir(aid) / "bid.json").read_text())
        self.assertEqual(s["sealed"]["commitment"], sealed.commitment(aid, "acme", expected, nonce))
        self.assertEqual(self.call("POST", f"/api/auction/{aid}/seal", {})[0], 409)  # the nonce is never replaced
        status, commit = self.call("GET", f"/api/auction/{aid}/commit")
        self.assertEqual((status, commit), (200, sealed.commit_file(aid, data, nonce)))
        log = sealed.new_log(aid)  # what the buyer does
        receipt, _ = sealed.receive(log, commit, "commit.json")
        wrong = dict(receipt, commitment="sha256:" + "2" * 64)
        self.assertEqual(self.call("POST", f"/api/auction/{aid}/receipt", {"receipt": wrong})[0], 409)
        status, s = self.call("POST", f"/api/auction/{aid}/receipt", {"receipt": receipt})
        self.assertEqual((status, s["sealed"]["receipt"]), (200, receipt))
        status, z = self.call("GET", f"/api/auction/{aid}/export")
        self.assertEqual(sorted(zipfile.ZipFile(io.BytesIO(z)).namelist()), ["acme/bid.json", "acme/confirm.txt", "acme/nonce.txt"])
        _, s = self.call("POST", f"/api/auction/{aid}/restart", {})
        self.assertIsNone(s["sealed"])
        self.assertFalse((self.bid_dir(aid) / "nonce.txt").exists())
        kept = next((self.ws / "auctions" / aid / "history").iterdir())
        self.assertTrue((kept / "nonce.txt").is_file() and (kept / "receipt.json").is_file())

    def test_questions(self):
        aid = self.create()
        os.environ["FAKE_ASE_MODE"] = "questions"
        self.translate(aid)
        _, s = self.call("GET", f"/api/auction/{aid}")
        self.assertEqual((s["status"], s["bid"]), ("questions", None))
        self.assertIn("above 10", s["questions"])

    def test_failed_run_is_reported(self):
        aid = self.create()
        os.environ["FAKE_ASE_MODE"] = "fail"
        j = self.translate(aid)
        self.assertEqual(j["state"], "failed")
        self.assertIn("exit code 3", j["error"])

    # --- what must not happen

    def test_record_log_inside_workspace_is_refused_before_the_run(self):
        aid = self.create()
        self.translate(aid)
        before = self.file_hash(aid)
        saved = os.environ["ASE_RECORDS"]
        os.environ["ASE_RECORDS"] = str(self.ws / "records")
        try:
            _, plan = self.call("POST", f"/api/auction/{aid}/plan", {"bidder": "acme"})
            status, body = self.call("POST", f"/api/auction/{aid}/translate", {"bidder": "acme", "approvedHash": plan["hash"]})
        finally:
            os.environ["ASE_RECORDS"] = saved
        self.assertEqual(status, 500)
        self.assertIn("inside the workspace", body["error"])
        _, s = self.call("GET", f"/api/auction/{aid}")
        self.assertEqual((s["status"], self.file_hash(aid)), ("bid", before))  # nothing archived, nothing locked
        self.assertEqual(self.translate(aid)["state"], "done")

    def test_confirm_requires_the_hash_that_was_shown(self):
        aid = self.create()
        self.translate(aid)
        zero = "sha256:" + "0" * 64
        status, body = self.call("POST", f"/api/auction/{aid}/confirm", {"hash": zero, "prefix": prefix(zero)})
        self.assertEqual(status, 409)
        self.assertFalse((self.bid_dir(aid) / "confirm.txt").exists())

    def test_confirm_requires_the_typed_prefix(self):
        aid = self.create()
        self.translate(aid)
        h = self.file_hash(aid)
        for body in ({"hash": h}, {"hash": h, "prefix": prefix(h)[:7] + "x"}, {"hash": h, "prefix": 12345678}):
            status, _ = self.call("POST", f"/api/auction/{aid}/confirm", body)
            self.assertEqual(status, 400, body)
        self.assertFalse((self.bid_dir(aid) / "confirm.txt").exists())

    def test_changed_bid_cannot_be_confirmed_with_the_old_hash(self):
        aid = self.create()
        self.translate(aid)
        _, s = self.call("GET", f"/api/auction/{aid}")
        p = self.bid_dir(aid) / "bid.json"
        p.write_text(p.read_text().replace("95000", "94000"))
        h = s["bid"]["hash"]
        status, _ = self.call("POST", f"/api/auction/{aid}/confirm", {"hash": h, "prefix": prefix(h)})
        self.assertEqual(status, 409)

    def test_questions_beside_a_bid_cannot_be_signed(self):
        """check-draft refuses questions.md and bid.json together; the GUI shows the questions, not the bid."""
        aid = self.create()
        os.environ["FAKE_ASE_MODE"] = "both"
        self.assertEqual(self.translate(aid)["state"], "failed")
        _, s = self.call("GET", f"/api/auction/{aid}")
        self.assertEqual((s["status"], s["bid"]), ("questions", None))
        h = self.file_hash(aid)
        status, _ = self.call("POST", f"/api/auction/{aid}/confirm", {"hash": h, "prefix": prefix(h)})
        self.assertEqual(status, 409)
        self.assertFalse((self.bid_dir(aid) / "confirm.txt").exists())

    def assert_rejected(self, aid, j):
        self.assertEqual(j["state"], "failed")
        self.assertIn("request.md", j["error"])
        self.assertEqual((self.bid_dir(aid) / "request.md").read_text(), "950 per load\n")
        _, s = self.call("GET", f"/api/auction/{aid}")
        self.assertEqual((s["status"], s["bid"]), ("request", None))
        # nothing the run left in bid/ stays there, not even its file at bid/history
        self.assertEqual(sorted(p.name for p in self.bid_dir(aid).iterdir()), ["bidder.txt", "request.md"])
        # history/ is outside bid/: the file the run put at bid/history is in nobody's way
        history = self.ws / "auctions" / aid / "history"
        rejected = [d for d in history.iterdir() if d.name.endswith("-rejected")]
        self.assertEqual(len(rejected), 1)
        self.assertTrue((rejected[0] / "bid.json").exists())

    def test_run_that_rewrites_the_request_is_rejected(self):
        aid = self.create()
        os.environ["FAKE_ASE_MODE"] = "tamper"
        self.assert_rejected(aid, self.translate(aid))

    def test_run_that_times_out_is_checked_too(self):
        aid = self.create()
        os.environ["FAKE_ASE_MODE"] = "hang"
        old, server.RUN_TIMEOUT = server.RUN_TIMEOUT, 3
        try:
            self.assert_rejected(aid, self.translate(aid))
        finally:
            server.RUN_TIMEOUT = old

    def test_bid_of_an_aborted_run_cannot_be_signed(self):
        aid = self.create()
        os.environ["FAKE_ASE_MODE"] = "abort"
        self.assertEqual(self.translate(aid)["state"], "failed")
        _, s = self.call("GET", f"/api/auction/{aid}")
        self.assertEqual((s["status"], s["bid"]), ("stale", None))
        self.assertIn("not the result of a completed translation", s["stale"])
        h = self.file_hash(aid)
        status, _ = self.call("POST", f"/api/auction/{aid}/confirm", {"hash": h, "prefix": prefix(h)})
        self.assertEqual(status, 409)

    def test_bid_for_another_bidder_cannot_be_signed(self):
        aid = self.create()
        os.environ["FAKE_ASE_MODE"] = "otherbidder"
        self.assertEqual(self.translate(aid)["state"], "done")
        _, s = self.call("GET", f"/api/auction/{aid}")
        self.assertEqual(s["status"], "stale")
        self.assertIn("someone-else", s["stale"])

    def test_bid_is_tied_to_the_offer_and_announcement_it_came_from(self):
        aid = self.create()
        self.translate(aid)
        req = self.bid_dir(aid) / "request.md"
        # changed by hand, outside the page
        req.write_bytes(b"1000 per load\n")
        _, s = self.call("GET", f"/api/auction/{aid}")
        self.assertEqual(s["status"], "stale")
        self.assertIn("your offer changed", s["stale"])
        req.write_bytes(b"950 per load\n")
        self.assertEqual(self.call("GET", f"/api/auction/{aid}")[1]["status"], "bid")
        ann = self.ws / "auctions" / aid / "auction.json"
        ann.write_text(ann.read_text().replace('"minorUnits": 2', '"minorUnits": 0'))
        _, s = self.call("GET", f"/api/auction/{aid}")
        self.assertEqual(s["status"], "stale")
        self.assertIn("announcement changed", s["stale"])
        # a bid.json that no translation here produced
        aid2 = "lanes-copy"
        a = json.loads((EX / "auction.json").read_text())
        a["id"] = aid2
        self.create(json.dumps(a))
        self.call("POST", f"/api/auction/{aid2}/request", {"request": "950 per load", "bidder": "acme"})
        bid = json.loads((EX / "bids" / "acme" / "bid.json").read_text())
        bid["auction"] = aid2
        (self.bid_dir(aid2) / "bid.json").write_text(json.dumps(bid))
        self.assertEqual(self.call("GET", f"/api/auction/{aid2}")[1]["status"], "stale")

    def test_a_signature_is_never_moved_away_by_saving(self):
        """Signed with bin/bid (no record of the source here): shown as signed and exportable, and
        neither saving nor translating moves it; any confirm.txt, matching or not, blocks both."""
        aid = self.create()
        self.call("POST", f"/api/auction/{aid}/request", {"request": "950 per load", "bidder": "acme"})
        bid = json.loads((EX / "bids" / "acme" / "bid.json").read_text())
        (self.bid_dir(aid) / "bid.json").write_text(json.dumps(bid))
        subprocess.run([sys.executable, str(ROOT / "bin" / "auction.py"), "confirm",
                        str(self.ws / "auctions" / aid / "auction.json"), str(self.bid_dir(aid) / "bid.json"),
                        str(self.bid_dir(aid) / "confirm.txt")], check=True, capture_output=True)
        _, s = self.call("GET", f"/api/auction/{aid}")
        self.assertEqual(s["status"], "confirmed")
        self.assertEqual(self.call("GET", f"/api/auction/{aid}/export")[0], 200)
        (self.bid_dir(aid) / "request.md").write_text("changed by hand\n")
        self.assertEqual(self.call("GET", f"/api/auction/{aid}")[1]["status"], "confirmed")
        (self.bid_dir(aid) / "confirm.txt").write_text("auction x\nbidder y\nhash z\n")  # not matching
        for action, body in (("request", {"request": "1000 per load", "bidder": "acme"}),
                             ("translate", {"bidder": "acme", "approvedHash": "x"})):
            status, _ = self.call("POST", f"/api/auction/{aid}/{action}", body)
            self.assertEqual(status, 409, action)
        self.assertTrue((self.bid_dir(aid) / "confirm.txt").exists())

    def test_saving_a_changed_offer_retires_the_old_bid(self):
        aid = self.create()
        self.translate(aid)
        _, s = self.call("POST", f"/api/auction/{aid}/request", {"request": "950 per load", "bidder": "acme"})
        self.assertEqual(s["status"], "bid")  # saved unchanged: the bid still belongs to it
        _, s = self.call("POST", f"/api/auction/{aid}/request", {"request": "1000 per load", "bidder": "acme"})
        self.assertEqual((s["status"], s["bid"]), ("request", None))
        self.assertTrue(any((d / "bid.json").exists() for d in (self.ws / "auctions" / aid / "history").iterdir()))

    def test_unsaved_bidder_id_is_not_used(self):
        aid = self.create()
        self.call("POST", f"/api/auction/{aid}/request", {"request": "950 per load", "bidder": "acme"})
        status, body = self.call("POST", f"/api/auction/{aid}/plan", {"bidder": "other"})
        self.assertEqual(status, 409, body)
        status, _ = self.call("POST", f"/api/auction/{aid}/translate", {"bidder": "other", "approvedHash": "x"})
        self.assertEqual(status, 409)

    def test_unreadable_result_leaves_the_page_usable(self):
        aid = self.create()
        os.environ["FAKE_ASE_MODE"] = "questions"
        self.translate(aid)
        (self.bid_dir(aid) / "questions.md").write_bytes(b"\xff\xfe broken")
        status, s = self.call("GET", f"/api/auction/{aid}")
        self.assertEqual((status, s["status"]), (200, "invalid"))
        self.assertEqual(self.call("POST", f"/api/auction/{aid}/restart", {})[1]["status"], "request")

    def test_run_that_leaves_a_confirmation_is_rejected(self):
        aid = self.create()
        os.environ["FAKE_ASE_MODE"] = "forge"
        j = self.translate(aid)
        self.assertEqual(j["state"], "failed")
        self.assertIn("confirm.txt", j["error"])
        self.assertFalse((self.bid_dir(aid) / "confirm.txt").exists())
        _, s = self.call("GET", f"/api/auction/{aid}")
        self.assertEqual(s["status"], "request")

    def test_nothing_is_shown_or_changed_while_a_translation_runs(self):
        aid = self.create()
        self.translate(aid)
        h = self.file_hash(aid)
        os.environ["FAKE_ASE_MODE"] = "gate"
        job = self.start(aid)
        _, s = self.call("GET", f"/api/auction/{aid}")
        self.assertEqual((s["status"], s["job"], s["bid"]), ("running", job, None))
        for action, body in (("confirm", {"hash": h, "prefix": prefix(h)}), ("restart", {}),
                             ("request", {"request": "other", "bidder": "acme"})):
            status, _ = self.call("POST", f"/api/auction/{aid}/{action}", body)
            self.assertEqual(status, 409, action)
        (self.ws / "gate").touch()
        self.assertEqual(self.wait(job)["state"], "done")
        _, s = self.call("GET", f"/api/auction/{aid}")
        self.assertEqual((s["status"], s["job"]), ("bid", None))
        self.assertEqual((self.bid_dir(aid) / "request.md").read_text(), "950 per load\n")

    def translate_bid(self, announcement, bid):
        """Create the auction and let the stand-in for ase 'translate' to exactly this bid."""
        aid = self.create(json.dumps(announcement))
        path = self.ws / f"{aid}-bid.json"
        path.write_text(json.dumps(bid))
        os.environ["FAKE_ASE_BID"] = str(path)
        try:
            self.assertEqual(self.translate(aid)["state"], "done")
        finally:
            os.environ["FAKE_ASE_BID"] = str(EX / "bids" / "acme" / "bid.json")
        return aid

    def test_large_quantities_stay_fast(self):
        a = json.loads((EX / "auction.json").read_text())
        a["id"], a["items"] = "bulk", [{"id": "grain", "name": "Grain", "unit": "kg", "quantity": 1_000_000}]
        bid = {"auction": "bulk", "bidder": "acme", "items": {"grain": {"price": 100, "max": 1_000_000}},
               "rules": [{"id": f"r{i}", "if": [{"type": "MinQuantity", "items": ["grain"], "atLeast": 1000 * (i + 1) + 7}],
                          "then": {"type": "TotalQuantityDiscount", "items": ["grain"], "perUnit": 1}} for i in range(6)],
               "exclusive": []}
        aid = self.translate_bid(a, bid)
        t = time.time()
        status, s = self.call("GET", f"/api/auction/{aid}")
        self.assertEqual(status, 200)
        self.assertLess(time.time() - t, 10)
        offer = s["bid"]["offers"][0]
        qs = [p["q"] for p in offer["curve"]]
        self.assertTrue(offer["sampled"])
        self.assertLessEqual(len(qs), server.CURVE_POINTS + 2 * 6 + 1 + server.CURVE_REFINE + 1)
        self.assertTrue({1006, 1007, 6006, 6007, 1_000_000} <= set(qs))  # each threshold and the one before
        t = time.time()
        _, listing = self.call("GET", "/api/auctions")
        self.assertLess(time.time() - t, 1)
        self.assertEqual(listing, [{"id": "bulk", "status": "bid"}])

    def test_sampled_chart_finds_breaks_between_samples(self):
        """A spend threshold moves with the per-unit markup, away from where base prices put it;
        every rule kind is present, with more units than the chart samples."""
        from auction.less import best_price
        from auction.model import parse_auction, parse_bid
        a = json.loads((EX / "auction.json").read_text())
        a["id"], a["items"] = "kinds", [{"id": "grain", "name": "Grain", "unit": "kg", "quantity": 3000}]
        MQ = lambda n: [{"type": "MinQuantity", "items": ["grain"], "atLeast": n}]  # noqa: E731
        bid = {"auction": "kinds", "bidder": "acme", "items": {"grain": {"price": 100, "max": 3000}}, "rules": [
            {"id": "mk", "if": MQ(1), "then": {"type": "Markup", "items": ["grain"], "perUnit": 37, "above": 0}},
            {"id": "spend", "if": [{"type": "MinSpend", "items": ["grain"], "atLeast": 200_000}],
             "then": {"type": "LumpSumDiscount", "amount": 5_000}},
            {"id": "inc", "if": MQ(1500), "then": {"type": "IncrementalDiscount", "items": ["grain"], "perUnit": 5, "above": 1499}},
            {"id": "tot", "if": MQ(2500), "then": {"type": "TotalQuantityDiscount", "items": ["grain"], "perUnit": 2}},
            {"id": "lump", "if": MQ(2900), "then": {"type": "LumpSumMarkup", "amount": 700}}], "exclusive": []}
        aid = self.translate_bid(a, bid)
        _, s = self.call("GET", f"/api/auction/{aid}")
        self.assertEqual(s["status"], "bid", s.get("stale") or s.get("invalid"))
        offer = s["bid"]["offers"][0]
        self.assertTrue(offer["sampled"])
        shown = {p["q"]: p["price"] for p in offer["curve"]}
        auction = parse_auction(a)[0]
        b = parse_bid(bid, auction)[0]
        full = [0] + [best_price(b, {"grain": q})[0] for q in range(1, 3001)]
        breaks = {q for q in range(1, 3000) if full[q + 1] - full[q] != full[q] - full[q - 1]}
        self.assertIn(1460, breaks)  # 200,000 / 137 per kg, not 200,000 / 100
        # the line drawn through the chart's points is the exact price at every quantity
        pts = sorted(shown.items())
        for (a, pa), (b, pb) in zip(pts, pts[1:]):
            self.assertEqual((pa, pb), (full[a], full[b]))
            for q in range(a + 1, b):
                self.assertEqual(pa * (b - q) + pb * (q - a), full[q] * (b - a), (a, q, b))

    def test_translate_needs_the_approved_procedure(self):
        aid = self.create()
        self.call("POST", f"/api/auction/{aid}/request", {"request": "x", "bidder": "acme"})
        status, _ = self.call("POST", f"/api/auction/{aid}/translate", {"bidder": "acme"})
        self.assertEqual(status, 400)
        _, job = self.call("POST", f"/api/auction/{aid}/translate", {"bidder": "acme", "approvedHash": "f" * 64})
        j = self.wait(job["job"])
        self.assertEqual(j["state"], "failed")
        self.assertIn("approve it again", j["error"])
        self.assertFalse((self.bid_dir(aid) / "bid.json").exists())

    def test_export_only_when_confirmed(self):
        aid = self.create()
        self.translate(aid)
        status, _ = self.call("GET", f"/api/auction/{aid}/export")
        self.assertEqual(status, 409)

    def test_restart_keeps_history(self):
        aid = self.create()
        self.translate(aid)
        _, s = self.call("POST", f"/api/auction/{aid}/restart", {})
        self.assertEqual(s["status"], "request")
        self.assertEqual(len(list((self.ws / "auctions" / aid / "history").iterdir())), 1)

    def test_invalid_and_duplicate_announcement(self):
        status, body = self.call("POST", "/api/auctions", {"announcement": '{"id": "x"}'})
        self.assertEqual(status, 422)
        self.create()
        status, _ = self.call("POST", "/api/auctions", {"announcement": (EX / "auction.json").read_text()})
        self.assertEqual(status, 409)

    def test_ids_are_checked_before_paths(self):
        self.assertEqual(self.call("GET", "/api/auction/..%2f..%2fetc")[0], 400)
        aid = self.create()
        for bidder in ("../evil", "acme\n"):
            status, _ = self.call("POST", f"/api/auction/{aid}/request", {"request": "x", "bidder": bidder})
            self.assertEqual(status, 400, repr(bidder))

    def test_only_loopback_hosts(self):
        self.assertEqual(self.call("GET", "/api/auctions", host="evil.example:80")[0], 403)
        self.assertEqual(self.call("GET", "/api/auctions", host="127.0.0.1.evil.example")[0], 403)
        self.assertEqual(self.call("GET", "/api/auctions", host="localhost:80x")[0], 403)
        for host in ("127.0.0.1:9000", "localhost", "[::1]:8765"):  # docker -p may map another port
            self.assertEqual(self.call("GET", "/api/auctions", host=host)[0], 200, host)

    def test_post_without_gui_header_is_refused(self):
        aid = self.create()
        status, _ = self.call("POST", f"/api/auction/{aid}/request", {"request": "x", "bidder": "acme"},
                              headers={"X-Auction-Gui": "0"})
        self.assertEqual(status, 403)

    def test_bad_requests_are_answered(self):
        for length in ("-1", "abc"):
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
            c.putrequest("POST", "/api/auctions", skip_host=True)
            for k, v in (("Host", f"127.0.0.1:{self.port}"), ("Content-Type", "application/json"),
                         ("X-Auction-Gui", "1"), ("Content-Length", length)):
                c.putheader(k, v)
            c.endheaders()
            r = c.getresponse()
            self.assertEqual((r.status, json.loads(r.read())["error"]), (400, "invalid Content-Length"))
        aid = self.create()
        (self.bid_dir(aid) / "request.md").write_bytes(b"\xff\xfe broken")
        status, body = self.call("GET", f"/api/auction/{aid}")
        self.assertEqual(status, 422)
        self.assertIn("UTF-8", body["error"])

    def test_static_files_only_from_static(self):
        self.assertEqual(self.call("GET", "/static/..%2fserver.py")[0], 404)
        status, data = self.call("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b"app.js", data)


def posix_bash() -> str | None:
    """A bash that runs scripts with python3 (on Windows the bash on PATH may be WSL's launcher)."""
    for cand in (shutil.which("bash"), "C:/Program Files/Git/bin/bash.exe"):
        if not cand or not Path(cand).exists():
            continue
        try:
            r = subprocess.run([cand, "-c", "command -v python3 >/dev/null && echo ok"], capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=20)
        except (OSError, subprocess.SubprocessError):
            continue
        if r.stdout.strip() == "ok":
            return cand
    return None


BASH = posix_bash()


@unittest.skipUnless(BASH, "needs bash with python3")
class BinBidTest(unittest.TestCase):
    """bin/bid with the stand-in for ase: signs only the hash it showed, refuses a tampered run."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        ws = self.ws = Path(self._tmp.name)
        for d in ("auction", "bin", "docs", "ase"):
            shutil.copytree(ROOT / d, ws / d, ignore=shutil.ignore_patterns("__pycache__"))
        self.bid = ws / "auctions" / "lanes-2027-q1" / "bid"
        self.bid.mkdir(parents=True)
        shutil.copy(EX / "auction.json", self.bid.parent / "auction.json")
        (self.bid / "request.md").write_text("950 per load\n")
        data = json.loads((EX / "bids" / "acme" / "bid.json").read_text())
        self.hash = bid_hash(data)  # the stand-in writes this bid for lanes-2027-q1/acme
        self.env = dict(os.environ, ASE=FAKE.as_posix(), ASE_RECORDS=Path(tempfile.mkdtemp(prefix="bid-records-")).as_posix(),
                        FAKE_ASE_BID=(EX / "bids" / "acme" / "bid.json").as_posix())

    def tearDown(self):
        self._tmp.cleanup()

    def run_bid(self, mode, answer):
        self.env["FAKE_ASE_MODE"] = mode
        return subprocess.run([BASH, (self.ws / "bin" / "bid").as_posix(), "lanes-2027-q1", "acme"],
                              input=answer + "\n", env=self.env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=120)

    def test_prompt_does_not_give_the_answer_and_signs_the_shown_hash(self):
        r = self.run_bid("bid", prefix(self.hash))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn(prefix(self.hash) + "…", r.stdout)
        self.assertIn(f"confirmed {self.hash}", r.stdout)
        self.assertIn(f"hash {self.hash}", (self.bid / "confirm.txt").read_text())

    def test_wrong_prefix_signs_nothing(self):
        r = self.run_bid("bid", "00000000")
        self.assertIn("not confirmed", r.stdout)
        self.assertFalse((self.bid / "confirm.txt").exists())

    def test_run_that_rewrites_the_request_is_rejected(self):
        for mode in ("tamper", "forge"):
            r = self.run_bid(mode, prefix(self.hash))
            self.assertEqual(r.returncode, 1, mode + r.stdout + r.stderr)
            self.assertIn("only you may write", r.stderr)
            self.assertEqual((self.bid / "request.md").read_text(), "950 per load\n")
            self.assertFalse((self.bid / "confirm.txt").exists())
            self.assertEqual(sorted(p.name for p in self.bid.iterdir()), ["request.md"], mode)
            rejected = [d for d in (self.bid.parent / "history").iterdir() if d.name.endswith("-rejected")]
            self.assertTrue(any((d / "bid.json").exists() for d in rejected), mode)


if __name__ == "__main__":
    unittest.main()
