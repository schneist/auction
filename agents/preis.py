"""Flow price per assignment: expected cost until an accepted result, failures and duration included.

  preis.py TARIFF RUNS OUT    read RUNS/<assignment>/run-*/ as belegung.sh writes them, write OUT (json), print a table

Positional paths only, no flags. Exit codes: 0 ok, 1 invalid input, 2 wrong usage.

An assignment is named <bidder of stage 1>-<bidder of stage 2>-...; stages are read from each run's
summary-<stage>.json in the order of the plan. Per run:

  cost    = sum over stages and token kinds of fillTokens[kind] x tariff[bidder][kind]   (failed runs count too)
  seconds = wall time of plan, run and nothing else
  price   = (mean cost + timeValuePerHour x mean seconds / 3600) / share of runs that passed the check

Dividing by the pass rate is the expected number of attempts when a failed run is repeated in full.
A stage that called a model but reports no fillTokens makes the assignment's cost incomplete; it is
then reported as such, never estimated.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

KINDS = ("input", "output", "cacheWrite", "cacheRead")


def _fail(msg: str) -> int:
    print(f"error: {msg}")
    return 1


def assignment(d: Path, tariff: dict) -> dict:
    bidders = d.name.split("-")
    runs, incomplete = [], False
    for r in sorted(d.glob("run-*"), key=lambda p: int(p.name.split("-")[1])):
        if not (r / "run.json").is_file():
            raise ValueError(f"{d.name}/{r.name}: no run.json, run not finished")
        meta = json.loads((r / "run.json").read_text(encoding="utf-8"))
        plan = json.loads((r / "plan.json").read_text(encoding="utf-8")) if (r / "plan.json").is_file() else {}
        stages = [s["name"] for s in plan.get("stufen", [])]
        if stages and len(stages) != len(bidders):
            raise ValueError(f"{d.name}: {len(bidders)} bidders in the name, {len(stages)} stages in the plan")
        cost, per_stage = 0.0, {}
        for stage, bidder in zip(stages, bidders):
            f = r / f"summary-{stage}.json"
            if not f.is_file():
                continue  # the sequence stopped before this stage
            s = json.loads(f.read_text(encoding="utf-8"))
            parts = s.get("fillTokens")
            if parts is None:
                if s.get("fillCalls", 0) > 0:
                    incomplete = True
                continue
            c = sum(parts[k] * tariff["perMillionTokens"][bidder][k] for k in KINDS) / 1_000_000
            per_stage[stage] = {"bidder": bidder, "cost": c, **{k: parts[k] for k in KINDS}}
            cost += c
        runs.append({"passed": meta["check"] == "ok", "outcome": meta["outcome"], "seconds": float(meta["wallSeconds"]),
                     "cost": cost, "stages": per_stage})
    if not runs:
        raise ValueError(f"{d.name}: no runs")
    n, passed = len(runs), sum(1 for r in runs if r["passed"])
    mean_cost = sum(r["cost"] for r in runs) / n
    mean_sec = sum(r["seconds"] for r in runs) / n
    attempt = mean_cost + tariff["timeValuePerHour"] * mean_sec / 3600
    stage_means = {}
    for r in runs:
        for st, v in r["stages"].items():
            m = stage_means.setdefault(st, {"bidder": v["bidder"], "n": 0, "cost": 0.0, **{k: 0 for k in KINDS}})
            m["n"] += 1
            m["cost"] += v["cost"]
            for k in KINDS:
                m[k] += v[k]
    for m in stage_means.values():
        for k in ("cost", *KINDS):
            m[k] = m[k] / m["n"]
    return {"assignment": d.name, "runs": n, "passed": passed, "costComplete": not incomplete,
            "meanCostPerAttempt": mean_cost, "meanSecondsPerAttempt": mean_sec,
            "price": attempt / (passed / n) if passed else None,
            "secondsUntilAccepted": mean_sec / (passed / n) if passed else None,
            "stageMeans": stage_means}


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__.split("\n\nPositional")[0].split("\n\n", 1)[1])
        return 2
    tariff = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    dirs = sorted(p for p in Path(argv[1]).iterdir() if p.is_dir())
    if not dirs:
        return _fail(f"no assignments under {argv[1]}")
    try:
        rows = [assignment(d, tariff) for d in dirs]
    except (ValueError, KeyError) as e:
        return _fail(str(e))
    Path(argv[2]).write_text(json.dumps({"currency": tariff["currency"], "timeValuePerHour": tariff["timeValuePerHour"],
                                         "assignments": rows}, indent=2) + "\n", encoding="utf-8")
    for a in rows:
        price = "none (no run passed)" if a["price"] is None else f"{a['price']:.4f}"
        until = "-" if a["secondsUntilAccepted"] is None else f"{a['secondsUntilAccepted']:.0f}"
        print(f"{a['assignment']:14} passed {a['passed']}/{a['runs']}  cost/attempt {a['meanCostPerAttempt']:.4f}  "
              f"s/attempt {a['meanSecondsPerAttempt']:.0f}  price {price}  s until accepted {until}"
              + ("" if a["costComplete"] else "  COST INCOMPLETE"))
        for st, m in a["stageMeans"].items():
            print(f"    {st:10} {m['bidder']:6} n={m['n']:2} cost {m['cost']:.4f}  in {m['input']:.0f} out {m['output']:.0f} "
                  f"cacheWrite {m['cacheWrite']:.0f} cacheRead {m['cacheRead']:.0f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
