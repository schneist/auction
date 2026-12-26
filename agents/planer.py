#!/usr/bin/env python3
"""Trial 41: a model as central coordinator. It is given every order of a round with its true worth and cost of
waiting and every offer, and decides which orders are done and which supplier does each stage.

    python3 agents/planer.py fragen SPEC OUT        writes OUT/cases.json and OUT/prompts/<round>.txt, no model call
    python3 agents/planer.py gross SPEC40 OUT       the same for the rounds of trial 40 (agents/round40/spec.json)
    python3 agents/planer.py auswerten OUT RUNS     reads RUNS/<bidder>/<round>/run-<i>/result.json (melden.sh), writes RUNS/planer.json

The rounds are those of trial 35 (`melden.draw`), so the queue and contract net of trial 39 and the exchange are
measured on the same rounds. No supplier there has places, so an order takes the sum of its stage times and no
order waits for another. A plan is measured as the exchange is: true worth of the orders done less their waiting
less what the suppliers ask (LESS price of all each does, discount included). A plan that breaks a bound of a
supplier is counted as infeasible and as nothing.

The rounds of trial 40 (`gross`) are drawn as there, so that the queue and contract net measured there stand next to
the model: 4 to 12 buyers, the large supplier runs its stages on 1 or 3 places, orders may count a stage until it is
accepted (its time is then its time per attempt over its rate of success). There the plan also lists, for every place,
the runs on it in the order they run; a run starts when the run before it in its order has ended and its place is
free (`exchange.left_shift`, which the exchange itself uses for its exact times). The prompt gives for every order the
time of each stage at each supplier in milliseconds.

Checks before anything is written (CLAUDE.md of ase, L#27): on every round the clearing of the exchange, written as
a plan (with its order on every place), is feasible and measured at the exchange's surplus; a plan that gives the
large supplier one run more than its capacity is infeasible; the empty plan is worth nothing. On the rounds of trial
40 also: the exchange's surplus is the one trial 40 wrote (a second way to the same rounds); an order that runs its
second stage before its first on one place is infeasible (the order goes in a circle).
"""

from __future__ import annotations

import copy
import json
import random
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
SHAPE_PLACES = ('{"plan": [{"buyer": "<buyer>", "order": "<order id>", "stages": {"<stage>": "<supplier>", ...}}, ...], '
                '"places": {"<supplier with places>": [["<buyer>/<order id>/<stage>", ...], ...]}, "reason": "<one sentence>"}')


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


def stage_times(rnd, o):
    """{stage: {supplier: milliseconds}} of one order (dict), as the exchange counts them."""
    auction, bids, orders = regeln.load(rnd["bids"], rnd["orders"])          # the times need no clearing
    order = next(x for e, bo in orders for x in bo.orders if x.id == o["id"] and e.buyer == o["_buyer"])
    stages = next(w.stages for w in auction.workflows if w.id == order.workflow)
    return {s: {e.bidder: exchange.stage_millis(order, b.offer(s)) for e, b in bids} for s in stages}


def describe_order_ms(rnd, buyer, o):
    times = stage_times(rnd, dict(o, _buyer=buyer))
    text = f"- order \"{o['id']}\": one run of {' then '.join(times)}. Done, it is worth {o['value']} to the buyer."
    if "waiting" in o:
        text += f" Waiting costs the buyer {o['waiting']['amount']} for every started {o['waiting']['per']} ms until the order is done."
    elif "deadline" in o:
        text += f" If it takes longer than {o['deadline']['max']} ms, that costs the buyer {o['deadline']['lateCost']} once."
    else:
        text += " Time does not matter to the buyer for this order."
    text += " Time of each stage: " + "; ".join(f"{s} " + ", ".join(f"{ms} ms at {m}" for m, ms in t.items()) for s, t in times.items()) + "."
    return text


def describe_bid_places(d):
    lines = [f"- supplier \"{d['bidder']}\":"]
    for item, offer in d["items"].items():
        lines.append(f"    {item}: {offer['price']} a run, at most {offer['max']} runs")
    for c in d.get("capacity", []):
        lines.append(f"    at most {c['max']} runs in all over {', '.join(c['items'])}"
                     + (f"; it has {c['places']} place{'s' if c['places'] > 1 else ''} (numbered from 0), each runs one of these runs at a time" if "places" in c else ""))
    for r in d.get("rules", []):
        lines.append(f"    from {r['if'][0]['atLeast']} runs in all on, every run is {r['then']['perUnit']} cheaper")
    return "\n".join(lines)


def prompt_places(rnd):
    placed = [d["bidder"] for d in rnd["bids"] if vergleich.places_of(d)]
    lines = ["You coordinate an exchange for agent work. Amounts are whole numbers in one unit; times are in milliseconds (ms).",
             "Your goal: the largest total, that is the worth of the orders done, minus what waiting costs their buyers, minus what the "
             "suppliers are paid.", "", "The orders, with their true worth, cost of waiting and the time of each stage at each supplier:"]
    for b in rnd["orders"]:
        lines.append(f"Buyer \"{b['buyer']}\":")
        lines += ["  " + describe_order_ms(rnd, b["buyer"], o) for o in b["orders"]]
    lines += ["", "The offers of the suppliers:", *[describe_bid_places(d) for d in rnd["bids"]], "",
              "How it works: you choose which orders are done; an order is done whole or not at all. For each order done you choose a "
              "supplier for each of its stages; the stages of one order may go to different suppliers. All orders are there at time 0. "
              "The stages of an order run one after the other. A supplier without places runs every stage at once when it is due. "
              f"For a supplier with places ({', '.join(placed)}) you also say on which place each of its runs goes and in which order "
              "the runs follow each other on that place: a run starts as soon as the stage before it in its order has ended and the run "
              "before it on its place has ended. An order is done when its last stage ends; its waiting counts from time 0 to then. "
              "Each supplier is paid its price for all the runs it does together, with its discount where the number of its runs "
              "reaches it. A supplier cannot do more runs than its bounds allow.", "",
              "Answer with one JSON object of exactly this shape and nothing else. List only the orders that are done; under \"places\" "
              "give for each supplier with places one list per place (all its places, empty lists allowed), each run written as "
              "buyer/order/stage, in the order they run:", SHAPE_PLACES]
    return "\n".join(lines) + "\n"


def draw_gross(spec):
    """The rounds of trial 40, drawn as vergleich_gross.run draws them; sets the announced quantity as it does."""
    for item in regeln.AUCTION["items"]:
        item["quantity"] = spec["quantity"]
    rounds = []
    for config in spec["configs"]:
        rng = random.Random(config["seed"])
        for k in range(config["rounds"]):
            bid_data, order_data = regeln.random_round(rng, config["discount"], tuple(config["buyers"]))
            bid_data[0]["capacity"][0]["max"] = config["capMax"]
            bid_data[0]["capacity"][0]["places"] = config["places"]
            rng.random()                                          # the seed of the drawn orders of arrival in trial 40
            rounds.append({"id": f"{config['id']}-{k}", "config": config["id"], "bids": bid_data, "orders": order_data})
    return rounds


def gross(spec, out, written=None):
    rounds = draw_gross(spec)
    if written is not None:                                       # a second way to the same rounds: what trial 40 wrote
        by = {(r["config"], r["round"]): r for r in written["rounds"]}
        for rnd in rounds:
            k = int(rnd["id"].rsplit("-", 1)[1])
            w = by[(rnd["config"], k)]
            award = regeln.cleared(rnd["bids"], rnd["orders"])[3]
            assert (award["surplus"], sum(len(b["orders"]) for b in rnd["orders"])) == (w["exchange"], w["orders"]), ("probe: the rounds of trial 40", rnd["id"])
    (out / "prompts").mkdir(parents=True, exist_ok=True)
    for rnd in rounds:
        (out / "prompts" / f"{rnd['id']}.txt").write_text(prompt_places(rnd))
    probes(rounds)
    (out / "cases.json").write_text(json.dumps({"spec": spec, "quantity": spec["quantity"], "rounds": rounds, "cases": [{"id": r["id"]} for r in rounds]}, indent=1, sort_keys=True) + "\n")
    return rounds


def fragen(spec, out):
    rounds = melden.draw(spec)
    (out / "prompts").mkdir(parents=True, exist_ok=True)
    for rnd in rounds:
        assert not any(vergleich.places_of(d) for d in rnd["bids"]), "no places in these rounds"
        (out / "prompts" / f"{rnd['id']}.txt").write_text(prompt(rnd))
    probes(rounds)
    (out / "cases.json").write_text(json.dumps({"spec": spec, "rounds": rounds, "cases": [{"id": r["id"]} for r in rounds]}, indent=1, sort_keys=True) + "\n")
    return rounds


def measure(rnd, plan, places=None):
    """(surplus, orders done, the exchange's surplus) of a plan, or a string saying why it is no feasible plan.
    places: supplier -> one list per place of "buyer/order/stage", in the order they run (only where a supplier has places)."""
    auction, bids, orders, award = regeln.cleared(rnd["bids"], rnd["orders"])
    by = {e.bidder: b for e, b in bids}
    data = {d["bidder"]: d for d in rnd["bids"]}
    placed = {d["bidder"]: vergleich.places_of(d) for d in rnd["bids"] if vergleich.places_of(d)}
    known = {(e.buyer, o.id): o for e, bo in orders for o in bo.orders}
    if not isinstance(plan, list):
        return "plan is not a list"
    q = {m: {} for m in by}
    rows, seen = [], set()
    for p in plan:
        key = (p.get("buyer"), p.get("order")) if isinstance(p, dict) else None
        if key not in known or key in seen:
            return f"unknown or repeated order {key}"
        seen.add(key)
        stages = next(w.stages for w in auction.workflows if w.id == known[key].workflow)
        given = p.get("stages")
        if not isinstance(given, dict) or sorted(given) != sorted(stages) or not all(given[s] in by for s in stages):
            return f"stages of {key} are not {list(stages)} with known suppliers"
        for s in stages:
            q[given[s]][s] = q[given[s]].get(s, 0) + 1
        rows.append({"buyer": key[0], "order": key[1], "accepted": True, "stages": {s: given[s] for s in stages}, "places": {}, "starts": {}})
    if not all(vergleich.fits(data[m], q[m]) for m in by):
        return "a supplier gets more runs than its bounds allow"
    runs_at = {}
    if placed and rows:
        if not isinstance(places, dict):
            return "places is not an object"
        for m, n in placed.items():
            lists = places.get(m, [])
            if not isinstance(lists, list) or len(lists) > n or not all(isinstance(x, list) for x in lists):
                return f"places of {m} are not at most {n} lists"
            for k, runs in enumerate(lists):
                for i, run in enumerate(runs):
                    parts = tuple(run.split("/")) if isinstance(run, str) else ()
                    if len(parts) != 3 or parts in runs_at:
                        return f"run {run!r} is no buyer/order/stage or comes twice"
                    runs_at[parts] = (m, k, i)
    for row in rows:
        for s, m in row["stages"].items():
            row["starts"][s] = 0
            if m in placed:
                at = runs_at.pop((row["buyer"], row["order"], s), None)
                if at is None or at[0] != m:
                    return f"run {row['buyer']}/{row['order']}/{s} is on no place of {m}"
                row["places"][s], row["starts"][s] = at[1], at[2]
    if runs_at:
        return f"runs on places of orders or stages the plan does not give there: {sorted(runs_at)[:3]}"
    try:
        exchange.left_shift(auction, by, known, rows)
    except ValueError:
        return "the order on the places goes in a circle"
    worth = 0
    for row in rows:
        o = known[(row["buyer"], row["order"])]
        worth += o.value - waiting_cost(o, exchange.end_of(o, auction, by, row))
    return worth - sum(vergleich.price(by[m], x) for m, x in q.items()), len(rows), award["surplus"]


def simulate(rnd, plan, places):
    """Second way to the surplus of a feasible plan (CLAUDE.md of ase: every calculation checked by a second way): the
    places run run by run, each takes its next run once the stage before it in its order has ended; no left_shift.
    None if a place waits for ever (a circle)."""
    auction, bids, orders, _ = regeln.cleared(rnd["bids"], rnd["orders"])
    by = {e.bidder: b for e, b in bids}
    known = {(e.buyer, o.id): o for e, bo in orders for o in bo.orders}
    stages = {(p["buyer"], p["order"]): [(s, p["stages"][s]) for s in auction.workflow(known[(p["buyer"], p["order"])].workflow).stages] for p in plan}
    placed = {d["bidder"] for d in rnd["bids"] if vergleich.places_of(d)}
    queues = [list(q) for m, qs in (places or {}).items() if m in placed for q in qs]
    pos, free, end = [0] * len(queues), [0] * len(queues), {}

    def ready(key, i):
        return 0 if i == 0 else end.get((*key, stages[key][i - 1][0]))
    changed = True
    while changed:
        changed = False
        for key, st in stages.items():
            for i, (s, m) in enumerate(st):
                if m not in placed and (*key, s) not in end and ready(key, i) is not None:
                    end[(*key, s)] = ready(key, i) + exchange.stage_millis(known[key], by[m].offer(s))
                    changed = True
        for j, q in enumerate(queues):
            if pos[j] < len(q):
                b, o, s = q[pos[j]].split("/")
                i = [x for x, _ in stages[(b, o)]].index(s)
                if ready((b, o), i) is not None:
                    free[j] = end[(b, o, s)] = max(ready((b, o), i), free[j]) + exchange.stage_millis(known[(b, o)], by[stages[(b, o)][i][1]].offer(s))
                    pos[j] += 1
                    changed = True
    if any(pos[j] < len(q) for j, q in enumerate(queues)):
        return None
    q = {m: {} for m in by}
    for st in stages.values():
        for s, m in st:
            q[m][s] = q[m].get(s, 0) + 1
    worth = sum(known[key].value - waiting_cost(known[key], end[(*key, st[-1][0])]) for key, st in stages.items())
    return worth - sum(vergleich.price(by[m], x) for m, x in q.items())


def as_plan(rnd, award):
    """The clearing of the exchange as a plan and its order on every place."""
    accepted = [r for r in award["orders"] if r["accepted"]]
    plan = [{"buyer": r["buyer"], "order": r["order"], "stages": r["stages"]} for r in accepted]
    places = {}
    for d in rnd["bids"]:
        n = vergleich.places_of(d)
        if n:
            runs = sorted((r["starts"][s], r["places"][s], f"{r['buyer']}/{r['order']}/{s}") for r in accepted for s, m in r["stages"].items() if m == d["bidder"])
            places[d["bidder"]] = [[run for _, k, run in runs if k == j] for j in range(n)]
    return plan, places


def probes(rounds):
    for rnd in rounds:
        award = regeln.cleared(rnd["bids"], rnd["orders"])[3]
        got = measure(rnd, *as_plan(rnd, award))
        assert not isinstance(got, str) and got[0] == award["surplus"], ("probe: the exchange as a plan", rnd["id"], got, award["surplus"])
        assert simulate(rnd, *as_plan(rnd, award)) == award["surplus"], ("probe: the exchange as a plan, second way", rnd["id"])
        assert measure(rnd, [], {})[0] == 0, "probe: the empty plan"
        cap = rnd["bids"][0]["capacity"][0]
        flow = {w["id"]: w["stages"] for w in regeln.AUCTION["workflows"]}
        flat = [(b["buyer"], o) for b in rnd["orders"] for o in b["orders"]]
        over = [{"buyer": b, "order": o["id"], "stages": {s: rnd["bids"][0]["bidder"] for s in flow[o["workflow"]]}} for b, o in flat]
        if sum(len(p["stages"]) for p in over) > cap["max"]:
            assert isinstance(measure(rnd, over, {}), str), ("probe: over the capacity", rnd["id"])
        n = vergleich.places_of(rnd["bids"][0])
        two = next(((b, o) for b, o in flat if len(flow[o["workflow"]]) == 2), None)
        if n and two:
            b, o = two
            m = rnd["bids"][0]["bidder"]
            first, second = flow[o["workflow"]]
            back = {m: [[f"{b}/{o['id']}/{second}", f"{b}/{o['id']}/{first}"]] + [[] for _ in range(n - 1)]}
            got = measure(rnd, [{"buyer": b, "order": o["id"], "stages": {first: m, second: m}}], back)
            assert isinstance(got, str) and "circle" in got, ("probe: second stage before the first on one place", rnd["id"], got)


def config_of(rnd):
    return rnd.get("config") or rnd["id"].rsplit("-", 1)[0]


def auswerten(out, runs):
    data = json.loads((out / "cases.json").read_text())
    if "quantity" in data:                                        # the rounds of trial 40 announce more runs
        for item in regeln.AUCTION["items"]:
            item["quantity"] = data["quantity"]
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
                    answer = json.loads(text[start:end + 1]) if start >= 0 else {}
                    plan, places = answer.get("plan"), answer.get("places", {})
                except (ValueError, AttributeError) as e:
                    plan, places = f"not JSON: {e}", None
                got = measure(rnd, plan, places) if not isinstance(plan, str) else plan
                if isinstance(got, str):
                    row.update({"infeasible": got, "surplus": 0, "exchange": regeln.cleared(rnd["bids"], rnd["orders"])[3]["surplus"]})
                else:
                    assert simulate(rnd, plan, places) == got[0], ("second way", bidder, rid, run.name, got[0])
                    # the exchange's optimum bounds every feasible plan (L#33): a plan above it means the solver is wrong
                    assert got[0] <= got[2], ("a plan above the exchange's optimum", bidder, rid, run.name, got)
                    row.update({"surplus": got[0], "done": got[1], "exchange": got[2]})
                rows.append(row)
    summary = []
    for bidder in sorted({r["bidder"] for r in rows}):
        groups = sorted({config_of(rounds[r["round"]]) for r in rows if r["bidder"] == bidder})
        for group in groups + [""]:
            mine = [r for r in rows if r["bidder"] == bidder and (not group or config_of(rounds[r["round"]]) == group)]
            ok = [r for r in mine if "infeasible" not in r]
            summary.append({"bidder": bidder, "group": group or "alle", "plans": len(mine), "feasible": len(ok),
                            "atExchange": sum(r["surplus"] == r["exchange"] for r in ok),
                            "surplusPct": round(100 * sum(r["surplus"] for r in mine) / sum(r["exchange"] for r in mine), 1),
                            "feasibleSurplusPct": round(100 * sum(r["surplus"] for r in ok) / sum(r["exchange"] for r in ok), 1) if ok else None,
                            "costUsd": round(sum(r["costUsd"] or 0 for r in mine), 4)})
    (runs / "planer.json").write_text(json.dumps({"rows": rows, "summary": summary}, indent=1, sort_keys=True) + "\n")
    return rows, summary


def main(argv):
    if len(argv) != 3 or argv[0] not in ("fragen", "gross", "auswerten"):
        print(__doc__, file=sys.stderr)
        return 2
    if argv[0] == "fragen":
        print(f"{len(fragen(json.loads(Path(argv[1]).read_text()), Path(argv[2])))} rounds")
        return 0
    if argv[0] == "gross":
        written = Path(argv[1]).parent / "vergleich.json"
        rounds = gross(json.loads(Path(argv[1]).read_text()), Path(argv[2]), json.loads(written.read_text()) if written.exists() else None)
        print(f"{len(rounds)} rounds" + ("" if written.exists() else f", not compared with {written}"))
        return 0
    rows, summary = auswerten(Path(argv[1]), Path(argv[2]))
    for r in rows:
        print(f"{r['bidder']:7} {r['round']:20} {r['run']:6} cost {r['costUsd']}  " + (f"infeasible: {r['infeasible']}" if "infeasible" in r else f"surplus {r['surplus']} of {r['exchange']}, done {r['done']}"))
    for s in summary:
        print(s)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
