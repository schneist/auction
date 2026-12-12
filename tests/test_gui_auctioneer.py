import base64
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

EX = ROOT / "examples" / "lanes"
ANNOUNCEMENT = json.loads((EX / "auction.json").read_text())

try:
    import highspy  # noqa: F401
    HAVE_HIGHS = True
except ImportError:
    HAVE_HIGHS = False


def bid_zip(bidder, files=None, folder=None):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        src = EX / "round" / "bids" / (folder or bidder)
        for name in files or ("bid.json", "confirm.txt"):
            z.writestr(f"{bidder}/{name}" if "/" not in name else name,
                       (src / Path(name).name).read_bytes() if (src / Path(name).name).exists() else b"x")
    return base64.b64encode(buf.getvalue()).decode()


class AuctioneerApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        ws = Path(cls._tmp.name)
        for d in ("auction", "bin", "docs", "ase"):
            shutil.copytree(ROOT / d, ws / d, ignore=shutil.ignore_patterns("__pycache__"))
        cls.ws = ws
        cls.httpd = server.serve(0)
        cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        server.ROLE = "supplier"
        cls._tmp.cleanup()

    def setUp(self):
        server.ROOT, server.AUCTIONS, server.ROLE = self.ws, self.ws / "auctions", "auctioneer"
        os.environ["ASE"] = str(ROOT / "tests" / "fake_ase.py")
        os.environ["ASE_RECORDS"] = tempfile.mkdtemp(prefix="gui-records-")
        shutil.rmtree(self.ws / "auctions", ignore_errors=True)
        shutil.rmtree(self.ws / "public", ignore_errors=True)

    def call(self, method, path, body=None, host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        h = {"Host": host or f"127.0.0.1:{self.port}"}
        if method == "POST":
            h.update({"Content-Type": "application/json", "X-Auction-Gui": "1"})
        c.request(method, path, body=json.dumps(body or {}) if method == "POST" else None, headers=h)
        r = c.getresponse()
        data = r.read()
        return r.status, (json.loads(data) if (r.getheader("Content-Type") or "").startswith("application/json") else data)

    def announce(self):
        status, s = self.call("POST", "/api/announcement", {"announcement": ANNOUNCEMENT})
        self.assertEqual(status, 200, s)
        return s["auction"]["id"]

    def import_all(self, aid):
        for b in ("acme", "bora", "carla"):
            status, s = self.call("POST", f"/api/auction/{aid}/import", {"zip": bid_zip(b)})
            self.assertEqual(status, 200, s)
        return s

    def run_round(self, aid):
        _, p = self.call("POST", f"/api/auction/{aid}/plan", {})
        status, job = self.call("POST", f"/api/auction/{aid}/run", {"approvedHash": p["hash"]})
        self.assertEqual(status, 200, job)
        for _ in range(300):
            _, j = self.call("GET", f"/api/job/{job['job']}")
            if j["state"] != "running":
                return j
            time.sleep(0.1)
        self.fail("round did not finish")

    # --- announcement

    def test_validate_reports_issues(self):
        bad = dict(ANNOUNCEMENT, currency="eur", items=[])
        _, r = self.call("POST", "/api/announcement/validate", {"announcement": bad})
        self.assertFalse(r["ok"])
        self.assertTrue(any("currency" in i for i in r["issues"]))
        self.assertTrue(any("items" in i for i in r["issues"]))
        status, _ = self.call("POST", "/api/announcement", {"announcement": bad})
        self.assertEqual(status, 422)

    def test_announcement_locked_once_bids_arrive(self):
        aid = self.announce()
        self.assertEqual(self.call("POST", "/api/announcement", {"announcement": ANNOUNCEMENT})[0], 200)  # no bids yet
        self.call("POST", f"/api/auction/{aid}/import", {"zip": bid_zip("acme")})
        self.assertEqual(self.call("POST", "/api/announcement", {"announcement": ANNOUNCEMENT})[0], 409)

    def test_download_announcement(self):
        aid = self.announce()
        status, data = self.call("GET", f"/api/auction/{aid}/download/announcement")
        self.assertEqual((status, data["id"]), (200, aid))

    # --- inbox

    def test_import_and_reject_changed_bid(self):
        aid = self.announce()
        s = self.import_all(aid)
        self.assertEqual([(b["bidder"], b["status"]) for b in s["bids"]],
                         [("acme", "accepted"), ("bora", "accepted"), ("carla", "accepted")])
        acme = next(b for b in s["bids"] if b["bidder"] == "acme")
        self.assertEqual(len(acme["view"]["offers"]), 3)
        p = self.ws / "auctions" / aid / "bids" / "bora" / "bid.json"
        p.write_text(p.read_text().replace("92000", "91000"))
        _, s = self.call("GET", f"/api/auction/{aid}")
        bora = next(b for b in s["bids"] if b["bidder"] == "bora")
        self.assertEqual(bora["status"], "rejected")
        self.assertIn("changed after confirmation", bora["reason"])

    def test_import_refuses_anything_but_one_bidders_two_files(self):
        aid = self.announce()
        cases = [
            {"zip": "not base64!"},
            {"zip": base64.b64encode(b"not a zip").decode()},
            {"zip": bid_zip("acme", files=["bid.json", "confirm.txt", "evil.sh"])},
            {"zip": bid_zip("acme", files=["bid.json", "confirm.txt", "bora/bid.json"])},
            {"zip": bid_zip("acme", files=["bid.json"])},
            {"zip": bid_zip("..", files=["../bid.json", "../confirm.txt"], folder="acme")},
            {"zip": bid_zip("Acme", folder="acme")},
        ]
        for body in cases:
            status, r = self.call("POST", f"/api/auction/{aid}/import", body)
            self.assertEqual(status, 400, (body["zip"][:20], r))
        self.assertFalse((self.ws / "auctions" / aid / "bids").exists() and any((self.ws / "auctions" / aid / "bids").iterdir()))

    def test_duplicate_import_and_remove(self):
        aid = self.announce()
        self.call("POST", f"/api/auction/{aid}/import", {"zip": bid_zip("acme")})
        self.assertEqual(self.call("POST", f"/api/auction/{aid}/import", {"zip": bid_zip("acme")})[0], 409)
        status, s = self.call("POST", f"/api/auction/{aid}/remove", {"bidder": "acme"})
        self.assertEqual((status, s["bids"]), (200, []))
        self.assertEqual(len(list((self.ws / "auctions" / aid / "bids-removed").iterdir())), 1)

    def test_run_needs_an_accepted_bid(self):
        aid = self.announce()
        _, p = self.call("POST", f"/api/auction/{aid}/plan", {})
        self.assertEqual(self.call("POST", f"/api/auction/{aid}/run", {"approvedHash": p["hash"]})[0], 409)

    # --- round

    @unittest.skipUnless(HAVE_HIGHS, "highspy not installed")
    def test_round_award_and_freeze(self):
        aid = self.announce()
        self.import_all(aid)
        self.assertEqual(self.run_round(aid)["state"], "done")
        _, s = self.call("GET", f"/api/auction/{aid}")
        r = s["round"]
        self.assertEqual((r["status"], r["total"], r["checked"], r["stale"]), ("optimal", "3820000", True, False))
        self.assertEqual(sorted(w["bidder"] for w in r["winners"]), ["acme", "carla"])
        self.assertTrue(all(c["awarded"] >= c["demand"] for c in r["coverage"]))
        status, data = self.call("GET", f"/api/auction/{aid}/download/report")
        self.assertEqual(status, 200)
        self.assertIn(b"38,200.00 EUR", data)
        # the round is frozen: no new bid (a new supplier, so this is not the duplicate check)
        self.assertEqual(self.call("POST", f"/api/auction/{aid}/import", {"zip": bid_zip("dora", folder="acme")})[0], 409)
        self.assertFalse((self.ws / "auctions" / aid / "bids" / "dora").exists())
        self.assertEqual(self.call("POST", f"/api/auction/{aid}/remove", {"bidder": "acme"})[0], 409)
        _, p = self.call("POST", f"/api/auction/{aid}/plan", {})
        self.assertEqual(self.call("POST", f"/api/auction/{aid}/run", {"approvedHash": p["hash"]})[0], 409)

    @unittest.skipUnless(HAVE_HIGHS, "highspy not installed")
    def test_tampered_award_shows_failed_check(self):
        aid = self.announce()
        self.import_all(aid)
        self.run_round(aid)
        p = self.ws / "auctions" / aid / "round" / "award.json"
        award = json.loads(p.read_text())
        award["winners"][0]["payment"] -= 100
        award["total"] -= 100
        p.write_text(json.dumps(award))
        _, s = self.call("GET", f"/api/auction/{aid}")
        self.assertFalse(s["round"]["checked"])
        self.assertTrue(any("WrongTotal" in x for x in s["round"]["problems"]))

    @unittest.skipUnless(HAVE_HIGHS, "highspy not installed")
    def test_publish(self):
        aid = self.announce()
        self.assertEqual(self.call("POST", f"/api/auction/{aid}/publish", {})[0], 409)  # no round yet
        self.import_all(aid)
        self.run_round(aid)
        target = self.ws / "public" / aid / "public.json"
        shutil.rmtree(self.ws / "public", ignore_errors=True)
        status, s = self.call("POST", f"/api/auction/{aid}/publish", {})
        self.assertEqual((status, s["round"]["published"]), (200, True))
        doc = json.loads(target.read_text())
        self.assertEqual([c["bidder"] for c in doc["considered"] if c["bidder"]], ["acme", "carla"])
        self.assertNotIn("bora", target.read_text())
        self.assertEqual(self.call("POST", f"/api/auction/{aid}/publish", {})[0], 200)  # the same again: fine
        target.write_text(target.read_text().replace('"total": 3820000', '"total": 1'))
        status, r = self.call("POST", f"/api/auction/{aid}/publish", {})
        self.assertEqual(status, 409)  # a different published result is not overwritten
        self.assertIn('"total": 1', target.read_text())

    def test_award_not_proven_optimal_is_shown_and_published_with_its_bound(self):
        aid = self.announce()
        self.import_all(aid)
        self.run_round(aid)
        p = self.ws / "auctions" / aid / "round" / "award.json"
        award = json.loads(p.read_text())
        p.write_text(json.dumps(dict(award, status="time-limit", bound=award["total"] - 382)))
        _, s = self.call("GET", f"/api/auction/{aid}")
        r = s["round"]
        self.assertEqual((r["status"], r["bound"], r["checked"]), ("time-limit", str(award["total"] - 382), True))
        shutil.rmtree(self.ws / "public", ignore_errors=True)
        status, s = self.call("POST", f"/api/auction/{aid}/publish", {})
        self.assertEqual(status, 200, s)
        doc = json.loads((self.ws / "public" / aid / "public.json").read_text())
        self.assertEqual((doc["award"]["status"], doc["award"]["bound"]), ("time-limit", award["total"] - 382))
        self.assertEqual(self.call("POST", f"/api/auction/{aid}/scenario",
                                   {"scenario": {"maxWinners": 1}})[0], 409)  # what-ifs compare with a proven award only

    # --- sealed submission

    def sealed_zip(self, bidder, nonce, with_nonce=True):
        buf = io.BytesIO()
        src = EX / "round" / "bids" / bidder
        with zipfile.ZipFile(buf, "w") as z:
            for name in ("bid.json", "confirm.txt"):
                z.writestr(f"{bidder}/{name}", (src / name).read_bytes())
            if with_nonce:
                z.writestr(f"{bidder}/nonce.txt", nonce + "\n")
        return base64.b64encode(buf.getvalue()).decode()

    @unittest.skipUnless(HAVE_HIGHS, "highspy not installed")
    def test_sealed_round(self):
        from auction import sealed
        aid = self.announce()
        nonces, receipts = {}, {}
        for b in ("carla", "acme", "bora"):  # the order of submission
            data = json.loads((EX / "round" / "bids" / b / "bid.json").read_text())
            nonces[b] = sealed.new_nonce()
            status, s = self.call("POST", f"/api/auction/{aid}/commit", {"commit": sealed.commit_file(aid, data, nonces[b])})
            self.assertEqual(status, 200, s)
            receipts[b] = s["receipt"]
        self.assertEqual([receipts[b]["n"] for b in ("carla", "acme", "bora")], [1, 2, 3])
        self.assertEqual((s["commitments"]["count"], s["commitments"]["sealed"]), (3, False))
        self.assertEqual(self.call("POST", "/api/announcement", {"announcement": ANNOUNCEMENT})[0], 409)  # locked
        status, r = self.call("POST", f"/api/auction/{aid}/import", {"zip": self.sealed_zip("acme", nonces["acme"])})
        self.assertEqual(status, 409, r)  # not before the deadline
        self.assertIn("deadline", r["error"])
        self.assertEqual(self.call("POST", f"/api/auction/{aid}/seal", {})[0], 200)
        late = {"auction": aid, "commitment": "sha256:" + "1" * 64}
        self.assertEqual(self.call("POST", f"/api/auction/{aid}/commit", {"commit": late})[0], 409)
        self.assertEqual(self.call("POST", f"/api/auction/{aid}/import",
                                   {"zip": self.sealed_zip("acme", nonces["acme"], with_nonce=False)})[0], 400)
        for b in ("acme", "bora", "carla"):
            status, s = self.call("POST", f"/api/auction/{aid}/import", {"zip": self.sealed_zip(b, nonces[b])})
            self.assertEqual(status, 200, s)
        self.assertEqual({x["bidder"]: x["position"] for x in s["bids"]}, {"carla": 1, "acme": 2, "bora": 3})
        status, data = self.call("GET", f"/api/auction/{aid}/download/receipt-2")
        self.assertEqual((status, data), (200, receipts["acme"]))
        self.assertEqual(self.run_round(aid)["state"], "done")
        _, s = self.call("GET", f"/api/auction/{aid}")
        r = s["round"]
        self.assertEqual((r["status"], r["checked"], r["total"]), ("optimal", True, "3820000"))
        self.assertEqual(r["ties"], {"rule": "earliest submission", "order": ["carla", "acme", "bora"]})
        status, s = self.call("POST", f"/api/auction/{aid}/publish", {})
        self.assertEqual(status, 200, s)
        doc = json.loads((self.ws / "public" / aid / "public.json").read_text())
        self.assertEqual(len(doc["commitments"]["entries"]), 3)
        won = [w["bidder"] for w in doc["award"]["winners"]]
        self.assertEqual(doc["award"]["ties"]["places"], {b: k + 1 for k, b in enumerate(["carla", "acme", "bora"]) if b in won})
        text = (self.ws / "public" / aid / "public.json").read_text()
        self.assertFalse([b for b in ("carla", "acme", "bora") if b not in won and f'"{b}"' in text])  # losers stay unnamed
        lines, issues = sealed.verify_receipt(doc["commitments"], receipts["bora"], "receipt.json")
        self.assertEqual(issues, [])

    def test_sealed_reveal_with_another_bid_is_rejected(self):
        from auction import sealed
        aid = self.announce()
        data = json.loads((EX / "round" / "bids" / "acme" / "bid.json").read_text())
        n = sealed.new_nonce()
        self.assertEqual(self.call("POST", f"/api/auction/{aid}/commit", {"commit": sealed.commit_file(aid, data, n)})[0], 200)
        self.assertEqual(self.call("POST", f"/api/auction/{aid}/seal", {})[0], 200)
        status, s = self.call("POST", f"/api/auction/{aid}/import", {"zip": self.sealed_zip("acme", sealed.new_nonce())})
        self.assertEqual(status, 200, s)
        self.assertEqual([(x["bidder"], x["status"]) for x in s["bids"]], [("acme", "rejected")])
        self.assertIn("no commitment", s["bids"][0]["reason"])

    def test_clear_auction_takes_no_commitment(self):
        from auction import sealed
        aid = self.announce()
        self.import_all(aid)
        data = json.loads((EX / "round" / "bids" / "acme" / "bid.json").read_text())
        status, r = self.call("POST", f"/api/auction/{aid}/commit", {"commit": sealed.commit_file(aid, data, sealed.new_nonce())})
        self.assertEqual(status, 409, r)
        status, r = self.call("POST", f"/api/auction/{aid}/import", {"zip": self.sealed_zip("acme", "x")})
        self.assertEqual(status, 400, r)  # a zip with nonce.txt is not a bid in the clear
        self.assertIn("acme/confirm.txt", r["error"])

    @unittest.skipUnless(HAVE_HIGHS, "highspy not installed")
    def test_failing_award_is_not_published(self):
        aid = self.announce()
        self.import_all(aid)
        self.run_round(aid)
        shutil.rmtree(self.ws / "public", ignore_errors=True)
        p = self.ws / "auctions" / aid / "round" / "award.json"
        award = json.loads(p.read_text())
        award["winners"][0]["payment"] -= 100
        award["total"] -= 100
        p.write_text(json.dumps(award))
        status, r = self.call("POST", f"/api/auction/{aid}/publish", {})
        self.assertEqual(status, 409)
        self.assertIn("WrongTotal", r["error"])
        self.assertFalse((self.ws / "public").exists())

    @unittest.skipUnless(HAVE_HIGHS, "highspy not installed")
    def test_scenarios_and_price_feedback(self):
        aid = self.announce()
        self.assertEqual(self.call("POST", f"/api/auction/{aid}/scenario", {"scenario": {}})[0], 409)  # no round yet
        self.import_all(aid)
        self.run_round(aid)
        official = (self.ws / "auctions" / aid / "round" / "award.json").read_text()
        status, s = self.call("POST", f"/api/auction/{aid}/scenario", {"scenario": {"maxWinners": 1}})
        self.assertEqual(status, 200, s)
        sc = s["round"]["scenarios"]
        self.assertEqual([(x["n"], x["status"], x["total"]) for x in sc], [(1, "optimal", "3912000")])
        _, s = self.call("POST", f"/api/auction/{aid}/scenario", {"scenario": {"suppliers": {"acme": {"maxQuantity": 0}, "carla": {"maxQuantity": 0}}}})
        self.assertEqual(s["round"]["scenarios"][1]["status"], "infeasible")  # bora alone cannot cover Salzburg-Linz
        self.assertEqual((self.ws / "auctions" / aid / "round" / "award.json").read_text(), official)  # unchanged
        self.assertEqual(s["round"]["total"], "3820000")
        status, r = self.call("POST", f"/api/auction/{aid}/scenario", {"scenario": {"suppliers": {"mallory": {}}}})
        self.assertEqual(status, 422)
        self.assertIn("UnknownBidder", r["error"])
        status, r = self.call("POST", f"/api/auction/{aid}/ask", {"bidder": "bora", "want": {"muc-vie": 20}})
        self.assertEqual((status, r["ask"], r["totalWithWant"], r["theirPayment"]), (200, "140000", "3960000", "1840000"))
        self.assertEqual(self.call("POST", f"/api/auction/{aid}/ask", {"bidder": "bora", "want": {"sbg-lnz": 1}})[0], 400)
        self.assertEqual(self.call("POST", f"/api/auction/{aid}/ask", {"bidder": "bora", "want": {"muc-vie": 21}})[0], 400)
        # a scenario award is never published
        status, s = self.call("POST", f"/api/auction/{aid}/publish", {})
        self.assertEqual(status, 200)
        pub = json.loads((self.ws / "public" / aid / "public.json").read_text())
        self.assertEqual(pub["award"]["total"], 3820000)

    def test_run_needs_the_approved_procedure(self):
        aid = self.announce()
        self.import_all(aid)
        self.assertEqual(self.call("POST", f"/api/auction/{aid}/run", {})[0], 400)
        _, job = self.call("POST", f"/api/auction/{aid}/run", {"approvedHash": "f" * 64})
        for _ in range(100):
            _, j = self.call("GET", f"/api/job/{job['job']}")
            if j["state"] != "running":
                break
            time.sleep(0.1)
        self.assertEqual(j["state"], "failed")
        self.assertFalse((self.ws / "auctions" / aid / "round").exists())

    # --- roles

    def test_supplier_routes_do_not_exist_here(self):
        aid = self.announce()
        self.assertEqual(self.call("POST", f"/api/auction/{aid}/request", {"request": "x", "bidder": "acme"})[0], 404)
        self.assertEqual(self.call("POST", f"/api/auction/{aid}/confirm", {})[0], 404)
        status, page = self.call("GET", "/")
        self.assertIn(b"auctioneer.js", page)

    def test_auctioneer_routes_do_not_exist_for_suppliers(self):
        server.ROLE = "supplier"
        self.assertEqual(self.call("POST", "/api/announcement", {"announcement": ANNOUNCEMENT})[0], 404)
        status, page = self.call("GET", "/")
        self.assertIn(b"app.js", page)

    def test_record_log_inside_workspace_is_refused(self):
        aid = self.announce()
        self.import_all(aid)
        os.environ["ASE_RECORDS"] = str(self.ws / "records")
        _, p = self.call("POST", f"/api/auction/{aid}/plan", {})
        status, body = self.call("POST", f"/api/auction/{aid}/run", {"approvedHash": p["hash"]})
        self.assertEqual(status, 500)  # refused before a job starts
        self.assertIn("inside the workspace", body["error"])
        self.assertFalse((self.ws / "auctions" / aid / "round").exists())

    def test_foreign_host_is_refused(self):
        self.assertEqual(self.call("GET", "/api/auctions", host="evil.example")[0], 403)


if __name__ == "__main__":
    unittest.main()
