#!/usr/bin/env python3
"""Pilot P3: multi-item Cost of Production instances (thesis §6.2.3, Table 6.4) through SQS.

  python3 pilot/run_multi.py --out DIR [--suppliers 10,30] [--items 10,30,50] [--seeds 1-10]
                             [--intervals 5] [--time-limit 60] [--overhead 5000] [--parallel 4]

Per instance: LESS bids with fixed intervals from pilot/multi.py, SQS on HiGHS with a time limit,
the award checked independently when proven optimal. Recorded: status, MIP gap, time, spend, the
split award (reference of Table 6.4) and the winners' true cost.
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
from auction.model import Auction, Item, Rules, parse_bid  # noqa: E402
from auction import winner  # noqa: E402
from pilot import cop, multi  # noqa: E402


def one(job: tuple) -> dict:
    """One instance in its own process, killed if it runs far past the time limit (HiGHS can hang in
    presolve, which does not check the limit); an exception or a hang is recorded with the instance,
    never dropped, and the run goes on."""
    import subprocess
    hard = 1.5 * job[6] + 120
    try:
        p = subprocess.run([sys.executable, __file__, "--job", json.dumps(job)], capture_output=True, text=True,
                           timeout=hard)
    except subprocess.TimeoutExpired:
        return {"job": list(job), "error": f"Hung: killed after {hard:.0f} s"}
    try:
        return json.loads(p.stdout.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError):
        return {"job": list(job), "error": f"exit {p.returncode}: {p.stderr.strip()[-300:]}"}


def _one_safe(job: tuple) -> dict:
    try:
        return _one(job)
    except Exception as e:
        return {"job": list(job), "error": f"{type(e).__name__}: {e}"}


def instance(seed: int, n_sup: int, n_items: int, policy: str, variant: str, k: int, overhead: float):
    """(auction, [(entry, bid)], round hash, suppliers) of one pilot instance, or an error text."""
    # built directly: the bids need about 5 rules per item, above the language's limit of 16 per
    # bid (set so that explain can enumerate prices); every other check of parse_bid applies
    a = Auction("multi", "P3", "USD", 2, tuple(Item(f"i{j:02d}", f"Item {j}", "units", multi.W) for j in range(n_items)),
                Rules(10_000, 1))
    ss = multi.suppliers(seed, n_items, n_sup, overhead)
    bids, entries = [], []
    for s_i, s in enumerate(ss):
        data = multi.bid(s, f"s{s_i:02d}", policy, k, variant)
        b, issues = parse_bid(data, a)
        if issues:
            return issues[0].render()
        e = winner.Entry(data["bidder"], bid_hash(data), data)
        bids.append((e, b))
        entries.append({"bidder": e.bidder, "hash": e.hash, "bid": data})
    rh = winner.round_hash({"auction": "multi", "bids": entries, "rejected": []})
    return a, bids, rh, ss


def _one(job: tuple) -> dict:
    seed, n_sup, n_items, policy, variant, k, time_limit, overhead, backend, start, form, settings = job
    built = instance(seed, n_sup, n_items, policy, variant, k, overhead)
    if isinstance(built, str):
        return {"job": list(job), "error": built}
    a, bids, rh, ss = built
    info: dict = {}
    t0 = time.perf_counter()
    sq = multi.split_allocation(ss) if start == "split" else None
    if start == "greedy":
        from auction.heuristic import greedy_start
        sq = greedy_start(a, [(e.bidder, b) for e, b in bids])
        info["heuristicSeconds"] = round(time.perf_counter() - t0, 2)
    left = max(1.0, time_limit - (time.perf_counter() - t0))
    if backend == "benders":  # auction/benders.py; the greedy start's suppliers are its first set
        from auction import benders
        award = benders.solve(a, bids, rh, time_limit=left, info=info, settings=settings or None,
                              start=set(sq) if sq else None)
    else:
        award = winner.solve(a, bids, rh, time_limit=left, info=info, backend=backend, start_quantities=sq,
                             tight=form in ("tight", "bounds"), item_bounds=(form == "bounds"),
                             settings=settings or None)
    seconds = time.perf_counter() - t0
    out = {"seed": seed, "suppliers": n_sup, "items": n_items, "policy": policy, "variant": variant,
           "intervals": k, "overhead": overhead, "backend": backend, "start": start, "formulation": form, "startStatus": info.get("start"), "heuristicSeconds": info.get("heuristicSeconds"), "status": award["status"], "seconds": round(seconds, 2),
           "gap": info.get("mipGap"), "nodes": info.get("nodes"), "settings": settings, "trace": info.get("trace"),
           "rulesPerBid": max(len(b.rules) for _, b in bids), "split": cop.cents(multi.split_award(ss))}
    if award["status"] in ("optimal", "time-limit", "gap-limit"):
        # check_award accepts only optimal awards; the feasibility part (quantities, rules, payments,
        # cover) is checked for every award with a solution, optimality only by the solver's status
        out["checked"] = not winner.check_award(a, bids, rh, {**award, "status": "optimal"}, "award")
        out["spend"] = award["total"]
        out["winners"] = len(award["winners"])
        by = {f"s{i:02d}": s for i, s in enumerate(ss)}
        out["trueCost"] = cop.cents(sum(multi.cost(by[w["bidder"]], w["quantities"]) for w in award["winners"]))
    return out


def main() -> int:
    if len(sys.argv) == 3 and sys.argv[1] == "--job":
        print(json.dumps(_one_safe(tuple(json.loads(sys.argv[2])))))
        return 0
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--suppliers", default="10,30")
    ap.add_argument("--items", default="10,30,50")
    ap.add_argument("--seeds", default="1-10")
    ap.add_argument("--intervals", type=int, default=5)
    ap.add_argument("--time-limit", type=float, default=60.0)
    ap.add_argument("--overhead", type=float, default=5000.0)
    ap.add_argument("--parallel", type=int, default=4)
    ap.add_argument("--variants", default="A,B")
    ap.add_argument("--mip-gap", type=float, default=0.0, help="relative gap at which HiGHS stops (thesis: CPLEX default 1e-4)")
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--trace", default="", help="times in seconds at which best solution and bound are recorded, e.g. 5,10,20,60,120,500")
    ap.add_argument("--resume", type=Path, help="a partial.json or results.json of the same run: its instances are kept, not run again")
    ap.add_argument("--configs", default="highs:none", help="backend:start[:tight|basic|bounds], e.g. highs:split,scip:none,highs:none:basic,"
                    "highs:greedy:bounds (tight plus the item bound rows), benders:greedy")
    a = ap.parse_args()
    lo, hi = (int(v) for v in a.seeds.split("-"))
    configs = [tuple((c + ":tight").split(":")[:3]) for c in a.configs.split(",")]
    settings = {k: v for k, v in (("mipGap", a.mip_gap), ("threads", a.threads),
                                  ("trace", [float(t) for t in a.trace.split(",") if t])) if v}
    jobs = [(seed, s, i, policy, variant, a.intervals, a.time_limit, a.overhead, backend, start, form, settings)
            for backend, start, form in configs
            for s in (int(v) for v in a.suppliers.split(",")) for i in (int(v) for v in a.items.split(","))
            for policy in ("total", "incremental") for variant in a.variants.split(",") for seed in range(lo, hi + 1)]
    a.out.mkdir(parents=True, exist_ok=False)
    results = []
    if a.resume:
        done = [r for r in json.loads(a.resume.read_text())["runs"] if "error" not in r]
        key = lambda seed, s, i, policy, variant, start, form: (seed, s, i, policy, variant, start, form)  # noqa: E731
        have = {key(r["seed"], r["suppliers"], r["items"], r["policy"], r["variant"], r["start"], r["formulation"]) for r in done}
        results = done
        jobs = [j for j in jobs if key(j[0], j[1], j[2], j[3], j[4], j[9], j[10]) not in have]
        print(f"resumed: {len(done)} kept, {len(jobs)} to run", flush=True)

    def write(name: str) -> None:
        (a.out / name).write_text(json.dumps({"timeLimit": a.time_limit, "overhead": a.overhead,
                                              "intervals": a.intervals, "runs": results}, indent=1))
    with ProcessPoolExecutor(a.parallel) as ex:
        for r in ex.map(one, jobs):
            results.append(r)
            write("partial.json")           # every result kept, if the run never ends
            if len(results) % 20 == 0:
                print(f"{len(results)} done, {len(jobs)} to run in this call", flush=True)
    write("results.json")
    print(f"done: {len(results)} instances, {sum('error' in r for r in results)} errors")
    return 0


if __name__ == "__main__":
    sys.exit(main())
