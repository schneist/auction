"""Supplier and quantity selection (SQS, thesis ch. 4): closing a round, solving it with HiGHS,
checking the award independently.

The buyer meets the demand of every item at minimum total payment, given every supplier's LESS
price function. Formulation after §4.1, with these precisions (docs/winner-determination.md):
  - every variable is integer; quantities x, volumes y, indicators c (rules) and j (conditions);
  - a fired per-unit discount or markup applies to its exact volume max(0, Σx - above);
  - conditions use exact indicators; markups (quantity conditions only) fire iff they hold;
  - big-M constants are quantities (at most the sum of maximum quantities), never amounts.
The solver works in floating point; its solution is rounded and then re-derived and checked in
exact integer arithmetic (less.py) before it is written.
"""

from __future__ import annotations

import math

from dataclasses import dataclass
from pathlib import Path

from .canonical import bid_hash
from .less import consistency_issues, payment, rule_holds
from .model import PER_UNIT_DISCOUNTS, PPM, Auction, Bid, Issue, load_json, parse_bid

SOLVER_THREADS = 1
SOLVER_SEED = 0


# ---------------------------------------------------------------- close


@dataclass(frozen=True)
class Entry:
    bidder: str
    hash: str
    data: dict


def close(auction: Auction, folder: str, log: dict | None = None, log_path: str = "log.json") -> tuple[dict, list[Issue]]:
    """Collect every bids/<bidder>/ with a valid bid.json and a matching confirm.txt. With the sealed
    receipt log of commit-reveal (auction/sealed.py) also nonce.txt, whose commitment must be in the
    log; the round then records the log's head and the order of submission ("order": bidders by the
    position of their commitment)."""
    from .cli import parse_confirmation  # local import: cli imports this module
    from . import sealed

    accepted, rejected, pos = [], [], {}
    root = Path(folder)
    if not root.is_dir():
        return {}, [Issue("FileUnreadable", folder, "not a directory")]
    if log is not None:
        issues = sealed.log_issues(log, auction.id, log_path)
        if issues:
            return {}, issues
        if not log["sealed"]:
            return {}, [Issue("LogNotSealed", log_path, "seal the log (seal-log) before the bids are revealed")]
    for d in sorted(p for p in root.iterdir() if p.is_dir()):
        reason = None
        bid_path, conf_path = d / "bid.json", d / "confirm.txt"
        if not bid_path.exists() or not conf_path.exists():
            reason = "bid.json or confirm.txt missing"
        else:
            data, issues = load_json(bid_path.read_text(encoding="utf-8"))
            bid = None
            if not issues:
                bid, issues = parse_bid(data, auction)
            conf, conf_issues = parse_confirmation(conf_path.read_text(encoding="utf-8"), str(conf_path))
            if issues:
                reason = "invalid bid: " + "; ".join(f"{i.code} at {i.path}" for i in issues)
            elif conf_issues:
                reason = "invalid confirm.txt"
            elif bid.bidder != d.name:
                reason = f"bidder {bid.bidder!r} submitted in folder {d.name!r}"
            elif conf != {"auction": auction.id, "bidder": bid.bidder, "hash": bid_hash(data)}:
                reason = "confirm.txt does not match the bid (changed after confirmation?)"
            elif log is not None:
                nonce_path = d / "nonce.txt"
                nonce = nonce_path.read_text(encoding="utf-8").strip() if nonce_path.exists() else None
                n = None if nonce is None else sealed.position(log, auction.id, bid.bidder, bid_hash(data), nonce)
                if nonce is None:
                    reason = "nonce.txt missing (sealed submission)"
                elif n is None:
                    reason = "no commitment for this bid in the log (changed after commitment, or not committed in time)"
                else:
                    pos[d.name] = n
        if reason is None:
            accepted.append({"bidder": d.name, "hash": bid_hash(data), "bid": data})
        else:
            rejected.append({"folder": d.name, "reason": reason})
    data = {"auction": auction.id, "bids": accepted, "rejected": rejected}
    if log is not None:
        data["log"] = sealed.head(log)
        data["order"] = sorted(pos, key=pos.get)
    return data, []


def round_order(data: dict) -> list[str] | None:
    """The order of submission of a sealed round (earliest first), None for a round without a log."""
    return list(data["order"]) if isinstance(data, dict) and "order" in data else None


def load_bids(data: object, auction: Auction, path: str) -> tuple[list[tuple[Entry, Bid]] | None, list[Issue]]:
    """Re-check a closed round file: every bid valid, hashes right, one bid per bidder."""
    if not isinstance(data, dict) or set(data) - {"log", "order"} != {"auction", "bids", "rejected"} \
            or data["auction"] != auction.id or ("log" in data) != ("order" in data):
        return None, [Issue("InvalidRound", path, "expected {auction, bids, rejected} (and log with order) for this auction")]
    out, seen, issues = [], set(), []
    for i, e in enumerate(data["bids"] if isinstance(data["bids"], list) else []):
        p = f"{path}:$.bids[{i}]"
        if not isinstance(e, dict) or set(e) != {"bidder", "hash", "bid"}:
            issues.append(Issue("InvalidRound", p, "expected {bidder, hash, bid}"))
            continue
        bid, bid_issues = parse_bid(e["bid"], auction)
        if bid_issues:
            issues += [Issue(x.code, f"{p}.bid{x.path[1:]}", x.message) for x in bid_issues]
        elif bid.bidder != e["bidder"] or bid_hash(e["bid"]) != e["hash"]:
            issues.append(Issue("InvalidRound", p, "bidder or hash does not match the bid"))
        elif e["bidder"] in seen:
            issues.append(Issue("InvalidRound", p, f"second bid of {e['bidder']!r}"))
        else:
            seen.add(e["bidder"])
            out.append((Entry(e["bidder"], e["hash"], e["bid"]), bid))
    if not issues and "order" in data and (not isinstance(data["order"], list) or sorted(data["order"]) != sorted(seen)
                                           or len(data["order"]) != len(seen)):
        issues.append(Issue("InvalidRound", f"{path}:$.order", "the order must list every bidder of the round once"))
    return (None, issues) if issues else (out, [])


# ---------------------------------------------------------------- solve


def _highs():
    """A HiGHS instance; its banner goes to the C-level stdout, so it is silenced at the descriptor."""
    import os
    import sys

    import highspy

    sys.stdout.flush()
    saved = os.dup(1)
    devnull = os.open(os.devnull, os.O_WRONLY)
    try:
        os.dup2(devnull, 1)
        h = highspy.Highs()
    finally:
        os.dup2(saved, 1)
        os.close(devnull)
        os.close(saved)
    return h, highspy


class _Model:
    def __init__(self):
        self.inf = math.inf
        self.lb, self.ub, self.cost = [], [], []
        self.rows: list[tuple[float, float, dict[int, float]]] = []
        self.item_use: dict[tuple[int, str], dict[int, float]] = {}  # (bid, item) -> its piece binaries
        self.item_cost: dict[tuple[int, str], dict[int, float]] = {}  # (bid, item) -> its objective terms

    def var(self, lb: int, ub: int, cost: float = 0.0) -> int:
        self.lb.append(float(lb))
        self.ub.append(float(ub))
        self.cost.append(float(cost))
        return len(self.lb) - 1

    def row(self, terms: dict[int, float], lo: float | None = None, hi: float | None = None) -> None:
        self.rows.append((-self.inf if lo is None else float(lo), self.inf if hi is None else float(hi), terms))


def _add(terms: dict[int, float], var: int, coef: float) -> dict[int, float]:
    terms[var] = terms.get(var, 0.0) + coef
    return terms


def _build_bidder(m: _Model, bid: Bid, tight: bool = True) -> tuple[dict[str, int], dict[str, int], dict[str, int]]:
    """Variables and constraints of one supplier's price function. Returns x and c variable ids."""
    x = {i: m.var(0, o.max, o.price) for i, o in bid.offers}
    qmax = {i: o.max for i, o in bid.offers}

    def qsum(items) -> dict[int, float]:
        return {x[i]: 1.0 for i in items}

    c, y = {}, {}
    for r in bid.rules:
        e = r.effect
        c[r.id] = m.var(0, 1)
        if e.per_unit_kind:
            u = max(0, sum(qmax[i] for i in e.items) - e.above)          # largest possible volume
            sign = -1.0 if e.kind in PER_UNIT_DISCOUNTS else 1.0
            y[r.id] = m.var(0, u, sign * e.per_unit)
            big = sum(qmax[i] for i in e.items) + e.above + 1
            m.row({y[r.id]: 1.0, c[r.id]: -float(u)}, hi=0)                          # y <= u*c
            # y >= Σx - above - big*(1-c)
            m.row(_add(_add(qsum(e.items), y[r.id], -1.0), c[r.id], float(big)), hi=e.above + big)
            if e.kind in PER_UNIT_DISCOUNTS:
                # y <= Σx - above*c   (3d): with c = 1 the volume is exact and Σx >= above
                m.row(_add(_add(qsum(e.items), y[r.id], -1.0), c[r.id], -float(e.above)), lo=0)
            else:
                # markup volume is max(0, Σx - above): z = [Σx > above]
                z = m.var(0, 1)
                m.row(_add(qsum(e.items), z, -float(e.above + 1)), lo=0)            # z=1 -> Σx >= above+1
                m.row(_add(qsum(e.items), z, -float(big)), hi=e.above)              # z=0 -> Σx <= above
                m.row({y[r.id]: 1.0, z: -float(u)}, hi=0)                           # z=0 -> y = 0
                m.row(_add(_add(qsum(e.items), y[r.id], -1.0), z, -float(big)), lo=e.above - big)  # y <= Σx-above
        else:
            sign = -1.0 if e.kind == "LumpSumDiscount" else 1.0
            m.cost[c[r.id]] = sign * e.amount

    for r in bid.rules:
        js = []
        for k in r.conditions:
            j = m.var(0, 1)
            js.append(j)
            if k.kind == "MinQuantity":
                m.row(_add(qsum(k.items), j, -float(k.at_least)), lo=0)            # j=1 -> Σx >= T
                big = sum(qmax[i] for i in k.items) - k.at_least + 1
                if big <= 0:
                    m.row({j: 1.0}, hi=0)                                           # can never hold
                else:
                    m.row(_add(qsum(k.items), j, -float(big)), hi=k.at_least - 1)  # j=0 -> Σx <= T-1
            else:  # MinSpend, discounts only: j=1 -> spend >= T   (6)
                terms = {x[i]: float(dict(bid.offers)[i].price) for i in k.items}
                for q in bid.rules:
                    if q.effect.per_unit_kind and set(q.effect.items) <= set(k.items):
                        sign = -1.0 if q.effect.kind in PER_UNIT_DISCOUNTS else 1.0
                        _add(terms, y[q.id], sign * q.effect.per_unit)
                m.row(_add(terms, j, -float(k.at_least)), lo=0)
        for j in js:
            m.row({c[r.id]: 1.0, j: -1.0}, hi=0)                                    # c <= j
        if not r.effect.is_discount:                                                # markups are forced (5m)
            m.row(_add({c[r.id]: 1.0}, js[0], 0.0) | {j: -1.0 for j in js}, lo=1 - len(js))
    for g in bid.exclusive:
        m.row({c[rid]: 1.0 for rid in g}, hi=1)
    if tight:
        _tighten(m, bid, x, c, y)
    return x, c, y


LOCAL_MAX_QUANTITY = 20_000  # items with a larger maximum are not tightened (one price evaluation per unit)


def _local_rules(bid: Bid, item: str) -> tuple:
    in_group = {rid for g in bid.exclusive for rid in g}
    return tuple(r for r in bid.rules if r.id not in in_group
                 and all(k.kind == "MinQuantity" and k.items == (item,) for k in r.conditions)
                 and (r.effect.items == (item,) or not r.effect.per_unit_kind))


def item_segments(bid: Bid, item: str) -> list[tuple[int, int, int, int]] | None:
    """The exact price of `item` under its local rules, as affine pieces (lo, hi, a, b): p(q) = a + b*q
    for every integer q in lo..hi, covering 1..max. Local rules: every condition a MinQuantity on this
    item alone, the effect a lump sum or per unit on this item alone, in no exclusive group. Discounts
    then never conflict and only lower the price, so the cheapest choice fires every one that holds.
    None if the item has no local rule or a maximum above LOCAL_MAX_QUANTITY."""
    from dataclasses import replace
    local = _local_rules(bid, item)
    offer = bid.offer(item)
    if not local or offer is None or offer.max > LOCAL_MAX_QUANTITY:
        return None
    sub = replace(bid, rules=local, exclusive=())

    def price(q: int) -> int:
        x = {item: q}
        return payment(sub, x, {r.id for r in local if rule_holds(sub, r, x, set())})

    p = [price(q) for q in range(offer.max + 1)]
    if p[0] != 0:
        return None
    pieces, lo = [], 1
    while lo <= offer.max:
        hi = lo
        b = p[lo + 1] - p[lo] if lo < offer.max else 0
        while hi < offer.max and p[hi + 1] - p[hi] == b:
            hi += 1
        pieces.append((lo, hi, p[lo] - b * lo, b))
        lo = hi + 1
    return pieces


def _tighten(m: _Model, bid: Bid, x: dict[str, int], c: dict[str, int], y: dict[str, int]) -> None:
    """Valid inequalities that close most of the LP gap of the big-M rows above; the model's integer
    solutions stay the same.
    (a) Per item with local rules: one binary per affine piece of its exact price (item_segments),
        x = Σ x_s, lo_s z_s <= x_s <= hi_s z_s, Σ z_s <= 1, and the item's part of the objective
        (base price plus its local rules) >= Σ (a_s z_s + b_s x_s). Any feasible fired set costs at
        least the cheapest one, so this cuts off no integer solution; the pieces are the convex hull
        of the item's price function.
    (b) A markup that must fire as soon as any of its items is bought (one MinQuantity condition,
        at least 1): c >= x_i / max_i for each item, or c >= Σ z_s where (a) applies."""
    zsum: dict[str, dict[int, float]] = {}
    for item, o in bid.offers:
        pieces = item_segments(bid, item)
        if not pieces:
            continue
        local = _local_rules(bid, item)
        link = {x[item]: -1.0}
        cut = {x[item]: float(o.price)}
        for r in local:
            e = r.effect
            if e.per_unit_kind:
                _add(cut, y[r.id], (-1.0 if e.kind in PER_UNIT_DISCOUNTS else 1.0) * e.per_unit)
            else:
                _add(cut, c[r.id], -float(e.amount) if e.kind == "LumpSumDiscount" else float(e.amount))
        m.item_cost[(id(bid), item)] = dict(cut)
        zs = {}
        for lo, hi, a, b in pieces:
            z, xs_ = m.var(0, 1), m.var(0, hi)
            m.row({xs_: 1.0, z: -float(lo)}, lo=0)                     # x_s >= lo z_s
            m.row({xs_: 1.0, z: -float(hi)}, hi=0)                     # x_s <= hi z_s
            link[xs_] = 1.0
            _add(cut, z, -float(a))
            _add(cut, xs_, -float(b))
            zs[z] = 1.0
        m.row(dict(zs), hi=1)
        m.row(link, lo=0, hi=0)                                        # x = Σ x_s
        # half a cent of slack: prices are integers, so the cut stays valid, and an incumbent that
        # misses it by rounding (1e-9 against amounts in the millions) is not rejected. Not scaled:
        # with coefficients scaled to at most 1, HiGHS 1.16 hung in presolve (strengthenInequalities,
        # in a sub-MIP) past its time limit on 3 of 6 pilot instances; unscaled none did
        m.row(cut, lo=-0.5)
        zsum[item] = zs
        m.item_use[(id(bid), item)] = zs
    for r in bid.rules:
        if r.effect.is_discount or len(r.conditions) != 1:
            continue
        k = r.conditions[0]
        if k.kind != "MinQuantity" or k.at_least != 1:
            continue
        for item in k.items:
            if item in zsum:
                m.row(_add({vz: -1.0 for vz in zsum[item]}, c[r.id], 1.0), lo=0)
            else:
                mx = bid.offer(item).max
                if mx > 0:
                    m.row({c[r.id]: float(mx), x[item]: -1.0}, lo=0)


ITEM_BOUND_MAX_DEMAND = 1_000  # items with a larger demand get no item bound row (quadratic in the demand)


def _at_least_prices(bid: Bid, item: str, demand: int) -> list[float] | None:
    """c[q] for q = 0..demand: the cheapest price under the item's local rules for at least q units
    (an all-units discount can make more units cheaper), inf where the offer cannot reach q. None if
    the item has local rules the tight form does not cover."""
    o = bid.offer(item)
    inf = math.inf
    if o is None or o.max == 0:
        return [0.0] + [inf] * demand
    pieces = item_segments(bid, item)
    if pieces is None:
        if _local_rules(bid, item):
            return None
        p = [float(o.price * q) for q in range(o.max + 1)]
    else:
        p = [0.0] * (o.max + 1)
        for lo, hi, a, b in pieces:
            for q in range(lo, hi + 1):
                p[q] = float(a + b * q)
    for q in range(o.max - 1, -1, -1):  # at least q: the cheapest of q..max
        p[q] = min(p[q], p[q + 1])
    return (p + [inf] * demand)[:demand + 1]


def _item_bound_rows(m: _Model, auction: Auction, bids: list[tuple[Entry, Bid]], xs: dict) -> None:
    """(c) Per item: what all suppliers charge for it under their local rules is at least the cheapest
    cover of its demand at those prices, computed exactly by dynamic programming over the suppliers
    (min-plus convolution of their at-least price arrays). Valid for every award: each supplier's
    local terms are at least its local price for its quantity (row (a), or base price times quantity
    where it has no local rule), and together the quantities cover the demand. The LP relaxation of
    the pieces mixes them across suppliers below that; on the pilot's 30 x 50 instances this row
    lifts the LP bound by about 8 %."""
    import numpy as np
    for item in auction.items:
        if item.quantity > ITEM_BOUND_MAX_DEMAND:
            continue
        terms: dict[int, float] = {}
        acc = np.full(item.quantity + 1, math.inf)
        acc[0] = 0.0
        for entry, bid in bids:
            if item.id not in xs[entry.bidder]:
                continue
            arr = _at_least_prices(bid, item.id, item.quantity)
            if arr is None:
                break
            key = (id(bid), item.id)
            if key in m.item_cost:
                for v, c in m.item_cost[key].items():
                    _add(terms, v, c)
            else:
                _add(terms, xs[entry.bidder][item.id], float(bid.offer(item.id).price))
            g = np.array(arr)
            n = len(acc)
            idx = np.arange(n)[:, None] - np.arange(n)[None, :]
            acc = np.where(idx >= 0, acc[np.clip(idx, 0, n - 1)] + g[None, :], math.inf).min(axis=1)
        else:
            if terms and acc[-1] < math.inf:
                m.row(terms, lo=float(acc[-1]) - 0.5)          # half a cent of slack, as row (a)


def _scenario_rows(m: _Model, scenario, bids: dict[str, Bid], xs, ys) -> None:
    """Side constraints of thesis §4.2: (9) quantity per supplier, (10) per supplier and item,
    (11) spend per supplier (lump sums not counted), (12, 13) number of winners."""
    for bidder, lim in scenario.suppliers.items():
        bid, x, y = bids[bidder], xs[bidder], ys[bidder]
        if lim.min_quantity is not None or lim.max_quantity is not None:
            m.row({v: 1.0 for v in x.values()}, lo=lim.min_quantity, hi=lim.max_quantity)
        for item, (lo, hi) in lim.items.items():
            m.row({x[item]: 1.0}, lo=lo, hi=hi)
        if lim.min_spend is not None or lim.max_spend is not None:
            terms = {x[i]: float(o.price) for i, o in bid.offers}
            for r in bid.rules:
                if r.effect.per_unit_kind:
                    sign = -1.0 if r.effect.kind in PER_UNIT_DISCOUNTS else 1.0
                    _add(terms, y[r.id], sign * r.effect.per_unit)
            m.row(terms, lo=lim.min_spend, hi=lim.max_spend)
    if scenario.max_winners is not None:
        wins = []
        for bidder, x in xs.items():
            a = m.var(0, 1)
            big = sum(o.max for _, o in bids[bidder].offers)
            m.row(_add({v: 1.0 for v in x.values()}, a, -float(big)), hi=0)     # any quantity -> a = 1
            wins.append(a)
        m.row({a: 1.0 for a in wins}, hi=scenario.max_winners)


def _run_highs(m: _Model, time_limit: float | None, start: list[float] | None = None,
               settings: dict | None = None, presolve: bool = True):
    """settings, for measurements only: {"mipGap": relative gap, "threads": n, "trace": [seconds, ...]}; and for
    a second run of the same model another way: {"presolve": "off", "seed": n}. {"feasibilityTolerance": x} for
    models with continuous variables (exchange with places), where 1e-9 is at the noise of the solver's own
    arithmetic and made it call clearings optimal that were not (agents/README.md, trial 34).
    With a gap above 0 a solution within the gap is "gap-limit", never "optimal", so check_award refuses it;
    the trace's bounds are then HiGHS's, which may stand above the optimum by up to that gap.
    trace records the best solution and bound as they stood at each of the given times.
    presolve=False for models whose quantities are all fixed: HiGHS 1.16's presolve then called a
    price 2 % too high optimal on a tight model (P10, s19 with 59 units of i33); without it, correct."""
    settings = settings or {}
    h, highspy = _highs()
    if time_limit is not None:
        h.setOptionValue("time_limit", float(time_limit))
    rel_gap = float(settings.get("mipGap", 0.0))
    threads = int(settings.get("threads", SOLVER_THREADS))
    if "presolve" in settings:
        h.setOptionValue("presolve", str(settings["presolve"]))
    for name, value in (("output_flag", False), ("threads", threads), ("random_seed", int(settings.get("seed", SOLVER_SEED))),
                        ("mip_rel_gap", rel_gap), ("mip_abs_gap", 0.0), ("mip_feasibility_tolerance", float(settings.get("feasibilityTolerance", 1e-9)))):
        h.setOptionValue(name, value)
    if not presolve:
        h.setOptionValue("presolve", "off")
    trace: list = []
    marks = sorted(settings.get("trace", ()))
    if marks:
        last = {"primal": None, "dual": None}

        def sample(e):
            d = e.data_out
            while marks and d.running_time >= marks[0]:
                trace.append({"seconds": marks.pop(0), **last})
            p = d.mip_primal_bound
            last["primal"] = p if abs(p) < 1e30 else None
            last["dual"] = d.mip_dual_bound if abs(d.mip_dual_bound) < 1e30 else None
        h.cbMipInterrupt.subscribe(sample)
    for j in range(len(m.lb)):
        h.addVar(m.lb[j], m.ub[j])
        if j not in getattr(m, "continuous", ()):
            h.changeColIntegrality(j, highspy.HighsVarType.kInteger)
        h.changeColCost(j, m.cost[j])
    for lo, hi, terms in m.rows:
        idx = list(terms)
        h.addRow(lo, hi, len(idx), idx, [terms[i] for i in idx])
    h.changeObjectiveSense(highspy.ObjSense.kMinimize)
    if start is not None:
        sol = highspy.HighsSolution()
        sol.col_value = list(start)
        sol.value_valid = True
        h.setSolution(sol)
    h.run()
    status = h.getModelStatus()
    hi = h.getInfo()
    info = {"mipGap": hi.mip_gap, "bound": hi.mip_dual_bound, "nodes": hi.mip_node_count}
    for t in marks:  # finished before these times: the final state
        trace.append({"seconds": t, "primal": hi.objective_function_value if hi.primal_solution_status == 2 else None,
                      "dual": hi.mip_dual_bound})
    if settings.get("trace"):
        info["trace"] = trace
    solver = {"name": "HiGHS", "version": h.version(), "threads": threads, "seed": SOLVER_SEED}
    if status == highspy.HighsModelStatus.kInfeasible:
        return "infeasible", None, info, solver
    if status == highspy.HighsModelStatus.kOptimal:
        if rel_gap > 0.0:
            # HiGHS 1.16 prunes by the relative gap and then reports the bound equal to the solution
            # (gap 0) even when a cheaper award exists (P9): only "within rel_gap" is proven
            info["bound"] = min(hi.mip_dual_bound, hi.objective_function_value * (1.0 - rel_gap))
            return "gap-limit", list(h.getSolution().col_value), info, solver
        return "optimal", list(h.getSolution().col_value), info, solver
    if status == highspy.HighsModelStatus.kTimeLimit and hi.primal_solution_status == 2:
        return "time-limit", list(h.getSolution().col_value), info, solver
    return "failed: " + h.modelStatusToString(status), None, info, solver


def _run_scip(m: _Model, time_limit: float | None):
    """The same model on SCIP (pyscipopt), for comparisons. One thread, fixed seed, zero gap."""
    import pyscipopt
    sm = pyscipopt.Model()
    sm.hideOutput()
    sm.setParam("randomization/randomseedshift", SOLVER_SEED)
    sm.setParam("limits/gap", 0.0)
    sm.setParam("limits/absgap", 0.0)
    sm.setParam("numerics/feastol", 1e-9)
    if time_limit is not None:
        sm.setParam("limits/time", float(time_limit))
    xs = [sm.addVar(lb=m.lb[j], ub=m.ub[j], vtype="I", obj=m.cost[j]) for j in range(len(m.lb))]
    for lo, hi, terms in m.rows:
        expr = pyscipopt.quicksum(c * xs[k] for k, c in terms.items())
        if lo != -math.inf and hi != math.inf:
            sm.addCons(expr >= lo)
            sm.addCons(expr <= hi)
        elif lo != -math.inf:
            sm.addCons(expr >= lo)
        elif hi != math.inf:
            sm.addCons(expr <= hi)
    sm.setMinimize()
    sm.optimize()
    st = sm.getStatus()
    info = {"mipGap": sm.getGap() if sm.getNSols() else None, "bound": sm.getDualbound(), "nodes": sm.getNNodes()}
    solver = {"name": "SCIP", "version": str(sm.version()), "threads": 1, "seed": SOLVER_SEED}
    if st == "infeasible":
        return "infeasible", None, info, solver
    if sm.getNSols() == 0:
        return "failed: " + st, None, info, solver
    best = sm.getBestSol()
    values = [sm.getSolVal(best, x) for x in xs]
    return ("optimal" if st == "optimal" else "time-limit"), values, info, solver


def solve(auction: Auction, bids: list[tuple[Entry, Bid]], round_hash: str, time_limit: float | None = None,
          scenario_data: dict | None = None, info: dict | None = None, backend: str = "highs",
          start_quantities: dict | None = None,
          side: tuple[tuple[dict[tuple[str, str], float], float], ...] = (),
          measured: dict | None = None, tight: bool = True, settings: dict | None = None,
          item_bounds: bool = False, fixed_quantities: dict | None = None,
          must_win: frozenset = frozenset(), exclude: frozenset = frozenset(), cutoff: float | None = None) -> dict:
    """settings: solver settings for measurements (_run_highs); an award never uses them.
    item_bounds: add row (c) of _item_bound_rows (with tight); off by default: on one of 72 small pilot
    rounds HiGHS 1.16's presolve then proved a bound 20 cents above a feasible award and called a
    worse one optimal (correct with presolve off), so awards do not use it; measurements may.
    fixed_quantities: {bidder: {item: quantity}}, every other quantity 0: only the rule indicators are
    chosen (the cheapest for these quantities); for allocations found outside the MIP (auction/benders.py).
    must_win / exclude: bidders that must get at least one unit / none (the tie rule, award);
    cutoff: only awards cheaper than this count, else status "infeasible".
    time_limit (seconds): stop early and return the best solution found, status \"time-limit\".
    scenario_data: side constraints (auction/scenario.py); the award then records them.
    backend: "highs" (the default, used for every award) or "scip" (for comparisons).
    start_quantities: {bidder: {item: quantity}}, a feasible allocation HiGHS starts from (the rule
    and condition indicators for it are found by a quick solve with these quantities fixed).

    side: further rows from code, each (coefficients, upper bound): the sum of
    coefficient[(bidder, item)] x quantity awarded must not exceed the bound. Coefficients describe the
    supply, not money (seconds per unit, -log of a success rate); they are not part of the payment and
    check_award does not see them: side_issues() checks them.

    measured: what the auctioneer measured (auction/admit.py). Requirements then count the worse of
    claim and measurement; the award records the measurements."""
    from .scenario import parse_scenario
    scenario = None
    if scenario_data is not None:
        scenario, issues = parse_scenario(scenario_data, {e.bidder: b for e, b in bids})
        if issues:
            raise ValueError("; ".join(i.render() for i in issues))
    counted = bids  # what the requirements count: the claims, or the worse of claim and measurement
    if measured is not None:
        from .admit import admitted, parse_measured
        issues = parse_measured(measured, auction, {e.bidder: b for e, b in bids})
        if issues:
            raise ValueError("; ".join(i.render() for i in issues))
        counted = admitted(auction, bids, measured)
    m = _Model()
    xs, cs, ys = {}, {}, {}
    for entry, bid in bids:
        xs[entry.bidder], cs[entry.bidder], ys[entry.bidder] = _build_bidder(m, bid, tight)
    if tight and item_bounds:
        _item_bound_rows(m, auction, bids, xs)
    if scenario is not None:
        _scenario_rows(m, scenario, {e.bidder: b for e, b in bids}, xs, ys)
    for item in auction.items:                                                      # demand (1)
        m.row({xs[b][item.id]: 1.0 for b in xs if item.id in xs[b]}, lo=item.quantity)
    for r in auction.requirements:                                                  # requirements of the announcement
        coefs, bound, largest = _requirement_row(r, counted)
        terms = {xs[b][i]: c for (b, i), c in coefs.items()}
        if r.miss_cost is not None:  # the buyer may take an award that misses it, at this cost
            terms[m.var(0, 1, r.miss_cost)] = -max(largest - bound, 0.0)
        if r.over is not None:       # or exceed it, at `amount` for every started `per` above the bound
            terms[m.var(0, math.ceil(max(largest - bound, 0.0) / r.over[0]), r.over[1])] = -float(r.over[0])
        m.row(terms, hi=bound)
    for entry, bid in bids:                                                         # capacities of the bidders
        for c in bid.capacity:
            m.row({xs[entry.bidder][i]: 1.0 for i in c.items}, hi=c.max)
    for coefs, bound in side:                                                       # further rows from code
        m.row({xs[b][i]: float(c) for (b, i), c in coefs.items() if b in xs and i in xs[b]}, hi=bound)

    for b in must_win:
        m.row({k: 1.0 for k in xs[b].values()}, lo=1)
    for b in exclude:
        for k in xs[b].values():
            m.ub[k] = 0.0
    if cutoff is not None:  # a row, not HiGHS' objective_bound: with that it called a dearer award optimal
        m.row({k: c for k, c in enumerate(m.cost) if c != 0.0}, hi=float(cutoff))
    if fixed_quantities is not None:
        for b, x in xs.items():
            for item, k in x.items():
                m.lb[k] = m.ub[k] = float(fixed_quantities.get(b, {}).get(item, 0))
    start = None
    if start_quantities is not None and backend == "highs":
        fixed = _Model()
        fixed.lb, fixed.ub, fixed.cost, fixed.rows = list(m.lb), list(m.ub), list(m.cost), m.rows
        for b, x in xs.items():
            for item, k in x.items():
                q = start_quantities.get(b, {}).get(item, 0)
                fixed.lb[k] = fixed.ub[k] = float(q)
        st, values, _, _ = _run_highs(fixed, 30.0, presolve=False)
        start = values if st in ("optimal", "time-limit") else None
        if info is not None:
            info["start"] = st
    if backend == "scip":
        status, v, sinfo, solver = _run_scip(m, time_limit)
    else:
        status, v, sinfo, solver = _run_highs(m, time_limit, start, settings, presolve=fixed_quantities is None)
    if info is not None:  # for measurements; not part of the award
        info.update(sinfo)
    result = {"auction": auction.id, "round": round_hash, "status": "", "total": 0, "winners": [], "solver": solver}
    if scenario_data is not None:
        result["scenario"] = scenario_data
    if measured is not None:
        result["measured"] = measured
    if v is None:
        result["status"] = status
        return result

    winners = []
    for entry, bid in bids:
        q = {i: int(round(v[k])) for i, k in xs[entry.bidder].items() if round(v[k]) > 0}
        if not q:
            continue
        fired = sorted(rid for rid, k in cs[entry.bidder].items() if round(v[k]) == 1)
        winners.append({"bidder": entry.bidder, "hash": entry.hash, "quantities": q, "rules": fired,
                        "payment": payment(bid, q, set(fired))})
    result["status"] = status
    result["winners"] = sorted(winners, key=lambda w: w["bidder"])
    result["total"] = sum(w["payment"] for w in winners)
    if any(r.miss_cost is not None for r in auction.requirements):
        waivable = {r.id for r in auction.requirements if r.miss_cost is not None}
        result["missed"] = sorted(rid for rid, _ in missed_requirements(auction, counted, winners) if rid in waivable)
    if any(r.over is not None for r in auction.requirements):
        result["over"] = exceedance(auction, counted, winners)
    return result


AWARD_SECONDS = 600.0  # the time budget of `award` (Benders, else the MIP); P11: the MIP after Benders found nothing cheaper


def award(auction: Auction, bids: list[tuple[Entry, Bid]], round_hash: str, measured: dict | None = None,
          info: dict | None = None, order: list[str] | None = None) -> dict:
    """The award of the `solve` command, found within AWARD_SECONDS. Where Benders applies
    (auction/benders.py: item-local rules plus a charge per supplier, no requirements, no
    measurements) Benders, else the MIP. Optimal only if proven, for Benders also confirmed by
    benders.verify_master. Not proven within the budget: the best award found, with status
    "time-limit" and "bound", a lower bound on the optimal total (for Benders confirmed by
    benders.confirm_bound), so that the award states how far above the optimum it can be at most
    (pilot P11). Either way the award passes check_award before it is written.
    order: the order of submission of a sealed round (earliest first); ties between equally cheap
    awards are then broken by it (_break_ties) if the award is optimal, and recorded under "ties".
    info: {"benders": its status or why it does not apply, "bendersSeconds", "tieChecks"}."""
    import time
    from . import benders
    master = None
    why = benders.applicable(auction, bids) if measured is None else "measurements"
    if why is None:
        binfo: dict = {}
        t0 = time.perf_counter()
        got = benders.solve(auction, bids, round_hash, time_limit=AWARD_SECONDS, info=binfo, verify=True)
        if info is not None:
            info.update({"benders": got["status"], "bendersSeconds": round(time.perf_counter() - t0, 2)})
        master = binfo.get("master")
        if got["status"] in ("time-limit", "unverified") and got["winners"]:
            lb = binfo.get("bound", 0.0)
            bound, names = benders.confirm_bound(master, lb if lb > -1e30 else 0.0)
            got["status"] = "time-limit"
            got["bound"] = _bound(bound, got["total"])
            got["solver"] = dict({k: v for k, v in got["solver"].items() if k != "verified"}, boundBy=names)
    else:
        if info is not None:
            info["benders"] = f"not applicable: {why}"
        minfo: dict = {}
        got = solve(auction, bids, round_hash, measured=measured, time_limit=AWARD_SECONDS, info=minfo)
        if got["status"] == "time-limit" and got["winners"]:
            got["bound"] = _bound(minfo.get("bound", 0.0), got["total"])
    if order is None or got["status"] != "optimal":
        return got
    return _break_ties(auction, bids, round_hash, got, order, measured, why is None, master, info)


def _bound(value: float, total: int) -> int:
    """A solver's lower bound as an integer amount: prices are integers, so the optimum is at least
    the bound rounded down (with a small tolerance); never above the total, never below 0."""
    import math
    if not math.isfinite(value):
        return 0
    return max(0, min(total, math.floor(value + 1e-6)))


def _break_ties(auction, bids, round_hash, base: dict, order: list[str], measured, use_benders: bool,
                master: dict | None, info: dict | None) -> dict:
    """The tie rule of a sealed round: among the awards of the optimal total T, the earliest bidder
    (order of submission) wins if any of them lets it win; given that, the second; and so on.
    "Wins" means at least one unit. Bidders are decided in order: one that wins in the current
    award stays a winner; for one that does not, an award of total T is sought in which it and every
    winner decided so far win, without those decided not to (Benders with these suppliers fixed,
    where it applies; its master's bound rules out most bidders at once; else the MIP with the row
    total <= T). Found: it becomes the current award. The final award's winners are exactly the
    bidders decided as winners. Which quantities they get among equally cheap awards is still up to
    the solver."""
    from . import benders
    T = base["total"]
    cur, inn, out, checks = base, [], [], []
    col = {e.bidder: k for k, (e, _) in enumerate(bids)}

    def winners(a: dict) -> set[str]:
        return {w["bidder"] for w in a["winners"]}

    for b in order:
        if b in winners(cur):
            inn.append(b)
            continue
        need, found = frozenset(inn) | {b}, None
        how = "mip"
        if use_benders and master is not None and \
                benders.master_bound(master, {col[x] for x in need}, {col[x] for x in out}) > T + 0.5:
            how = "master bound"
        else:
            if use_benders:
                binfo: dict = {}
                r = benders.solve(auction, bids, round_hash, time_limit=AWARD_SECONDS, verify=True, info=binfo,
                                  fixed_in=need, fixed_out=frozenset(out), rows=master["rows"] if master else None)
                if r["status"] == "infeasible" or (r["status"] == "optimal" and r["total"] > T):
                    how = "benders"
                elif r["status"] == "optimal" and r["total"] == T and need <= winners(r):
                    how, found = "benders", r
                elif r["status"] == "optimal" and r["total"] == T:
                    # in the set but delivering nothing: possible only without a charge. Add every allowed
                    # supplier without one (cannot raise the total) and ask the items for a cover in which
                    # all of `need` deliver. If no allowed supplier has a charge, the items are independent
                    # and the answer is exact either way; otherwise only a found cover decides.
                    allowed = {e.bidder for e, _ in bids} - set(out)
                    free = {x for x in allowed if benders._charge(dict((e.bidder, bb) for e, bb in bids)[x]) == 0}
                    q = benders.forced_cover(auction, bids, set(binfo["set"]) | free, set(need), T)
                    if q is not None:
                        a = solve(auction, bids, round_hash, fixed_quantities=q)
                        if a["status"] == "optimal" and a["total"] == T and need <= winners(a):
                            how, found = "items", a
                    elif free == allowed and benders.forced_cover(auction, bids, allowed, set(need), T, budget=10**9) is None:
                        how = "items"
            if how == "mip":
                r = solve(auction, bids, round_hash, measured=measured, must_win=need, exclude=frozenset(out),
                          cutoff=T + 0.5)
                if r["status"] == "optimal" and r["total"] == T:
                    found = r
                elif r["status"] != "infeasible":
                    raise RuntimeError(f"tie rule: no decision for {b} ({r['status']})")
        checks.append({"bidder": b, "wins": found is not None, "by": how})
        if found is not None:
            cur = found
            inn.append(b)
        else:
            out.append(b)
    if info is not None:
        info["tieChecks"] = checks
    return dict(cur, ties={"rule": "earliest submission", "order": list(order)})


def _requirement_row(r, bids: list[tuple[Entry, Bid]]) -> tuple[dict[tuple[str, str], float], float, float]:
    """One requirement as a row over quantities: coefficients, bound, and the largest value the row can take.
    A product of rates becomes a sum of logarithms; the tolerance on its bound is for the floating-point
    solver only, check_award decides exactly."""
    import math

    offers = [(e.bidder, i, o) for e, bid in bids for i, o in bid.offers if i in r.items]
    if r.combine == "sum":
        coefs, bound = {(b, i): float(counted_value(r, o)) for b, i, o in offers}, float(r.bound)
    else:
        coefs = {(b, i): -math.log(o.attribute(r.attribute) / PPM) for b, i, o in offers}
        bound = -math.log(r.bound / PPM) + 1e-9
    return coefs, bound, sum(coefs[(b, i)] * o.max for b, i, o in offers)


def counted_value(r, offer) -> int:
    """What one unit of an offer counts in a sum requirement: its attribute, or with `repeat` the attribute
    x PPM / rate rounded up (exact, in integers): the average when the unit is repeated until accepted."""
    value = offer.attribute(r.attribute)
    if r.repeat is None:
        return value
    return -((-value * PPM) // offer.attribute(r.repeat))


def missed_requirements(auction: Auction, bids: list[tuple[Entry, Bid]], winners: list[dict]) -> list[tuple[str, str]]:
    """Independent of the solver and in exact arithmetic: the requirements the award does not meet, with the reason."""
    from fractions import Fraction

    by = {e.bidder: bid for e, bid in bids}
    out = []
    for r in auction.requirements:
        offs = [(by[w["bidder"]].offer(i), q) for w in winners for i, q in w["quantities"].items() if i in r.items]
        got = [(counted_value(r, o) if r.combine == "sum" else o.attribute(r.attribute), q) for o, q in offs]
        if r.combine == "sum":
            value = sum(a * q for a, q in got)
            if value > r.bound:
                out.append((r.id, f"{r.attribute} adds up to {value}, at most {r.bound} allowed"))
        else:
            value = Fraction(1)
            for a, q in got:
                value *= Fraction(a, PPM) ** q
            if value < Fraction(r.bound, PPM):
                out.append((r.id, f"{r.attribute} multiplies to {float(value):.6f}, at least {r.bound / PPM} required"))
    return out


def exceedance(auction: Auction, bids: list[tuple[Entry, Bid]], winners: list[dict]) -> dict[str, int]:
    """Exact: for every requirement with an overCost that the award exceeds, the started steps of `per` above the bound."""
    by = {e.bidder: bid for e, bid in bids}
    out = {}
    for r in auction.requirements:
        if r.over is None:
            continue
        value = sum(counted_value(r, by[w["bidder"]].offer(i)) * q for w in winners for i, q in w["quantities"].items() if i in r.items)
        if value > r.bound:
            out[r.id] = -((r.bound - value) // r.over[0])  # ceiling of (value - bound) / per
    return out


def over_cost(auction: Auction, over: dict[str, int]) -> int:
    return sum(r.over[1] * over.get(r.id, 0) for r in auction.requirements if r.over is not None)


def miss_cost(auction: Auction, missed: list[str]) -> int:
    return sum(r.miss_cost for r in auction.requirements if r.id in missed and r.miss_cost is not None)


def requirement_issues(auction: Auction, bids: list[tuple[Entry, Bid]], award: dict, path: str) -> list[Issue]:
    """Every requirement holds, or it has a missCost and the award lists it under `missed`; capacities hold."""
    issues = []
    waivable = {r.id for r in auction.requirements if r.miss_cost is not None}
    missed = missed_requirements(auction, bids, award["winners"])
    paid = {r.id for r in auction.requirements if r.over is not None}
    if paid and award.get("over") != exceedance(auction, bids, award["winners"]):
        issues.append(Issue("InvalidAward", path, f"over is {award.get('over')}, the award exceeds by {exceedance(auction, bids, award['winners'])}"))
    if not paid and "over" in award:
        issues.append(Issue("InvalidAward", path, "over is only part of an award when a requirement has an overCost"))
    for rid, why in missed:
        if rid not in waivable and rid not in paid:
            issues.append(Issue("RequirementNotMet", path, f"{rid}: {why}"))
    if waivable and award.get("missed") != sorted(rid for rid, _ in missed if rid in waivable):
        issues.append(Issue("InvalidAward", path, f"missed is {award.get('missed')}, the award misses {sorted(rid for rid, _ in missed if rid in waivable)}"))
    if not waivable and "missed" in award:
        issues.append(Issue("InvalidAward", path, "missed is only part of an award when a requirement has a missCost"))
    by = {e.bidder: bid for e, bid in bids}
    for w in award["winners"]:
        for c in by[w["bidder"]].capacity:
            used = sum(q for i, q in w["quantities"].items() if i in c.items)
            if used > c.max:
                issues.append(Issue("CapacityExceeded", path, f"{w['bidder']}, {c.id}: {used} awarded, at most {c.max} offered"))
    return issues


def side_value(award: dict, coefs: dict[tuple[str, str], float]) -> float:
    """Left-hand side of a side constraint for an award, computed from the award alone."""
    return sum(coefs.get((w["bidder"], i), 0.0) * q for w in award["winners"] for i, q in w["quantities"].items())


def side_issues(award: dict, side, tolerance: float = 1e-6) -> list[Issue]:
    """Independent of the solver: every side constraint holds for the award."""
    return [Issue("SideConstraintViolated", f"side[{k}]", f"{side_value(award, coefs)} exceeds {bound}")
            for k, (coefs, bound) in enumerate(side) if side_value(award, coefs) > bound + tolerance]


# ---------------------------------------------------------------- check


def check_award(auction: Auction, bids: list[tuple[Entry, Bid]], round_hash: str, award: object, path: str) -> list[Issue]:
    """Independent of the solver: quantities within each offer, every applied rule's conditions hold,
    every markup that applies is applied, exclusive rules respected, payments recomputed exactly,
    demand covered."""
    issues: list[Issue] = []
    keys = {"auction", "round", "status", "total", "winners", "solver"}
    if not isinstance(award, dict) or set(award) - {"scenario", "missed", "measured", "over", "ties", "bound"} != keys:
        return [Issue("InvalidAward", path, f"expected exactly the fields {sorted(keys)} (and scenario, missed, measured, over, ties, bound)")]
    if ("bound" in award) != (award["status"] == "time-limit"):
        return [Issue("InvalidAward", f"{path}:$.bound", "an award that is not proven optimal (status time-limit) states its bound, and only it")]
    if "bound" in award:  # the best award found within the time budget: the optimum is at least bound
        b = award["bound"]
        if not isinstance(b, int) or isinstance(b, bool) or not isinstance(award["total"], int) or not 0 <= b <= award["total"]:
            return [Issue("InvalidAward", f"{path}:$.bound", "expected an integer amount between 0 and the total")]
        if "ties" in award:
            return [Issue("InvalidAward", f"{path}:$.ties", "the tie rule applies only to an award proven optimal")]
        if not award["winners"]:
            return [Issue("NotSolved", path, "no award was found within the time budget")]
    if "ties" in award:  # the tie rule of a sealed round: its order lists every bidder once
        t = award["ties"]
        if not isinstance(t, dict) or set(t) != {"rule", "order"} or t["rule"] != "earliest submission" \
                or not isinstance(t["order"], list) or sorted(t["order"]) != sorted(e.bidder for e, _ in bids):
            return [Issue("InvalidAward", f"{path}:$.ties", "expected {rule: earliest submission, order: every bidder once}")]
    counted = bids
    if "measured" in award:  # requirements count the worse of claim and measurement (auction/admit.py)
        from .admit import admitted, parse_measured
        m_issues = parse_measured(award["measured"], auction, {e.bidder: b for e, b in bids})
        if m_issues:
            return [Issue(i.code, f"{path}:measured{i.path[1:]}", i.message) for i in m_issues]
        counted = admitted(auction, bids, award["measured"])
    scenario = None
    if "scenario" in award:
        from .scenario import parse_scenario
        scenario, s_issues = parse_scenario(award["scenario"], {e.bidder: b for e, b in bids})
        if s_issues:
            return [Issue(i.code, f"{path}:scenario{i.path[1:]}", i.message) for i in s_issues]
    if award["auction"] != auction.id or award["round"] != round_hash:
        issues.append(Issue("AwardMismatch", path, "award is for another auction or another set of bids"))
    if award["status"] == "infeasible":
        if award["winners"] or award["total"] != 0:
            issues.append(Issue("InvalidAward", path, "an infeasible round has no winners"))
        return issues
    if award["status"] not in ("optimal", "time-limit"):
        return issues + [Issue("NotSolved", path, f"status {award['status']!r}")]

    by_bidder = {e.bidder: (e, b) for e, b in bids}
    covered = {item.id: 0 for item in auction.items}
    total, seen = 0, set()
    for n, w in enumerate(award["winners"]):
        p = f"{path}:$.winners[{n}]"
        if not isinstance(w, dict) or set(w) != {"bidder", "hash", "quantities", "rules", "payment"}:
            issues.append(Issue("InvalidAward", p, "expected {bidder, hash, quantities, rules, payment}"))
            continue
        if w["bidder"] not in by_bidder or w["bidder"] in seen:
            issues.append(Issue("UnknownWinner", p, f"{w['bidder']!r} has no bid in this round or appears twice"))
            continue
        seen.add(w["bidder"])
        entry, bid = by_bidder[w["bidder"]]
        if w["hash"] != entry.hash:
            issues.append(Issue("AwardMismatch", p, "hash differs from the submitted bid"))
        x = w["quantities"]
        bad_q = [i for i, q in x.items() if bid.offer(i) is None or not isinstance(q, int) or isinstance(q, bool)
                 or not 1 <= q <= bid.offer(i).max]
        if bad_q or not x:
            issues.append(Issue("OverOffer", p, f"quantities {sorted(bad_q) or '{}'} are not within the offer"))
            continue
        fired = set(w["rules"])
        for problem in consistency_issues(bid, x, fired):
            issues.append(Issue("RuleViolated", p, problem))
        expected = payment(bid, x, fired)
        if w["payment"] != expected:
            issues.append(Issue("WrongTotal", p, f"payment {w['payment']} but the bid gives {expected} for these quantities and rules"))
        total += w["payment"]
        for i, q in x.items():
            covered[i] += q
    if award["total"] != total:
        issues.append(Issue("WrongTotal", path, f"total {award['total']} but the winners add up to {total}"))
    for item in auction.items:
        if covered[item.id] < item.quantity:
            issues.append(Issue("NotCovered", path, f"{item.id}: {covered[item.id]} of {item.quantity} {item.unit} covered"))
    if not issues:
        issues += requirement_issues(auction, counted, award, path)
    if scenario is not None:
        from .scenario import scenario_issues
        issues += scenario_issues(scenario, {e.bidder: b for e, b in bids}, award, path)
    return issues


def ask_price(auction: Auction, bids: list[tuple[Entry, Bid]], round_hash: str, bidder: str, want: dict) -> dict:
    """Price feedback (thesis §4.2.1): the lump-sum discount `bidder` would have needed for the
    buyer to award it exactly `want`: the cheapest total with `want` fixed, minus the cheapest
    total without. 0 if that award is already optimal."""
    from .scenario import fixing
    by = {e.bidder: b for e, b in bids}
    if bidder not in by:
        raise ValueError(f"{bidder!r} has no bid in this round")
    base = solve(auction, bids, round_hash)
    fixed = solve(auction, bids, round_hash, scenario_data=fixing(by[bidder], want))
    out = {"bidder": bidder, "want": {i: q for i, q in want.items() if q}, "baseTotal": base["total"],
           "status": fixed["status"]}
    if base["status"] != "optimal" or fixed["status"] != "optimal":
        return out
    mine = next((w for w in fixed["winners"] if w["bidder"] == bidder), None)
    out.update({"totalWithWant": fixed["total"], "ask": fixed["total"] - base["total"],
                "theirPayment": mine["payment"] if mine else 0})
    return out


def round_hash(round_data: object) -> str:
    return bid_hash(round_data)
