"""Auctioneer GUI (G2): announcement, bid inbox, round, award. Uses server.py's paths, checks and
ase helpers; computes nothing itself beyond what the auction package and ase return.

Layout per auction (the same as the round flow expects):
  auctions/<id>/auction.json
  auctions/<id>/bids/<bidder>/bid.json, confirm.txt     as exported by the supplier GUI
  auctions/<id>/round/round.json, award.json, report.md written by the round flow
"""

from __future__ import annotations

import base64
import binascii
import io
import json
import shutil
import subprocess
import threading
import time
import uuid
import zipfile
from pathlib import Path

import server as s
from auction import winner
from auction.model import ID_RE, load_json, parse_auction

MAX_FILE = 200_000
ROUND_LOCK = threading.Lock()   # one round at a time; held for the whole run


def ase_plan(auction_id: str, out: Path) -> dict:
    ase, config, _ = s._ase_env()
    r = subprocess.run([ase, "plan", "--flow", "ase/round.flow.json", f"auction={auction_id}",
                        "--envelope", "ase/envelope.json", "--config", config, "--workspace", ".", "--out", str(out)],
                       cwd=s.ROOT, capture_output=True, text=True, timeout=600)
    hashes = [ln.split()[1] for ln in r.stdout.splitlines() if ln.startswith("hash ")]
    if r.returncode != 0 or not hashes:
        raise s.Problem(502, "ase plan failed: " + (r.stdout + r.stderr)[-1500:])
    return {"hash": hashes[0], "explain": r.stdout}


def _run_ase(plan_file: Path, approved: str, auction_id: str, summary: Path, job: dict) -> None:
    ase, config, _ = s._ase_env()
    records = s._records_dir()
    records.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    try:
        r = subprocess.run([ase, "run", "--plan", str(plan_file), "--envelope", "ase/envelope.json",
                            "--config", config, "--workspace", ".", "--approve", approved, "--no-ask",
                            "--record", str(records / f"{auction_id}-round-{stamp}.log"), "--summary", str(summary)],
                           cwd=s.ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=s.RUN_TIMEOUT)
    except subprocess.TimeoutExpired:
        raise s.Problem(504, "the round did not finish in time") from None
    job["log"] = r.stdout[-4000:]
    if r.returncode != 0:
        raise s.Problem(502, f"ase run ended with exit code {r.returncode}")


def _start_job(work) -> dict:
    if not ROUND_LOCK.acquire(blocking=False):
        raise s.Problem(409, "a round is already running")
    job = {"id": uuid.uuid4().hex, "state": "running", "log": "", "started": time.time()}
    s._remember(job)

    def run():
        try:
            work(job)
            job["state"] = "done"
        except s.Problem as e:
            job["state"], job["error"] = "failed", str(e)
        except Exception as e:  # reported to the page, never swallowed
            job["state"], job["error"] = "failed", f"{type(e).__name__}: {e}"
        finally:
            ROUND_LOCK.release()

    threading.Thread(target=run, daemon=True).start()
    return {"job": job["id"]}


def _announcement(d: Path):
    return s._parse_auction(s._read(d / "auction.json"))


def list_view() -> list[dict]:
    out = []
    if s.AUCTIONS.is_dir():
        for d in sorted(s.AUCTIONS.iterdir()):
            if ID_RE.fullmatch(d.name) and (d / "auction.json").is_file():
                bids = d / "bids"
                n = len([b for b in bids.iterdir() if b.is_dir()]) if bids.is_dir() else 0
                out.append({"id": d.name, "bids": n, "solved": (d / "round" / "award.json").is_file()})
    return out


def check_announcement(body: dict) -> tuple[object, list]:
    data = body.get("announcement")
    if not isinstance(data, dict):
        raise s.Problem(400, "announcement: expected an object")
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    parsed, issues = load_json(text)            # the same strict path a file takes
    auction = None
    if not issues:
        auction, issues = parse_auction(parsed)
    return auction, [i.render() for i in issues], text


def validate_announcement(body: dict) -> dict:
    _, issues, _ = check_announcement(body)
    return {"ok": not issues, "issues": issues}


def save_announcement(body: dict) -> dict:
    auction, issues, text = check_announcement(body)
    if issues:
        raise s.Problem(422, "; ".join(issues))
    d = s.AUCTIONS / auction.id
    has_bids = (d / "bids").is_dir() and any((d / "bids").iterdir())
    if (d / "auction.json").exists() and (has_bids or (d / "round").exists()):
        raise s.Problem(409, "bids exist for this auction; the announcement can no longer change")
    d.mkdir(parents=True, exist_ok=True)
    (d / "auction.json").write_text(text, encoding="utf-8")
    return state(auction.id)


def _accepted_now(auction, d: Path) -> dict:
    bids = d / "bids"
    if not bids.is_dir():
        return {"auction": auction.id, "bids": [], "rejected": []}
    data, issues = winner.close(auction, str(bids))
    if issues:
        raise s.Problem(500, "; ".join(i.render() for i in issues))
    return data


def state(auction_id: str) -> dict:
    d = s._dir(auction_id)
    auction = _announcement(d)
    closed = _accepted_now(auction, d)
    bids = []
    for e in closed["bids"]:
        b, _ = winner.parse_bid(e["bid"], auction)
        bids.append({"bidder": e["bidder"], "status": "accepted", "hash": e["hash"],
                     "view": s.bid_view(auction, b, e["hash"])})
    for r in closed["rejected"]:
        bids.append({"bidder": r["folder"], "status": "rejected", "reason": r["reason"]})
    bids.sort(key=lambda x: x["bidder"])
    return {"auction": s.auction_view(auction), "announcement": (d / "auction.json").read_text(encoding="utf-8"),
            "bids": bids, "round": round_view(auction, d, closed)}


def round_view(auction, d: Path, closed_now: dict) -> dict | None:
    rd = d / "round"
    if not (rd / "award.json").is_file() or not (rd / "round.json").is_file():
        return None
    round_data, i1 = load_json((rd / "round.json").read_text(encoding="utf-8"))
    award, i2 = load_json((rd / "award.json").read_text(encoding="utf-8"))
    if i1 or i2:
        return {"error": "round files are not valid JSON"}
    bids, issues = winner.load_bids(round_data, auction, "round.json")
    rh = winner.round_hash(round_data)
    problems = [i.render() for i in issues] if issues else \
        [i.render() for i in winner.check_award(auction, bids, rh, award, "award.json")]
    stale = sorted(e["hash"] for e in round_data.get("bids", [])) != sorted(e["hash"] for e in closed_now["bids"])
    # amounts as strings of digits, like the supplier page: the page formats them by language
    winners = [{**w, "payment": str(w["payment"])} for w in award.get("winners", [])]
    coverage = [{"item": it.id, "name": it.name, "unit": it.unit, "demand": it.quantity,
                 "awarded": sum(w["quantities"].get(it.id, 0) for w in award.get("winners", []))}
                for it in auction.items]
    report = (rd / "report.md").read_text(encoding="utf-8") if (rd / "report.md").is_file() else ""
    published = s.ROOT / "public" / d.name / "public.json"
    return {"status": award.get("status"), "total": str(award.get("total", 0)),
            "solver": award.get("solver"), "roundHash": rh, "checked": not problems, "problems": problems,
            "stale": stale, "winners": winners, "coverage": coverage, "rejected": round_data.get("rejected", []),
            "report": report, "published": published.is_file(), "scenarios": _scenarios(d),
            "publishedPath": f"public/{d.name}/public.json"}


def import_bid(auction_id: str, body: dict) -> dict:
    """A zip as exported by the supplier GUI: exactly <bidder>/bid.json and <bidder>/confirm.txt."""
    d = s._dir(auction_id)
    if (d / "round").exists():
        raise s.Problem(409, "the round has been run; start a new auction for new bids")
    try:
        raw = base64.b64decode(body.get("zip", ""), validate=True)
        z = zipfile.ZipFile(io.BytesIO(raw))
    except (binascii.Error, zipfile.BadZipFile, TypeError, ValueError):
        raise s.Problem(400, "expected a zip file as exported by the supplier GUI")
    names = sorted(i.filename for i in z.infolist())
    bidders = {n.split("/", 1)[0] for n in names}
    if len(bidders) != 1:
        raise s.Problem(400, "the zip must hold the files of exactly one bidder")
    bidder = s._id(bidders.pop(), "bidder folder")
    if names != [f"{bidder}/bid.json", f"{bidder}/confirm.txt"]:
        raise s.Problem(400, f"the zip must hold exactly {bidder}/bid.json and {bidder}/confirm.txt")
    if any(i.file_size > MAX_FILE for i in z.infolist()):
        raise s.Problem(413, "file too large")
    target = d / "bids" / bidder
    if target.exists():
        raise s.Problem(409, f"a bid of {bidder!r} is already in the inbox; remove it first")
    target.mkdir(parents=True)
    for f in ("bid.json", "confirm.txt"):
        (target / f).write_bytes(z.read(f"{bidder}/{f}"))
    return state(auction_id)


def remove_bid(auction_id: str, body: dict) -> dict:
    d = s._dir(auction_id)
    if (d / "round").exists():
        raise s.Problem(409, "the round has been run; its bids stay as they were")
    bidder = s._id(body.get("bidder"), "bidder")
    src = d / "bids" / bidder
    if not src.is_dir():
        raise s.Problem(404, f"no bid of {bidder!r}")
    dest = d / "bids-removed" / f"{bidder}-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}"
    dest.parent.mkdir(exist_ok=True)
    shutil.move(str(src), str(dest))
    return state(auction_id)


def plan_round(auction_id: str, body: dict) -> dict:
    d = s._dir(auction_id)
    return ase_plan(auction_id, d / "round.plan.json")


def run_round(auction_id: str, body: dict) -> dict:
    d = s._dir(auction_id)
    approved = body.get("approvedHash")
    if not isinstance(approved, str):
        raise s.Problem(400, "approve the round procedure first")
    s._records_dir()
    if (d / "round").exists():
        raise s.Problem(409, "this round has been run; its result stays as it is")
    if not _accepted_now(_announcement(d), d)["bids"]:
        raise s.Problem(409, "no accepted bid in the inbox")

    def work(job):
        p = plan_round(auction_id, {})
        if p["hash"] != approved:
            raise s.Problem(409, "the procedure changed since you approved it; show and approve it again")
        _run_ase(d / "round.plan.json", approved, auction_id, d / "round-summary.json", job)

    return _start_job(work)


def _public_doc(auction_id: str) -> tuple[dict, Path]:
    from auction import public
    d = s._dir(auction_id)
    rd = d / "round"
    if not (rd / "award.json").is_file():
        raise s.Problem(409, "run the round first")
    ann, i0 = load_json(s._read(d / "auction.json"))
    round_data, i1 = load_json(s._read(rd / "round.json"))
    award, i2 = load_json(s._read(rd / "award.json"))
    if i0 or i1 or i2:
        raise s.Problem(422, "round files are not valid JSON")
    auction, issues = parse_auction(ann)
    if not issues:
        doc, issues = public.publish(auction, ann, round_data, award)
    if issues:
        raise s.Problem(409, "not published: " + "; ".join(i.render() for i in issues))
    return doc, s.ROOT / "public" / auction_id / "public.json"


def publish(auction_id: str, body: dict) -> dict:
    """Write public/<auction>/public.json for the results page; commit and push it to publish.
    A different result already published for this auction is never overwritten."""
    doc, target = _public_doc(auction_id)
    text = json.dumps(doc, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    if target.is_file() and target.read_text(encoding="utf-8") != text:
        raise s.Problem(409, f"{target.relative_to(s.ROOT)} holds a different result; remove it by hand if this is intended")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return state(auction_id)


def _round_for_analysis(auction_id: str):
    d = s._dir(auction_id)
    rd = d / "round"
    if not (rd / "award.json").is_file():
        raise s.Problem(409, "run the round first")
    auction = _announcement(d)
    round_data, i1 = load_json(s._read(rd / "round.json"))
    award, i2 = load_json(s._read(rd / "award.json"))
    if i1 or i2:
        raise s.Problem(422, "round files are not valid JSON")
    bids, issues = winner.load_bids(round_data, auction, "round.json")
    if issues:
        raise s.Problem(422, "; ".join(i.render() for i in issues))
    if award.get("status") != "optimal":
        raise s.Problem(409, "the round has no award to compare with")
    return d, auction, bids, winner.round_hash(round_data), award


def _scenarios(d: Path) -> list[dict]:
    out = []
    sd = d / "round" / "scenarios"
    for f in sorted(sd.glob("*.json"), key=lambda f: int(f.stem)) if sd.is_dir() else []:
        a, issues = load_json(s._read(f))
        if not issues:
            out.append({"n": int(f.stem), "scenario": a.get("scenario"), "status": a.get("status"),
                        "total": str(a.get("total", 0)),
                        "winners": [{**w, "payment": str(w["payment"])} for w in a.get("winners", [])]})
    return out


def run_scenario(auction_id: str, body: dict) -> dict:
    """A what-if award under side constraints (thesis §4.2). Solved here, without ase: no model is
    involved and the official award does not change. Checked like the award, then kept in
    round/scenarios/<n>.json."""
    from auction.scenario import parse_scenario
    d, auction, bids, rh, _ = _round_for_analysis(auction_id)
    data = body.get("scenario")
    _, issues = parse_scenario(data, {e.bidder: b for e, b in bids})
    if issues:
        raise s.Problem(422, "; ".join(i.render() for i in issues))
    if not ROUND_LOCK.acquire(blocking=False):
        raise s.Problem(409, "the solver is busy")
    try:
        award = winner.solve(auction, bids, rh, time_limit=60, scenario_data=data)
    finally:
        ROUND_LOCK.release()
    if award["status"] not in ("optimal", "infeasible"):
        raise s.Problem(504, f"no answer within 60 s ({award['status']})")
    problems = winner.check_award(auction, bids, rh, award, "scenario")
    if problems:
        raise s.Problem(500, "the scenario's award fails the check: " + "; ".join(i.render() for i in problems))
    sd = d / "round" / "scenarios"
    sd.mkdir(exist_ok=True)
    n = 1 + max((int(f.stem) for f in sd.glob("*.json") if f.stem.isdigit()), default=0)
    (sd / f"{n}.json").write_text(json.dumps(award, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return state(auction_id)


def ask(auction_id: str, body: dict) -> dict:
    """Price feedback (thesis §4.2.1) for one supplier and the quantities it would like to win."""
    d, auction, bids, rh, _ = _round_for_analysis(auction_id)
    bidder = s._id(body.get("bidder"), "bidder")
    by = {e.bidder: b for e, b in bids}
    if bidder not in by:
        raise s.Problem(404, f"{bidder!r} has no bid in this round")
    want = body.get("want")
    if not isinstance(want, dict) or any(by[bidder].offer(i) is None or not isinstance(q, int) or isinstance(q, bool)
                                         or not 0 <= q <= by[bidder].offer(i).max for i, q in want.items()):
        raise s.Problem(400, f"want: quantities within {bidder}'s offer")
    if not ROUND_LOCK.acquire(blocking=False):
        raise s.Problem(409, "the solver is busy")
    try:
        r = winner.ask_price(auction, bids, rh, bidder, want)
    finally:
        ROUND_LOCK.release()
    return {k: (str(v) if k in ("baseTotal", "totalWithWant", "ask", "theirPayment") else v) for k, v in r.items()}


def download(auction_id: str, what: str) -> tuple[bytes, str, str]:
    d = s._dir(auction_id)
    files = {"announcement": (d / "auction.json", "application/json", f"{auction_id}.json"),
             "report": (d / "round" / "report.md", "text/markdown; charset=utf-8", f"{auction_id}-report.md"),
             "award": (d / "round" / "award.json", "application/json", f"{auction_id}-award.json")}
    if what not in files or not files[what][0].is_file():
        raise s.Problem(404, "not available")
    f, ctype, name = files[what]
    return f.read_bytes(), ctype, name


POST_AUCTION = {"import": import_bid, "remove": remove_bid, "plan": plan_round, "run": run_round, "publish": publish,
                "scenario": run_scenario, "ask": ask}


def get(h, parts: list[str]):
    """GET routes of the auctioneer role; h is server.Handler."""
    if parts == ["api", "auctions"]:
        return h._json(200, list_view())
    if len(parts) == 3 and parts[:2] == ["api", "auction"]:
        return h._json(200, state(parts[2]))
    if len(parts) == 5 and parts[:2] == ["api", "auction"] and parts[3] == "download":
        data, ctype, name = download(parts[2], parts[4])
        return h._send(200, data, ctype, {"Content-Disposition": f'attachment; filename="{name}"'})
    if len(parts) == 3 and parts[:2] == ["api", "job"]:
        job = s.JOBS.get(parts[2])
        if job is None:
            raise s.Problem(404, "no such job")
        return h._json(200, job)
    raise s.Problem(404, "not found")


def post(h, parts: list[str], body: dict):
    if parts == ["api", "announcement", "validate"]:
        return h._json(200, validate_announcement(body))
    if parts == ["api", "announcement"]:
        return h._json(200, save_announcement(body))
    if len(parts) == 4 and parts[:2] == ["api", "auction"] and parts[3] in POST_AUCTION:
        return h._json(200, POST_AUCTION[parts[3]](parts[2], body))
    raise s.Problem(404, "not found")
