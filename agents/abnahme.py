"""Who bears a run that is not accepted: pay per accepted stage, the bidder repeats at its own cost (trial 11).

  abnahme.py ORDERS OUT    ORDERS as for auftraege.py (every order with its own measured round), OUT (json)

Run from the repository root. Positional paths only. Exit codes: 0 ok, 1 invalid input, 2 wrong usage.

A calculation on measured rounds, no solver and no change to the bid language. The rule:

  payment    a stage is paid when it is accepted. The bidder of a stage that fails repeats it at its own
             cost, so it asks cost per attempt / success rate: its expected cost until accepted.
  damage     the buyer bears the lateness and counts it beforehand. An order whose stages add up to more
             than the deadline is late (lateCost). An order in time on the first attempt is late when a
             stage has to be repeated: expected lateCost x (1 - product of the success rates).
             Assumed: every repetition misses the deadline.
  award      per capacity of the scarce bidder the assignment of all orders with the smallest sum of
             payments and expected damage, found by trying every assignment.

No minimum success rate: `minSuccess` of ORDERS is only used to show the award under the old rule
(hard minimum, price per attempt) next to the new one.
"""

from __future__ import annotations

import itertools
import json
import math
import sys
from pathlib import Path


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__.split("\n\nRun from")[0].split("\n\n", 1)[1])
        return 2
    spec = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    cap, orders = spec["capacity"], spec["orders"]
    options = {}  # order -> list of assignments with what they cost under both rules
    for o in orders:
        d = Path(argv[0]).parent / o["round"]
        attrs = json.loads((d / "attributes.json").read_text(encoding="utf-8"))
        stages = [i["id"] for i in json.loads((d / "auction.json").read_text(encoding="utf-8"))["items"]]
        rows = []
        for asg in itertools.product(sorted(attrs), repeat=len(stages)):
            m = [attrs[b].get(st) for b, st in zip(asg, stages)]
            if any(x is None or x["successRate"] <= 0 for x in m):
                continue  # a bidder that never passed a stage does not offer it
            rate = math.prod(x["successRate"] for x in m)
            seconds = sum(x["secondsPerAttempt"] for x in m)
            late = seconds > o["deadlineSeconds"]
            rows.append({"assignment": "-".join(asg), "scarce": sum(1 for b in asg if b == cap["bidder"]), "rate": rate, "seconds": seconds, "late": late,
                         "perAttempt": sum(x["costPerAttempt"] for x in m),
                         "untilAccepted": sum(x["costPerAttempt"] / x["successRate"] for x in m),
                         "damage": o["lateCost"] if late else o["lateCost"] * (1 - rate),
                         "oldOk": rate >= o.get("minSuccess", 0), "oldLate": o["lateCost"] if late else 0.0})
        options[o["id"]] = rows

    def best(n: int, new: bool):
        found = None
        for combo in itertools.product(*(options[o["id"]] for o in orders)):
            if sum(r["scarce"] for r in combo) > n or (not new and not all(r["oldOk"] for r in combo)):
                continue
            pay = sum(r["untilAccepted"] if new else r["perAttempt"] for r in combo)
            dmg = sum(r["damage"] if new else r["oldLate"] for r in combo)
            if found is None or pay + dmg < found[0] - 1e-12:
                found = (pay + dmg, pay, dmg, combo)
        return found

    out_rows = []
    for n in range(cap["from"], cap["to"] + 1):
        row = {"capacity": n}
        for key, new in (("old", False), ("new", True)):
            f = best(n, new)
            row[key] = None if f is None else {
                "payments": round(f[1], 6), "damage": round(f[2], 6), "total": round(f[0], 6),
                "orders": {o["id"]: {"assignment": r["assignment"], "late": r["late"], "rate": round(r["rate"], 4)} for o, r in zip(orders, f[3])}}
        out_rows.append(row)
    Path(argv[1]).write_text(json.dumps({"orders": orders, "capacity": cap, "rows": out_rows}, indent=2) + "\n", encoding="utf-8")
    for row in out_rows:
        for key in ("old", "new"):
            r = row[key]
            if r is None:
                print(f"{row['capacity']} {key}: infeasible")
                continue
            line = "  ".join(f"{i}: {x['assignment']}{' LATE' if x['late'] else ''} ({x['rate']:.2f})" for i, x in r["orders"].items())
            print(f"{row['capacity']} {key}: payments {r['payments']:.4f} + {'expected ' if key == 'new' else ''}late {r['damage']:.4f} = {r['total']:.4f}   {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
