"""Orders whose duration is not known when the scarce place is given (trial 27).

  dauer.py SPEC OUT    SPEC (json, see round27/spec.json), OUT (json)

Run from the repository root. Positional paths only. Exit codes: 0 ok, 1 a check failed, 2 wrong usage.

A calculation, no solver and no runs, in the model of knowledge/o71/theorie.md (agentic-step-engine): one scarce place,
n orders present together, order i waits at w[i] USD per second. New: nobody knows how long an order holds the place.
Known is its expected duration m[i]; the realised duration is m[i] times a factor with mean 1 (lognormal with the
coefficient of variation of the spec, assumed). Measured: the expected seconds (opus' whole orders in trial 20, drawn
as in trial 26). Assumed: the counts of waiting machines, the shape and the size of the variation.

Part 1, what not knowing costs. Three ways to serve:
  queue        random order; its expected cost is the cost with the expected durations (the order does not depend on them).
  expected     by falling w/m: the best that can be done without knowing the realised durations and without interrupting.
  clairvoyant  by falling w over the realised duration: a bound nobody can reach, the value of knowing.
Reported: the loss of the queue over "expected", the gain of "clairvoyant" over "expected" (both as shares of the
expected cost of waiting under "expected"), and the share of the way from the queue to clairvoyant that "expected" covers.

Part 2, incentives when the order reports both its waiting cost and its expected duration. Exact, in fractions, on
small drawn cases; an order is risk neutral and counts its expected cost of waiting plus its expected payment.
  realised   an order pays its realised duration times the reported waiting cost of all orders served after it.
  reported   it pays its reported expected duration times the same sum.
For every order every misreport from a grid (waiting cost, expected duration, both) is tried against the truthful
reports of the others. Expected: no misreport gains under "realised"; some gain under "reported".

Checks, each against a second way: without variation clairvoyant gains nothing; the formula for the queue against all
permutations (small n); "expected" is the best of all fixed orders (small n); a case by hand (A: 10 s expected,
3 per second; B: 20 s, 2 per second: A first, 90 in all, A pays 20; B reporting 5 s pays its way to a total of 100
against 60 under "realised" and of 55 against 60 under "reported").
"""
from __future__ import annotations
import itertools, json, math, random, statistics, sys
from fractions import Fraction
from pathlib import Path


def cost(order, t, w):
    clock = total = 0
    for i in order:
        clock += t[i]; total += w[i] * clock
    return total


def pair_loss(idx, t, w):
    return sum(abs(w[i] * t[j] - w[j] * t[i]) for a, i in enumerate(idx) for j in idx[a + 1:]) / 2


def by_ratio(t, w):
    return sorted(range(len(t)), key=lambda i: (-Fraction(w[i]) / Fraction(t[i]), i) if isinstance(t[i], (int, Fraction)) else (-w[i] / t[i], i))


def own_cost(i, m, w, rep_m, rep_w, rule):
    """Expected waiting cost plus expected payment of order i; m, w true, rep_* what is reported."""
    order = by_ratio(rep_m, rep_w); pos = order.index(i)
    wait = w[i] * sum(m[j] for j in order[:pos + 1])
    later = sum(rep_w[j] for j in order[pos + 1:])
    return wait + (m[i] if rule == "realised" else rep_m[i]) * later


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr); return 2
    spec = json.loads(Path(argv[0]).read_text(encoding="utf-8")); here = Path(argv[0]).parent
    cells = json.loads((here.parent / spec["seconds"]).read_text(encoding="utf-8"))["cells"]
    secs = [(c["seconds"]["min"], c["seconds"]["max"]) for c in cells if c["bidder"] == spec["scarce"]]
    per_s = spec["waiting"]["usdPerHour"] / 3600; rng = random.Random(spec["seed"]); ok = True

    def draw(n, counts):
        return [rng.uniform(*rng.choice(secs)) for _ in range(n)], [rng.choice(counts) * per_s for _ in range(n)]

    def factor(cv):
        if cv == 0: return 1.0
        s2 = math.log(1 + cv * cv); return rng.lognormvariate(-s2 / 2, s2 ** 0.5)

    # checks
    for _ in range(200):
        n = rng.randint(2, 6); m, w = draw(n, spec["waiting"]["counts"]["wide"]); order = by_ratio(m, w); opt = cost(order, m, w)
        perms = [cost(p, m, w) for p in itertools.permutations(range(n))]
        if abs(sum(perms) / len(perms) - opt - pair_loss(order, m, w)) > 1e-9 or min(perms) < opt - 1e-12: ok = False
    hm, hw = [Fraction(10), Fraction(20)], [Fraction(3), Fraction(2)]
    hand = [by_ratio(hm, hw) == [0, 1], cost([0, 1], hm, hw) == 90, own_cost(0, hm, hw, hm, hw, "realised") == 30 + 20,
            own_cost(1, hm, hw, hm, hw, "realised") == 60, own_cost(1, hm, hw, [hm[0], Fraction(5)], hw, "realised") == 100,
            own_cost(1, hm, hw, [hm[0], Fraction(5)], hw, "reported") == 55]
    if not all(hand): ok = False

    # part 1
    rows = []
    for spread, counts in spec["waiting"]["counts"].items():
        for n in spec["ordersAtOnce"]:
            cases = [draw(n, counts) for _ in range(spec["draws"])]
            for cv in spec["variation"]:
                q_over, clair, covered = [], [], []
                for m, w in cases:
                    order = by_ratio(m, w); exp = cost(order, m, w); loss = pair_loss(order, m, w); real = 0.0
                    for _ in range(spec["realisations"]):
                        t = [x * factor(cv) for x in m]; real += cost(order, t, w) - cost(by_ratio(t, w), t, w)
                    gain = real / spec["realisations"]
                    q_over.append(loss / exp); clair.append(gain / exp); covered.append(1.0 if loss + gain == 0 else loss / (loss + gain))
                if cv == 0 and max(clair) > 1e-12: ok = False
                se = lambda x: round(statistics.stdev(x) / len(x) ** 0.5, 4)
                rows.append({"spread": spread, "orders": n, "variation": cv, "draws": len(cases),
                             "queueOverExpected": [round(statistics.mean(q_over), 4), se(q_over)],
                             "clairvoyantBelowExpected": [round(statistics.mean(clair), 4), se(clair)],
                             "expectedCoversOfTheWay": [round(statistics.mean(covered), 4), se(covered)]})

    # part 2
    tried = {"realised": 0, "reported": 0}; gains = {"realised": 0, "reported": 0}; largest = {"realised": Fraction(0), "reported": Fraction(0)}
    cases_with_gain = {"realised": 0, "reported": 0}
    grid_m = [Fraction(x) for x in (5, 10, 20, 30, 45, 60, 90)]; grid_w = [Fraction(x) for x in (1, 2, 5, 10, 20, 50)]
    for _ in range(spec["incentiveCases"]):
        n = rng.randint(2, 5); m = [rng.choice(grid_m) for _ in range(n)]; w = [rng.choice(grid_w) for _ in range(n)]
        if cost(by_ratio(m, w), m, w) != min(cost(p, m, w) for p in itertools.permutations(range(n))): ok = False
        hit = {"realised": False, "reported": False}
        for rule in tried:
            for i in range(n):
                true = own_cost(i, m, w, m, w, rule)
                for rm, rw in itertools.product(grid_m, grid_w):
                    if (rm, rw) == (m[i], w[i]): continue
                    lie = own_cost(i, m, w, m[:i] + [rm] + m[i + 1:], w[:i] + [rw] + w[i + 1:], rule); tried[rule] += 1
                    if lie < true:
                        gains[rule] += 1; hit[rule] = True; largest[rule] = max(largest[rule], (true - lie) / true)
            cases_with_gain[rule] += hit[rule]
    if gains["realised"] != 0 or gains["reported"] == 0: ok = False
    incentives = {r: {"misreportsTried": tried[r], "misreportsThatGain": gains[r], "casesWithAGain": cases_with_gain[r],
                      "cases": spec["incentiveCases"], "largestGainShareOfOwnCost": round(float(largest[r]), 4)} for r in tried}
    Path(argv[1]).write_text(json.dumps({"checks": ok, "byHand": hand, "rows": rows, "incentives": incentives}, indent=2) + "\n", encoding="utf-8")
    print(f"checks {'ok' if ok else 'FAILED'}")
    print("spread orders variation  queue over expected  clairvoyant below expected  expected covers")
    for r in rows:
        print(f"{r['spread']:6} {r['orders']:6} {r['variation']:9}  {100 * r['queueOverExpected'][0]:6.1f}%            "
              f"{100 * r['clairvoyantBelowExpected'][0]:6.1f}% ±{100 * r['clairvoyantBelowExpected'][1]:.1f}            {100 * r['expectedCoversOfTheWay'][0]:5.1f}%")
    for r, v in incentives.items():
        print(f"payment on the {r} duration: {v['misreportsThatGain']} of {v['misreportsTried']} misreports gain, in {v['casesWithAGain']} of {v['cases']} cases, largest {100 * v['largestGainShareOfOwnCost']:.1f}% of the own cost")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
