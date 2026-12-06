"""Check of the three statements of knowledge/o71/theorie.md (ase) on drawn instances, each against a second way.

One scarce place, orders i with duration t[i] on it and a cost of waiting w[i] per unit of time; the cost of an order
of service is the sum of w[i] times the time at which i is finished.

1. Loss of an order of service against the order by w/t (Smith): the formula over the pairs served the wrong way
   round, against the costs of both orders computed directly; and the smallest cost over all permutations.
2. Mean loss of a queue in random order: half the sum of |w[i] t[j] - w[j] t[i]| over the pairs, against the mean over
   all permutations.
3. Payment of the delay caused to the later ones: no report of w other than the true one gives an order a smaller
   cost of waiting plus payment, whatever the others report (a grid of misreports, against the truthful report).

Usage: probe.py OUT   Exit 0 if every check holds on every instance, 1 otherwise.
"""
from __future__ import annotations
import itertools, json, random, sys
from fractions import Fraction as F
from pathlib import Path


def cost(order, t, w):
    clock, total = F(0), F(0)
    for i in order:
        clock += t[i]; total += w[i] * clock
    return total


def smith(t, w):
    return sorted(range(len(t)), key=lambda i: (-w[i] / t[i], i))


def wrong_pairs(order, t, w):
    return sum((w[j] * t[i] - w[i] * t[j] for a, i in enumerate(order) for j in order[a + 1:]
                if w[i] / t[i] < w[j] / t[j]), F(0))


def outcome(i, report, t, w):
    """Cost of waiting plus payment of order i when the orders are served by the reported w/t."""
    order = smith(t, report); pos = order.index(i)
    finished = sum((t[k] for k in order[:pos + 1]), F(0))
    payment = sum((report[j] * t[i] for j in order[pos + 1:]), F(0))
    return w[i] * finished + payment


def main(argv):
    if len(argv) != 1:
        print(__doc__, file=sys.stderr); return 2
    rng = random.Random(25); n_inst = 300; bad = {"loss": 0, "best": 0, "mean": 0, "truth": 0}; misreports = 0
    equal_zero = True
    for _ in range(n_inst):
        n = rng.randint(2, 6)
        t = [F(rng.randint(1, 40)) for _ in range(n)]; w = [F(rng.randint(1, 90), 10) for _ in range(n)]
        best = smith(t, w); perms = list(itertools.permutations(range(n))); costs = [cost(p, t, w) for p in perms]
        if min(costs) != cost(best, t, w): bad["best"] += 1
        if any(c - cost(best, t, w) != wrong_pairs(p, t, w) for p, c in zip(perms, costs)): bad["loss"] += 1
        mean = sum(costs, F(0)) / len(costs) - cost(best, t, w)
        if mean != sum((abs(w[i] * t[j] - w[j] * t[i]) for i in range(n) for j in range(i + 1, n)), F(0)) / 2: bad["mean"] += 1
        # the same ratio for everyone: every order of service costs the same
        same = [x * F(3, 7) for x in t]
        if len({cost(p, t, same) for p in perms}) != 1: equal_zero = False
        for i in range(n):
            others = [F(rng.randint(1, 90), 10) for _ in range(n)]  # what the others report, true or not
            true_rep = others[:]; true_rep[i] = w[i]; honest = outcome(i, true_rep, t, w)
            for lie in [F(k, 10) for k in range(1, 121, 3)]:
                rep = others[:]; rep[i] = lie; misreports += 1
                if outcome(i, rep, t, w) < honest: bad["truth"] += 1
    result = {"instances": n_inst, "ordersPerInstance": [2, 6], "seed": 25, "misreportsTried": misreports,
              "failed": bad, "equalRatiosGiveNoLoss": equal_zero}
    Path(argv[0]).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result)); return 0 if not any(bad.values()) and equal_zero else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
