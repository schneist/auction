"""Is there an equilibrium of pay-as-bid, and what does it pay? (trial 25)

  gleichgewicht.py RUNDE OUT    RUNDE as auftraege.py writes it (bids at cost), OUT (directory)

Run from the repository root. Positional paths only. Exit codes: 0 ok, 1 invalid input, 2 wrong usage.

A calculation, no runs. As in trial 16 the bids of RUNDE are each bidder's cost, every bidder knows the round and the
other bids and is paid its bid. Other than there a bidder sets all its prices at once.

1. Coalitions. The cost of the round (payments at cost and waiting) with every subset of the bidders. From it the
   saving of each bidder (what the round costs more without it) and the core: margins of the bidders such that no
   group of them gets more than the round would cost more without the group. If the savings lie in the core, they
   are its only point that no bidder can improve on; if not, the bidders together get less than their savings.
2. Best reply. For a bidder b and the prices of the others: h(X) is the cost of the round to the buyer when b offers
   the stages X for nothing. For every set W of stages b may want to win, a linear programme finds the prices with
   the largest sum over W under which the buyer takes exactly W (for every X: the prices of W less those of X are at
   most h(X) - h(W), less a step), prices not below cost; then, at that sum, the smallest prices for the stages b
   does not win. The best W is b's best reply. The prices found are put into the solver and what it awards is taken.
4. The profile in which every bidder plays its best reply to the others at cost, and whether any bidder gains by a
   reply to that profile. If none does, it is an equilibrium up to the tolerance.
3. Turns of best replies from the bids at cost, in every order of the bidders, until no bidder gains more than a
   tolerance by a reply (at most 25 turns). A bidder that wins nothing and cannot gain goes back to its cost; without
   that two bidders underbid each other by the smallest step for thousands of turns. A profile at which no bidder gains is an equilibrium up to that tolerance.
"""

from __future__ import annotations

import copy
import itertools
import json
import sys
from pathlib import Path

import highspy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import abrechnung as ab  # noqa: E402
from auction import winner  # noqa: E402
from auction.canonical import bid_hash  # noqa: E402
from auction.model import parse_bid  # noqa: E402

TOL = 2e-5   # USD: a gain below it is none (prices are whole units of 1e-7 USD, the solver counts started seconds)
STEP = 5e-7  # USD: by how much the buyer must prefer the set a bidder aims at
TURNS = 25


def lp(n, cost_vec, rows, lower, upper, maximize):
    """max or min cost_vec . p  s.t. each row (coefficients, upper bound), lower <= p <= upper. None if infeasible."""
    h = highspy.Highs(); h.setOptionValue("output_flag", False)
    for i in range(n):
        h.addVar(lower[i], upper[i])
    for i in range(n):
        h.changeColCost(i, cost_vec[i])
    for coef, ub in rows:
        idx = [i for i in range(n) if coef[i] != 0]
        h.addRow(-highspy.kHighsInf, ub, len(idx), idx, [float(coef[i]) for i in idx])
    h.changeObjectiveSense(highspy.ObjSense.kMaximize if maximize else highspy.ObjSense.kMinimize)
    h.run()
    if h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
        return None
    return list(h.getSolution().col_value)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    runde, out = Path(argv[0]), Path(argv[1])
    try:
        auction, bids = ab._round(runde)
    except ValueError as e:
        return ab._fail(str(e))
    scale = 10 ** auction.minor_units * 1000
    base = {e.bidder: copy.deepcopy(e.data) for e, _ in bids}
    cost = {b: {i: o["price"] for i, o in d["items"].items()} for b, d in base.items()}
    names = sorted(base); solves = 0

    def solve(d):
        nonlocal solves
        solves += 1
        entries = []
        for b in sorted(d):
            bid, issues = parse_bid(d[b], auction)
            if issues:
                raise ValueError(f"{b}: " + "; ".join(i.render() for i in issues))
            entries.append((winner.Entry(b, bid_hash(d[b]), d[b]), bid))
        award = winner.solve(auction, entries, "runde")
        if award["status"] != "optimal":
            return None, {}
        tot = (award["total"] + winner.miss_cost(auction, award.get("missed", [])) + winner.over_cost(auction, award.get("over", {}))) / scale
        return tot, {i: w["bidder"] for w in award["winners"] for i in w["quantities"]}

    def restricted(d, b, keep, price0):
        """The bids of d with b offering only the stages keep (for nothing if price0)."""
        r = {x: v for x, v in d.items() if x != b}
        if keep:
            own = copy.deepcopy(d[b]); own["items"] = {i: o for i, o in own["items"].items() if i in keep}
            if price0:
                for o in own["items"].values():
                    o["price"] = 1  # the smallest price a bid may name; taken off again in h
            for c in own.get("capacity", []):
                c["items"] = [i for i in c["items"] if i in keep]
            if "capacity" in own:
                own["capacity"] = [c for c in own["capacity"] if c["items"]]
                if not own["capacity"]:
                    del own["capacity"]
            r[b] = own
        return r

    def margin(b, d, who):
        return sum(d[b]["items"][i]["price"] - cost[b][i] for i, w in who.items() if w == b) / scale

    def reply(b, d):
        """b's best reply to the prices of the others in d: (margin, prices in units) or None."""
        items = sorted(cost[b]); n = len(items); pos = {i: k for k, i in enumerate(items)}
        subsets = [frozenset(c) for r in range(n + 1) for c in itertools.combinations(items, r)]
        h = {}
        for x in subsets:
            tot, who = solve(restricted(d, b, x, True))
            if tot is not None:
                h[x] = tot - sum(1 for w in who.values() if w == b) / scale
        lower = [cost[b][i] / scale for i in items]; upper = [max(lower) * 100] * n; best = None
        for w in subsets:
            if not w or w not in h:
                continue
            rows = []
            for x, hx in h.items():
                if x == w:
                    continue
                coef = [0] * n
                for i in w - x:
                    coef[pos[i]] = 1
                for i in x - w:
                    coef[pos[i]] = -1
                rows.append((coef, hx - h[w] - STEP))
            obj = [1 if i in w else 0 for i in items]
            p = lp(n, obj, rows, lower, upper, True)
            if p is None:
                continue
            top = sum(p[pos[i]] for i in w)
            p2 = lp(n, [0 if i in w else 1 for i in items], rows + [([-o for o in obj], -(top - 1e-9))], lower, upper, False) or p
            m = top - sum(cost[b][i] for i in w) / scale
            if best is None or m > best[0] + 1e-9:
                best = (m, {i: (int(p2[pos[i]] * scale) if i in w else -int(-p2[pos[i]] * scale // 1)) for i in items})
        if best is None:
            return None
        trial = copy.deepcopy(d)
        for i, v in best[1].items():
            trial[b]["items"][i]["price"] = max(v, cost[b][i])
        tot, who = solve(trial)
        return margin(b, trial, who), trial[b]

    try:
        # 1. coalitions
        coalition = {}
        for r in range(1, len(names) + 1):
            for s in itertools.combinations(names, r):
                tot, who = solve({b: base[b] for b in s})
                coalition[s] = tot
        all_ = tuple(names); c_all = coalition[all_]
        if c_all is None:
            return ab._fail("the round has no award at cost")
        _, who_cost = solve(base)
        paid_cost = sum(cost[w][i] for i, w in who_cost.items()) / scale

        def without(t):
            rest = tuple(b for b in names if b not in t)
            return None if not rest else coalition[rest]
        saving = {b: (None if without((b,)) is None else without((b,)) - c_all) for b in names}
        bounds = []  # (group, most the group can get)
        for r in range(1, len(names) + 1):
            for t in itertools.combinations(names, r):
                w = without(t)
                if w is not None:
                    bounds.append((t, w - c_all))
        in_core = all(saving[b] is not None for b in names) and all(sum(saving[b] for b in t) <= ub + 1e-9 for t, ub in bounds)
        n = len(names)
        rows = [([1 if b in t else 0 for b in names], ub) for t, ub in bounds]
        big = [max(ub for _, ub in bounds) * 10] * n
        m = lp(n, [1] * n, rows, [0] * n, big, True)
        core_max = None if m is None else sum(m)
        unbounded = [b for b in names if not any(t == (b,) for t, _ in bounds)]

        # 3. turns of best replies, every order of the bidders
        rests = []
        for order in (itertools.permutations(names) if TURNS else []):
            d = copy.deepcopy(base); rest = False; turns = 0
            for turn in range(1, TURNS + 1):
                turns = turn; gained = 0
                for b in order:
                    _, who = solve(d); now = margin(b, d, who); r = reply(b, d)
                    if r is not None and r[0] > now + TOL:
                        d[b] = r[1]; gained += 1
                    elif not any(w == b for w in who.values()) and d[b] != base[b]:
                        d[b] = copy.deepcopy(base[b]); gained += 1  # a bidder that wins nothing and can gain nothing asks its cost
                if gained == 0:
                    rest = True
                    break
            tot, who = solve(d)
            gains = {}
            for b in names:
                r = reply(b, d); gains[b] = 0.0 if r is None else round(max(0.0, r[0] - margin(b, d, who)), 7)
            rests.append({"order": list(order), "rest": rest, "turns": turns,
                          "payments": round(sum(d[w]["items"][i]["price"] for i, w in who.items()) / scale, 6),
                          "paymentsAndWaiting": round(tot, 6),
                          "sameAssignment": who == who_cost,
                          "margins": {b: round(margin(b, d, who), 6) for b in names},
                          "factors": {b: {i: round(d[b]["items"][i]["price"] / cost[b][i], 3) for i in sorted(cost[b])} for b in names},
                          "won": {b: sorted(i for i, w in who.items() if w == b) for b in names},
                          "largestGainByReply": gains,
                          "equilibrium": rest and all(g <= TOL for g in gains.values())})
            print(f"order {'-'.join(order)}: rest {rest} after {turns} turns, payments {rests[-1]['payments']:.4f}, equilibrium {rests[-1]['equilibrium']}", file=sys.stderr)
        # 4. every bidder's best reply to the others at cost, all at once, and the replies to that profile
        d = {b: (reply(b, base) or (0, base[b]))[1] for b in names}
        tot, who = solve(d); gains = {}
        for b in names:
            r = reply(b, d); gains[b] = 0.0 if r is None else round(max(0.0, r[0] - margin(b, d, who)), 7)
        candidate = {"payments": round(sum(d[w]["items"][i]["price"] for i, w in who.items()) / scale, 6),
                     "paymentsAndWaiting": round(tot, 6), "sameAssignment": who == who_cost,
                     "margins": {b: round(margin(b, d, who), 6) for b in names},
                     "factors": {b: {i: round(d[b]["items"][i]["price"] / cost[b][i], 3) for i in sorted(cost[b])} for b in names},
                     "largestGainByReply": gains, "equilibrium": all(g <= TOL for g in gains.values())}
    except ValueError as e:
        return ab._fail(str(e))
    result = {"tolerance": TOL, "solves": solves, "repliesToCost": candidate,
              "atCost": {"payments": round(paid_cost, 6), "paymentsAndWaiting": round(c_all, 6), "assignment": who_cost},
              "coalitions": {"+".join(s): (None if v is None else round(v, 6)) for s, v in coalition.items()},
              "saving": {b: (None if v is None else round(v, 6)) for b, v in saving.items()},
              "savingRulePayments": None if any(v is None for v in saving.values()) else round(paid_cost + sum(saving.values()), 6),
              "core": {"bounds": {"+".join(t): round(ub, 6) for t, ub in bounds}, "savingsInCore": in_core,
                       "largestSumOfMargins": None if core_max is None else round(core_max, 6),
                       "largestPayments": None if core_max is None else round(paid_cost + core_max, 6),
                       "biddersWithoutBound": unbounded},
              "bestReplies": rests}
    out.mkdir(parents=True, exist_ok=True)
    (out / "gleichgewicht.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    c = result["core"]
    print(f"replies to cost: payments {candidate['payments']:.4f}, margins {candidate['margins']}, gains {candidate['largestGainByReply']}, equilibrium {candidate['equilibrium']}")
    print(f"at cost {paid_cost:.4f}; saving rule {result['savingRulePayments']}; savings in core {in_core}; "
          f"largest payments in core {c['largestPayments']}; rests " + ", ".join(f"{r['payments']:.4f}{'' if r['equilibrium'] else '*'}" for r in rests))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
