"""Several orders compete for scarce capacity of one bidder: who gets it, and what a unit of it is worth.

  auftraege.py ROUND ORDERS OUT    ROUND as written by `frist.py stufen` (bids, attributes), ORDERS (json), OUT (json)

Positional paths only, no flags. Exit codes: 0 ok, 1 invalid input or a failed check, 2 wrong usage.

Every order is one run of the same flow with its own deadline and with what missing that deadline
costs the buyer (`lateCost`, in the currency of the round). One auction over all orders:

  lots       <order>-<stage>, demanded once, offered by every bidder at its measured price and seconds
  deadline   per order a side constraint: seconds of its stages <= deadline, unless the order is late
  late       per order a lot <order>-termin, offered by `puenktlich` (smallest price, deadline holds) and
             by `verzug` (price lateCost, deadline lifted): the buyer's own alternative, entered as a bid
  capacity   a side constraint: the scarce bidder wins at most N lots over all orders

The round is solved for every capacity of ORDERS. The price of capacity is read off the awards: what
the total rises by when one unit is taken away. Payment in the auction stays pay-as-bid; that price
is a shadow price, nobody is paid it.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from auction import winner  # noqa: E402
from auction.canonical import bid_hash  # noqa: E402
from auction.model import parse_auction, parse_bid  # noqa: E402

LIFT = 100_000.0  # seconds; lifts a deadline when the order is taken as late


def _fail(msg: str) -> int:
    print(f"error: {msg}")
    return 1


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__.split("\n\nPositional")[0].split("\n\n", 1)[1])
        return 2
    root = Path(argv[0])
    base = json.loads((root / "auction.json").read_text(encoding="utf-8"))
    attributes = json.loads((root / "attributes.json").read_text(encoding="utf-8"))
    spec = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    stages = [i["id"] for i in base["items"]]
    scale = 10 ** base["minorUnits"] * 1000  # amounts are per 1000 runs, as in the round
    orders = spec["orders"]
    items = [{"id": f"{o['id']}-{st}", "name": f"Order {o['id']}, stage {st}", "unit": "1000 runs", "quantity": 1}
             for o in orders for st in stages]
    items += [{"id": f"{o['id']}-termin", "name": f"Order {o['id']}, deadline", "unit": "1000 runs", "quantity": 1} for o in orders]
    auction_data = dict(base, id="agents-trial-4", title="Coordination trial 4: orders compete for scarce capacity", items=items)
    auction, issues = parse_auction(auction_data)
    if issues:
        return _fail("; ".join(i.render() for i in issues))
    raw = {}
    for f in sorted(root.glob("bids/*/bid.json")):
        b = json.loads(f.read_text(encoding="utf-8"))
        raw[b["bidder"]] = {f"{o['id']}-{st}": offer for o in orders for st, offer in b["items"].items()}
    raw["puenktlich"] = {f"{o['id']}-termin": {"price": 1, "max": 1} for o in orders}
    raw["verzug"] = {f"{o['id']}-termin": {"price": round(o["lateCost"] * scale), "max": 1} for o in orders}
    bids = []
    for bidder, offers in sorted(raw.items()):
        data = {"auction": auction.id, "bidder": bidder, "items": offers, "rules": [], "exclusive": []}
        bid, issues = parse_bid(data, auction)
        if issues:
            return _fail(f"bid of {bidder}: " + "; ".join(i.render() for i in issues))
        bids.append((winner.Entry(bidder, bid_hash(data), data), bid))
    suppliers = [b for b in raw if b in attributes]
    deadlines = []
    for o in orders:
        coefs = {(b, f"{o['id']}-{st}"): attributes[b][st]["secondsPerAttempt"] for b in suppliers for st in stages}
        coefs[("verzug", f"{o['id']}-termin")] = -LIFT
        deadlines.append((coefs, float(o["deadlineSeconds"])))
    cap = spec["capacity"]
    scarce = {(cap["bidder"], f"{o['id']}-{st}"): 1.0 for o in orders for st in stages}
    rows = []
    for n in range(cap["from"], cap["to"] + 1):
        side = tuple(deadlines) + ((scarce, float(n)),)
        award = winner.solve(auction, bids, "capacity", side=side)
        row = {"capacity": n, "status": award["status"]}
        if award["status"] == "optimal":
            problems = winner.check_award(auction, bids, "capacity", award, "award") + winner.side_issues(award, side)
            if problems:
                return _fail(f"capacity {n}: " + "; ".join(i.render() for i in problems))
            who = {i: w["bidder"] for w in award["winners"] for i in w["quantities"]}
            per_order = []
            for o in orders:
                asg = [who[f"{o['id']}-{st}"] for st in stages]
                sec = sum(attributes[b][st]["secondsPerAttempt"] for b, st in zip(asg, stages))
                late = who[f"{o['id']}-termin"] == "verzug"
                if late != (sec > o["deadlineSeconds"] + 1e-6) and not late:
                    return _fail(f"capacity {n}, order {o['id']}: on time by the award but {sec} s")
                per_order.append({"order": o["id"], "assignment": "-".join(asg), "seconds": round(sec, 1), "late": late,
                                  "cost": round(sum(attributes[b][st]["costPerAttempt"] for b, st in zip(asg, stages)), 6)})
            row.update({"total": award["total"] / scale, "used": int(winner.side_value(award, scarce)), "orders": per_order})
        rows.append(row)
    for prev, row in zip(rows, rows[1:]):
        if prev["status"] == row["status"] == "optimal":
            row["valueOfThisUnit"] = round(prev["total"] - row["total"], 6)
    Path(argv[2]).write_text(json.dumps({"orders": orders, "capacity": cap, "awards": rows}, indent=2) + "\n", encoding="utf-8")
    for row in rows:
        if row["status"] != "optimal":
            print(f"capacity {row['capacity']}: {row['status']}")
            continue
        line = "  ".join(f"{p['order']}: {p['assignment']} {p['seconds']} s{' LATE' if p['late'] else ''}" for p in row["orders"])
        worth = f"  unit worth {row['valueOfThisUnit']:.4f}" if "valueOfThisUnit" in row else ""
        print(f"capacity {row['capacity']} (used {row['used']}): total {row['total']:.4f}{worth}\n    {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
