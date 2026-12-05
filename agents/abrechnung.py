"""A round carried out: what was awarded, what the runs then did, and what the award may count on (trial 10).

  abrechnung.py plan   ORDERS RUNDE                 print per order: order, task directory, awarded assignment
  abrechnung.py settle TARIFF ORDERS RUNDE RUNS OUT  RUNS/<order>/<assignment>/run-*/ as belegung.sh writes them

Run from the repository root. Positional paths only. Exit codes: 0 ok, 1 invalid input or a failed check, 2 wrong usage.

ORDERS and RUNDE are the input and the output of auftraege.py: RUNDE holds auction.json and the bids
at the capacity that was written. `plan` solves that round and names what has to run. `settle` reads
the runs of exactly those assignments and writes OUT/abrechnung.json and OUT/measured.json:

  per stage   claimed and measured seconds and success rate, the bid price and the measured cost
  per order   in how many runs the result was accepted and the deadline was met (sum of its stages)
  measured    the measurement in the form `solve AUCTION ROUND OUT MEASURED` reads: the new runs pooled
              with the runs behind the bid (attributes.json of the order's round), every attempt counted once
  recount     the same round solved again with the worse of claim and that measurement (auction/admit.py)
  recountNewRunsOnly   the same with the new runs alone, to show what pooling changes

Payment stays pay-as-bid: the buyer pays the bid per run, whatever the run cost the bidder.
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import frist  # noqa: E402
from auction import admit, winner  # noqa: E402
from auction.canonical import bid_hash  # noqa: E402
from auction.model import parse_auction, parse_bid  # noqa: E402


def _fail(msg: str) -> int:
    print(f"error: {msg}")
    return 1


def _round(runde: Path):
    auction, issues = parse_auction(json.loads((runde / "auction.json").read_text(encoding="utf-8")))
    if issues:
        raise ValueError("; ".join(i.render() for i in issues))
    bids = []
    for f in sorted(runde.glob("bids/*/bid.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        bid, issues = parse_bid(data, auction)
        if issues:
            raise ValueError(f"{f}: " + "; ".join(i.render() for i in issues))
        bids.append((winner.Entry(data["bidder"], bid_hash(data), data), bid))
    return auction, bids


def _award(auction, bids, measured=None):
    award = winner.solve(auction, bids, "runde", measured=measured)
    if award["status"] != "optimal":
        return award, {}
    problems = winner.check_award(auction, bids, "runde", award, "award")
    if problems:
        raise ValueError("; ".join(i.render() for i in problems))
    return award, {i: w["bidder"] for w in award["winners"] for i in w["quantities"]}


def _task_dir(orders_path: Path, order: dict) -> Path:
    here = Path(__file__).resolve().parent
    d = here / "aufgaben" / order["task"]
    return d if d.is_dir() else here / "folge"  # the first task (gruss) lives in folge/


def main(argv: list[str]) -> int:
    if not ((len(argv) == 3 and argv[0] == "plan") or (len(argv) == 6 and argv[0] == "settle")):
        print(__doc__.split("\n\nRun from")[0].split("\n\n", 1)[1])
        return 2
    orders_path, runde = (Path(argv[1]), Path(argv[2])) if argv[0] == "plan" else (Path(argv[2]), Path(argv[3]))
    spec = json.loads(orders_path.read_text(encoding="utf-8"))
    try:
        auction, bids = _round(runde)
        award, who = _award(auction, bids)
    except ValueError as e:
        return _fail(str(e))
    if not who:
        return _fail(f"the round is {award['status']}")
    stages = sorted({i.id.split("-", 1)[1] for i in auction.items}, key=[i.id.split("-", 1)[1] for i in auction.items].index)
    asg = {o["id"]: [who[f"{o['id']}-{st}"] for st in stages] for o in spec["orders"]}
    if argv[0] == "plan":
        for o in spec["orders"]:
            print(o["id"], _task_dir(orders_path, o), "-".join(asg[o["id"]]))
        return 0

    tariff, runs, out = argv[1], Path(argv[4]), Path(argv[5])
    scale = 10 ** auction.minor_units * 1000
    offers = {e.bidder: e.data["items"] for e, _ in bids}
    measured: dict[str, dict] = {}
    alone: dict[str, dict] = {}
    rows = []
    for o in spec["orders"]:
        name = "-".join(asg[o["id"]])
        d = runs / o["id"]
        got = sorted(p.name for p in d.iterdir() if p.is_dir()) if d.is_dir() else []
        if got != [name]:
            return _fail(f"order {o['id']}: awarded {name}, runs of {got or 'nothing'} under {d}")
        broken = [r.name for r in sorted((d / name).glob('run-*')) if not (r / 'plan.json').is_file() or not (r / 'run.json').is_file()]
        if broken:
            return _fail(f"order {o['id']}: runs without plan or result: {', '.join(broken)}")
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as log:
            if frist.stufen(tariff, str(d), tmp) != 0:
                return _fail(f"order {o['id']}: " + log.getvalue().strip())
            m = json.loads((Path(tmp) / "attributes.json").read_text(encoding="utf-8"))
        behind_dir = (orders_path.parent / o["round"]) if "round" in o else None
        if behind_dir is None or not (behind_dir / "attributes.json").is_file():
            return _fail(f"order {o['id']}: no attributes.json of the runs behind the bid")
        behind = json.loads((behind_dir / "attributes.json").read_text(encoding="utf-8"))
        per_run = []
        for r in sorted((d / name).glob("run-*")):
            secs = [json.loads(f.read_text(encoding="utf-8"))["seconds"] for st in stages if (f := r / f"summary-{st}.json").is_file()]
            ok = json.loads((r / "run.json").read_text(encoding="utf-8"))["check"] == "ok"
            per_run.append({"run": r.name, "accepted": ok, "stageSeconds": round(sum(secs), 1),
                            "inTime": ok and len(secs) == len(stages) and sum(secs) <= o["deadlineSeconds"]})
        st_rows = []
        for st, b in zip(stages, asg[o["id"]]):
            item, offer = f"{o['id']}-{st}", offers[b][f"{o['id']}-{st}"]
            if st not in m.get(b, {}):
                st_rows.append({"stage": st, "bidder": b, "attempts": 0})
                continue
            x = m[b][st]
            alone.setdefault(b, {})[item] = {"millis": round(x["secondsPerAttempt"] * 1000), "success-ppm": max(1, round(x["successRate"] * 1_000_000))}
            y = behind[b][st]
            n, done = y["attempts"] + x["attempts"], y["done"] + x["done"]
            secs = (y["secondsPerAttempt"] * y["attempts"] + x["secondsPerAttempt"] * x["attempts"]) / n
            measured.setdefault(b, {})[item] = {"millis": round(secs * 1000), "success-ppm": max(1, round(done / n * 1_000_000))}
            st_rows.append({"stage": st, "bidder": b, "attempts": x["attempts"], "done": x["done"],
                            "claimedSeconds": offer["attributes"]["millis"] / 1000, "measuredSeconds": x["secondsPerAttempt"],
                            "claimedSuccess": offer["attributes"].get("success-ppm", 1_000_000) / 1_000_000, "measuredSuccess": x["successRate"],
                            "pooledAttempts": n, "pooledDone": done, "pooledSeconds": round(secs, 3),
                            "paidPerRun": offer["price"] / scale, "costPerRun": x["costPerAttempt"]})
        rows.append({"order": o["id"], "task": o["task"], "assignment": name, "deadlineSeconds": o["deadlineSeconds"],
                     "awardedLate": f"frist-{o['id']}" in award.get("missed", []), "runs": len(per_run),
                     "accepted": sum(r["accepted"] for r in per_run), "inTime": sum(r["inTime"] for r in per_run),
                     "stages": st_rows, "perRun": per_run})
    issues = admit.parse_measured(measured, auction, {e.bidder: b for e, b in bids})
    if issues:
        return _fail("measured: " + "; ".join(i.render() for i in issues))
    late = lambda a: (winner.miss_cost(auction, a.get("missed", [])) + winner.over_cost(auction, a.get("over", {}))) / scale  # noqa: E731

    def recounted(m: dict) -> dict:
        again, who2 = _award(auction, bids, m)
        r = {"status": again["status"]}
        if who2:
            r.update({"payments": again["total"] / scale, "lateCost": late(again), "missed": again.get("missed", []),
                      "assignments": {o["id"]: "-".join(who2[f"{o['id']}-{st}"] for st in stages) for o in spec["orders"]}})
        return r

    try:
        recount, recount_alone = recounted(measured), recounted(alone)
    except ValueError as e:
        return _fail(f"recount: {e}")
    bidders = {}
    for row in rows:
        for s in row["stages"]:
            if s["attempts"]:
                b = bidders.setdefault(s["bidder"], {"paid": 0.0, "cost": 0.0})
                b["paid"] += s["paidPerRun"] * s["attempts"]
                b["cost"] += s["costPerRun"] * s["attempts"]
    result = {"award": {"payments": award["total"] / scale, "lateCost": late(award), "missed": award.get("missed", []),
                        "assignments": {k: "-".join(v) for k, v in asg.items()}},
              "orders": rows, "bidders": {b: {k: round(v, 6) for k, v in x.items()} for b, x in sorted(bidders.items())}, "recount": recount, "recountNewRunsOnly": recount_alone}
    out.mkdir(parents=True, exist_ok=True)
    (out / "measured.json").write_text(json.dumps(measured, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / "abrechnung.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for row in rows:
        print(f"order {row['order']} ({row['task']}, {row['assignment']}, deadline {row['deadlineSeconds']} s{', awarded late' if row['awardedLate'] else ''}): "
              f"accepted {row['accepted']}/{row['runs']}, in time {row['inTime']}/{row['runs']}")
        for s in row["stages"]:
            if not s["attempts"]:
                print(f"  {s['stage']:10} {s['bidder']:6} never reached")
                continue
            print(f"  {s['stage']:10} {s['bidder']:6} seconds {s['claimedSeconds']:6.1f} claimed {s['measuredSeconds']:6.1f} new {s['pooledSeconds']:6.1f} pooled   "
                  f"success {s['claimedSuccess']:.2f} claimed {s['done']}/{s['attempts']} new {s['pooledDone']}/{s['pooledAttempts']} pooled   paid {s['paidPerRun']:.4f} cost {s['costPerRun']:.4f}")
    for b, x in result["bidders"].items():
        print(f"bidder {b}: paid {x['paid']:.4f}, cost {x['cost']:.4f}, margin {x['paid'] - x['cost']:+.4f}")
    for label, r in (("award", result["award"]), ("recount, pooled", recount), ("recount, new runs only", recount_alone)):
        print(f"{label + ':':24}" + (f"{r['assignments']}  payments {r['payments']:.4f} + late {r['lateCost']:.4f}" if "assignments" in r else r["status"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
