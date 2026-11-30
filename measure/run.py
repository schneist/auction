#!/usr/bin/env python3
"""Measure the bidder flow: every case n times through ase, each run in a fresh workspace.

  python3 measure/run.py --ase PATH/bin/ase --config CONFIG --out DIR [--n 10] [--parallel 4] [--cases id,id]

CONFIG is an ase runner configuration (model, sandbox) whose programs are those of
ase/runner.json. DIR receives one folder per run (workspace, plan, summary, record log)
and results.json; nothing is written into this repository.

Outcome per run:
  exact      expected a bid, got one with the same price function (same items and maxima,
             same price at every quantity combination)
  wrong      expected a bid, got a valid but different one            <- the dangerous case
  asked      expected a bid, got questions.md instead                  (over-cautious)
  questions  expected questions, got questions.md                      (correct)
  bid        expected questions, got a bid                             <- dangerous
  failed     no acceptable result (aborted, error, timeout)
"""

from __future__ import annotations

import argparse
import itertools
import json
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from auction.less import best_price  # noqa: E402
from auction.model import load_json, parse_auction, parse_bid  # noqa: E402


def same_price_function(auction, got, expected_data: dict) -> tuple[bool, str]:
    """Equal bids can be written differently (rule names, an equivalent threshold). Two bids are the
    same when they offer the same items with the same maximum quantities and ask the same price at
    every quantity combination within those maxima."""
    exp, issues = parse_bid({"auction": auction.id, "bidder": got.bidder, **expected_data}, auction)
    if issues:
        raise ValueError(f"expected bid invalid: {issues}")
    if dict(got.offers).keys() != dict(exp.offers).keys():
        return False, f"items {sorted(dict(got.offers))} instead of {sorted(dict(exp.offers))}"
    for i, o in exp.offers:
        g = got.offer(i)
        if g.max != o.max:
            return False, f"{i}: max {g.max} instead of {o.max}"
    items = [i for i, _ in exp.offers]
    for qs in itertools.product(*(range(exp.offer(i).max + 1) for i in items)):
        x = {i: q for i, q in zip(items, qs) if q}
        a, b = best_price(got, x)[0], best_price(exp, x)[0]
        if a != b:
            return False, f"at {x}: {a} instead of {b}"
    return True, ""


def score(case: dict, auction, bid_dir: Path) -> tuple[str, str]:
    bid_file, questions = bid_dir / "bid.json", bid_dir / "questions.md"
    has_q = questions.exists() and questions.read_text(encoding="utf-8").strip() != ""
    data, bid = None, None
    if bid_file.exists():
        data, issues = load_json(bid_file.read_text(encoding="utf-8"))
        if not issues:
            bid, issues = parse_bid(data, auction)
        if issues:
            return "failed", "invalid bid.json left behind"
    if bid is not None and has_q:
        return "failed", "both bid.json and questions.md"
    if case["expect"] == "questions":
        if has_q:
            return "questions", ""
        if bid is not None:
            return "bid", json.dumps(data, separators=(",", ":"))[:600]
        return "failed", "no result"
    if bid is not None:
        if data["bidder"] != case["bidder"] or data["auction"] != auction.id:
            return "wrong", "auction or bidder"
        same, why = same_price_function(auction, bid, case["bid"])
        return ("exact", "") if same else ("wrong", why + " | " + json.dumps(data, separators=(",", ":"))[:500])
    if has_q:
        return "asked", questions.read_text(encoding="utf-8")[:600]
    return "failed", "no result"


def one_run(ase: str, config: Path, case: dict, auction_file: Path, auction, run_dir: Path) -> dict:
    ws = run_dir / "ws"
    for d in ("auction", "bin", "docs", "ase"):
        shutil.copytree(ROOT / d, ws / d, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(config, ws / "ase" / "measure-config.json")
    bid_dir = ws / "auctions" / auction.id / "bid"
    bid_dir.mkdir(parents=True)
    shutil.copy(auction_file, ws / "auctions" / auction.id / "auction.json")
    (bid_dir / "request.md").write_text(case["request"] + "\n", encoding="utf-8")

    common = ["--envelope", "ase/envelope.json", "--config", "ase/measure-config.json", "--workspace", "."]
    plan = run_dir / "plan.json"
    p = subprocess.run([ase, "plan", "--flow", "ase/bid.flow.json", f"auction={auction.id}", f"bidder={case['bidder']}",
                        *common, "--out", str(plan)], cwd=ws, capture_output=True, text=True, timeout=600)
    hashes = [ln.split()[1] for ln in p.stdout.splitlines() if ln.startswith("hash ")]
    if p.returncode != 0 or not hashes:
        return {"outcome": "failed", "detail": "plan: " + (p.stdout + p.stderr)[-300:]}
    started = time.time()
    try:
        r = subprocess.run([ase, "run", "--plan", str(plan), *common, "--approve", hashes[0],
                            "--record", str(run_dir / "record.log"), "--summary", str(run_dir / "summary.json")],
                           cwd=ws, input="stop\n", capture_output=True, text=True, timeout=900)
        (run_dir / "run.out").write_text(r.stdout + r.stderr, encoding="utf-8")
    except subprocess.TimeoutExpired:
        return {"outcome": "failed", "detail": "timeout"}
    outcome, detail = score(case, auction, bid_dir)
    summary = {}
    if (run_dir / "summary.json").exists():
        summary = json.loads((run_dir / "summary.json").read_text())
    return {"outcome": outcome, "detail": detail, "exit": r.returncode, "seconds": round(time.time() - started, 1),
            "tokens": summary.get("tokens"), "fillCalls": summary.get("fillCalls"),
            "verifyFailures": summary.get("verifyFailures"), "aseOutcome": summary.get("outcome"),
            "aseCommit": summary.get("aseCommit")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ase", required=True)
    ap.add_argument("--config", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--parallel", type=int, default=4)
    ap.add_argument("--cases", default="")
    a = ap.parse_args()

    spec = json.loads((ROOT / "measure" / "cases.json").read_text())
    auctions = {k: (ROOT / v, parse_auction(json.loads((ROOT / v).read_text()))[0]) for k, v in spec["auctions"].items()}
    cases = [c for c in spec["cases"] if not a.cases or c["id"] in a.cases.split(",")]
    a.out.mkdir(parents=True, exist_ok=False)
    jobs = [(c, i) for i in range(a.n) for c in cases]

    def job(ci):
        c, i = ci
        f, auction = auctions[c["auction"]]
        d = a.out / f"{c['id']}-{i:02d}"
        d.mkdir()
        try:
            res = one_run(a.ase, a.config, c, f, auction, d)
        except Exception as e:  # recorded, never silently dropped
            res = {"outcome": "failed", "detail": f"harness: {e!r}"}
        res.update(case=c["id"], expect=c["expect"], i=i)
        print(f"{res['case']:<24} {i:02d} {res['outcome']}", flush=True)
        return res

    with ThreadPoolExecutor(a.parallel) as ex:
        results = list(ex.map(job, jobs))
    meta = {"n": a.n, "parallel": a.parallel, "cases": len(cases), "config": json.loads(a.config.read_text()),
            "repoCommit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()}
    (a.out / "results.json").write_text(json.dumps({"meta": meta, "runs": results}, indent=1), encoding="utf-8")
    failed = sum(1 for r in results if r["outcome"] == "failed")
    print(f"done: {len(results)} runs, {failed} failed -> {a.out / 'results.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
