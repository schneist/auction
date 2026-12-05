"""Several orders compete for scarce capacity of one bidder: who gets it, and what a unit of it is worth.

  auftraege.py ROUND ORDERS OUT    ROUND as written by `frist.py stufen` (bids, attributes), ORDERS (json), OUT (directory)

Positional paths only, no flags. Exit codes: 0 ok, 1 invalid input or a failed check, 2 wrong usage.

Every order is one run of a flow with its own deadline and with what missing that deadline costs
the buyer (`lateCost`, in the currency of the round). Without more, every order is a run of the flow
measured in ROUND. An order may name its own measured round (`"round": "<directory>"`, relative to
ORDERS; same bidders, stages and currency) and a minimum success rate (`"minSuccess": 0.9`). In place
of `lateCost` an order may state `"lateCostPerSecond"`: what every started second after the deadline
costs (`overCost` in the language). With `"untilAccepted": true` a stage is paid when it is accepted
and its bidder repeats it at its own cost: the offer asks cost per attempt / success rate, and the
deadline counts the milliseconds until accepted (`repeat` in the language). One
auction over all orders, all of it in the bid language (docs/bid-language.md):

  lots         <order>-<stage>, demanded once, offered by every bidder at its measured price
  attributes   every offer states its measured milliseconds
  deadline     per order a requirement: milliseconds of its stages add up to at most the deadline,
               with missCost = lateCost, so the buyer may take the order late at that cost
  success      per order with minSuccess a requirement: the success rates of its stages multiply to at
               least that; a bidder that never passed a stage of an order does not offer that lot
  capacity     in the bid of the scarce bidder: at most N lots over all orders

The round is solved for every capacity of ORDERS (OUT/capacity.json). The worth of a unit of capacity
is read off the awards: what payments plus missed deadlines rise by when one unit is taken away.
Payment stays pay-as-bid; that worth is a shadow price, nobody is paid it. For the capacity
`write` of ORDERS the round is written as files (OUT/auction.json, OUT/bids/<bidder>/bid.json) for
the command line and the round flow.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from auction import winner  # noqa: E402
from auction.canonical import bid_hash  # noqa: E402
from auction.model import parse_auction, parse_bid  # noqa: E402


def _fail(msg: str) -> int:
    print(f"error: {msg}")
    return 1


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__.split("\n\nPositional")[0].split("\n\n", 1)[1])
        return 2
    root = Path(argv[0])
    base = json.loads((root / "auction.json").read_text(encoding="utf-8"))
    spec = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    stages = [i["id"] for i in base["items"]]
    scale = 10 ** base["minorUnits"] * 1000  # amounts are per 1000 runs, as in the round
    orders, cap = spec["orders"], spec["capacity"]
    rounds = {}  # per order: the measured round it is a run of
    for o in orders:
        d = (Path(argv[1]).parent / o["round"]) if "round" in o else root
        a = json.loads((d / "auction.json").read_text(encoding="utf-8"))
        if [i["id"] for i in a["items"]] != stages or (a["currency"], a["minorUnits"]) != (base["currency"], base["minorUnits"]):
            return _fail(f"order {o['id']}: round {d} has other stages or another currency than {root}")
        rounds[o["id"]] = {"attributes": json.loads((d / "attributes.json").read_text(encoding="utf-8")),
                           "bids": {b["bidder"]: b for b in (json.loads(f.read_text(encoding="utf-8")) for f in sorted(d.glob("bids/*/bid.json")))}}
    requirements = [{"id": f"frist-{o['id']}", "attribute": "millis", "combine": "sum", "max": round(o["deadlineSeconds"] * 1000),
                     "items": [f"{o['id']}-{st}" for st in stages],
                     **({"repeat": "success-ppm"} if o.get("untilAccepted") else {}),
                     **({"overCost": {"per": 1000, "amount": round(o["lateCostPerSecond"] * scale)}} if "lateCostPerSecond" in o
                        else {"missCost": round(o["lateCost"] * scale)})} for o in orders]
    requirements += [{"id": f"quote-{o['id']}", "attribute": "success-ppm", "combine": "product", "min": round(o["minSuccess"] * 1_000_000),
                      "items": [f"{o['id']}-{st}" for st in stages]} for o in orders if "minSuccess" in o]
    auction_data = {
        "id": spec["auction"], "title": spec["title"], "currency": base["currency"], "minorUnits": base["minorUnits"],
        "items": [{"id": f"{o['id']}-{st}", "name": f"Order {o['id']}, stage {st}", "unit": "1000 runs", "quantity": 1}
                  for o in orders for st in stages],
        "rules": base["rules"], "requirements": requirements}
    auction, issues = parse_auction(auction_data)
    if issues:
        return _fail("; ".join(i.render() for i in issues))
    attributes = {o["id"]: rounds[o["id"]]["attributes"] for o in orders}
    base_bids: dict[str, dict] = {}
    for o in orders:
        for bidder, b in rounds[o["id"]]["bids"].items():
            for st, offer in b["items"].items():
                m = attributes[o["id"]][bidder][st]
                attrs = {"millis": round(m["secondsPerAttempt"] * 1000)}
                price = offer["price"]
                if "minSuccess" in o or o.get("untilAccepted"):
                    if m["successRate"] <= 0:
                        continue  # never passed this stage: no offer for this lot
                    attrs["success-ppm"] = max(1, round(m["successRate"] * 1_000_000))
                if o.get("untilAccepted"):
                    price = -((-price * 1_000_000) // attrs["success-ppm"])  # the bidder repeats at its own cost
                base_bids.setdefault(bidder, {})[f"{o['id']}-{st}"] = {"price": price, "max": 1, "attributes": attrs}

    def bid_data(bidder: str, n: int) -> dict:
        data = {"auction": auction.id, "bidder": bidder, "items": base_bids[bidder], "rules": [], "exclusive": []}
        if bidder == cap["bidder"]:
            data["capacity"] = [{"id": "stufen", "items": sorted(base_bids[bidder]), "max": n}]
        return data

    rows = []
    for n in range(cap["from"], cap["to"] + 1):
        bids = []
        for bidder in sorted(base_bids):
            data = bid_data(bidder, n)
            bid, issues = parse_bid(data, auction)
            if issues:
                return _fail(f"bid of {bidder}: " + "; ".join(i.render() for i in issues))
            bids.append((winner.Entry(bidder, bid_hash(data), data), bid))
        award = winner.solve(auction, bids, "capacity")
        row = {"capacity": n, "status": award["status"]}
        if award["status"] == "optimal":
            problems = winner.check_award(auction, bids, "capacity", award, "award")
            if problems:
                return _fail(f"capacity {n}: " + "; ".join(i.render() for i in problems))
            who = {i: w["bidder"] for w in award["winners"] for i in w["quantities"]}
            per_order = []
            for o in orders:
                asg = [who[f"{o['id']}-{st}"] for st in stages]
                per_order.append({"order": o["id"], "assignment": "-".join(asg), "late": f"frist-{o['id']}" in award.get("missed", []) or f"frist-{o['id']}" in award.get("over", {}),
                                  "lateSeconds": award.get("over", {}).get(f"frist-{o['id']}", 0),
                                  "seconds": round(sum(attributes[o["id"]][b][st]["secondsPerAttempt"] / (attributes[o["id"]][b][st]["successRate"] if o.get("untilAccepted") else 1)
                                                       for b, st in zip(asg, stages)), 1)})
            late = winner.miss_cost(auction, award.get("missed", [])) + winner.over_cost(auction, award.get("over", {}))
            row.update({"payments": award["total"] / scale, "lateCost": late / scale, "total": (award["total"] + late) / scale,
                        "used": sum(1 for i, b in who.items() if b == cap["bidder"]), "orders": per_order})
        rows.append(row)
    for prev, row in zip(rows, rows[1:]):
        if prev["status"] == row["status"] == "optimal":
            row["worthOfThisUnit"] = round(prev["total"] - row["total"], 6)
    out = Path(argv[2])
    (out / "bids").mkdir(parents=True, exist_ok=True)
    (out / "capacity.json").write_text(json.dumps({"orders": orders, "capacity": cap, "awards": rows}, indent=2) + "\n", encoding="utf-8")
    (out / "auction.json").write_text(json.dumps(auction_data, indent=2) + "\n", encoding="utf-8")
    for bidder in sorted(base_bids):
        (out / "bids" / bidder).mkdir(exist_ok=True)
        (out / "bids" / bidder / "bid.json").write_text(json.dumps(bid_data(bidder, cap["write"]), indent=2) + "\n", encoding="utf-8")
    for row in rows:
        if row["status"] != "optimal":
            print(f"capacity {row['capacity']}: {row['status']}")
            continue
        line = "  ".join(f"{p['order']}: {p['assignment']} {p['seconds']} s{' LATE' if p['late'] else ''}" for p in row["orders"])
        worth = f"  unit worth {row['worthOfThisUnit']:.4f}" if "worthOfThisUnit" in row else ""
        print(f"capacity {row['capacity']} (used {row['used']}): payments {row['payments']:.4f} + late {row['lateCost']:.4f} = {row['total']:.4f}{worth}\n    {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
