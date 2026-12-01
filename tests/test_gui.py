import http.client
import io
import json
import os
import shutil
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


class GuiApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        ws = Path(cls._tmp.name)
        for d in ("auction", "bin", "docs", "ase"):
            shutil.copytree(ROOT / d, ws / d, ignore=shutil.ignore_patterns("__pycache__"))
        cls.ws = ws
        server.ROOT, server.AUCTIONS = ws, ws / "auctions"
        os.environ["ASE"] = str(ROOT / "tests" / "fake_ase.py")
        os.environ["ASE_RECORDS"] = str(ws / "records")
        os.environ["FAKE_ASE_BID"] = str(EX / "bids" / "acme" / "bid.json")
        cls.httpd = server.serve(0)
        cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls._tmp.cleanup()

    def setUp(self):
        shutil.rmtree(self.ws / "auctions", ignore_errors=True)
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

    def create(self):
        status, body = self.call("POST", "/api/auctions", {"announcement": (EX / "auction.json").read_text()})
        self.assertEqual(status, 201, body)
        return body["id"]

    def translate(self, aid, bidder="acme"):
        self.call("POST", f"/api/auction/{aid}/request", {"request": "950 per load", "bidder": bidder})
        _, plan = self.call("POST", f"/api/auction/{aid}/plan", {"bidder": bidder})
        _, job = self.call("POST", f"/api/auction/{aid}/translate", {"bidder": bidder, "approvedHash": plan["hash"]})
        for _ in range(100):
            _, j = self.call("GET", f"/api/job/{job['job']}")
            if j["state"] != "running":
                return j
            time.sleep(0.1)
        self.fail("job did not finish")

    # --- the happy path

    def test_bid_confirm_export(self):
        aid = self.create()
        self.assertEqual(self.translate(aid)["state"], "done")
        _, s = self.call("GET", f"/api/auction/{aid}")
        self.assertEqual(s["status"], "bid")
        expected = bid_hash(json.loads((self.ws / "auctions" / aid / "bid" / "bid.json").read_text()))
        self.assertEqual(s["bid"]["hash"], expected)
        mv = next(o for o in s["bid"]["offers"] if o["item"] == "muc-vie")
        self.assertEqual(mv["curve"][10]["price"], 900000)  # 10 loads with the volume discount
        self.assertIn("50.00 EUR off EVERY unit", " ".join(r["then"] for r in s["bid"]["rules"]))
        status, s = self.call("POST", f"/api/auction/{aid}/confirm", {"hash": expected})
        self.assertEqual((status, s["status"]), (200, "confirmed"))
        status, data = self.call("GET", f"/api/auction/{aid}/export")
        self.assertEqual(status, 200)
        names = sorted(zipfile.ZipFile(io.BytesIO(data)).namelist())
        self.assertEqual(names, ["acme/bid.json", "acme/confirm.txt"])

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

    def test_confirm_requires_the_hash_that_was_shown(self):
        aid = self.create()
        self.translate(aid)
        status, body = self.call("POST", f"/api/auction/{aid}/confirm", {"hash": "sha256:" + "0" * 64})
        self.assertEqual(status, 409)
        self.assertFalse((self.ws / "auctions" / aid / "bid" / "confirm.txt").exists())

    def test_changed_bid_cannot_be_confirmed_with_the_old_hash(self):
        aid = self.create()
        self.translate(aid)
        _, s = self.call("GET", f"/api/auction/{aid}")
        p = self.ws / "auctions" / aid / "bid" / "bid.json"
        p.write_text(p.read_text().replace("95000", "94000"))
        status, _ = self.call("POST", f"/api/auction/{aid}/confirm", {"hash": s["bid"]["hash"]})
        self.assertEqual(status, 409)

    def test_translate_needs_the_approved_procedure(self):
        aid = self.create()
        self.call("POST", f"/api/auction/{aid}/request", {"request": "x", "bidder": "acme"})
        status, _ = self.call("POST", f"/api/auction/{aid}/translate", {"bidder": "acme"})
        self.assertEqual(status, 400)
        _, job = self.call("POST", f"/api/auction/{aid}/translate", {"bidder": "acme", "approvedHash": "f" * 64})
        for _ in range(100):
            _, j = self.call("GET", f"/api/job/{job['job']}")
            if j["state"] != "running":
                break
            time.sleep(0.1)
        self.assertEqual(j["state"], "failed")
        self.assertIn("approve it again", j["error"])
        self.assertFalse((self.ws / "auctions" / aid / "bid" / "bid.json").exists())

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
        self.assertEqual(len(list((self.ws / "auctions" / aid / "bid" / "history").iterdir())), 1)

    def test_invalid_and_duplicate_announcement(self):
        status, body = self.call("POST", "/api/auctions", {"announcement": '{"id": "x"}'})
        self.assertEqual(status, 422)
        self.create()
        status, _ = self.call("POST", "/api/auctions", {"announcement": (EX / "auction.json").read_text()})
        self.assertEqual(status, 409)

    def test_ids_are_checked_before_paths(self):
        self.assertEqual(self.call("GET", "/api/auction/..%2f..%2fetc")[0], 400)
        aid = self.create()
        status, _ = self.call("POST", f"/api/auction/{aid}/request", {"request": "x", "bidder": "../evil"})
        self.assertEqual(status, 400)

    def test_foreign_host_is_refused(self):
        self.assertEqual(self.call("GET", "/api/auctions", host="evil.example:80")[0], 403)

    def test_post_without_gui_header_is_refused(self):
        aid = self.create()
        status, _ = self.call("POST", f"/api/auction/{aid}/request", {"request": "x", "bidder": "acme"},
                              headers={"X-Auction-Gui": "0"})
        self.assertEqual(status, 403)

    def test_static_files_only_from_static(self):
        self.assertEqual(self.call("GET", "/static/..%2fserver.py")[0], 404)
        status, data = self.call("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b"app.js", data)


if __name__ == "__main__":
    unittest.main()
