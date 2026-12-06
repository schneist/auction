#!/usr/bin/env python3
"""Trial 20: evaluate runs of eigen.sh against the stage flows until accepted.

usage: eigen_auswertung.py RUNS TARIFF OUT
RUNS/<task>/<bidder>/run-<i>/{result.json,check.txt}; tasks mahnung, lager, gruss.
Cost is counted by TARIFF (5-minute cache write), next to it with the cache
write at twice the input price (one hour), which is what the CLI reports.
The stage flows come from round15/<task>/attributes.json: both stages by the
same bidder, cost and seconds per attempt divided by the success rate.
"""
import glob
import json
import os
import statistics as st
import sys


def main() -> int:
    runs, tariff_path, out = sys.argv[1:4]
    here = os.path.dirname(os.path.abspath(__file__))
    tariff = json.load(open(tariff_path))["perMillionTokens"]
    cells, total, total_1h, total_cli = [], 0.0, 0.0, 0.0
    for task in ("mahnung", "lager", "gruss"):
        stages = json.load(open(os.path.join(here, "round15", task, "attributes.json")))
        for bidder in ("haiku", "sonnet", "opus"):
            p = tariff[bidder]
            cost, cost_1h, cli, sec, turns, share, ok, tin, tout = [], [], [], [], [], [], 0, [], []
            for d in sorted(glob.glob(os.path.join(runs, task, bidder, "run-*"))):
                r = json.load(open(os.path.join(d, "result.json")))
                u = r["usage"]
                w, rd = u["cache_creation_input_tokens"], u["cache_read_input_tokens"]
                base = (u["input_tokens"] * p["input"] + u["output_tokens"] * p["output"]
                        + rd * p["cacheRead"])
                cost.append((base + w * p["cacheWrite"]) / 1e6)
                cost_1h.append((base + w * 2 * p["input"]) / 1e6)
                cli.append(r["total_cost_usd"])
                sec.append(r["duration_ms"] / 1000)
                turns.append(r["num_turns"])
                share.append(rd / (u["input_tokens"] + w + rd))
                tin.append(u["input_tokens"] + w + rd)
                tout.append(u["output_tokens"])
                lines = open(os.path.join(d, "check.txt")).read().strip().splitlines()
                ok += bool(lines) and lines[-1].startswith("OK")
            if not cost:
                print(f"no runs for {task} {bidder}", file=sys.stderr)
                return 2
            total, total_1h, total_cli = total + sum(cost), total_1h + sum(cost_1h), total_cli + sum(cli)
            s_cost = sum(v["costPerAttempt"] / v["successRate"] for v in stages[bidder].values())
            s_sec = sum(v["secondsPerAttempt"] / v["successRate"] for v in stages[bidder].values())
            cells.append({
                "task": task, "bidder": bidder, "runs": len(cost), "accepted": ok,
                "cost": {"mean": round(st.mean(cost), 4), "min": round(min(cost), 4), "max": round(max(cost), 4)},
                "seconds": {"mean": round(st.mean(sec), 1), "min": round(min(sec), 1), "max": round(max(sec), 1)},
                "turns": round(st.mean(turns), 1), "cacheReadShare": round(st.mean(share), 3),
                "tokens": {"inputSide": round(st.mean(tin)), "output": round(st.mean(tout))},
                "stages": {"cost": round(s_cost, 4), "seconds": round(s_sec, 1)},
                "costOverStages": round(st.mean(cost) / s_cost, 2),
                "secondsOverStages": round(st.mean(sec) / s_sec, 2),
            })
    json.dump({"cells": cells, "sum": {"tariff": round(total, 4), "cacheWriteOneHour": round(total_1h, 4),
                                       "cli": round(total_cli, 4)}}, open(out, "w"), indent=1)
    for c in cells:
        print(c["task"], c["bidder"], f'{c["accepted"]}/{c["runs"]}', c["cost"]["mean"], c["seconds"]["mean"],
              "stages", c["stages"]["cost"], c["stages"]["seconds"], "x", c["costOverStages"], c["secondsOverStages"])
    print("sum", round(total, 4), "one hour", round(total_1h, 4), "cli", round(total_cli, 4))
    return 0


if __name__ == "__main__":
    sys.exit(main())
