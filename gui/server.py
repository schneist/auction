#!/usr/bin/env python3
"""Supplier GUI (G1): a local web app on top of bin/auction.py and the ase bid flow.

  python3 gui/server.py [--port 8765]                       supplier (G1), then http://127.0.0.1:8765/
  python3 gui/server.py --role auctioneer [--port 8765]     auctioneer (G2), see gui/auctioneer.py

Runs on the supplier's machine. It listens on 127.0.0.1 only, answers only requests whose Host is
127.0.0.1, localhost or [::1] (any port, so that a DNS-rebound name is refused), and takes
state-changing requests only with the header X-Auction-Gui (a browser does not send it cross-origin
without a CORS preflight, which this server never grants).
Requests and bids stay in auctions/; the model key stays in the environment of this process.

The GUI never computes a price itself: validation, explain, prices and confirmation come from the
auction package, the translation from ase (env ASE, ASE_CONFIG, ASE_RECORDS as for bin/bid).

The translation may write anywhere in auctions/<a>/bid/ (the flow's limit). So everything the
GUI relies on lies outside that folder, where the agent cannot write:
  auctions/<a>/bid.source.json  written after a completed translation: hashes of the request, the
                                bidder id, the announcement and the bid it produced. A bid can be
                                signed only while all four still match the files.
  auctions/<a>/history/         earlier and rejected results.
request.md and bidder.txt are the supplier's files in bid/: a run that changes them, or leaves a
confirm.txt, is rejected, the supplier's files restored and the result put into history/.
"""

from __future__ import annotations

import argparse
import hashlib
import heapq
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
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# started as a script this module is __main__; auctioneer.py imports it as "server": one module, one state
sys.modules.setdefault("server", sys.modules[__name__])

ROOT = Path(__file__).resolve().parent.parent
STATIC = Path(__file__).resolve().parent / "static"
sys.path.insert(0, str(ROOT))

from auction.canonical import bid_hash  # noqa: E402
from auction.cli import confirmation  # noqa: E402
from auction.explain import _condition, _effect, example_points, money  # noqa: E402
from auction.less import best_price  # noqa: E402
from auction.model import ID_RE, load_json, parse_auction, parse_bid  # noqa: E402

AUCTIONS = ROOT / "auctions"
ROLE = "supplier"           # or "auctioneer" (--role): each role serves only its own page and API
MAX_BODY = 3_000_000        # the auctioneer uploads bid zips (base64)
CURVE_POINTS = 120          # chart quantities per item beyond the thresholds; best_price is costly
CURVE_REFINE = 240          # further quantities, at most, to find breaks between the sampled ones
MAX_JOBS = 50               # finished jobs kept for the page to poll
MAX_VIEWS = 32
RUN_TIMEOUT = 1800         # seconds for one translation
ROUND_TIMEOUT = 2100       # seconds for a round: ase stops solve after 1500 s and the run after 1800 s (ase/runner.json)
RUN_PLAN = "bid.run-plan.json"  # the plan a translation runs, apart from the one shown
SOURCE = "bid.source.json"      # in auctions/<a>/, outside the agent's reach
SUPPLIER_FILES = ("request.md", "bidder.txt")
JOBS: dict[str, dict] = {}
RUNNING: dict[str, str] = {}            # auction id -> id of the translation job running for it
VIEWS: dict[tuple[str, str], dict] = {}  # (sha256 of auction.json, bid hash) -> bid view
RUN_LOCK = threading.Lock()             # held for a whole translation and for every write to bid/
HOSTS = ("127.0.0.1", "localhost", "[::1]")
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml"}


class Problem(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def _id(value: object, what: str) -> str:
    if not isinstance(value, str) or not ID_RE.fullmatch(value):
        raise Problem(400, f"{what} must match {ID_RE.pattern}")
    return value


def _dir(auction_id: str) -> Path:
    d = AUCTIONS / _id(auction_id, "auction")
    if not (d / "auction.json").is_file():
        raise Problem(404, f"no auction {auction_id!r}")
    return d


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise Problem(422, f"{path.name} is not UTF-8 text") from None


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _file_sha(path: Path) -> str | None:
    return _sha(path.read_bytes()) if path.is_file() else None


def _parse_auction(text: str):
    data, issues = load_json(text)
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


def _records_dir() -> Path:
    """ASE_RECORDS as ase will take it: outside the workspace, or ase refuses the run (and the page
    would only see its exit code). Checked before a run starts, so nothing is moved or locked."""
    _, _, records = _ase_env()
    if records.resolve().is_relative_to(ROOT.resolve()):
        raise Problem(500, f"ASE_RECORDS ({records}) lies inside the workspace; ase keeps its record logs "
                           "outside it. Point ASE_RECORDS elsewhere and restart the GUI.")
    return records


@contextmanager
def _idle():
    """Writes to bid/ only while no translation runs, so nothing is signed or moved under a run."""
    if not RUN_LOCK.acquire(blocking=False):
        raise Problem(409, "a translation is running; wait until it has finished")
    try:
        yield
    finally:
        RUN_LOCK.release()


# ---------------------------------------------------------------- what is on disk


def _source_issue(d: Path, auction, bid, digest: str, saved_bidder: str) -> str | None:
    """Why this bid.json may not be signed, or None: it must be the result of a completed
    translation of the request, bidder id and announcement that are on disk now."""
    try:
        src = json.loads((d / SOURCE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        src = None
    if not isinstance(src, dict):
        return "this bid.json is not the result of a completed translation here; translate your offer again"
    if src.get("bid") != digest:
        return "bid.json changed after the translation; translate your offer again"
    if src.get("request") != _file_sha(d / "bid" / "request.md"):
        return "your offer changed after this bid was translated; translate it again"
    if src.get("auction") != _file_sha(d / "auction.json"):
        return "the announcement changed after this bid was translated; translate your offer again"
    if not (bid.bidder == src.get("bidder") == saved_bidder):
        return f"the bid is for bidder {bid.bidder!r}, your bidder id is {saved_bidder!r}; translate your offer again"
    return None


def _current(auction_id: str) -> dict:
    """The files of one auction as the GUI reads them, without building the bid view.

    Precedence: a running translation hides every result (its files are drafts); questions.md wins
    over a bid.json beside it, because check-draft refuses that pair and the questions must be
    answered first; a valid bid.json counts only with a matching bid.source.json ("stale"
    otherwise), and confirm.txt only if it signs that file's hash.
    """
    d = _dir(auction_id)
    text = _read(d / "auction.json")
    auction = _parse_auction(text)
    b = d / "bid"
    cur = {"dir": d, "auction": auction, "auctionText": text, "request": "", "bidder": "", "status": "empty",
           "job": RUNNING.get(auction_id), "questions": None, "invalid": None, "stale": None, "bid": None,
           "digest": None}
    if (b / "request.md").is_file():
        cur["request"], cur["status"] = _read(b / "request.md"), "request"
    if (b / "bidder.txt").is_file():
        cur["bidder"] = _read(b / "bidder.txt").strip()
    if cur["job"]:
        cur["status"] = "running"
        return cur
    try:
        if (b / "questions.md").is_file():
            cur["status"], cur["questions"] = "questions", _read(b / "questions.md")
            return cur
        if not (b / "bid.json").is_file():
            return cur
        data, issues = load_json(_read(b / "bid.json"))
    except Problem as p:  # a result file the translation left unreadable
        cur["status"], cur["invalid"] = "invalid", [str(p)]
        return cur
    bid = None
    if not issues:
        bid, issues = parse_bid(data, auction)
    if issues:
        cur["status"], cur["invalid"] = "invalid", [i.render() for i in issues]
        return cur
    digest = bid_hash(data)
    signed = False
    if (b / "confirm.txt").is_file():
        try:
            signed = _read(b / "confirm.txt") == confirmation(auction.id, bid.bidder, digest)
        except Problem:
            pass
    if signed:  # signed already (here or with bin/bid): the supplier's act, whatever the record says
        cur["status"], cur["bid"], cur["digest"] = "confirmed", bid, digest
        return cur
    stale = _source_issue(d, auction, bid, digest, cur["bidder"])
    if stale:
        cur["status"], cur["stale"] = "stale", stale
        return cur
    cur["status"], cur["bid"], cur["digest"] = "bid", bid, digest
    return cur


def _refuse_if_signed(b: Path, doing: str) -> None:
    """Any confirm.txt, matching or not, is left alone until the supplier starts a new bid."""
    if (b / "confirm.txt").exists() or (b / "confirm.txt").is_symlink():
        raise Problem(409, f"there is a confirm.txt; start a new bid to {doing}")


# ---------------------------------------------------------------- views


def auction_view(auction) -> dict:
    return {"id": auction.id, "title": auction.title, "currency": auction.currency,
            "minorUnits": auction.minor_units,
            "items": [{"id": i.id, "name": i.name, "unit": i.unit, "quantity": i.quantity} for i in auction.items],
            "rules": {"maxRules": auction.rules.max_rules, "maxConditions": auction.rules.max_conditions}}


def curve_quantities(bid, item_id: str, offer) -> list[int]:
    """Quantities for the price chart of one item: every quantity up to CURVE_POINTS, beyond that
    evenly spaced ones plus each quantity where a rule on this item can switch on and the one before."""
    m = offer.max
    if m <= CURVE_POINTS:
        return list(range(1, m + 1))
    qs = {1 + round(k * (m - 1) / (CURVE_POINTS - 1)) for k in range(CURVE_POINTS)}
    for r in bid.rules:
        if item_id in r.effect.items and r.effect.above:
            qs |= {r.effect.above, r.effect.above + 1}
        for c in r.conditions:
            if item_id in c.items:
                at = c.at_least if c.kind == "MinQuantity" else -(-c.at_least // max(offer.price, 1))
                qs |= {at - 1, at}
    return sorted(q for q in qs if 1 <= q <= m)


def price_curve(bid, item_id: str, offer) -> tuple[list[dict], bool]:
    """best_price of this item alone at the chart's quantities. Between two sampled quantities the
    price is a straight line unless a rule switches there (a spend threshold, for instance, moves
    with the per-unit discounts that apply). Widest gap first, a gap whose midpoint is off the
    line between its ends is halved, within CURVE_REFINE more prices, until the break lies between
    two neighbouring quantities. (A rise and an equal fall around the midpoint would pass as
    straight; the examples show exact prices.)"""
    memo: dict[int, int] = {0: 0}

    def p(q: int) -> int:
        if q not in memo:
            memo[q] = best_price(bid, {item_id: q})[0]
        return memo[q]

    qs = curve_quantities(bid, item_id, offer)
    for q in qs:
        p(q)
    sampled = len(qs) < offer.max
    if sampled:
        limit = len(memo) + CURVE_REFINE
        gaps = [(a - b, a, b) for a, b in zip(qs, qs[1:]) if b - a > 1]
        heapq.heapify(gaps)
        while gaps and len(memo) < limit:
            _, a, b = heapq.heappop(gaps)
            m = (a + b) // 2
            if p(m) * (b - a) == p(a) * (b - m) + p(b) * (m - a):
                continue  # on the line
            for lo, hi in ((a, m), (m, b)):
                if hi - lo > 1:
                    heapq.heappush(gaps, (lo - hi, lo, hi))
    curve = [{"q": q, "price": memo[q]} for q in sorted(memo)]
    return curve, sampled


def _names(items, auction) -> list[dict]:
    return [{"id": i, "name": auction.item(i).name, "unit": auction.item(i).unit} for i in items]


def bid_view(auction, bid, digest: str) -> dict:
    # Amounts go out as strings of digits: JSON numbers above 2**53 would lose digits in the page.
    # The chart's prices stay numbers: they only place points.
    offers = []
    for item_id, o in bid.offers:
        it = auction.item(item_id)
        curve, sampled = price_curve(bid, item_id, o)
        offers.append({"item": item_id, "name": it.name, "unit": it.unit, "price": str(o.price),
                       "priceText": money(o.price, auction), "max": o.max, "curve": curve, "sampled": sampled})
    # "if"/"then" are explain's English sentences, word for word; "conditions"/"effect" carry the same
    # rule as data, for the page to say it in another language
    rules = [{"id": r.id, "if": [_condition(c, auction) for c in r.conditions], "then": _effect(r.effect, auction),
              "markup": not r.effect.is_discount,
              "conditions": [{"kind": c.kind, "items": _names(c.items, auction),
                              "atLeast": str(c.at_least) if c.kind == "MinSpend" else c.at_least}
                             for c in r.conditions],
              "effect": {"kind": r.effect.kind, "items": _names(r.effect.items, auction),
                         "perUnit": str(r.effect.per_unit), "above": r.effect.above,
                         "amount": str(r.effect.amount)}} for r in bid.rules]
    examples = []
    for x in example_points(bid, auction):
        price, fired = best_price(bid, x)
        examples.append({"quantities": x, "price": str(price), "priceText": money(price, auction),
                         "rules": sorted(fired)})
    return {"hash": digest, "bidder": bid.bidder, "offers": offers, "rules": rules,
            "exclusive": [list(g) for g in bid.exclusive], "examples": examples}


def _cached_view(cur: dict) -> dict:
    key = (_sha(cur["auctionText"].encode("utf-8")), cur["digest"])
    view = VIEWS.get(key)
    if view is None:
        view = bid_view(cur["auction"], cur["bid"], cur["digest"])
        while len(VIEWS) >= MAX_VIEWS:
            VIEWS.pop(next(iter(VIEWS)))
        VIEWS[key] = view
    return view


def state(auction_id: str) -> dict:
    cur = _current(auction_id)
    out = {k: cur[k] for k in ("request", "bidder", "status", "job", "questions", "invalid", "stale")}
    out["auction"] = auction_view(cur["auction"])
    out["bid"] = _cached_view(cur) if cur["bid"] is not None else None
    out["confirmed"] = cur["digest"] if cur["status"] == "confirmed" else None
    out["sealed"] = _sealed_view(cur) if cur["status"] == "confirmed" else None
    return out


def _sealed_view(cur: dict) -> dict | None:
    """Sealed submission of a signed bid: its commitment, and the receipt if the buyer sent one."""
    b = cur["dir"] / "bid"
    if not (b / "commit.json").is_file():
        return None
    commit, _ = load_json(_read(b / "commit.json"))
    receipt = None
    if (b / "receipt.json").is_file():
        receipt, _ = load_json(_read(b / "receipt.json"))
    return {"commitment": commit.get("commitment") if isinstance(commit, dict) else None,
            "receipt": receipt if isinstance(receipt, dict) else None}


def list_auctions() -> list[dict]:
    out = []
    if AUCTIONS.is_dir():
        for d in sorted(AUCTIONS.iterdir()):
            if ID_RE.fullmatch(d.name) and (d / "auction.json").is_file():
                try:
                    out.append({"id": d.name, "status": _current(d.name)["status"]})
                except Problem as p:
                    out.append({"id": d.name, "status": "invalid", "error": str(p)})
    return out


# ---------------------------------------------------------------- actions


def create_auction(body: dict) -> dict:
    text = body.get("announcement")
    if not isinstance(text, str):
        raise Problem(400, "announcement: expected the text of auction.json")
    auction = _parse_auction(text)
    d = AUCTIONS / auction.id
    if (d / "auction.json").exists():
        raise Problem(409, f"auction {auction.id!r} exists already")
    (d / "bid").mkdir(parents=True, exist_ok=True)
    (d / "auction.json").write_text(text, encoding="utf-8")
    return {"id": auction.id}


def _archive(d: Path, tag: str = "") -> None:
    """Move everything in bid/ but the supplier's own files, and the record of the source, to
    auctions/<a>/history/<time><tag>/, outside the folder the translation may write to. So nothing
    a run left there (a note for the next run, say) outlives it."""
    b = d / "bid"
    present = sorted(f for f in b.iterdir() if f.name not in SUPPLIER_FILES) if b.is_dir() else []
    present += [d / SOURCE] if (d / SOURCE).exists() else []
    if not present:
        return
    name = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + tag
    dest, n = d / "history" / name, 1
    while dest.exists():
        dest, n = d / "history" / f"{name}-{n}", n + 1
    dest.mkdir(parents=True)
    for f in present:
        shutil.move(str(f), str(dest / f.name))


def save_request(auction_id: str, body: dict) -> dict:
    d = _dir(auction_id)
    text, bidder = body.get("request"), _id(body.get("bidder"), "bidder")
    if not isinstance(text, str) or not text.strip():
        raise Problem(400, "request: write your offer first")
    if len(text) > 20_000:
        raise Problem(400, "request: at most 20,000 characters")
    new = {"request.md": (text.rstrip() + "\n").encode("utf-8"), "bidder.txt": (bidder + "\n").encode("utf-8")}
    b = d / "bid"
    with _idle():
        _refuse_if_signed(b, "change the offer")
        old = {f: ((b / f).read_bytes() if (b / f).is_file() else None) for f in new}
        if old != new:
            _archive(d)  # a result belongs to the offer it was translated from
        b.mkdir(exist_ok=True)
        for f, data in new.items():
            (b / f).write_bytes(data)
    return state(auction_id)


def _saved_bidder(d: Path, body: dict) -> str:
    """The bidder id saved with the offer; the page's field must not differ from it unsaved."""
    if not (d / "bid" / "request.md").is_file() or not (d / "bid" / "bidder.txt").is_file():
        raise Problem(400, "save your offer first")
    saved = _id(_read(d / "bid" / "bidder.txt").strip(), "bidder.txt")
    if body.get("bidder") not in (None, saved):
        raise Problem(409, "the bidder id differs from the saved one; save your offer first")
    return saved


def plan(auction_id: str, bidder: str, out_name: str = "bid.plan.json") -> dict:
    """Check the translation procedure with ase and return what the supplier approves."""
    d = _dir(auction_id)
    ase, config, _ = _ase_env()
    out = d / out_name
    r = subprocess.run([ase, "plan", "--flow", "ase/bid.flow.json", f"auction={auction_id}", f"bidder={bidder}",
                        "--envelope", "ase/envelope.json", "--config", config, "--workspace", ".", "--out", str(out)],
                       cwd=ROOT, capture_output=True, text=True, timeout=600)
    hashes = [ln.split()[1] for ln in r.stdout.splitlines() if ln.startswith("hash ")]
    if r.returncode != 0 or not hashes:
        raise Problem(502, "ase plan failed: " + (r.stdout + r.stderr)[-1500:])
    return {"hash": hashes[0], "explain": r.stdout}


def show_plan(auction_id: str, body: dict) -> dict:
    return plan(auction_id, _saved_bidder(_dir(auction_id), body))


def _remember(job: dict) -> None:
    JOBS[job["id"]] = job
    finished = [k for k, j in list(JOBS.items()) if j["state"] != "running"]
    for k in finished[:max(0, len(JOBS) - MAX_JOBS)]:
        JOBS.pop(k, None)


def _tampered(b: Path, before: dict[str, bytes | None]) -> list[str]:
    """The supplier's files the run changed, created or removed, and a confirm.txt it left."""
    def now(f: str) -> bytes | None:
        p = b / f
        return p.read_bytes() if p.is_file() and not p.is_symlink() else (b"" if p.exists() or p.is_symlink() else None)
    changed = [f for f, data in before.items() if now(f) != data]
    return changed + (["confirm.txt"] if (b / "confirm.txt").exists() or (b / "confirm.txt").is_symlink() else [])


def _restore(b: Path, before: dict[str, bytes | None]) -> None:
    for f, data in before.items():
        p = b / f
        if p.is_dir() and not p.is_symlink():
            shutil.rmtree(p)
        elif p.exists() or p.is_symlink():
            p.unlink()
        if data is not None:
            p.write_bytes(data)


def _record_source(d: Path, bidder: str, before: dict) -> None:
    """After a completed translation: which request, bidder, announcement and bid belong together.
    Request and announcement as they were when the run started, so a change during it shows."""
    b = d / "bid"
    if not (b / "bid.json").is_file() or (b / "questions.md").exists():
        return
    data, issues = load_json(_read(b / "bid.json"))
    if issues:
        return
    src = {"request": _sha(before["request.md"]), "bidder": bidder, "auction": before["auction"],
           "bid": bid_hash(data)}
    (d / SOURCE).write_text(json.dumps(src, indent=2) + "\n", encoding="utf-8")


def translate(auction_id: str, body: dict) -> dict:
    d = _dir(auction_id)
    b = d / "bid"
    approved = body.get("approvedHash")
    if not isinstance(approved, str):
        raise Problem(400, "approve the translation procedure first")
    _records_dir()
    if not RUN_LOCK.acquire(blocking=False):
        raise Problem(409, "a translation is already running")
    try:
        bidder = _saved_bidder(d, body)
        _refuse_if_signed(b, "translate again")
        job ={"id": uuid.uuid4().hex, "state": "running", "log": "", "error": None, "started": time.time()}
        _remember(job)
        RUNNING[auction_id] = job["id"]
    except BaseException:
        RUN_LOCK.release()
        raise

    def work():
        result = {"state": "failed"}
        before = None
        try:
            # its own plan file: "show the procedure" may run meanwhile and rewrites bid.plan.json
            p = plan(auction_id, bidder, RUN_PLAN)
            if p["hash"] != approved:
                raise Problem(409, "the procedure changed since you approved it; show and approve it again")
            _archive(d)
            before = {f: ((b / f).read_bytes() if (b / f).is_file() else None) for f in SUPPLIER_FILES}
            announced = _file_sha(d / "auction.json")
            ase, config, _ = _ase_env()
            records = _records_dir()
            records.mkdir(parents=True, exist_ok=True)
            r = subprocess.run([ase, "run", "--plan", str(d / RUN_PLAN), "--envelope", "ase/envelope.json",
                                "--config", config, "--workspace", ".", "--approve", approved, "--no-ask",
                                "--record", str(records / f"{auction_id}-{bidder}-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.log"),
                                "--summary", str(d / "summary.json")],
                               cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=RUN_TIMEOUT)
            result["log"] = r.stdout[-4000:]
            if r.returncode != 0:
                result["error"] = f"ase run ended with exit code {r.returncode}"
            else:
                result["state"] = "done"
        except Problem as e:
            result["error"] = str(e)
        except Exception as e:  # reported to the page, never swallowed (a timeout, for one)
            result["error"] = f"{type(e).__name__}: {e}"
        # whatever the run's end: check the supplier's files, then record what belongs together
        try:
            if before is not None:
                tampered = _tampered(b, before)
                if tampered:
                    _restore(b, before)
                    _archive(d, "-rejected")
                    result = {"state": "failed", "log": result.get("log", ""),
                              "error": f"the translation wrote {', '.join(tampered)}, which only you may write; "
                                       "its result was put aside in history/ and your files were restored"}
                elif result["state"] == "done":
                    _record_source(d, bidder, {**before, "auction": announced})
        except Exception as e:
            result = {"state": "failed", "log": result.get("log", ""), "error": f"{type(e).__name__}: {e}"}
        finally:
            RUNNING.pop(auction_id, None)
            JOBS[job["id"]] = {**job, **result}  # a new dict: the page may be reading the old one
            RUN_LOCK.release()

    try:
        threading.Thread(target=work, daemon=True).start()
    except BaseException:
        RUNNING.pop(auction_id, None)
        RUN_LOCK.release()
        raise
    return {"job": job["id"]}


def confirm(auction_id: str, body: dict) -> dict:
    """Sign exactly the bid the supplier saw: the hash shown must be the hash of the file now, and
    the supplier must have typed its first 8 characters."""
    with _idle():
        cur = _current(auction_id)
        if cur["status"] != "bid":
            raise Problem(409, "there is no unconfirmed valid bid")
        if body.get("hash") != cur["digest"]:
            raise Problem(409, "the bid changed since it was shown; reload and check it again")
        prefix = body.get("prefix")
        if not isinstance(prefix, str) or prefix.strip() != cur["digest"].removeprefix("sha256:")[:8]:
            raise Problem(400, "type the first 8 characters of the hash to sign")
        text = confirmation(cur["auction"].id, cur["bid"].bidder, cur["digest"])
        (cur["dir"] / "bid" / "confirm.txt").write_text(text, encoding="utf-8")
    return state(auction_id)


def commit(auction_id: str, body: dict) -> dict:
    """Sealed submission: the commitment of the signed bid (auction/sealed.py), to send to the buyer
    before the deadline. nonce.txt stays here until the reveal; it is never overwritten."""
    from auction import sealed
    with _idle():
        cur = _current(auction_id)
        if cur["status"] != "confirmed":
            raise Problem(409, "sign the bid first")
        b = cur["dir"] / "bid"
        if (b / "nonce.txt").exists():
            raise Problem(409, "this bid is already sealed")
        data, _ = load_json(_read(b / "bid.json"))
        nonce = sealed.new_nonce()
        (b / "nonce.txt").write_text(nonce + "\n", encoding="utf-8")
        (b / "commit.json").write_text(json.dumps(sealed.commit_file(cur["auction"].id, data, nonce), indent=2,
                                                  sort_keys=True) + "\n", encoding="utf-8")
    return state(auction_id)


def save_receipt(auction_id: str, body: dict) -> dict:
    """The buyer's receipt for the commitment: kept to check the published log later."""
    with _idle():
        cur = _current(auction_id)
        view = _sealed_view(cur) if cur["status"] == "confirmed" else None
        if view is None:
            raise Problem(409, "seal the bid first")
        r = body.get("receipt")
        if not isinstance(r, dict) or set(r) != {"auction", "n", "commitment", "hash"} \
                or not isinstance(r["n"], int) or isinstance(r["n"], bool) or r["n"] < 1:
            raise Problem(400, "expected the receipt.json the buyer sent: {auction, n, commitment, hash}")
        if r["auction"] != cur["auction"].id or r["commitment"] != view["commitment"]:
            raise Problem(409, "this receipt is not for this bid's commitment")
        (cur["dir"] / "bid" / "receipt.json").write_text(json.dumps(r, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return state(auction_id)


def commit_file(auction_id: str) -> bytes:
    with _idle():
        cur = _current(auction_id)
        f = cur["dir"] / "bid" / "commit.json"
        if cur["status"] != "confirmed" or not f.is_file():
            raise Problem(409, "seal the bid first")
        return f.read_bytes()


def restart(auction_id: str) -> dict:
    d = _dir(auction_id)
    with _idle():
        _archive(d)
    return state(auction_id)


def export(auction_id: str) -> bytes:
    """The bid for the buyer; once sealed, with nonce.txt: the reveal, for after the deadline."""
    with _idle():
        cur = _current(auction_id)
        if cur["status"] != "confirmed":
            raise Problem(409, "only a confirmed bid can be exported")
        b = cur["dir"] / "bid"
        buf = io.BytesIO()
        files = ("bid.json", "confirm.txt", "nonce.txt") if (b / "nonce.txt").is_file() else ("bid.json", "confirm.txt")
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for f in files:
                z.write(b / f, f"{cur['bid'].bidder}/{f}")
    return buf.getvalue()


# ---------------------------------------------------------------- HTTP


def host_ok(host: str | None) -> bool:
    """Only a loopback name, with any port: the port may differ behind docker -p."""
    h = (host or "").strip().lower()
    name = h[:h.find("]") + 1] if h.startswith("[") else h.split(":", 1)[0]
    rest = h[len(name):]
    return name in HOSTS and (rest == "" or (rest[0] == ":" and rest[1:].isdigit()))


class Handler(BaseHTTPRequestHandler):
    server_version = "auction-gui"

    def log_message(self, fmt, *args):  # quiet; errors are answered as JSON
        pass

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

    def _body(self) -> dict:
        if self.headers.get("X-Auction-Gui") != "1" or not (self.headers.get("Content-Type") or "").startswith("application/json"):
            raise Problem(403, "missing GUI header")
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise Problem(400, "invalid Content-Length") from None
        if length < 0:
            raise Problem(400, "invalid Content-Length")
        if length > MAX_BODY:
            raise Problem(413, "request too large")
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise Problem(400, "invalid JSON") from None
        if not isinstance(body, dict):
            raise Problem(400, "expected a JSON object")
        return body

    def _route(self, method: str):
        if not host_ok(self.headers.get("Host")):
            return self._json(403, {"error": "this GUI answers on 127.0.0.1 only"})
        path = self.path.split("?", 1)[0]
        parts = [p for p in path.split("/") if p]
        try:
            if method == "GET":
                if path in ("/", "/index.html"):
                    return self._file("auctioneer.html" if ROLE == "auctioneer" else "index.html")
                if len(parts) == 2 and parts[0] == "static":
                    return self._file(parts[1])
                if ROLE == "auctioneer":
                    import auctioneer
                    return auctioneer.get(self, parts)
                if parts == ["api", "auctions"]:
                    return self._json(200, list_auctions())
                if len(parts) == 3 and parts[:2] == ["api", "auction"]:
                    return self._json(200, state(parts[2]))
                if len(parts) == 4 and parts[:2] == ["api", "auction"] and parts[3] == "commit":
                    return self._send(200, commit_file(parts[2]), "application/json",
                                      {"Content-Disposition": f'attachment; filename="{parts[2]}-commit.json"'})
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
            body = self._body()
            if ROLE == "auctioneer":
                import auctioneer
                return auctioneer.post(self, parts, body)
            if parts == ["api", "auctions"]:
                return self._json(201, create_auction(body))
            if len(parts) == 4 and parts[:2] == ["api", "auction"]:
                action = {"request": save_request, "plan": show_plan, "translate": translate,
                          "confirm": confirm, "seal": commit, "receipt": save_receipt,
                          "restart": lambda a, b: restart(a)}.get(parts[3])
                if action is None:
                    raise Problem(404, "not found")
                return self._json(200, action(parts[2], body))
            raise Problem(404, "not found")
        except Problem as p:
            return self._json(p.status, {"error": str(p)})
        except Exception as e:  # answered, not dropped: the page shows what went wrong
            return self._json(500, {"error": f"{type(e).__name__}: {e}"})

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
    ap.add_argument("--role", choices=("supplier", "auctioneer"), default="supplier")
    ap.add_argument("--bind", default="127.0.0.1",
                    help="address to listen on; in Docker 0.0.0.0, published only as -p 127.0.0.1:8765:8765")
    ap.add_argument("--workspace", type=Path, default=None,
                    help="checkout holding auction/, bin/, docs/, ase/ and auctions/ (default: this repository)")
    a = ap.parse_args()
    global ROOT, AUCTIONS, ROLE
    ROLE = a.role
    if a.workspace is not None:
        ROOT = a.workspace.resolve()
        AUCTIONS = ROOT / "auctions"
    httpd = serve(a.port, a.bind)
    print(f"{ROLE.capitalize()} GUI on http://127.0.0.1:{a.port}/  (Ctrl-C to stop)", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
