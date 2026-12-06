#!/usr/bin/env python3
"""Trial 31: several orders in one session (mehrere.sh) against the single runs of trial 20.

usage: mehrere_auswertung.py RUNS TARIFF BASE OUT
RUNS/<bidder>/j<j>/s<i>/{result.json,orders.txt,check-<k>.txt}; BASE is round20/eigen.json.
A session's cost is counted by TARIFF (5-minute cache write) as in trial 20. Its base is the sum of the
mean cost (seconds) of a single run of each of its orders in trial 20; the ratio session over base
below 1 is an economy of scale. Check on every session: the cost with the cache write at twice the
input price is what the CLI reports (a second way to the same number); the script stops if not.
"""
import glob
import json
import os
import statistics as st
import sys

NAMES = {"mahnung": "mahnung", "lager": "lager", "folge": "gruss"}
BIDDERS = ("sonnet", "opus")
SIZES = (2, 4)


def main() -> int:
    runs, tariff_path, base_path, out = sys.argv[1:5]
    tariff = json.load(open(tariff_path))["perMillionTokens"]
    base = {(c["task"], c["bidder"]): c for c in json.load(open(base_path))["cells"]}
    cells, total, total_cli = [], 0.0, 0.0
    for bidder in BIDDERS:
        p = tariff[bidder]
        for j in SIZES:
            rows = []
            for d in sorted(glob.glob(os.path.join(runs, bidder, f"j{j}", "s*"))):
                r = json.load(open(os.path.join(d, "result.json")))
                orders = [NAMES[os.path.basename(x.strip())] for x in open(os.path.join(d, "orders.txt")) if x.strip()]
                if len(orders) != j:
                    print(f"{d}: {len(orders)} orders, expected {j}", file=sys.stderr)
                    return 2
                u = r["usage"]
                w, rd = u["cache_creation_input_tokens"], u["cache_read_input_tokens"]
                rest = u["input_tokens"] * p["input"] + u["output_tokens"] * p["output"] + rd * p["cacheRead"]
                cost, cost_1h, cli = (rest + w * p["cacheWrite"]) / 1e6, (rest + w * 2 * p["input"]) / 1e6, r["total_cost_usd"]
                if abs(cost_1h - cli) > 0.0005:
                    print(f"{d}: cost {cost_1h:.4f} by the tariff (one hour), CLI {cli:.4f}", file=sys.stderr)
                    return 1
                ok = []
                for k in range(1, j + 1):
                    lines = open(os.path.join(d, f"check-{k}.txt")).read().strip().splitlines()
                    ok.append(bool(lines) and lines[-1].startswith("OK"))
                b_cost = sum(base[(o, bidder)]["cost"]["mean"] for o in orders)
                b_sec = sum(base[(o, bidder)]["seconds"]["mean"] for o in orders)
                b_in = sum(base[(o, bidder)]["tokens"]["inputSide"] for o in orders)
                b_out = sum(base[(o, bidder)]["tokens"]["output"] for o in orders)
                sec = r["duration_ms"] / 1000
                rows.append({
                    "session": os.path.basename(d), "orders": orders, "accepted": sum(ok), "ended": r.get("subtype", ""),
                    "cost": round(cost, 4), "baseCost": round(b_cost, 4), "costOverBase": round(cost / b_cost, 3),
                    "seconds": round(sec, 1), "baseSeconds": round(b_sec, 1), "secondsOverBase": round(sec / b_sec, 3),
                    "turns": r["num_turns"], "cli": round(cli, 4),
                    "tokens": {"input": u["input_tokens"], "cacheWrite": w, "cacheRead": rd, "output": u["output_tokens"]},
                    "inputSideOverBase": round((u["input_tokens"] + w + rd) / b_in, 3),
                    "outputOverBase": round(u["output_tokens"] / b_out, 3),
                })
            if not rows:
                print(f"no sessions for {bidder} j{j}", file=sys.stderr)
                return 2
            total, total_cli = total + sum(x["cost"] for x in rows), total_cli + sum(x["cli"] for x in rows)

            def mean(key):
                return round(st.mean(x[key] for x in rows), 3)

            cells.append({
                "bidder": bidder, "orders": j, "sessions": len(rows),
                "accepted": sum(x["accepted"] for x in rows), "of": j * len(rows),
                "costOverBase": {"mean": mean("costOverBase"), "min": min(x["costOverBase"] for x in rows),
                                 "max": max(x["costOverBase"] for x in rows)},
                "secondsOverBase": {"mean": mean("secondsOverBase"), "min": min(x["secondsOverBase"] for x in rows),
                                    "max": max(x["secondsOverBase"] for x in rows)},
                "costPerOrder": round(st.mean(x["cost"] / j for x in rows), 4),
                "secondsPerOrder": round(st.mean(x["seconds"] / j for x in rows), 1),
                "inputSideOverBase": mean("inputSideOverBase"), "outputOverBase": mean("outputOverBase"),
                "rows": rows,
            })
    # Second way to the single run: a line through the complete sessions of 2 and of 4 orders (session = fixed + orders
    # * each) gives the cost of a session of one order; next to it the mean of the three single cells of trial 20.
    lines = []
    for bidder in BIDDERS:
        by = {c["orders"]: [x for x in c["rows"] if x["accepted"] == c["orders"]] for c in cells if c["bidder"] == bidder}
        row = {"bidder": bidder, "completeSessions": {str(j): len(by[j]) for j in SIZES}}
        for key, cell in (("cost", "cost"), ("seconds", "seconds")):
            lo, hi = (st.mean(x[key] for x in by[j]) for j in SIZES)
            each = (hi - lo) / (SIZES[1] - SIZES[0])
            fixed = lo - SIZES[0] * each
            single = st.mean(base[(t, bidder)][cell]["mean"] for t in ("mahnung", "lager", "gruss"))
            row[key] = {"fixed": round(fixed, 4), "each": round(each, 4), "oneOrder": round(fixed + each, 4),
                        "trial20": round(single, 4), "oneOrderOverTrial20": round((fixed + each) / single, 3),
                        "completeOverBase": {str(j): round(st.mean(x[key + "OverBase"] for x in by[j]), 3) for j in SIZES}}
        lines.append(row)
    json.dump({"cells": cells, "lines": lines, "sum": {"tariff": round(total, 4), "cli": round(total_cli, 4)}}, open(out, "w"), indent=1)
    for c in cells:
        print(c["bidder"], c["orders"], f'{c["accepted"]}/{c["of"]}', "cost x", c["costOverBase"], "time x", c["secondsOverBase"],
              "per order", c["costPerOrder"], c["secondsPerOrder"], "in x", c["inputSideOverBase"], "out x", c["outputOverBase"])
    for x in lines:
        print(x["bidder"], "complete", x["completeSessions"], "cost", x["cost"], "seconds", x["seconds"])
    print("sum", round(total, 4), "cli", round(total_cli, 4))
    return 0


if __name__ == "__main__":
    sys.exit(main())
