#!/usr/bin/env python3
"""Pilot: single-item Cost of Production instances (thesis §6.2.1) through SQS.

  python3 pilot/run.py --out DIR [--suppliers 2,8,32,64] [--seeds 1-30] [--parallel 4] [--time-limit 60]

For every seed, number of suppliers, bid policy (incremental | total), number of fixed intervals
(4 | 8) and variant (A: fixed intervals as in §6.2.1; B: plus the first fixed-cost step as a
lump-sum markup, §5.2.2.1): generate LESS bids from the cost model, validate them, solve SQS
with HiGHS, check the award independently, and record
  spend      what the buyer pays (pay-as-bid)
  split      reference: best split award at 30 % / 70 % with truthful quotes (§6.2.1.3)
  efficient  least true cost of covering the demand with any split (dynamic programming)
  true cost  the winners' true cost of the awarded quantities
  time, status (optimal | time-limit), number of rules per bid.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from auction.canonical import bid_hash  # noqa: E402
from auction.model import parse_auction, parse_bid  # noqa: E402
from auction import winner  # noqa: E402
from pilot import cop  # noqa: E402

AUCTION = {"id": "cop", "title": "Cost of Production pilot", "currency": "USD", "minorUnits": 2,
           "items": [{"id": "item", "name": "Item", "unit": "units", "quantity": cop.W}],
           "rules": {"maxRules": 16, "maxConditions": 1}}


def one(job: tuple) -> dict:
    seed, n, policy, k, variant, time_limit, overhead = job
    a, _ = parse_auction(AUCTION)
    ps = cop.suppliers(seed, n, overhead)
    entries, bids, rules = [], [], []
    for s, p in enumerate(ps):
        lump = cop.first_step_lump(p) if variant == "B" else 0
        prices = (cop.incremental_prices if policy == "incremental" else cop.total_prices)(p, k, lump)
        data = cop.less_bid("cop", f"s{s:02d}", "item", policy, prices, k, lump)
        bid, issues = parse_bid(data, a)
        if issues:
            return {"job": job, "error": f"invalid bid s{s}: {issues[0].render()}"}
        entry = winner.Entry(f"s{s:02d}", bid_hash(data), data)
        entries.append({"bidder": entry.bidder, "hash": entry.hash, "bid": data})
        bids.append((entry, bid))
        rules.append(len(bid.rules))
    round_data = {"auction": "cop", "bids": entries, "rejected": []}
    rh = winner.round_hash(round_data)
    t0 = time.perf_counter()
    award = winner.solve(a, bids, rh, time_limit=time_limit)
    seconds = time.perf_counter() - t0
    out = {"overhead": overhead, "seed": seed, "suppliers": n, "policy": policy, "intervals": k, "variant": variant,
           "status": award["status"], "seconds": round(seconds, 3), "rulesPerBid": max(rules),
           "split": cop.cents(cop.split_award(ps)), "efficient": cop.cents(cop.efficient_cost(ps))}
    if award["status"] in ("optimal", "time-limit"):
        if award["status"] == "optimal":
            problems = winner.check_award(a, bids, rh, award, "award")
            out["checked"] = not problems
        out["spend"] = award["total"]
        out["winners"] = len(award["winners"])
        out["trueCost"] = cop.cents(sum(cop.cost(ps[int(w["bidder"][1:])], w["quantities"]["item"]) for w in award["winners"]))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--suppliers", default="2,8,32,64")
    ap.add_argument("--seeds", default="1-30")
    ap.add_argument("--parallel", type=int, default=4)
    ap.add_argument("--time-limit", type=float, default=60.0)
    ap.add_argument("--overhead", type=float, default=0.0, help="fixed overhead A in dollars (Figure 5.6: 5000)")
    a = ap.parse_args()
    lo, hi = (int(v) for v in a.seeds.split("-"))
    jobs = [(seed, n, policy, k, variant, a.time_limit, a.overhead)
            for n in (int(v) for v in a.suppliers.split(","))
            for policy in ("incremental", "total") for k in (4, 8) for variant in ("A", "B")
            for seed in range(lo, hi + 1)]
    a.out.mkdir(parents=True, exist_ok=False)
    results = []
    with ProcessPoolExecutor(a.parallel) as ex:
        for r in ex.map(one, jobs):
            results.append(r)
            if len(results) % 40 == 0:
                print(f"{len(results)}/{len(jobs)}", flush=True)
    (a.out / "results.json").write_text(json.dumps({"timeLimit": a.time_limit, "overhead": a.overhead, "runs": results}, indent=1))
    print(f"done: {len(results)} instances, {sum('error' in r for r in results)} errors")
    return 0


if __name__ == "__main__":
    sys.exit(main())
