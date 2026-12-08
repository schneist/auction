#!/usr/bin/env python3
"""Trial 41: a model as central coordinator. It is given every order of a round with its true worth and cost of
waiting and every offer, and decides which orders are done and which supplier does each stage.

    python3 agents/planer.py fragen SPEC OUT        writes OUT/cases.json and OUT/prompts/<round>.txt, no model call
    python3 agents/planer.py auswerten OUT RUNS     reads RUNS/<bidder>/<round>/run-<i>/result.json (melden.sh), writes RUNS/planer.json

The rounds are those of trial 35 (`melden.draw`), so the queue and contract net of trial 39 and the exchange are
measured on the same rounds. No supplier there has places, so an order takes the sum of its stage times and no
order waits for another. A plan is measured as the exchange is: true worth of the orders done less their waiting
less what the suppliers ask (LESS price of all each does, discount included). A plan that breaks a bound of a
supplier is counted as infeasible and as nothing.

Checks before anything is written (CLAUDE.md of ase, L#27): on every round the clearing of the exchange, written as
a plan, is feasible and measured at the exchange's surplus; a plan that gives the large supplier one run more than
its capacity is infeasible; the empty plan is worth nothing.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import melden  # noqa: E402
import regeln  # noqa: E402
import vergleich  # noqa: E402
from auction import exchange  # noqa: E402
from auction.order import waiting_cost  # noqa: E402

SHAPE = '{"plan": [{"buyer": "<buyer>", "order": "<order id>", "stages": {"<stage>": "<supplier>", ...}}, ...], "reason": "<one sentence>"}'


def prompt(rnd):
    lines = ["You coordinate an exchange for agent work. All amounts are in the same unit, whole numbers.",
             "Your goal: the largest total, that is the worth of the orders done, minus what waiting costs their buyers, minus what the "
             "suppliers are paid.", "", "The orders, with their true worth and cost of waiting:"]
    for b in rnd["orders"]:
        lines.append(f"Buyer \"{b['buyer']}\":")
        lines += ["  " + melden.describe_order(o) for o in b["orders"]]
    lines += ["", "The offers of the suppliers:", *[melden.describe_bid(d) for d in rnd["bids"]], "",
              "How it works: you choose which orders are done; an order is done whole or not at all. For each order done you choose a "
              "supplier for each of its stages; the stages of one order may go to different suppliers. The stages of an order run one "
              "after the other, so the order takes the sum of the times of its stages. No order waits for another. Each supplier is paid "
              "its price for all the runs it does together, with its discount where the number of its runs reaches it. A supplier "
              "cannot do more runs than its bounds allow.", "",
              "Answer with one JSON object of exactly this shape and nothing else, listing only the orders that are done:", SHAPE]
    return "\n".join(lines) + "\n"


def fragen(spec, out):
    rounds = melden.draw(spec)
    (out / "prompts").mkdir(parents=True, exist_ok=True)
    for rnd in rounds:
        assert not any(vergleich.places_of(d) for d in rnd["bids"]), "no places in these rounds"
        (out / "prompts" / f"{rnd['id']}.txt").write_text(prompt(rnd))
    probes(rounds)
    (out / "cases.json").write_text(json.dumps({"spec": spec, "rounds": rounds, "cases": [{"id": r["id"]} for r in rounds]}, indent=1, sort_keys=True) + "\n")
    return rounds


def measure(rnd, plan):
    """(surplus, orders done) of a plan, or a string saying why it is no feasible plan."""
    auction, bids, orders, award = regeln.cleared(rnd["bids"], rnd["orders"])
    by = {e.bidder: b for e, b in bids}
    data = {d["bidder"]: d for d in rnd["bids"]}
    known = {(e.buyer, o.id): o for e, bo in orders for o in bo.orders}
    if not isinstance(plan, list):
        return "plan is not a list"
    q = {m: {} for m in by}
    worth, seen = 0, set()
    for p in plan:
        key = (p.get("buyer"), p.get("order")) if isinstance(p, dict) else None
        if key not in known or key in seen:
            return f"unknown or repeated order {key}"
        seen.add(key)
        o = known[key]
        stages = next(w.stages for w in auction.workflows if w.id == o.workflow)
        given = p.get("stages")
        if not isinstance(given, dict) or sorted(given) != sorted(stages) or not all(given[s] in by for s in stages):
            return f"stages of {key} are not {list(stages)} with known suppliers"
        millis = 0
        for s in stages:
            q[given[s]][s] = q[given[s]].get(s, 0) + 1
            millis += exchange.stage_millis(o, by[given[s]].offer(s))
        worth += o.value - waiting_cost(o, millis)
    if not all(vergleich.fits(data[m], q[m]) for m in by):
        return "a supplier gets more runs than its bounds allow"
    return worth - sum(vergleich.price(by[m], x) for m, x in q.items()), len(seen), award["surplus"]


def probes(rounds):
    for rnd in rounds:
        award = regeln.cleared(rnd["bids"], rnd["orders"])[3]
        plan = [{"buyer": r["buyer"], "order": r["order"], "stages": r["stages"]} for r in award["orders"] if r["accepted"]]
        got = measure(rnd, plan)
        assert got[0] == award["surplus"], ("probe: the exchange as a plan", rnd["id"], got, award["surplus"])
        assert measure(rnd, [])[0] == 0, "probe: the empty plan"
        cap = rnd["bids"][0]["capacity"][0]
        flat = [(b["buyer"], o) for b in rnd["orders"] for o in b["orders"]]
        over = [{"buyer": b, "order": o["id"], "stages": {s: "gross" for s in next(w["stages"] for w in regeln.AUCTION["workflows"] if w["id"] == o["workflow"])}} for b, o in flat]
        if sum(len(p["stages"]) for p in over) > cap["max"]:
            assert isinstance(measure(rnd, over), str), ("probe: over the capacity", rnd["id"])


def auswerten(out, runs):
    data = json.loads((out / "cases.json").read_text())
    rounds = {r["id"]: r for r in data["rounds"]}
    probes(data["rounds"])
    rows = []
    for bidder in sorted(p.name for p in runs.iterdir() if p.is_dir()):
        for rid, rnd in rounds.items():
            for run in sorted((runs / bidder / rid).glob("run-*"), key=lambda p: int(p.name[4:])):
                result = json.loads((run / "result.json").read_text())
                text = result.get("result") or ""
                row = {"bidder": bidder, "round": rid, "run": run.name, "costUsd": result.get("total_cost_usd")}
                start, end = text.find("{"), text.rfind("}")
                try:
                    plan = json.loads(text[start:end + 1]).get("plan") if start >= 0 else None
                except ValueError as e:
                    plan = f"not JSON: {e}"
                got = measure(rnd, plan) if not isinstance(plan, str) else plan
                if isinstance(got, str):
                    row.update({"infeasible": got, "surplus": 0, "exchange": regeln.cleared(rnd["bids"], rnd["orders"])[3]["surplus"]})
                else:
                    row.update({"surplus": got[0], "done": got[1], "exchange": got[2]})
                rows.append(row)
    summary = []
    for bidder in sorted({r["bidder"] for r in rows}):
        for group in ("kein-rabatt", "grosser-rabatt", ""):
            mine = [r for r in rows if r["bidder"] == bidder and r["round"].startswith(group)]
            ok = [r for r in mine if "infeasible" not in r]
            summary.append({"bidder": bidder, "group": group or "alle", "plans": len(mine), "feasible": len(ok),
                            "atExchange": sum(r["surplus"] == r["exchange"] for r in ok),
                            "surplusPct": round(100 * sum(r["surplus"] for r in mine) / sum(r["exchange"] for r in mine), 1),
                            "feasibleSurplusPct": round(100 * sum(r["surplus"] for r in ok) / sum(r["exchange"] for r in ok), 1) if ok else None,
                            "costUsd": round(sum(r["costUsd"] or 0 for r in mine), 4)})
    (runs / "planer.json").write_text(json.dumps({"rows": rows, "summary": summary}, indent=1, sort_keys=True) + "\n")
    return rows, summary


def main(argv):
    if len(argv) != 3 or argv[0] not in ("fragen", "auswerten"):
        print(__doc__, file=sys.stderr)
        return 2
    if argv[0] == "fragen":
        print(f"{len(fragen(json.loads(Path(argv[1]).read_text()), Path(argv[2])))} rounds")
        return 0
    rows, summary = auswerten(Path(argv[1]), Path(argv[2]))
    for r in rows:
        print(f"{r['bidder']:7} {r['round']:20} {r['run']:6} cost {r['costUsd']}  " + (f"infeasible: {r['infeasible']}" if "infeasible" in r else f"surplus {r['surplus']} of {r['exchange']}, done {r['done']}"))
    for s in summary:
        print(s)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
