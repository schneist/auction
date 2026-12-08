#!/usr/bin/env python3
"""Trial 40: queue and contract net (trial 39) on larger rounds, where the large supplier runs its stages on
1 or 3 places, so that orders wait for each other. A calculation, no model calls.

    python3 agents/vergleich_gross.py agents/round40/spec.json agents/round40/vergleich.json

Rounds as in trial 28 (`regeln.random_round`) with more buyers; the large supplier's capacity is set to `capMax`
runs on `places` places; the auction announces `quantity` runs of each item instead of 12. Orders of arrival are drawn (`samples` per round), not all taken: with up to 24 orders
there are too many.

Checks (L#27, L#33): neither way is above the exchange in any round and drawn order (the exchange is the optimum);
in rounds without a discount the two ways are the same; every round with its capacity bounds, item bounds and places lifted and
its discounts taken out: both ways reach the exchange in every drawn order; the hand case of trial 39.
"""

from __future__ import annotations

import copy
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import regeln  # noqa: E402
import vergleich  # noqa: E402

WAYS = vergleich.WAYS


def run(spec):
    vergleich.probes()
    # the announcement of examples/agents asks for 12 runs of each item; larger rounds need more (checked only when
    # orders are read from files, `exchange.load_orders`): announced here as `quantity`
    for item in regeln.AUCTION["items"]:
        item["quantity"] = spec["quantity"]
    rows = []
    for config in spec["configs"]:
        rng = random.Random(config["seed"])
        for k in range(config["rounds"]):
            bid_data, order_data = regeln.random_round(rng, config["discount"], tuple(config["buyers"]))
            bid_data[0]["capacity"][0]["max"] = config["capMax"]
            bid_data[0]["capacity"][0]["places"] = config["places"]
            draws = random.Random(rng.random())
            r = vergleich.round_result(bid_data, order_data, (draws, spec["samples"]))
            if not any(d.get("rules") for d in bid_data):
                assert r["queue"] == r["contract-net"], ("probe: without a discount the two ways are the same", config["id"], k)
            free = copy.deepcopy(bid_data)
            for d in free:
                d["rules"] = []
                for o in d["items"].values():
                    o["max"] = spec["quantity"]
                for c in d.get("capacity", []):
                    c["max"] = spec["quantity"] * len(c["items"])
                    c.pop("places", None)
            f = vergleich.round_result(free, order_data, (random.Random(k), 20))
            assert all(f[w]["worst"] == f["exchange"] for w in WAYS), ("probe: no bound, no places, no discount", config["id"], k, f)
            r.update({"config": config["id"], "round": k})
            rows.append(r)
            print(f"{config['id']} {k}: {r['orders']} orders, exchange {r['exchange']}, queue {float(r['queue']['mean']):.1f}, contract net {float(r['contract-net']['mean']):.1f}", flush=True)
    summary = []
    for config in spec["configs"]:
        mine = [r for r in rows if r["config"] == config["id"]]
        ex = sum(r["exchange"] for r in mine)
        s = {"config": config["id"], "rounds": len(mine), "orders": sum(r["orders"] for r in mine), "exchange": ex,
             "exchangeDone": sum(r["exchangeDone"] for r in mine)}
        for w in WAYS:
            mean = sum(r[w]["mean"] for r in mine)
            s[w] = {"meanPct": round(float(100 * mean / ex), 1), "worstPct": round(100 * sum(r[w]["worst"] for r in mine) / ex, 1),
                    "meanDone": round(float(sum(r[w]["meanDone"] for r in mine)), 2),
                    "roundsBelowAlways": sum(r[w]["best"] < r["exchange"] for r in mine)}
        summary.append(s)
    for r in rows:
        for w in WAYS:
            r[w]["mean"], r[w]["meanDone"] = str(r[w]["mean"]), str(r[w]["meanDone"])
    return {"spec": spec, "rounds": rows, "summary": summary}


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    out = run(json.loads(Path(argv[0]).read_text()))
    Path(argv[1]).parent.mkdir(parents=True, exist_ok=True)
    Path(argv[1]).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    for s in out["summary"]:
        print(f"{s['config']:22} rounds {s['rounds']} orders {s['orders']} exchange {s['exchange']} done {s['exchangeDone']}", end="")
        for w in WAYS:
            x = s[w]
            print(f" | {w} {x['meanPct']} % (worst {x['worstPct']} %) done {x['meanDone']} below always {x['roundsBelowAlways']}", end="")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
