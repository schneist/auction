"""Late cost from a successor that waits and is billed by time (trial 9).

  warten.py ROUND ORDERS WORK OUT    ROUND as for auftraege.py, ORDERS with `waiting`, WORK an empty directory, OUT (json)

Run from the repository root. Positional paths only. Exit codes: 0 ok, 1 a round failed, 2 wrong usage.

ORDERS names a resource billed by time (`waiting.usdPerHour`, with its source) and a list of counts
(`waiting.counts`). For every count n each order gets deadline 0 and lateCostPerSecond = n x usdPerHour / 3600:
n such machines run and wait from the start until the order's result is there. The rounds are solved
with ample capacity; OUT holds the award per count and, per order, the smallest count from which a
faster and dearer assignment is awarded. Nobody states a time value: it is n x the price of the machine.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def main(argv: list[str]) -> int:
    if len(argv) != 4:
        print(__doc__.split("\n\nRun from")[0].split("\n\n", 1)[1])
        return 2
    round_dir, orders_path, work, out = (Path(a) for a in argv)
    spec = json.loads(orders_path.read_text(encoding="utf-8"))
    w = spec["waiting"]
    rows = []
    for n in w["counts"]:
        rate = n * w["usdPerHour"] / 3600
        orders = [{k: v for k, v in o.items() if k not in ("lateCost", "deadlineSeconds")} | {"deadlineSeconds": 0, "lateCostPerSecond": rate}
                  | ({"round": str((orders_path.parent / o["round"]).resolve())} if "round" in o else {}) for o in spec["orders"]]
        cap = spec["capacity"]["to"]
        one = dict(spec, orders=orders, auction=f"{spec['auction']}-n{n}", capacity=dict(spec["capacity"], **{"from": cap, "write": cap}))
        (work / f"n{n}.json").write_text(json.dumps(one), encoding="utf-8")
        if subprocess.run([sys.executable, "agents/auftraege.py", str(round_dir), str(work / f"n{n}.json"), str(work / f"n{n}")],
                          stdout=subprocess.DEVNULL).returncode != 0:
            print(f"error: round for {n} waiting failed")
            return 1
        award = json.loads((work / f"n{n}" / "capacity.json").read_text(encoding="utf-8"))["awards"][0]
        if award["status"] != "optimal":
            print(f"error: round for {n} waiting is {award['status']}")
            return 1
        rows.append({"waiting": n, "usdPerSecond": round(rate, 8), "payments": award["payments"], "waitCost": award["lateCost"],
                     "total": award["total"], "orders": {o["order"]: {"assignment": o["assignment"], "seconds": o["seconds"]} for o in award["orders"]}})
    first = {}
    for o in spec["orders"]:
        base = rows[0]["orders"][o["id"]]["assignment"]
        first[o["id"]] = next(({"waiting": r["waiting"], "from": base, "to": r["orders"][o["id"]]["assignment"]}
                               for r in rows if r["orders"][o["id"]]["assignment"] != base), None)
    out.write_text(json.dumps({"waiting": w, "rows": rows, "firstChange": first}, indent=2) + "\n", encoding="utf-8")
    for r in rows:
        line = "  ".join(f"{i}: {a['assignment']} {a['seconds']} s" for i, a in r["orders"].items())
        print(f"{r['waiting']:3} waiting ({r['usdPerSecond'] * 3600:.2f} USD/h): payments {r['payments']:.4f} + waiting {r['waitCost']:.4f} = {r['total']:.4f}   {line}")
    for i, f in first.items():
        print(f"{i}: " + ("no change in this range" if f is None else f"from {f['waiting']} waiting {f['from']} -> {f['to']}"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
