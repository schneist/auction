#!/usr/bin/env python3
"""Supplier GUI (G1): a local web app on top of bin/auction.py and the ase bid flow.

  python3 gui/server.py [--port 8765]        then open http://127.0.0.1:8765/

Runs on the supplier's machine. It listens on 127.0.0.1 only, answers only requests whose Host is
that address, and takes state-changing requests only with the header X-Auction-Gui (a browser
does not send it cross-origin without a CORS preflight, which this server never grants).
Requests and bids stay in auctions/; the model key stays in the environment of this process.

The GUI never computes a price itself: validation, explain, prices and confirmation come from the
auction package, the translation from ase (env ASE, ASE_CONFIG, ASE_RECORDS as for bin/bid).
"""

from __future__ import annotations

import argparse
import io
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import uuid
import zipfile
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIC = Path(__file__).resolve().parent / "static"
sys.path.insert(0, str(ROOT))

from auction.canonical import bid_hash  # noqa: E402
from auction.cli import confirmation  # noqa: E402
from auction.explain import _condition, _effect, example_points, money  # noqa: E402
from auction.less import best_price  # noqa: E402
from auction.model import ID_RE, load_json, parse_auction, parse_bid  # noqa: E402

AUCTIONS = ROOT / "auctions"
MAX_BODY = 1_000_000
JOBS: dict[str, dict] = {}
RUN_LOCK = threading.Lock()
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml"}


class Problem(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def _id(value: object, what: str) -> str:
    if not isinstance(value, str) or not ID_RE.match(value):
        raise Problem(400, f"{what} must match {ID_RE.pattern}")
    return value


def _dir(auction_id: str) -> Path:
    d = AUCTIONS / _id(auction_id, "auction")
    if not (d / "auction.json").is_file():
        raise Problem(404, f"no auction {auction_id!r}")
    return d


def _load_auction(d: Path):
    data, issues = load_json((d / "auction.json").read_text(encoding="utf-8"))
    auction = None
    if not issues:
        auction, issues = parse_auction(data)
    if issues:
        raise Problem(422, "; ".join(i.render() for i in issues))
    return auction


def _ase_env() -> tuple[str, str, Path]:
    ase = os.environ.get("ASE", "ase")
    config = os.environ.get("ASE_CONFIG", "ase/runner.json")
    records = Path(os.environ.get("ASE_RECORDS", str(Path.home() / ".ase-records")))
    return ase, config, records


# ---------------------------------------------------------------- views


def auction_view(auction) -> dict:
    return {"id": auction.id, "title": auction.title, "currency": auction.currency,
            "minorUnits": auction.minor_units,
            "items": [{"id": i.id, "name": i.name, "unit": i.unit, "quantity": i.quantity} for i in auction.items],
            "rules": {"maxRules": auction.rules.max_rules, "maxConditions": auction.rules.max_conditions}}


def bid_view(auction, bid, digest: str) -> dict:
    offers = []
    for item_id, o in bid.offers:
        it = auction.item(item_id)
        curve = []
        for q in range(0, o.max + 1):
            price = best_price(bid, {item_id: q})[0] if q else 0
            curve.append({"q": q, "price": price})
        offers.append({"item": item_id, "name": it.name, "unit": it.unit, "price": o.price,
                       "priceText": money(o.price, auction), "max": o.max, "curve": curve})
    rules = [{"id": r.id, "if": [_condition(c, auction) for c in r.conditions], "then": _effect(r.effect, auction),
              "markup": not r.effect.is_discount} for r in bid.rules]
    examples = []
    for x in example_points(bid, auction):
        price, fired = best_price(bid, x)
        examples.append({"quantities": x, "price": price, "priceText": money(price, auction), "rules": sorted(fired)})
    return {"hash": digest, "bidder": bid.bidder, "offers": offers, "rules": rules,
            "exclusive": [list(g) for g in bid.exclusive], "examples": examples}


def state(auction_id: str) -> dict:
    d = _dir(auction_id)
    auction = _load_auction(d)
    b = d / "bid"
    out = {"auction": auction_view(auction), "request": "", "bidder": "", "status": "empty",
           "questions": None, "bid": None, "confirmed": None, "invalid": None}
    if (b / "request.md").is_file():
        out["request"] = (b / "request.md").read_text(encoding="utf-8")
        out["status"] = "request"
    if (b / "bidder.txt").is_file():
        out["bidder"] = (b / "bidder.txt").read_text(encoding="utf-8").strip()
    if (b / "questions.md").is_file():
        out["status"], out["questions"] = "questions", (b / "questions.md").read_text(encoding="utf-8")
    if (b / "bid.json").is_file():
        data, issues = load_json((b / "bid.json").read_text(encoding="utf-8"))
        bid = None
        if not issues:
            bid, issues = parse_bid(data, auction)
        if issues:
            out["status"], out["invalid"] = "invalid", [i.render() for i in issues]
        else:
            out["status"], out["bid"] = "bid", bid_view(auction, bid, bid_hash(data))
            if (b / "confirm.txt").is_file():
                text = (b / "confirm.txt").read_text(encoding="utf-8")
                if text == confirmation(auction.id, bid.bidder, bid_hash(data)):
                    out["status"], out["confirmed"] = "confirmed", bid_hash(data)
    return out


def list_auctions() -> list[dict]:
    out = []
    if AUCTIONS.is_dir():
        for d in sorted(AUCTIONS.iterdir()):
            if ID_RE.match(d.name) and (d / "auction.json").is_file():
                try:
                    out.append({"id": d.name, "status": state(d.name)["status"]})
                except Problem as p:
                    out.append({"id": d.name, "status": "invalid", "error": str(p)})
    return out


# ---------------------------------------------------------------- actions


def create_auction(body: dict) -> dict:
    text = body.get("announcement")
    if not isinstance(text, str):
        raise Problem(400, "announcement: expected the text of auction.json")
    data, issues = load_json(text)
    auction = None
    if not issues:
        auction, issues = parse_auction(data)
    if issues:
        raise Problem(422, "; ".join(i.render() for i in issues))
    d = AUCTIONS / auction.id
    if (d / "auction.json").exists():
        raise Problem(409, f"auction {auction.id!r} exists already")
    (d / "bid").mkdir(parents=True)
    (d / "auction.json").write_text(text, encoding="utf-8")
    return {"id": auction.id}


def save_request(auction_id: str, body: dict) -> dict:
    d = _dir(auction_id)
    text, bidder = body.get("request"), _id(body.get("bidder"), "bidder")
    if not isinstance(text, str) or not text.strip():
        raise Problem(400, "request: write your offer first")
    if len(text) > 20_000:
        raise Problem(400, "request: at most 20,000 characters")
    (d / "bid").mkdir(exist_ok=True)
    if (d / "bid" / "confirm.txt").exists():
        raise Problem(409, "this bid is confirmed; start a new one to change the request")
    (d / "bid" / "request.md").write_text(text.rstrip() + "\n", encoding="utf-8")
    (d / "bid" / "bidder.txt").write_text(bidder + "\n", encoding="utf-8")
    return state(auction_id)


def plan(auction_id: str, bidder: str) -> dict:
    """Check the translation procedure with ase and return what the supplier approves."""
    d = _dir(auction_id)
    ase, config, _ = _ase_env()
    out = d / "bid.plan.json"
    r = subprocess.run([ase, "plan", "--flow", "ase/bid.flow.json", f"auction={auction_id}", f"bidder={bidder}",
                        "--envelope", "ase/envelope.json", "--config", config, "--workspace", ".", "--out", str(out)],
                       cwd=ROOT, capture_output=True, text=True, timeout=600)
    hashes = [ln.split()[1] for ln in r.stdout.splitlines() if ln.startswith("hash ")]
    if r.returncode != 0 or not hashes:
        raise Problem(502, "ase plan failed: " + (r.stdout + r.stderr)[-1500:])
    return {"hash": hashes[0], "explain": r.stdout}


def show_plan(auction_id: str, body: dict) -> dict:
    return plan(auction_id, _id(body.get("bidder"), "bidder"))


def _archive(b: Path) -> None:
    present = [f for f in ("bid.json", "questions.md", "explain.md", "confirm.txt") if (b / f).exists()]
    if present:
        dest = b / "history" / time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        dest.mkdir(parents=True, exist_ok=True)
        for f in present:
            shutil.move(str(b / f), str(dest / f))


def translate(auction_id: str, body: dict) -> dict:
    d = _dir(auction_id)
    bidder = _id(body.get("bidder"), "bidder")
    approved = body.get("approvedHash")
    if not isinstance(approved, str):
        raise Problem(400, "approve the translation procedure first")
    if (d / "bid" / "confirm.txt").exists():
        raise Problem(409, "this bid is confirmed; start a new one to translate again")
    if not (d / "bid" / "request.md").is_file():
        raise Problem(400, "save your offer first")
    if not RUN_LOCK.acquire(blocking=False):
        raise Problem(409, "a translation is already running")
    job = {"id": uuid.uuid4().hex, "state": "running", "log": "", "started": time.time()}
    JOBS[job["id"]] = job

    def work():
        try:
            p = plan(auction_id, bidder)
            if p["hash"] != approved:
                raise Problem(409, "the procedure changed since you approved it; show and approve it again")
            _archive(d / "bid")
            ase, config, records = _ase_env()
            records.mkdir(parents=True, exist_ok=True)
            r = subprocess.run([ase, "run", "--plan", str(d / "bid.plan.json"), "--envelope", "ase/envelope.json",
                                "--config", config, "--workspace", ".", "--approve", approved, "--no-ask",
                                "--record", str(records / f"{auction_id}-{bidder}-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.log"),
                                "--summary", str(d / "summary.json")],
                               cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=1800)
            job["log"] = r.stdout[-4000:]
            job["state"] = "done" if r.returncode == 0 else "failed"
            if r.returncode != 0:
                job["error"] = f"ase run ended with exit code {r.returncode}"
        except Problem as e:
            job["state"], job["error"] = "failed", str(e)
        except Exception as e:  # reported to the page, never swallowed
            job["state"], job["error"] = "failed", f"{type(e).__name__}: {e}"
        finally:
            RUN_LOCK.release()

    threading.Thread(target=work, daemon=True).start()
    return {"job": job["id"]}


def confirm(auction_id: str, body: dict) -> dict:
    """Sign exactly the bid the supplier saw: the hash shown must be the hash of the file now."""
    d = _dir(auction_id)
    s = state(auction_id)
    if s["status"] != "bid":
        raise Problem(409, "there is no unconfirmed valid bid")
    if body.get("hash") != s["bid"]["hash"]:
        raise Problem(409, "the bid changed since it was shown; reload and check it again")
    text = confirmation(s["auction"]["id"], s["bid"]["bidder"], s["bid"]["hash"])
    (d / "bid" / "confirm.txt").write_text(text, encoding="utf-8")
    return state(auction_id)


def restart(auction_id: str) -> dict:
    d = _dir(auction_id)
    _archive(d / "bid")
    return state(auction_id)


def export(auction_id: str) -> bytes:
    s = state(auction_id)
    if s["status"] != "confirmed":
        raise Problem(409, "only a confirmed bid can be exported")
    b = _dir(auction_id) / "bid"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in ("bid.json", "confirm.txt"):
            z.write(b / f, f"{s['bid']['bidder']}/{f}")
    return buf.getvalue()


# ---------------------------------------------------------------- HTTP


class Handler(BaseHTTPRequestHandler):
    server_version = "auction-gui"

    def log_message(self, fmt, *args):  # quiet; errors are answered as JSON
        pass

    def _host_ok(self) -> bool:
        port = self.server.server_address[1]
        return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def _send(self, status: int, body: bytes, ctype: str, extra: dict | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self'; script-src 'self'")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, data: object) -> None:
        self._send(status, json.dumps(data).encode("utf-8"), "application/json")

    def _route(self, method: str):
        if not self._host_ok():
            return self._json(403, {"error": "this GUI answers on 127.0.0.1 only"})
        path = self.path.split("?", 1)[0]
        parts = [p for p in path.split("/") if p]
        try:
            if method == "GET":
                if path in ("/", "/index.html"):
                    return self._file("index.html")
                if len(parts) == 2 and parts[0] == "static":
                    return self._file(parts[1])
                if parts == ["api", "auctions"]:
                    return self._json(200, list_auctions())
                if len(parts) == 3 and parts[:2] == ["api", "auction"]:
                    return self._json(200, state(parts[2]))
                if len(parts) == 4 and parts[:2] == ["api", "auction"] and parts[3] == "export":
                    data = export(parts[2])
                    return self._send(200, data, "application/zip",
                                      {"Content-Disposition": f'attachment; filename="{parts[2]}-bid.zip"'})
                if len(parts) == 3 and parts[:2] == ["api", "job"]:
                    job = JOBS.get(parts[2])
                    if job is None:
                        raise Problem(404, "no such job")
                    return self._json(200, job)
                raise Problem(404, "not found")
            # POST
            if self.headers.get("X-Auction-Gui") != "1" or not (self.headers.get("Content-Type") or "").startswith("application/json"):
                raise Problem(403, "missing GUI header")
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                raise Problem(413, "request too large")
            body = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(body, dict):
                raise Problem(400, "expected a JSON object")
            if parts == ["api", "auctions"]:
                return self._json(201, create_auction(body))
            if len(parts) == 4 and parts[:2] == ["api", "auction"]:
                action = {"request": save_request, "plan": show_plan, "translate": translate,
                          "confirm": confirm, "restart": lambda a, b: restart(a)}.get(parts[3])
                if action is None:
                    raise Problem(404, "not found")
                return self._json(200, action(parts[2], body))
            raise Problem(404, "not found")
        except Problem as p:
            return self._json(p.status, {"error": str(p)})
        except json.JSONDecodeError:
            return self._json(400, {"error": "invalid JSON"})

    def _file(self, name: str):
        f = (STATIC / name).resolve()
        if f.parent != STATIC.resolve() or not f.is_file() or f.suffix not in TYPES:
            raise Problem(404, "not found")
        return self._send(200, f.read_bytes(), TYPES[f.suffix])

    def do_GET(self):
        self._route("GET")

    def do_POST(self):
        self._route("POST")


def serve(port: int, bind: str = "127.0.0.1") -> ThreadingHTTPServer:
    return ThreadingHTTPServer((bind, port), Handler)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--bind", default="127.0.0.1",
                    help="address to listen on; in Docker 0.0.0.0, published only as -p 127.0.0.1:8765:8765")
    ap.add_argument("--workspace", type=Path, default=None,
                    help="checkout holding auction/, bin/, docs/, ase/ and auctions/ (default: this repository)")
    a = ap.parse_args()
    global ROOT, AUCTIONS
    if a.workspace is not None:
        ROOT = a.workspace.resolve()
        AUCTIONS = ROOT / "auctions"
    httpd = serve(a.port, a.bind)
    print(f"Supplier GUI on http://127.0.0.1:{a.port}/  (Ctrl-C to stop)", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
