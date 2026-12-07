"""Clearing an exchange: suppliers bid in LESS, buyers order runs of workflows (order.py), one programme decides
which orders are done and which supplier does which stage of each.

  maximise   the worth of the accepted orders - the payments to the suppliers - what waiting costs the buyers

An order is accepted whole or not at all. A stage of an accepted order goes to exactly one supplier; what a
supplier is paid follows from its LESS price function over the quantities it gets in all (so a quantity rule is a
discount over the stages of many orders). The time of an order is the sum of the stated milliseconds of its
stages (with untilAccepted: milliseconds x 1000000 / success rate, rounded up, what a stage takes until accepted);
waiting and lateness are counted as the order states them. minSuccess bounds the product of the stated rates.
Capacity is what the bids state (`capacity`, `max`). Where a capacity has `places`, its stages run one after the
other on each place and the clearing decides the order; without places nobody waits for anybody.

The solver works in floating point. Its solution is rounded and everything that is written (payments, times,
waiting, surplus) is derived again in exact integer arithmetic; check_clearing checks an award without the solver.
Payments here are the bids of the suppliers (pay-as-bid). What a buyer pays is a rule of its own, not part of this.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from .canonical import bid_hash
from .less import consistency_issues, payment
from .model import PPM, SUCCESS_ATTRIBUTE, TIME_ATTRIBUTE, Auction, Bid, Issue, load_json
from .order import BuyerOrder, Order, parse_order, waiting_cost
from .winner import SOLVER_SEED, Entry, _build_bidder, _Model, _run_highs


@dataclass(frozen=True)
class OrderEntry:
    buyer: str
    hash: str
    data: dict


def close_orders(auction: Auction, folder: str) -> tuple[dict, list[Issue]]:
    """Collect every <buyer>/ under folder with a valid order.json and the matching confirm.txt."""
    from .cli import order_confirmation  # local import: cli imports this module

    accepted, rejected = [], []
    root = Path(folder)
    if not root.is_dir():
        return {}, [Issue("FileUnreadable", folder, "not a directory")]
    for d in sorted(p for p in root.iterdir() if p.is_dir()):
        order_path, conf_path = d / "order.json", d / "confirm.txt"
        if not order_path.exists() or not conf_path.exists():
            rejected.append({"folder": d.name, "reason": "order.json or confirm.txt missing"})
            continue
        data, issues = load_json(order_path.read_text(encoding="utf-8"))
        order = None
        if not issues:
            order, issues = parse_order(data, auction)
        if issues:
            reason = "invalid order: " + "; ".join(f"{i.code} at {i.path}" for i in issues)
        elif order.buyer != d.name:
            reason = f"buyer {order.buyer!r} submitted in folder {d.name!r}"
        elif conf_path.read_text(encoding="utf-8") != order_confirmation(auction.id, order.buyer, bid_hash(data)):
            reason = "confirm.txt does not match the order (changed after confirmation?)"
        else:
            accepted.append({"buyer": d.name, "hash": bid_hash(data), "order": data})
            continue
        rejected.append({"folder": d.name, "reason": reason})
    return {"auction": auction.id, "orders": accepted, "rejected": rejected}, []


def load_orders(data: object, auction: Auction, path: str) -> tuple[list[tuple[OrderEntry, BuyerOrder]] | None, list[Issue]]:
    """Re-check a closed file of orders: every order valid, hashes right, one file per buyer, and all buyers
    together order no more of a stage than the auction announces."""
    if not isinstance(data, dict) or set(data) != {"auction", "orders", "rejected"} or data["auction"] != auction.id:
        return None, [Issue("InvalidRound", path, "expected {auction, orders, rejected} for this auction")]
    out, seen, issues = [], set(), []
    for i, e in enumerate(data["orders"] if isinstance(data["orders"], list) else []):
        p = f"{path}:$.orders[{i}]"
        if not isinstance(e, dict) or set(e) != {"buyer", "hash", "order"}:
            issues.append(Issue("InvalidRound", p, "expected {buyer, hash, order}"))
            continue
        order, order_issues = parse_order(e["order"], auction)
        if order_issues:
            issues += [Issue(x.code, f"{p}.order{x.path[1:]}", x.message) for x in order_issues]
        elif order.buyer != e["buyer"] or bid_hash(e["order"]) != e["hash"]:
            issues.append(Issue("InvalidRound", p, "buyer or hash does not match the order"))
        elif e["buyer"] in seen:
            issues.append(Issue("InvalidRound", p, f"second file of {e['buyer']!r}"))
        else:
            seen.add(e["buyer"])
            out.append((OrderEntry(e["buyer"], e["hash"], e["order"]), order))
    if not issues:
        for item in auction.items:
            wanted = sum(1 for _, bo in out for o in bo.orders if item.id in auction.workflow(o.workflow).stages)
            if wanted > item.quantity:
                issues.append(Issue("TooMany", path, f"{wanted} orders need {item.id!r}, the auction announces {item.quantity}"))
    return (None, issues) if issues else (out, [])


def orders_hash(data: object) -> str:
    return bid_hash({"auction": data["auction"], "orders": data["orders"]})


def stage_millis(order: Order, offer) -> int:
    """What a stage counts towards the time of this order, exact: the stated milliseconds per attempt, or with
    untilAccepted what it takes until accepted (milliseconds x PPM / rate, rounded up)."""
    millis = offer.attribute(TIME_ATTRIBUTE)
    if not order.until_accepted:
        return millis
    return -((-millis * PPM) // offer.attribute(SUCCESS_ATTRIBUTE))


def _all(orders: list[tuple[OrderEntry, BuyerOrder]]) -> list[tuple[str, Order]]:
    return [(e.buyer, o) for e, bo in orders for o in bo.orders]


def clear(auction: Auction, bids: list[tuple[Entry, Bid]], orders: list[tuple[OrderEntry, BuyerOrder]],
          round_hash: str, orders_digest: str, time_limit: float | None = None, tight: bool = True) -> dict:
    m = _Model()
    m.continuous = set()
    xs, cs = {}, {}
    for entry, bid in bids:
        xs[entry.bidder], cs[entry.bidder], _ = _build_bidder(m, bid, tight)
    by = {e.bidder: b for e, b in bids}
    placed = _placed(bids)
    # with places: times in units, so that no row carries milliseconds next to 0/1 (see the comment at the steps)
    horizon = max(1, sum(max((stage_millis(o, bid.offer(stage)) for bid in by.values() if bid.offer(stage) is not None), default=0)
                         for _, o in _all(orders) for stage in auction.workflow(o.workflow).stages)
                  + max((t for _, c in placed for t in c.busy_until or ()), default=0))
    unit = max(1, horizon // 1000)
    link: dict[tuple[str, str], dict[int, float]] = {(b, i): {k: -1.0} for b, x in xs.items() for i, k in x.items()}
    accept, assign, start = {}, {}, {}
    for buyer, o in _all(orders):
        key = (buyer, o.id)
        z = accept[key] = m.var(0, 1, -float(o.value))
        time_terms: dict[int, float] = {}
        rate_terms: dict[int, float] = {}
        stage_terms: list[dict[int, float]] = []
        largest = 0
        stages = auction.workflow(o.workflow).stages
        for stage in stages:
            row = {z: -1.0}
            worst = 0
            stage_terms.append({})
            for b, bid in by.items():
                offer = bid.offer(stage)
                if offer is None:
                    continue
                a = assign[(key, stage, b)] = m.var(0, 1)
                row[a] = 1.0
                link[(b, stage)][a] = 1.0
                time_terms[a] = float(stage_millis(o, offer))
                stage_terms[-1][a] = float(stage_millis(o, offer))
                rate_terms[a] = -math.log(offer.attribute(SUCCESS_ATTRIBUTE) / PPM)
                worst = max(worst, stage_millis(o, offer))
            m.row(row, lo=0, hi=0)                                   # the stage goes to one supplier, or the order is not done
            largest += worst
        if placed:                                                   # a stage starts when the one before has ended
            for n, stage in enumerate(stages):
                start[(key, stage)] = m.var(0, -(-horizon // unit))
                m.continuous.add(start[(key, stage)])
                if n:
                    m.row({start[(key, stage)]: 1.0, start[(key, stages[n - 1])]: -1.0} | {a: -t / unit for a, t in stage_terms[n - 1].items()}, lo=0)
            time_terms = {start[(key, stages[-1])]: float(unit)} | stage_terms[-1]      # when the last stage ends
            largest = horizon
        if o.waiting is not None:                                    # every started `per` costs `amount`
            per, amount = o.waiting
            steps = m.var(0, -(-largest // per), float(amount))
            m.row({a: t / per for a, t in time_terms.items()} | {steps: -1.0}, hi=0)   # in steps, not milliseconds: rows with
            # coefficients near 1e8 made the solver call clearings optimal that were not (agents/README.md, trial 29)
        elif o.deadline is not None:                                 # later than `max` costs `lateCost`, once
            limit, late = o.deadline
            if largest > limit:
                flag = m.var(0, 1, float(late))
                m.row({a: t / largest for a, t in time_terms.items()} | {flag: -(largest - limit) / largest}, hi=limit / largest)
        if o.min_success is not None:
            m.row(rate_terms, hi=-math.log(o.min_success / PPM) + 1e-9)
    for terms in link.values():                                      # what a supplier gets of an item is what is assigned to it
        m.row(terms, lo=0, hi=0)
    for entry, bid in bids:
        for c in bid.capacity:
            m.row({xs[entry.bidder][i]: 1.0 for i in c.items}, hi=c.max)
    on_place = {}
    big = 2.0 * (-(-horizon // unit)) + 1.0
    for b, c in placed:                                              # on a place one stage runs at a time
        jobs = [(key, stage, a, stage_millis(_order(orders, key), by[b].offer(stage)) / unit)
                for (key, stage, bidder), a in assign.items() if bidder == b and stage in c.items]
        for key, stage, a, _ in jobs:
            row = {a: -1.0}
            for k in range(c.places):
                y = on_place[(b, c.id, k, key, stage)] = m.var(0, 1)
                row[y] = 1.0
            m.row(row, lo=0, hi=0)                                   # a stage at this supplier is on exactly one place
            if c.busy_until and any(c.busy_until):                   # and starts when its place is free of earlier work
                m.row({start[(key, stage)]: 1.0} | {on_place[(b, c.id, k, key, stage)]: -t / unit for k, t in enumerate(c.busy_until) if t}, lo=0)
        for i, (key1, stage1, _, t1) in enumerate(jobs):
            for key2, stage2, _, t2 in jobs[i + 1:]:
                first = m.var(0, 1)                                  # 1: the first of the two runs before the second
                s1, s2 = start[(key1, stage1)], start[(key2, stage2)]
                for k in range(c.places):
                    y1, y2 = on_place[(b, c.id, k, key1, stage1)], on_place[(b, c.id, k, key2, stage2)]
                    m.row({s2: 1.0, s1: -1.0, first: -big, y1: -big, y2: -big}, lo=t1 - 3 * big)
                    m.row({s1: 1.0, s2: -1.0, first: big, y1: -big, y2: -big}, lo=t2 - 2 * big)

    status, v, _, solver = _run_twice(m, time_limit)
    result = {"auction": auction.id, "round": round_hash, "ordersRound": orders_digest, "status": status, "orders": [],
              "winners": [], "total": 0, "waiting": 0, "value": 0, "surplus": 0, "solver": solver}
    if v is None:
        return result
    for entry, bo in orders:
        for o in bo.orders:
            key = (entry.buyer, o.id)
            row = {"buyer": entry.buyer, "order": o.id, "hash": entry.hash, "accepted": round(v[accept[key]]) == 1}
            if row["accepted"]:
                row["stages"] = {stage: next(b for b in sorted(by) if (key, stage, b) in assign and round(v[assign[(key, stage, b)]]) == 1)
                                 for stage in auction.workflow(o.workflow).stages}
                row["millis"] = order_millis(o, row["stages"], by)
                row["waiting"] = waiting_cost(o, row["millis"])
                row["value"] = o.value
            result["orders"].append(row)
    if placed:                                                       # the order on each place is the solver's; the times are exact
        for row in result["orders"]:
            if row["accepted"]:
                key = (row["buyer"], row["order"])
                row["places"] = {stage: k for (b, _, k, key2, stage), y in on_place.items() if key2 == key and round(v[y]) == 1}
                row["starts"] = {stage: v[start[(key, stage)]] for stage in row["stages"]}
        expected = {(e.buyer, o.id): o for e, bo in orders for o in bo.orders}
        try:
            left_shift(auction, by, expected, result["orders"])
        except ValueError:
            result["status"] = "inexact"
            return result
        for row in result["orders"]:
            if row["accepted"]:
                o = expected[(row["buyer"], row["order"])]
                row["millis"] = end_of(o, auction, by, row)
                row["waiting"] = waiting_cost(o, row["millis"])
    quantities = _quantities(result["orders"])
    for entry, bid in bids:
        q = quantities.get(entry.bidder)
        if not q:
            continue
        fired = sorted(rid for rid, k in cs[entry.bidder].items() if round(v[k]) == 1)
        result["winners"].append({"bidder": entry.bidder, "hash": entry.hash, "quantities": q, "rules": fired,
                                  "payment": payment(bid, q, set(fired))})
    result["winners"].sort(key=lambda w: w["bidder"])
    _totals(result)
    if placed and result["status"] == "optimal" and result["surplus"] != -round(sum(c * x for c, x in zip(m.cost, v))):
        result["status"] = "inexact"                                 # the exact times give another surplus than the solver counted
    return result


STATS = {"clearings": 0, "third": 0}


def _run_twice(m: _Model, time_limit: float | None):
    """The model solved a second time without presolve. The solver has called a clearing optimal that was not
    (agents/README.md, trial 34: one step of waiting too many, 14099 for 14100, right without presolve or with
    another seed). If the two runs give another objective, a third (no presolve, another seed) decides: optimal
    is the best of the three only if two of them reach it, otherwise the status is inexact. With places (times
    are continuous) the feasibility tolerance is 1e-7, not 1e-9: at 1e-9 two clearings of trial 34 came out wrong,
    one with presolve and one without, and right at 1e-7 and 1e-6 with and without presolve and three seeds.
    STATS counts the clearings and how many needed the third run."""
    base = {"feasibilityTolerance": 1e-7} if getattr(m, "continuous", None) else {}
    STATS["clearings"] += 1
    status, v, info, solver = _run_highs(m, time_limit, settings=base)
    if v is None or status != "optimal":
        return status, v, info, solver
    runs = [(status, v)]
    for settings in ({"presolve": "off"}, {"presolve": "off", "seed": SOLVER_SEED + 1}):
        s, x, _, _ = _run_highs(m, time_limit, settings=base | settings)
        if x is not None and s == "optimal":
            runs.append((s, x))
        values = [round(sum(c * y for c, y in zip(m.cost, x))) for _, x in runs]
        if len(runs) == 2 and values[0] == values[1]:
            break
    best = min(values)
    STATS["third"] += len(runs) > 2 or len(values) != 2
    solver = {**solver, "runs": len(runs), "agree": values.count(best)}
    return ("optimal" if values.count(best) >= 2 else "inexact"), runs[values.index(best)][1], info, solver


def _placed(bids: list[tuple[Entry, Bid]]) -> list[tuple[str, object]]:
    return [(e.bidder, c) for e, bid in bids for c in bid.capacity if c.places is not None]


def _order(orders: list[tuple[OrderEntry, BuyerOrder]], key: tuple[str, str]) -> Order:
    return next(o for e, bo in orders for o in bo.orders if (e.buyer, o.id) == key)


def place_of(by: dict[str, Bid], bidder: str, stage: str):
    """The capacity with places that stage runs on at this bidder, or None."""
    return next((c for c in by[bidder].capacity if c.places is not None and stage in c.items), None)


def end_of(o: Order, auction: Auction, by: dict[str, Bid], row: dict) -> int:
    last = auction.workflow(o.workflow).stages[-1]
    return row["starts"][last] + stage_millis(o, by[row["stages"][last]].offer(last))


def left_shift(auction: Auction, by: dict[str, Bid], expected: dict, rows: list[dict]) -> None:
    """Replaces the `starts` of the accepted rows by the earliest exact ones, in milliseconds from the start of the
    round, keeping the order on every place (by the starts given, then by buyer, order and stage): a stage starts
    when the stage before it in its order has ended and the place is free (also of what the bid states it is
    busy with). ValueError if that order goes in a circle."""
    jobs = {}
    queues: dict[tuple, list] = {}
    for row in rows:
        if not row["accepted"]:
            continue
        key = (row["buyer"], row["order"])
        o = expected[key]
        before = None
        for stage in auction.workflow(o.workflow).stages:
            b = row["stages"][stage]
            jobs[(key, stage)] = [stage_millis(o, by[b].offer(stage)), before, None, 0]
            c = place_of(by, b, stage)
            if c is not None:
                jobs[(key, stage)][3] = c.busy_until[row["places"][stage]] if c.busy_until else 0
                queues.setdefault((b, c.id, row["places"][stage]), []).append((row["starts"][stage], key, stage))
            before = (key, stage)
    for queue in queues.values():
        queue.sort()
        for (_, key1, stage1), (_, key2, stage2) in zip(queue, queue[1:]):
            jobs[(key2, stage2)][2] = (key1, stage1)
    starts = {j: 0 for j in jobs}
    for _ in range(len(jobs) + 1):
        changed = False
        for j, (_, before, ahead, free) in jobs.items():
            s = max([starts[x] + jobs[x][0] for x in (before, ahead) if x is not None] + [free])
            if s != starts[j]:
                starts[j], changed = s, True
        if not changed:
            break
    else:
        raise ValueError("the order on the places goes in a circle")
    for row in rows:
        if row["accepted"]:
            row["starts"] = {stage: starts[((row["buyer"], row["order"]), stage)] for stage in row["stages"]}


def busy_after(auction: Auction, bids: list[tuple[Entry, Bid]], orders: list[tuple[OrderEntry, BuyerOrder]], award: dict,
               later: int) -> dict[str, dict[str, list[int]]]:
    """bidder -> capacity -> for every place the milliseconds it is still busy `later` milliseconds after the start
    of this round, with what the bids stated and what this clearing put on it: the `busyUntil` of a next round."""
    by = {e.bidder: b for e, b in bids}
    expected = {(e.buyer, o.id): o for e, bo in orders for o in bo.orders}
    out = {b: {c.id: list(c.busy_until or [0] * c.places) for c in bid.capacity if c.places is not None} for b, bid in by.items()}
    for row in award["orders"]:
        if not row["accepted"]:
            continue
        o = expected[(row["buyer"], row["order"])]
        for stage, k in row.get("places", {}).items():
            b = row["stages"][stage]
            c = place_of(by, b, stage)
            out[b][c.id][k] = max(out[b][c.id][k], row["starts"][stage] + stage_millis(o, by[b].offer(stage)))
    return {b: {cid: [max(0, t - later) for t in ts] for cid, ts in caps.items()} for b, caps in out.items() if caps}


def order_millis(order: Order, stages: dict[str, str], by: dict[str, Bid]) -> int:
    return sum(stage_millis(order, by[b].offer(stage)) for stage, b in stages.items())


def _quantities(rows: list[dict]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for row in rows:
        for stage, b in row.get("stages", {}).items():
            out.setdefault(b, {})
            out[b][stage] = out[b].get(stage, 0) + 1
    return out


def _totals(result: dict) -> None:
    result["total"] = sum(w["payment"] for w in result["winners"])
    result["waiting"] = sum(r["waiting"] for r in result["orders"] if r["accepted"])
    result["value"] = sum(r["value"] for r in result["orders"] if r["accepted"])
    result["surplus"] = result["value"] - result["total"] - result["waiting"]


KEYS = {"auction", "round", "ordersRound", "status", "orders", "winners", "total", "waiting", "value", "surplus", "solver"}


def check_clearing(auction: Auction, bids: list[tuple[Entry, Bid]], orders: list[tuple[OrderEntry, BuyerOrder]],
                   round_hash: str, orders_digest: str, award: object, path: str) -> list[Issue]:
    """Independent of the solver and in exact arithmetic: every order of the round is listed once; an accepted
    order has every stage of its workflow at a supplier that offers it and meets its minSuccess; times, waiting,
    worth, payments and surplus add up; what a supplier gets is what was assigned to it, within its offer, its
    capacity and its rules. That nothing better exists is the solver's claim (status optimal, gap 0), not checked here."""
    if not isinstance(award, dict) or set(award) != KEYS:
        return [Issue("InvalidAward", path, f"expected exactly the fields {sorted(KEYS)}")]
    issues: list[Issue] = []
    if award["auction"] != auction.id or award["round"] != round_hash or award["ordersRound"] != orders_digest:
        issues.append(Issue("AwardMismatch", path, "award is for another auction, another set of bids or another set of orders"))
    if award["status"] != "optimal":
        return issues + [Issue("NotSolved", path, f"status {award['status']!r}")]
    by = {e.bidder: b for e, b in bids}
    hashes = {e.bidder: e.hash for e, _ in bids}
    expected = {(e.buyer, o.id): (e.hash, o) for e, bo in orders for o in bo.orders}
    placed = bool(_placed(bids))
    busy: dict[tuple, list] = {}
    seen = set()
    rows = award["orders"] if isinstance(award["orders"], list) else []
    for n, row in enumerate(rows):
        p = f"{path}:$.orders[{n}]"
        if not isinstance(row, dict) or not {"buyer", "order", "hash", "accepted"} <= set(row) or not isinstance(row["accepted"], bool):
            issues.append(Issue("InvalidAward", p, "expected {buyer, order, hash, accepted, ...}"))
            continue
        key = (row["buyer"], row["order"])
        if key not in expected or key in seen:
            issues.append(Issue("UnknownOrder", p, f"{key} is not an order of this round or appears twice"))
            continue
        seen.add(key)
        digest, o = expected[key]
        if row["hash"] != digest:
            issues.append(Issue("AwardMismatch", p, "hash differs from the confirmed order"))
        if not row["accepted"]:
            if set(row) != {"buyer", "order", "hash", "accepted"}:
                issues.append(Issue("InvalidAward", p, "an order that is not done has no stages, time, waiting or worth"))
            continue
        fields = {"buyer", "order", "hash", "accepted", "stages", "millis", "waiting", "value"} | ({"starts", "places"} if placed else set())
        if set(row) != fields:
            issues.append(Issue("InvalidAward", p, f"expected {sorted(fields)}"))
            continue
        stages = auction.workflow(o.workflow).stages
        st = row["stages"]
        if not isinstance(st, dict) or set(st) != set(stages) or any(b not in by or by[b].offer(s) is None for s, b in st.items()):
            issues.append(Issue("InvalidAward", p, "every stage of the workflow goes to one supplier that offers it"))
            continue
        millis = order_millis(o, st, by)
        if placed:                                                   # stages one after the other, each on a place where it needs one
            starts, places = row["starts"], row["places"]
            needs = {s: place_of(by, b, s) for s, b in st.items()}
            if (not isinstance(starts, dict) or set(starts) != set(stages) or any(not isinstance(t, int) or isinstance(t, bool) or t < 0 for t in starts.values())
                    or not isinstance(places, dict) or set(places) != {s for s, c in needs.items() if c is not None}
                    or any(not isinstance(k, int) or isinstance(k, bool) or not 0 <= k < needs[s].places for s, k in places.items())):
                issues.append(Issue("InvalidAward", p, "expected a start for every stage and a place for every stage at a supplier with places"))
                continue
            ends = {s: starts[s] + stage_millis(o, by[st[s]].offer(s)) for s in stages}
            if any(starts[s2] < ends[s1] for s1, s2 in zip(stages, stages[1:])):
                issues.append(Issue("RuleViolated", p, "a stage starts before the stage before it has ended"))
            millis = ends[stages[-1]]
            for s, k in places.items():
                busy.setdefault((st[s], needs[s].id, k), []).append((starts[s], ends[s], key, s))
        if (row["millis"], row["waiting"], row["value"]) != (millis, waiting_cost(o, millis), o.value):
            issues.append(Issue("WrongTotal", p, f"time, waiting and worth are {millis}, {waiting_cost(o, millis)}, {o.value} for these stages"))
        if o.min_success is not None:
            rate = Fraction(1)
            for s, b in st.items():
                rate *= Fraction(by[b].offer(s).attribute(SUCCESS_ATTRIBUTE), PPM)
            if rate < Fraction(o.min_success, PPM):
                issues.append(Issue("RequirementNotMet", p, f"success rates multiply to {float(rate):.6f}, at least {o.min_success / PPM} ordered"))
    for key in sorted(set(expected) - seen):
        issues.append(Issue("InvalidAward", path, f"order {key} of the round is missing"))
    for place, runs in sorted(busy.items()):
        runs.sort()
        free = next(c for c in by[place[0]].capacity if c.id == place[1]).busy_until
        if free and runs[0][0] < free[place[2]]:
            issues.append(Issue("CapacityExceeded", path, f"place {place}: {runs[0][2]} {runs[0][3]} starts at {runs[0][0]}, the place is busy until {free[place[2]]}"))
        for (_, end1, key1, s1), (start2, _, key2, s2) in zip(runs, runs[1:]):
            if start2 < end1:
                issues.append(Issue("CapacityExceeded", path, f"place {place}: {key2} {s2} starts at {start2}, before {key1} {s1} has ended at {end1}"))
    if issues:
        return issues
    quantities = _quantities(rows)
    winners = award["winners"] if isinstance(award["winners"], list) else []
    listed = set()
    for n, w in enumerate(winners):
        p = f"{path}:$.winners[{n}]"
        if not isinstance(w, dict) or set(w) != {"bidder", "hash", "quantities", "rules", "payment"} or w["bidder"] not in by or w["bidder"] in listed:
            issues.append(Issue("InvalidAward", p, "expected {bidder, hash, quantities, rules, payment} of a bidder of this round, once"))
            continue
        listed.add(w["bidder"])
        bid = by[w["bidder"]]
        if w["hash"] != hashes[w["bidder"]]:
            issues.append(Issue("AwardMismatch", p, "hash differs from the submitted bid"))
        if w["quantities"] != quantities.get(w["bidder"]):
            issues.append(Issue("WrongTotal", p, f"quantities {w['quantities']} but the orders assign {quantities.get(w['bidder'])}"))
            continue
        x = w["quantities"]
        if any(q > bid.offer(i).max for i, q in x.items()):
            issues.append(Issue("OverOffer", p, "more than the bid offers"))
            continue
        for c in bid.capacity:
            used = sum(q for i, q in x.items() if i in c.items)
            if used > c.max:
                issues.append(Issue("CapacityExceeded", p, f"{c.id}: {used} awarded, at most {c.max} offered"))
        fired = set(w["rules"])
        for problem in consistency_issues(bid, x, fired):
            issues.append(Issue("RuleViolated", p, problem))
        if w["payment"] != payment(bid, x, fired):
            issues.append(Issue("WrongTotal", p, f"payment {w['payment']} but the bid gives {payment(bid, x, fired)} for these quantities and rules"))
    for b in sorted(set(quantities) - listed):
        issues.append(Issue("InvalidAward", path, f"{b!r} is assigned stages but is not among the winners"))
    if not issues:
        probe = {k: award[k] for k in ("orders", "winners")}
        _totals(probe)
        for k in ("total", "waiting", "value", "surplus"):
            if award[k] != probe[k]:
                issues.append(Issue("WrongTotal", path, f"{k} is {award[k]} but the award adds up to {probe[k]}"))
    return issues
