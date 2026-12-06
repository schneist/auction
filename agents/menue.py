"""A priority menu against the queue and the order by waiting cost per second (trial 26).

  menue.py SPEC OUT    SPEC (json, see round26/spec.json), OUT (json)

Run from the repository root. Positional paths only. Exit codes: 0 ok, 1 a check failed, 2 wrong usage.

A calculation, no solver and no runs, in the model of knowledge/o71/theorie.md (agentic-step-engine): one scarce place,
n orders present together, order i holds the place for t[i] seconds and waits at w[i] USD per second. Measured: the
seconds (opus' whole orders in trial 20; drawn evenly between the fastest and the slowest run of a task). Assumed: the
counts of waiting machines.

Ways to serve the orders:
  queue     random order (a list price, first come first served): the mean over all orders of service, by the formula
            half the sum of |w[i] t[j] - w[j] t[i]| over the pairs above the best.
  best      by falling w/t (what the auction with the payment of the delay does).
  menu K    K classes of priority, cut on w/t; a higher class is served first, within a class the order is random.
            "own": the best cuts for the orders present (no fixed menu can do better).
            "fixed": cuts chosen once on the first half of the draws (the quantiles of w/t that lose least there),
            used unchanged on the second half, whatever the number of orders: a menu is posted before the orders come.
That an order picks the class of its ratio is assumed; the prices that make it do so are not calculated.

Reported per number of orders and spread of the counts, on the second half of the draws: the loss of the queue over
the best order (share of the best order's cost of waiting), and the share of that loss a menu of K classes removes,
with the standard error of the mean over the draws.
Checks, each against a second way: the formula for the queue against all permutations (small n); the best cuts against
every way of cutting (small n); as many classes as orders lose nothing; one class is the queue.
"""
from __future__ import annotations
import itertools, json, random, statistics, sys
from pathlib import Path


def cost(order, t, w):
    clock = total = 0.0
    for i in order:
        clock += t[i]; total += w[i] * clock
    return total


def pair_loss(idx, t, w):
    return sum(abs(w[i] * t[j] - w[j] * t[i]) for a, i in enumerate(idx) for j in idx[a + 1:]) / 2


def by_ratio(t, w):
    return sorted(range(len(t)), key=lambda i: -w[i] / t[i])


def best_cuts(order, t, w, k):
    """Smallest loss of k classes of neighbours in order (dynamic programme)."""
    n = len(order); inside = [[pair_loss(order[a:b], t, w) for b in range(n + 1)] for a in range(n + 1)]
    best = [[float("inf")] * (n + 1) for _ in range(k + 1)]; best[0][0] = 0.0
    for c in range(1, k + 1):
        for b in range(n + 1):
            best[c][b] = min(best[c - 1][a] + inside[a][b] for a in range(b + 1))
    return min(best[c][n] for c in range(1, k + 1))


def fixed_loss(t, w, cuts):
    """Loss when the classes are cut at fixed values of w/t (cuts falling)."""
    groups = [[] for _ in range(len(cuts) + 1)]
    for i in range(len(t)):
        r = w[i] / t[i]; groups[sum(1 for c in cuts if r < c)].append(i)
    return sum(pair_loss(g, t, w) for g in groups)


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr); return 2
    spec = json.loads(Path(argv[0]).read_text(encoding="utf-8")); here = Path(argv[0]).parent
    cells = json.loads((here.parent / spec["seconds"]).read_text(encoding="utf-8"))["cells"]
    secs = [(c["seconds"]["min"], c["seconds"]["max"]) for c in cells if c["bidder"] == spec["scarce"]]
    per_s = spec["waiting"]["usdPerHour"] / 3600; rng = random.Random(spec["seed"]); ok = True

    def draw(n, counts):
        t = [rng.uniform(*rng.choice(secs)) for _ in range(n)]
        return t, [rng.choice(counts) * per_s for _ in range(n)]

    # checks
    for _ in range(200):
        n = rng.randint(2, 6); t, w = draw(n, spec["waiting"]["counts"]["wide"]); order = by_ratio(t, w); opt = cost(order, t, w)
        perms = [cost(p, t, w) for p in itertools.permutations(range(n))]
        if abs(sum(perms) / len(perms) - opt - pair_loss(order, t, w)) > 1e-9 or min(perms) < opt - 1e-12: ok = False
        for k in range(1, n + 1):
            brute = min(sum(pair_loss(order[a:b], t, w) for a, b in zip((0,) + c, c + (n,)))
                        for c in itertools.combinations(range(1, n), k - 1))
            if abs(brute - best_cuts(order, t, w, k)) > 1e-9: ok = False
        if best_cuts(order, t, w, n) > 1e-12 or abs(best_cuts(order, t, w, 1) - pair_loss(order, t, w)) > 1e-12: ok = False
    rows = []
    for spread, counts in spec["waiting"]["counts"].items():
        half = spec["draws"] // 2
        fit = {n: [draw(n, counts) for _ in range(half)] for n in spec["ordersAtOnce"]}
        test = {n: [draw(n, counts) for _ in range(half)] for n in spec["ordersAtOnce"]}
        ratios = sorted(w[i] / t[i] for d in fit.values() for t, w in d for i in range(len(t)))
        grid = [ratios[int(len(ratios) * q / 20)] for q in range(1, 20)]  # every twentieth of the ratios seen
        fixed = {}
        for k in spec["classes"]:
            if k == 1:
                fixed[k] = (); continue
            fixed[k] = min((tuple(sorted(c, reverse=True)) for c in itertools.combinations(sorted(set(grid)), k - 1)),
                           key=lambda c: sum(fixed_loss(t, w, c) for d in fit.values() for t, w in d))
        for n in spec["ordersAtOnce"]:
            q_over, own, fix = [], {k: [] for k in spec["classes"]}, {k: [] for k in spec["classes"]}
            for t, w in test[n]:
                order = by_ratio(t, w); opt = cost(order, t, w); loss = pair_loss(order, t, w); q_over.append(loss / opt)
                for k in spec["classes"]:
                    own[k].append(0.0 if loss == 0 else 1 - best_cuts(order, t, w, k) / loss)
                    fix[k].append(0.0 if loss == 0 else 1 - fixed_loss(t, w, fixed[k]) / loss)
            se = lambda x: round(statistics.stdev(x) / len(x) ** 0.5, 4)
            rows.append({"spread": spread, "orders": n, "draws": len(q_over),
                         "queueOverBest": [round(statistics.mean(q_over), 4), se(q_over)],
                         "menuRemoves": {str(k): {"own": [round(statistics.mean(own[k]), 4), se(own[k])],
                                                  "fixed": [round(statistics.mean(fix[k]), 4), se(fix[k])]} for k in spec["classes"]}})
        rows[-1]["fixedCuts"] = {str(k): [round(c * 3600, 2) for c in v] for k, v in fixed.items()}
    Path(argv[1]).write_text(json.dumps({"checks": ok, "rows": rows}, indent=2) + "\n", encoding="utf-8")
    print(f"checks {'ok' if ok else 'FAILED'}")
    print("spread orders  queue over best   " + "   ".join(f"K={k} own / fixed" for k in spec["classes"]))
    for r in rows:
        print(f"{r['spread']:6} {r['orders']:6}  {100 * r['queueOverBest'][0]:5.1f}% ±{100 * r['queueOverBest'][1]:.1f}   "
              + "   ".join(f"{100 * v['own'][0]:5.1f}% / {100 * v['fixed'][0]:5.1f}%" for v in r["menuRemoves"].values()))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
