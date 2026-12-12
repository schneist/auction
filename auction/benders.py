"""Benders decomposition over the choice of suppliers, for rounds whose cost separates into a charge
per supplier and a price per item and supplier (measurements; awards use winner.solve).

Applies when every rule of every bid is either local to one item (winner.item_segments covers it: a
MinQuantity condition on that item, the effect on that item or a lump sum, in no exclusive group) or
a supplier charge: a lump-sum markup with one condition "at least 1 unit" over every item the bid
offers. No capacities, requirements, scenarios or side rows. The pilot's variant B is of this kind.

Then the cost of an award is sum_s A_s [s delivers] + sum_i sum_s p_is(x_is), and for a set S of
suppliers allowed to deliver, item i costs at least f_i(S), the cheapest cover of its demand by S,
which dynamic programming computes exactly (min-plus convolution of the suppliers' at-least prices).

Master (HiGHS): min sum_s A_s c_s + sum_i eta_i, c binary, eta_i >= f_i(all). For a set S it proposes,
each item gets the cut
    eta_i >= f_i(S) - sum_{s not in S} d_is c_s,
    d_is = min(f_i(S) - f_i(all), max_q (lam q - p~_is(q))),
where lam is the smallest slope with F_S(w) >= f_i(S) - lam (W - w) for every w (F_S the cover cost
table of S). It is valid for every set U: suppliers in U \\ S deliver q_s, S covers the rest, so
f_i(U) >= f_i(S) - lam sum q_s + sum p~_is(q_s) >= f_i(S) - sum d_is; suppliers missing from U only
raise f_i (more suppliers never cost more); and a capped d_is drops the cut to f_i(all) or below.
If S cannot cover an item: sum_{s not in S} c_s >= 1.

Each master solution S and, while time allows, its neighbours (one supplier more or less) are
evaluated exactly; their value is an upper bound, cuts violated by the master solution are added.
The master's bound is a lower bound of the round. Stop when they meet (status optimal), the set gap
is reached (gap-limit), or the time limit (time-limit). The award for the best set is priced by
winner.solve with the quantities fixed, so its total is the bids' exact payment.
"""
from __future__ import annotations

import math
import time

import numpy as np

from .model import Auction, Bid
from . import winner

INF = math.inf


def _charge(bid: Bid) -> int | None:
    """The supplier charge of a bid (0 if none), None if a rule is neither local nor a charge."""
    offered = {i for i, _ in bid.offers}
    local = {r.id for i in offered for r in winner._local_rules(bid, i)}
    total = 0
    for r in bid.rules:
        if r.id in local:
            continue
        k = r.conditions[0] if len(r.conditions) == 1 else None
        if (r.effect.kind == "LumpSumMarkup" and k is not None and k.kind == "MinQuantity" and k.at_least == 1
                and offered <= set(k.items) and not any(r.id in g for g in bid.exclusive)):
            total += r.effect.amount
            continue
        return None
    return total


def applicable(auction: Auction, bids: list[tuple[winner.Entry, Bid]]) -> str | None:
    """None if the decomposition applies, else the reason."""
    if auction.requirements:
        return "the announcement has requirements"
    for e, b in bids:
        if b.capacity:
            return f"{e.bidder} states capacities"
        if _charge(b) is None:
            return f"{e.bidder} has a rule that is neither local to one item nor a supplier charge"
        for i, o in b.offers:
            if o.max > winner.LOCAL_MAX_QUANTITY:
                return f"{e.bidder} offers more than {winner.LOCAL_MAX_QUANTITY} of {i}"
    if any(it.quantity > winner.ITEM_BOUND_MAX_DEMAND for it in auction.items):
        return f"a demand above {winner.ITEM_BOUND_MAX_DEMAND}"
    return None


def _prices(bid: Bid, item: str, demand: int) -> tuple[np.ndarray, np.ndarray]:
    """(c, arg) for q = 0..demand: c[q] the cheapest local price for at least q units, arg[q] that
    quantity (inf / -1 where the offer cannot reach q)."""
    o = bid.offer(item)
    c = np.full(demand + 1, INF)
    arg = np.full(demand + 1, -1)
    c[0], arg[0] = 0.0, 0
    if o is None or o.max == 0:
        return c, arg
    pieces = winner.item_segments(bid, item)
    p = np.zeros(o.max + 1)
    if pieces is None:
        p[:] = o.price * np.arange(o.max + 1)
    else:
        for lo, hi, a, b in pieces:
            q = np.arange(lo, hi + 1)
            p[q] = a + b * q
    best, at = INF, -1
    full = np.full(o.max + 1, INF)
    fa = np.full(o.max + 1, -1)
    for q in range(o.max, -1, -1):
        if p[q] <= best:
            best, at = p[q], q
        full[q], fa[q] = best, at
    n = min(o.max, demand) + 1
    c[:n], arg[:n] = full[:n], fa[:n]
    return c, arg


def _conv(f: np.ndarray, g: np.ndarray) -> np.ndarray:
    n = len(f)
    idx = np.arange(n)[:, None] - np.arange(n)[None, :]
    return np.where(idx >= 0, f[np.clip(idx, 0, n - 1)] + g[None, :], INF).min(axis=1)


def solve(auction: Auction, bids: list[tuple[winner.Entry, Bid]], round_hash: str, time_limit: float = 60.0,
          info: dict | None = None, settings: dict | None = None, start: set[str] | None = None,
          verify: bool = False, fixed_in: frozenset = frozenset(), fixed_out: frozenset = frozenset(),
          rows: list | None = None) -> dict:
    """An award as winner.solve returns it. settings: {"mipGap", "trace"} as for winner.solve;
    start: a set of suppliers to evaluate first (e.g. those of the greedy start).
    verify: before calling the award optimal, solve the final master again (verify_master); if that
    does not confirm the bound, the status is "unverified". info then also holds "verified" and
    "quantities" (the allocation, for a start of the MIP).
    fixed_in / fixed_out: suppliers that must be / must not be in the set (the tie rule, winner.award);
    a supplier in the set may still deliver nothing. rows: cuts of an earlier run on the same round
    (info["master"]["rows"]), valid here too. info["master"]: the final master."""
    why = applicable(auction, bids)
    if why is not None:
        raise ValueError(f"Benders does not apply: {why}")
    settings = settings or {}
    rel_gap = float(settings.get("mipGap", 0.0))
    marks = sorted(settings.get("trace", ()))
    trace: list = []
    t0 = time.perf_counter()
    names = [e.bidder for e, _ in bids]
    by = {e.bidder: b for e, b in bids}
    charge = {s: float(_charge(by[s])) for s in names}
    items = [it.id for it in auction.items]
    demand = {it.id: it.quantity for it in auction.items}
    price, arg = {}, {}
    for s in names:
        for i in items:
            price[(s, i)], arg[(s, i)] = _prices(by[s], i, demand[i])

    def table(i: str, S) -> np.ndarray:
        acc = np.full(demand[i] + 1, INF)
        acc[0] = 0.0
        for s in names:
            if s in S:
                acc = _conv(acc, price[(s, i)])
        return acc

    f_all = {i: float(table(i, names)[-1]) for i in items}
    if any(v == INF for v in f_all.values()):
        return winner.solve(auction, bids, round_hash, info=info)  # no cover at all: the MIP says so

    h, hs = winner._highs()
    for name, value in (("output_flag", False), ("threads", 1), ("random_seed", winner.SOLVER_SEED),
                        ("mip_abs_gap", 0.0), ("mip_feasibility_tolerance", 1e-9)):
        h.setOptionValue(name, value)
    n = len(names)
    col = {s: k for k, s in enumerate(names)}
    eta = {i: n + j for j, i in enumerate(items)}
    for s in names:
        h.addVar(0, 1)
        h.changeColIntegrality(col[s], hs.HighsVarType.kInteger)
        h.changeColCost(col[s], charge[s])
    for i in items:
        h.addVar(f_all[i], INF)
        h.changeColCost(eta[i], 1.0)
    master = {"cost": [charge[s] for s in names] + [1.0] * len(items),
              "lb": [0.0] * n + [f_all[i] for i in items], "ub": [1.0] * n + [INF] * len(items),
              "integer": n, "rows": []}  # the master as built, for verify_master
    for s in names:
        if s in fixed_in or s in fixed_out:
            v = 1.0 if s in fixed_in else 0.0
            h.changeColBounds(col[s], v, v)
            master["lb"][col[s]] = master["ub"][col[s]] = v
    for lo, terms in rows or ():
        h.addRow(lo, INF, len(terms), list(terms), list(terms.values()))
        master["rows"].append((lo, dict(terms)))

    state = {"ub": INF, "best": None, "lb": -INF, "cuts": 0, "sets": 0}

    def mark() -> None:
        now = time.perf_counter() - t0
        while marks and now >= marks[0]:
            trace.append({"seconds": marks.pop(0), "primal": None if state["ub"] == INF else state["ub"],
                          "dual": None if state["lb"] == -INF else state["lb"]})

    def evaluate(S: frozenset, at: list[float] | None) -> None:
        """Exact value of S (upper bound); cuts for S, only those violated by the master point `at`."""
        state["sets"] += 1
        total = sum(charge[s] for s in S)
        for i in items:
            F = table(i, S)
            f = float(F[-1])
            total += f
            if f == INF:
                terms = {col[s]: 1.0 for s in names if s not in S}
                if at is None or sum(at[k] for k in terms) < 1.0 - 1e-6:
                    h.addRow(1.0, INF, len(terms), list(terms), list(terms.values()))
                    master["rows"].append((1.0, dict(terms)))
                    state["cuts"] += 1
                continue
            W = demand[i]
            w = np.arange(W)
            lam = max(0.0, float(np.max((f - F[:W]) / (W - w)))) if W > 0 else 0.0
            q = np.arange(W + 1)
            terms = {eta[i]: 1.0}
            for s in names:
                if s not in S:
                    d = min(max(float(np.max(lam * q - price[(s, i)])), 0.0), f - f_all[i])
                    if d > 0:
                        terms[col[s]] = d
            if at is None or sum(at[k] * c for k, c in terms.items()) < f - 0.5:  # violated by a cent or more
                h.addRow(f, INF, len(terms), list(terms), list(terms.values()))
                master["rows"].append((f, dict(terms)))
                state["cuts"] += 1
        if total < state["ub"]:
            state["ub"], state["best"] = total, S
        mark()

    allowed = frozenset(names) - fixed_out
    if start:
        evaluate((frozenset(start) | fixed_in) & allowed, None)
    evaluate(allowed, None)
    seen: set[frozenset] = set()
    master_optimal = False
    exact = False  # the next master solve without the coarse gap
    while True:
        left = time_limit - (time.perf_counter() - t0)
        if left <= 0:
            break
        gap = (state["ub"] - state["lb"]) / state["ub"] if state["lb"] > -INF else 1.0
        used = 0.0 if exact or gap <= rel_gap else max(rel_gap, gap / 4)
        h.setOptionValue("mip_rel_gap", used)
        exact = False
        h.setOptionValue("time_limit", max(0.1, left))
        h.run()
        hi = h.getInfo()
        if h.getModelStatus() == hs.HighsModelStatus.kInfeasible:  # no set within fixed_in / fixed_out covers
            state["lb"] = INF
            break
        master_optimal = h.getModelStatus() == hs.HighsModelStatus.kOptimal and used == 0.0
        bound = hi.mip_dual_bound
        if used > 0.0 and hi.primal_solution_status == 2:
            # pruning by the relative gap, HiGHS reports a bound up to that gap above the master's optimum
            bound = min(bound, hi.objective_function_value * (1.0 - used))
        state["lb"] = max(state["lb"], bound)
        mark()
        if state["lb"] >= state["ub"] - 0.5 or (state["ub"] - state["lb"]) / state["ub"] <= rel_gap:
            break
        if hi.primal_solution_status != 2:
            continue
        v = list(h.getSolution().col_value)
        S = frozenset(s for s in names if v[col[s]] > 0.5)
        before = state["cuts"]
        evaluate(S, v)  # also for a set seen as a neighbour, whose cuts were added only where violated then
        if S in seen:
            if state["cuts"] == before:  # nothing new to cut: only a tighter master solve helps
                exact = True
            continue
        seen.add(S)
        for s in names:  # neighbours: one supplier more or less
            if time.perf_counter() - t0 >= time_limit:
                break
            if s in fixed_in or s in fixed_out:
                continue
            T = S - {s} if s in S else S | {s}
            if T and T not in seen:
                seen.add(T)
                evaluate(T, v)
    mark()
    for t in marks:
        trace.append({"seconds": t, "primal": state["ub"], "dual": state["lb"]})

    if info is not None:
        info["master"] = master
        info["set"] = sorted(state["best"]) if state["best"] is not None else None
    S = state["best"]
    if S is None:
        if state["lb"] == INF:
            return {"auction": auction.id, "round": round_hash, "status": "infeasible", "total": 0, "winners": [],
                    "solver": {"name": "Benders (HiGHS master)", "version": h.version(), "threads": 1,
                               "seed": winner.SOLVER_SEED}}
        raise RuntimeError("Benders found no set within the time limit")  # cannot happen: `allowed` is evaluated first
    quantities: dict[str, dict[str, int]] = {}
    for i in items:
        order = [s for s in names if s in S]
        accs = [np.full(demand[i] + 1, INF)]
        accs[0][0] = 0.0
        for s in order:
            accs.append(_conv(accs[-1], price[(s, i)]))
        w = demand[i]
        for k in range(len(order) - 1, -1, -1):
            s = order[k]
            qq = np.arange(w + 1)
            b = int(np.argmin(accs[k][w - qq] + price[(s, i)][qq]))
            if b > 0:
                quantities.setdefault(s, {})[i] = int(arg[(s, i)][b])
            w -= b
    award = winner.solve(auction, bids, round_hash, fixed_quantities=quantities, item_bounds=False)
    proven = state["lb"] >= award["total"] - 0.5
    if award["status"] == "optimal":
        award["status"] = "optimal" if proven else (
            "gap-limit" if (award["total"] - state["lb"]) / award["total"] <= rel_gap else "time-limit")
    verified: list[str] = []
    if verify and award["status"] == "optimal":
        verified, why = verify_master(master, award["total"])
        if why is not None:
            award["status"] = "unverified"
    award["solver"] = dict(award["solver"], name="Benders (HiGHS master)")
    if verified:
        award["solver"]["verified"] = verified
    if info is not None:
        lb = state["lb"]
        info.update({"mipGap": max(0.0, (award["total"] - lb) / award["total"]) if lb > -INF else 1.0,
                     "bound": lb, "nodes": None, "sets": state["sets"], "cuts": state["cuts"],
                     "masterOptimal": master_optimal, "quantities": quantities})
        if verify:
            info["verified"] = verified
        if settings.get("trace"):
            info["trace"] = trace
    return award


def master_bound(master: dict, ones: set[int] = frozenset(), zeros: set[int] = frozenset()) -> float:
    """Lower bound of the master with the supplier columns `ones` fixed at 1 and `zeros` at 0 (inf if
    no set is left), by HiGHS without presolve. Its cuts hold for every set, so this bounds every
    award whose suppliers include `ones` and exclude `zeros`."""
    import highspy
    h = highspy.Highs()
    for name, value in (("output_flag", False), ("threads", 1), ("random_seed", winner.SOLVER_SEED),
                        ("presolve", "off"), ("mip_rel_gap", 0.0), ("mip_abs_gap", 0.0),
                        ("mip_feasibility_tolerance", 1e-9)):
        h.setOptionValue(name, value)
    for j, c in enumerate(master["cost"]):
        lb, ub = master["lb"][j], master["ub"][j]
        if j in ones:
            lb = max(lb, 1.0)
        if j in zeros:
            ub = 0.0
        h.addVar(lb, ub)
        h.changeColCost(j, c)
        if j < master["integer"]:
            h.changeColIntegrality(j, highspy.HighsVarType.kInteger)
    for lo, terms in master["rows"]:
        h.addRow(lo, INF, len(terms), list(terms), list(terms.values()))
    h.run()
    st = h.getModelStatus()
    if st == highspy.HighsModelStatus.kInfeasible:
        return INF
    if st != highspy.HighsModelStatus.kOptimal:
        return -INF
    return h.getInfo().mip_dual_bound


def verify_master(master: dict, total: int) -> tuple[list[str], str | None]:
    """Solve the final master (every cut, gap 0) again, independently of the run that proved the
    bound: HiGHS without presolve (its presolve made three errors in the pilot, P9 and P10), and SCIP
    if pyscipopt is installed. Each must prove a bound of at least total − 0.5 (prices are integers).
    (names of the solvers that confirmed it, None) or (those, why not)."""
    import highspy
    ok: list[str] = []
    h = highspy.Highs()
    for name, value in (("output_flag", False), ("threads", 1), ("random_seed", winner.SOLVER_SEED),
                        ("presolve", "off"), ("mip_rel_gap", 0.0), ("mip_abs_gap", 0.0),
                        ("mip_feasibility_tolerance", 1e-9)):
        h.setOptionValue(name, value)
    for j, c in enumerate(master["cost"]):
        h.addVar(master["lb"][j], master["ub"][j])
        h.changeColCost(j, c)
        if j < master["integer"]:
            h.changeColIntegrality(j, highspy.HighsVarType.kInteger)
    for lo, terms in master["rows"]:
        h.addRow(lo, INF, len(terms), list(terms), list(terms.values()))
    h.run()
    if h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
        return ok, "HiGHS without presolve: " + h.modelStatusToString(h.getModelStatus())
    bound = h.getInfo().mip_dual_bound
    if bound < total - 0.5:
        return ok, f"HiGHS without presolve: bound {bound:.2f} below {total}"
    ok.append(f"HiGHS {h.version()} without presolve")
    try:
        import pyscipopt
    except ImportError:
        return ok, None
    sm = pyscipopt.Model()
    sm.hideOutput()
    sm.setParam("randomization/randomseedshift", winner.SOLVER_SEED)
    sm.setParam("limits/gap", 0.0)
    sm.setParam("limits/absgap", 0.0)
    xs = [sm.addVar(lb=master["lb"][j], ub=None if master["ub"][j] == INF else master["ub"][j],
                    vtype="B" if j < master["integer"] else "C", obj=c) for j, c in enumerate(master["cost"])]
    for lo, terms in master["rows"]:
        sm.addCons(pyscipopt.quicksum(c * xs[k] for k, c in terms.items()) >= lo)
    sm.setMinimize()
    sm.optimize()
    if sm.getStatus() != "optimal":
        return ok, "SCIP: " + sm.getStatus()
    if sm.getDualbound() < total - 0.5:
        return ok, f"SCIP: bound {sm.getDualbound():.2f} below {total}"
    ok.append(f"SCIP {sm.version()}")
    return ok, None


def confirm_bound(master: dict, lb: float, time_limit: float = 60.0) -> tuple[float, list[str]]:
    """A lower bound on the optimal total for an award that is not proven optimal: the final master
    (every cut) solved again by HiGHS without presolve and by SCIP if installed, each for at most
    time_limit seconds; their dual bounds are valid lower bounds of the master and so of the optimum.
    Returns the smallest of lb (the run's own bound) and theirs, and the names of the solvers that
    gave one. Taking the smallest keeps the published bound valid if one solver errs upwards."""
    import highspy
    bounds, names = [lb], []
    h = highspy.Highs()
    for name, value in (("output_flag", False), ("threads", 1), ("random_seed", winner.SOLVER_SEED),
                        ("presolve", "off"), ("mip_rel_gap", 0.0), ("mip_abs_gap", 0.0),
                        ("mip_feasibility_tolerance", 1e-9), ("time_limit", float(time_limit))):
        h.setOptionValue(name, value)
    for j, c in enumerate(master["cost"]):
        h.addVar(master["lb"][j], master["ub"][j])
        h.changeColCost(j, c)
        if j < master["integer"]:
            h.changeColIntegrality(j, highspy.HighsVarType.kInteger)
    for lo, terms in master["rows"]:
        h.addRow(lo, INF, len(terms), list(terms), list(terms.values()))
    h.run()
    db = h.getInfo().mip_dual_bound
    if abs(db) < 1e30:
        bounds.append(db)
        names.append(f"HiGHS {h.version()} without presolve")
    else:
        bounds.append(0.0)
    try:
        import pyscipopt
    except ImportError:
        return min(bounds), names
    sm = pyscipopt.Model()
    sm.hideOutput()
    sm.setParam("randomization/randomseedshift", winner.SOLVER_SEED)
    sm.setParam("limits/time", float(time_limit))
    xs = [sm.addVar(lb=master["lb"][j], ub=None if master["ub"][j] == INF else master["ub"][j],
                    vtype="B" if j < master["integer"] else "C", obj=c) for j, c in enumerate(master["cost"])]
    for lo, terms in master["rows"]:
        sm.addCons(pyscipopt.quicksum(c * xs[k] for k, c in terms.items()) >= lo)
    sm.setMinimize()
    sm.optimize()
    db = sm.getDualbound()
    if abs(db) < 1e30:
        bounds.append(db)
        names.append(f"SCIP {sm.version()}")
    else:
        bounds.append(0.0)
    return min(bounds), names


def forced_cover(auction: Auction, bids: list[tuple[winner.Entry, Bid]], S: set[str], need: set[str],
                 total: float, budget: int = 20_000) -> dict[str, dict[str, int]] | None:
    """Quantities over the suppliers S that cost exactly `total` (charges of S plus each item's
    cheapest cover) and give every supplier in `need` at least one unit, or None if there are none or
    the search took more than `budget` cover computations. Items are independent once S is fixed, so
    it is an assignment: each supplier of `need` to an item whose cheapest cover stays the same when
    it must deliver there (with the others assigned to that item). For the tie rule (winner._break_ties)."""
    by = {e.bidder: b for e, b in bids}
    names = [e.bidder for e, _ in bids if e.bidder in S]
    items = [it.id for it in auction.items]
    demand = {it.id: it.quantity for it in auction.items}
    price, arg = {}, {}
    for s_ in names:
        for i in items:
            price[(s_, i)], arg[(s_, i)] = _prices(by[s_], i, demand[i])

    def forced(s_: str, i: str, F) -> np.ndarray:
        p = price[(s_, i)]
        if s_ in F:
            p = p.copy()
            p[0] = INF
        return p

    memo: dict = {}

    def cover(i: str, F: frozenset) -> float:
        if (i, F) not in memo:
            if len(memo) >= budget:
                raise TimeoutError
            acc = np.full(demand[i] + 1, INF)
            acc[0] = 0.0
            for s_ in names:
                acc = _conv(acc, forced(s_, i, F))
            memo[(i, F)] = float(acc[-1])
        return memo[(i, F)]

    f = {i: cover(i, frozenset()) for i in items}
    charges = sum(float(_charge(by[s_])) for s_ in names)
    if charges + sum(f.values()) > total + 0.5:
        return None
    if not need <= set(names):
        return None
    todo = sorted(need)

    def assign(k: int, F: dict) -> dict | None:
        if k == len(todo):
            return F
        b = todo[k]
        for i in items:
            G = F[i] | {b}
            if cover(i, G) <= f[i] + 0.5:
                got = assign(k + 1, dict(F, **{i: G}))
                if got is not None:
                    return got
        return None

    try:
        F = assign(0, {i: frozenset() for i in items})
    except TimeoutError:
        return None
    if F is None:
        return None
    quantities: dict[str, dict[str, int]] = {}
    for i in items:
        accs = [np.full(demand[i] + 1, INF)]
        accs[0][0] = 0.0
        for s_ in names:
            accs.append(_conv(accs[-1], forced(s_, i, F[i])))
        w = demand[i]
        for k in range(len(names) - 1, -1, -1):
            s_ = names[k]
            qq = np.arange(w + 1)
            b = int(np.argmin(accs[k][w - qq] + forced(s_, i, F[i])[qq]))
            if b > 0:
                quantities.setdefault(s_, {})[i] = int(arg[(s_, i)][b])
            w -= b
    return quantities
