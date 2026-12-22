#!/usr/bin/env python3
"""Stage 1 of the bid flow (ase/order.flow.json): every buyer of the 30 small rounds submits through ase, no model.

    ASE=<path>/bin/ase python3 agents/gebotsflow.py OUT [BUYERS]

The contracts are those of trial 67 ("in parts", agents/round67/zusammen.json): each figure is told as the parts that
add up to it, the true orders come from the generator of the rounds and never reach the flow. For every buyer: ase
plan, ase run with the hash of that plan, record and summary outside the workspace. Then for each round close,
close-orders, clear and settle (pivot) from the command line, each with its check. Counted are the closed orders that
equal the true ones and the model calls ase reports. BUYERS: only the first so many buyers, without the rounds' clearing.
OUT must not exist. Exit 1 if any flow or command fails or any order differs. No call to a model, no costs.
"""
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "agents")]
import melden  # noqa: E402
from auction.canonical import bid_hash  # noqa: E402
from auction.cli import confirmation  # noqa: E402

ASE = os.environ.get("ASE", "ase")
# directories of PATH behind links resolved: bwrap of ase cannot mount them otherwise (ase O#66, tools/sbt-cloud.sh there)
ENV = dict(os.environ, PATH=os.pathsep.join(dict.fromkeys(os.path.realpath(d) for d in os.environ["PATH"].split(os.pathsep) if os.path.isdir(d))))
AUCTION = json.loads((ROOT / "examples/agents/auction.json").read_text())
LABELS = {"income": ("client", "second client, for a copy"), "waiting": ("penalty to the client", "staff standing by"),
          "deadline": ("penalty to the client", "lost follow-up order")}


def contracts(buyer, parts):
    """What the buyer knows: the parts of trial 67, never their sums."""
    def told(kind, label, amounts):
        return [{label: name, "amount": a} for name, a in zip(LABELS[kind], amounts)]
    orders = []
    for o in buyer["orders"]:
        p = parts[o["id"]]
        c = {k: v for k, v in o.items() if k not in ("value", "waiting", "deadline")}
        c["income"] = told("income", "from", p["value"])
        if "waiting" in o:
            c["waiting"] = {"per": o["waiting"]["per"], "costs": told("waiting", "for", p["waiting"])}
        if "deadline" in o:
            c["deadline"] = {"max": o["deadline"]["max"], "costs": told("deadline", "for", p["lateCost"])}
        orders.append(c)
    return {"auction": buyer["auction"], "buyer": buyer["buyer"], "orders": orders}


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1) + "\n")


def flow(ws, rec, rnd, buyer, name="order"):
    """One buyer through ase; seconds of the run, model calls, or an error."""
    tag = f"{rnd}-{buyer}"
    plan = rec / f"{tag}.plan.json"
    common = ["--envelope", "ase/envelope.json", "--config", "ase/runner.json", "--workspace", "."]
    begin = time.monotonic()
    p = subprocess.run([ASE, "plan", "--flow", f"ase/{name}.flow.json", f"auction={rnd}", f"buyer={buyer}", *common, "--out", plan],
                       cwd=ws, env=ENV, capture_output=True, text=True)
    (rec / f"{tag}.plan.txt").write_text(p.stdout + p.stderr)
    found = re.search(r"^hash +([0-9a-f]{64})$", p.stdout, re.M)
    if p.returncode or not found:
        return {"error": f"{tag}: plan exit {p.returncode}"}
    middle = time.monotonic()
    r = subprocess.run([ASE, "run", "--plan", plan, *common, "--approve", found[1], "--no-ask", "--record", rec / f"{tag}.log",
                        "--summary", rec / f"{tag}.summary.json"], cwd=ws, env=ENV, capture_output=True, text=True)
    (rec / f"{tag}.run.txt").write_text(r.stdout + r.stderr)
    if r.returncode:
        return {"error": f"{tag}: run exit {r.returncode}"}
    s = json.loads((rec / f"{tag}.summary.json").read_text())
    return {"plan": middle - begin, "run": time.monotonic() - middle, "calls": s["planCalls"] + s["fillCalls"], "tokens": s["tokens"]}


def command(ws, *args):
    r = subprocess.run([sys.executable, "bin/auction.py", *args], cwd=ws, capture_output=True, text=True)
    return None if r.returncode == 0 else f"{args[0]} {args[1]}: exit {r.returncode}: {r.stdout.strip()[:300]}"


def exchange(ws, rnd):
    """The round after the deadline, from the submitted folders."""
    a = f"auctions/{rnd}"
    r = [f"{a}/auction.json", f"{a}/round.json", f"{a}/closed.json", f"{a}/award.json", f"{a}/settlement.json"]
    for args in (["close", r[0], f"{a}/bids", r[1]], ["close-orders", r[0], f"{a}/orders", r[2]], ["clear", *r[:4]],
                 ["check-clearing", *r[:4]], ["settle", *r], ["check-settlement", *r]):
        error = command(ws, *args)
        if error:
            return error
    return None


def prepare(out):
    """The workspace of the flow with every round: announcement, confirmed bids, contracts. Returns it with the folder of
    the records, the rounds of trial 67 "in parts" and the buyers as (round, true orders)."""
    ws, rec = out / "ws", out / "record"
    rec.mkdir(parents=True)
    for d in ("bin", "auction", "ase"):
        shutil.copytree(ROOT / d, ws / d, ignore=shutil.ignore_patterns("__pycache__"))
    spec = json.loads((ROOT / "agents/round67/zusammen.json").read_text())
    rounds = melden.lage_teile(melden.draw(spec), spec["lageSeed"])
    buyers = []
    for rnd in rounds:
        d = ws / "auctions" / rnd["id"]
        dump(d / "auction.json", AUCTION)
        for b in rnd["bids"]:
            dump(d / "bids" / b["bidder"] / "bid.json", b)
            (d / "bids" / b["bidder"] / "confirm.txt").write_text(confirmation(AUCTION["id"], b["bidder"], bid_hash(b)))
        for n, b in enumerate(rnd["orders"]):
            dump(d / "contracts" / f"{b['buyer']}.json", contracts(b, {o["id"]: rnd["lage"][f"{n}/{o['id']}"] for o in b["orders"]}))
            buyers.append((rnd["id"], b))
    return ws, rec, rounds, buyers


def main(argv):
    if len(argv) not in (1, 2):
        print(__doc__, file=sys.stderr)
        return 2
    out, first = Path(argv[0]).resolve(), int(argv[1]) if len(argv) == 2 else None
    ws, rec, rounds, buyers = prepare(out)
    asked = buyers[:first]
    begin = time.monotonic()
    with ThreadPoolExecutor(3) as pool:
        rows = list(pool.map(lambda x: flow(ws, rec, x[0], x[1]["buyer"]), asked))
    wall = time.monotonic() - begin
    errors = [r["error"] for r in rows if "error" in r]
    done = [r for r in rows if "error" not in r]
    same = sum(1 for rnd, b in asked if (p := ws / "auctions" / rnd / "orders" / b["buyer"] / "order.json").exists() and json.loads(p.read_text()) == b)
    print(f"buyers through the flow: {len(done)} of {len(asked)}; submitted orders equal to the true ones: {same} of {len(asked)}")
    if done:
        print(f"model calls {sum(r['calls'] for r in done)}, tokens {sum(r['tokens'] for r in done)}")
        print(f"median seconds a buyer: plan {statistics.median(r['plan'] for r in done):.2f}, run {statistics.median(r['run'] for r in done):.2f}; all {wall:.0f} s, 3 at a time")
    if first is None and not errors:
        with ThreadPoolExecutor(4) as pool:
            failed = [e for e in pool.map(lambda r: exchange(ws, r["id"]), rounds) if e]
        errors += failed
        closed = [json.loads((ws / "auctions" / r["id"] / "closed.json").read_text()) for r in rounds if (ws / "auctions" / r["id"] / "closed.json").exists()]
        taken = sum(1 for r, c in zip(rounds, closed) if not c["rejected"] and [e["order"] for e in c["orders"]] == r["orders"])
        print(f"rounds closed with exactly the true orders, none rejected: {taken} of {len(rounds)}; cleared and settled with their checks: {len(rounds) - len(failed)} of {len(rounds)}")
        errors += [] if taken == len(rounds) else ["a closed round differs"]
    for e in errors[:10]:
        print("FAILED", e)
    return 1 if errors or same != len(asked) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
