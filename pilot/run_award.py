#!/usr/bin/env python3
"""Pilot P11: how long the award of the `solve` command (winner.award) takes on the 30-supplier
instances of P5-P10, and what it has when stopped.

  python3 pilot/run_award.py --out DIR [--items 30,50] [--variants B] [--seeds 1-10] [--cap 1800] [--parallel 4]

Per instance the path winner.award took up to P11: Benders for at most winner.AWARD_SECONDS (then
BENDERS_SECONDS) with verify=True, taken only if proven optimal; otherwise the MIP started from
Benders' best quantities. Since P11 award stops after Benders instead (status time-limit with a bound). award gives
the MIP no time limit; here it gets what is left of --cap, with a trace of best solution and bound,
so that the record says whether award would have ended within the cap and how far it got.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from auction import benders, winner  # noqa: E402
from pilot import cop, multi  # noqa: E402
from pilot.run_multi import instance  # noqa: E402

MARKS = [60, 120, 300, 600, 900, 1200, 1800, 2400, 3600]


def _one(job: list) -> dict:
    seed, n_sup, n_items, policy, variant, cap = job
    a, bids, rh, ss = instance(seed, n_sup, n_items, policy, variant, 5, 5000.0)
    out = {"seed": seed, "suppliers": n_sup, "items": n_items, "policy": policy, "variant": variant, "cap": cap}
    why = benders.applicable(a, bids)
    out["benders"] = f"not applicable: {why}" if why else None
    t0 = time.perf_counter()
    start, got = None, None
    if why is None:
        binfo: dict = {}
        got = benders.solve(a, bids, rh, time_limit=winner.AWARD_SECONDS, info=binfo, verify=True)
        out.update({"benders": got["status"], "bendersSeconds": round(time.perf_counter() - t0, 2),
                    "bendersTotal": got.get("total"), "bendersVerified": binfo.get("verified"),
                    "bendersBound": binfo.get("bound"), "bendersGap": binfo.get("mipGap")})
        if got["status"] != "optimal":
            start, got = binfo.get("quantities"), None
            if start:
                q = winner.solve(a, bids, rh, fixed_quantities=start)
                out["startTotal"] = q.get("total")
    if got is None:
        left = cap - (time.perf_counter() - t0)
        info: dict = {}
        t1 = time.perf_counter()
        got = winner.solve(a, bids, rh, start_quantities=start, time_limit=max(1.0, left), info=info,
                           settings={"trace": [m - (t1 - t0) for m in MARKS if m > t1 - t0]})
        out.update({"mipSeconds": round(time.perf_counter() - t1, 2), "mipStatus": got["status"],
                    "mipGap": info.get("mipGap"), "trace": info.get("trace")})
    out.update({"status": got["status"], "seconds": round(time.perf_counter() - t0, 2), "total": got.get("total")})
    if got["status"] == "optimal":
        out["checked"] = not winner.check_award(a, bids, rh, got, "award")
    return out


def one(job: list) -> dict:
    hard = job[5] + 600
    try:
        p = subprocess.run([sys.executable, __file__, "--job", json.dumps(job)], capture_output=True, text=True, timeout=hard)
    except subprocess.TimeoutExpired:
        return {"job": job, "error": f"Hung: killed after {hard} s"}
    try:
        return json.loads(p.stdout.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError):
        return {"job": job, "error": f"exit {p.returncode}: {p.stderr.strip()[-300:]}"}


def main() -> int:
    if len(sys.argv) == 3 and sys.argv[1] == "--job":
        job = json.loads(sys.argv[2])
        try:
            print(json.dumps(_one(job)))
        except Exception as e:
            print(json.dumps({"job": job, "error": f"{type(e).__name__}: {e}"}))
        return 0
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--suppliers", type=int, default=30)
    ap.add_argument("--items", default="30,50")
    ap.add_argument("--variants", default="B")
    ap.add_argument("--seeds", default="1-10")
    ap.add_argument("--cap", type=float, default=1800.0)
    ap.add_argument("--parallel", type=int, default=4)
    a = ap.parse_args()
    lo, hi = (int(v) for v in a.seeds.split("-"))
    jobs = [[seed, a.suppliers, int(i), policy, v, a.cap] for i in a.items.split(",") for v in a.variants.split(",")
            for policy in ("total", "incremental") for seed in range(lo, hi + 1)]
    a.out.mkdir(parents=True, exist_ok=False)
    results: list = []
    with ProcessPoolExecutor(a.parallel) as ex:
        for r in ex.map(one, jobs):
            results.append(r)
            (a.out / "partial.json").write_text(json.dumps({"cap": a.cap, "runs": results}, indent=1))
            print(f"{len(results)}/{len(jobs)} {r.get('items')} {r.get('policy')} {r.get('seed')} {r.get('status', r.get('error'))} {r.get('seconds')}", flush=True)
    (a.out / "results.json").write_text(json.dumps({"cap": a.cap, "runs": results}, indent=1))
    print(f"done: {len(results)} instances, {sum('error' in r for r in results)} errors")
    return 0


if __name__ == "__main__":
    sys.exit(main())
