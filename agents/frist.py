"""Deadline as a side constraint of the buyer: the time value follows from the winner determination.

  stufen TARIFF RUNS OUT    from measured runs (belegung.sh) write OUT/auction.json, OUT/bids/<bidder>/bid.json
                            and OUT/attributes.json: per stage and bidder cost, seconds and success rate
  sweep  ROUND ORDER OUT    solve the round ROUND (as written by stufen) for every deadline of ORDER, write OUT (json)
  runde  ROUND ORDER OUT    write the same round for the command line and the round flow: OUT/auction.json with the
                            order as requirements, OUT/bids/<bidder>/bid.json with the attributes in the bid

Positional paths only, no flags. Exit codes: 0 ok, 1 invalid input or a failed check, 2 wrong usage.

A lot is one stage of the flow, demanded once; a bid is the measured mean cost of one attempt at that
stage (per 1000 runs, so that it is an integer amount). Seconds and success rate are measured
attributes of the supply, kept next to the bids because the bid language has no field for them.
The order states what the buyer knows: a deadline for one attempt at the whole flow (stages run one
after the other, so their seconds add up) and a minimum success rate (rates multiply, so their
logarithms add up). Both become side constraints of the winner determination (auction/winner.py).

Between two neighbouring awards of the sweep, the time value is what the tighter deadline costs:
(difference in cost) / (difference in seconds). Nobody states it; it is read off the awards.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from auction import winner  # noqa: E402
from auction.canonical import bid_hash  # noqa: E402
from auction.model import parse_auction, parse_bid  # noqa: E402

KINDS = ("input", "output", "cacheWrite", "cacheRead")
PER = 1000  # runs per unit of a lot


def _fail(msg: str) -> int:
    print(f"error: {msg}")
    return 1


def stufen(tariff_path: str, runs: str, out: str) -> int:
    tariff = json.loads(Path(tariff_path).read_text(encoding="utf-8"))
    acc: dict[tuple[str, str], dict] = {}
    order: list[str] = []
    for d in sorted(p for p in Path(runs).iterdir() if p.is_dir()):
        bidders = d.name.split("-")
        for r in sorted(d.glob("run-*")):
            if not (r / "run.json").is_file():
                return _fail(f"{d.name}/{r.name}: no run.json, run not finished")
            stages = [s["name"] for s in json.loads((r / "plan.json").read_text(encoding="utf-8"))["stufen"]]
            if len(stages) != len(bidders):
                return _fail(f"{d.name}: {len(bidders)} bidders in the name, {len(stages)} stages in the plan")
            order = order or stages
            for stage, bidder in zip(stages, bidders):
                f = r / f"summary-{stage}.json"
                if not f.is_file():
                    continue  # the sequence stopped before this stage: no attempt at it
                s = json.loads(f.read_text(encoding="utf-8"))
                if "fillTokens" not in s:
                    return _fail(f"{f}: no fillTokens, cost unknown")
                a = acc.setdefault((stage, bidder), {"n": 0, "done": 0, "cost": 0.0, "seconds": 0.0})
                a["n"] += 1
                a["done"] += 1 if s["outcome"] == "done" else 0
                a["cost"] += sum(s["fillTokens"][k] * tariff["perMillionTokens"][bidder][k] for k in KINDS) / 1_000_000
                a["seconds"] += s["seconds"]
    if not acc:
        return _fail(f"no runs under {runs}")
    minor = 4
    attributes, offers = {}, {}
    for (stage, bidder), a in sorted(acc.items()):
        cost, sec, rate = a["cost"] / a["n"], a["seconds"] / a["n"], a["done"] / a["n"]
        price = math.ceil(cost * PER * 10 ** minor)
        attributes.setdefault(bidder, {})[stage] = {"attempts": a["n"], "done": a["done"], "successRate": rate,
                                                    "secondsPerAttempt": round(sec, 3), "costPerAttempt": round(cost, 6)}
        if a["done"] > 0:
            offers.setdefault(bidder, {})[stage] = {"price": price, "max": 1}
        print(f"{stage:10} {bidder:6} attempts {a['n']:2} done {a['done']:2}  cost {cost:.4f}  seconds {sec:5.1f}  price {price}")
    auction = {"id": "agents-trial-3", "title": "Coordination trial 3: stages of one flow, deadline as side constraint",
               "currency": tariff["currency"], "minorUnits": minor,
               "items": [{"id": st, "name": f"Stage {st}", "unit": f"{PER} runs", "quantity": 1} for st in order],
               "rules": {"maxRules": 0, "maxConditions": 1}}
    o = Path(out)
    (o / "bids").mkdir(parents=True, exist_ok=True)
    (o / "auction.json").write_text(json.dumps(auction, indent=2) + "\n", encoding="utf-8")
    (o / "attributes.json").write_text(json.dumps(attributes, indent=2) + "\n", encoding="utf-8")
    for bidder, items in sorted(offers.items()):
        (o / "bids" / bidder).mkdir(exist_ok=True)
        bid = {"auction": auction["id"], "bidder": bidder, "items": items, "rules": [], "exclusive": []}
        (o / "bids" / bidder / "bid.json").write_text(json.dumps(bid, indent=2) + "\n", encoding="utf-8")
    return 0


def sweep(round_dir: str, order_path: str, out: str) -> int:
    root = Path(round_dir)
    auction, issues = parse_auction(json.loads((root / "auction.json").read_text(encoding="utf-8")))
    if issues:
        return _fail("; ".join(i.render() for i in issues))
    attributes = json.loads((root / "attributes.json").read_text(encoding="utf-8"))
    order = json.loads(Path(order_path).read_text(encoding="utf-8"))
    bids = []
    for f in sorted(root.glob("bids/*/bid.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        bid, issues = parse_bid(data, auction)
        if issues:
            return _fail(f"{f}: " + "; ".join(i.render() for i in issues))
        bids.append((winner.Entry(bid.bidder, bid_hash(data), data), bid))
    pairs = [(b, st) for b, sts in attributes.items() for st, v in sts.items() if v["done"] > 0]
    seconds = {(b, st): attributes[b][st]["secondsPerAttempt"] for b, st in pairs}
    neglog = {(b, st): -math.log(attributes[b][st]["successRate"]) for b, st in pairs}
    d = order["deadlineSeconds"]
    rows, prev = [], None
    for k in range(int(round((d["to"] - d["from"]) / d["step"])) + 1):
        deadline = d["from"] + k * d["step"]
        side = ((seconds, float(deadline)), (neglog, -math.log(order["minSuccess"]) + 1e-9))
        award = winner.solve(auction, bids, "sweep", side=side)
        row = {"deadlineSeconds": deadline, "status": award["status"]}
        if award["status"] == "optimal":
            problems = winner.check_award(auction, bids, "sweep", award, "award") + winner.side_issues(award, side)
            if problems:
                return _fail(f"deadline {deadline}: " + "; ".join(i.render() for i in problems))
            who = {i: w["bidder"] for w in award["winners"] for i in w["quantities"]}
            cost = sum(attributes[who[i.id]][i.id]["costPerAttempt"] for i in auction.items)
            sec = winner.side_value(award, seconds)
            rate = math.exp(-winner.side_value(award, neglog))
            row.update({"assignment": "-".join(who[i.id] for i in auction.items), "total": award["total"],
                        "costPerAttempt": round(cost, 6), "secondsPerAttempt": round(sec, 3), "successRate": round(rate, 4),
                        "priceUntilAccepted": round(cost / rate, 6), "secondsUntilAccepted": round(sec / rate, 3)})
        rows.append(row)
    changes = []  # from the loosest deadline to the tightest: where the award changes, and what that costs per hour
    for row in reversed(rows):
        if row["status"] != "optimal":
            continue
        if prev is not None and row["assignment"] != prev["assignment"]:
            dc, ds = row["costPerAttempt"] - prev["costPerAttempt"], prev["secondsPerAttempt"] - row["secondsPerAttempt"]
            changes.append({"deadlineBelowSeconds": prev["deadlineSeconds"], "from": prev["assignment"], "to": row["assignment"],
                            "extraCost": round(dc, 6), "secondsSaved": round(ds, 3),
                            "timeValuePerHour": round(dc / ds * 3600, 2) if ds > 0 else None})
        if prev is None or row["assignment"] != prev["assignment"]:
            prev = row
        else:
            prev = dict(prev, deadlineSeconds=row["deadlineSeconds"])
    Path(out).write_text(json.dumps({"order": order, "awards": rows, "changes": changes}, indent=2) + "\n", encoding="utf-8")
    last = None
    for row in rows:
        key = row.get("assignment", row["status"])
        if key != last:
            if row["status"] == "optimal":
                print(f"deadline {row['deadlineSeconds']:>5} s and looser: {row['assignment']:12} cost {row['costPerAttempt']:.4f}  "
                      f"{row['secondsPerAttempt']:.1f} s  success {row['successRate']:.2f}  until accepted {row['priceUntilAccepted']:.4f} / {row['secondsUntilAccepted']:.1f} s")
            else:
                print(f"deadline {row['deadlineSeconds']:>5} s and looser: {row['status']}")
            last = key
    for c in changes:
        print(f"below {c['deadlineBelowSeconds']} s: {c['from']} -> {c['to']}, +{c['extraCost']:.4f} for {c['secondsSaved']:.1f} s, time value {c['timeValuePerHour']} per hour")
    return 0


def runde(round_dir: str, order_path: str, out: str) -> int:
    root = Path(round_dir)
    base = json.loads((root / "auction.json").read_text(encoding="utf-8"))
    attributes = json.loads((root / "attributes.json").read_text(encoding="utf-8"))
    order = json.loads(Path(order_path).read_text(encoding="utf-8"))
    items = [i["id"] for i in base["items"]]
    auction = dict(base, id=order["auction"], title=order["title"], requirements=[
        {"id": "frist", "attribute": "millis", "combine": "sum", "max": round(order["deadlineSeconds"] * 1000), "items": items},
        {"id": "quote", "attribute": "success-ppm", "combine": "product", "min": round(order["minSuccess"] * 1_000_000), "items": items}])
    o = Path(out)
    (o / "bids").mkdir(parents=True, exist_ok=True)
    (o / "auction.json").write_text(json.dumps(auction, indent=2) + "\n", encoding="utf-8")
    for f in sorted(root.glob("bids/*/bid.json")):
        bid = json.loads(f.read_text(encoding="utf-8"))
        bid["auction"] = auction["id"]
        for item, offer in bid["items"].items():
            a = attributes[bid["bidder"]][item]
            offer["attributes"] = {"millis": round(a["secondsPerAttempt"] * 1000), "success-ppm": round(a["successRate"] * 1_000_000)}
        (o / "bids" / bid["bidder"]).mkdir(exist_ok=True)
        (o / "bids" / bid["bidder"] / "bid.json").write_text(json.dumps(bid, indent=2) + "\n", encoding="utf-8")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) == 4 and argv[0] == "stufen":
        return stufen(*argv[1:])
    if len(argv) == 4 and argv[0] == "sweep":
        return sweep(*argv[1:])
    if len(argv) == 4 and argv[0] == "runde":
        return runde(*argv[1:])
    print(__doc__.split("\n\nPositional")[0].split("\n\n", 1)[1])
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
