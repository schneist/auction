"""Check of statement P (clearing period) of knowledge/o71/theorie.md (ase), each part against a second way.

Orders of one class arrive at one supplier every `a` minutes; a session of n orders costs what the supplier's bid
with the measured line of trial 31 asks (list price, less the fixed part for every order after the first); an order
costs w cents a minute of waiting. The exchange clears when the n-th order is there. Against serving every order on
arrival at the list price.

1. The gain of a bundle, counted directly (price of the bid by `less.best_price`, the waiting of every order added
   up), against the formula (n - 1) F - w a n (n - 1) / 2.
2. P1: the gain is positive exactly if n >= 2 and w a n < 2 F.
3. P3: the bundle size with the largest gain per minute, found by trying every n, against the smallest n with
   w a n (n + 1) >= 2 F.

Usage: periode.py OUT   Exit 0 if every check holds, 1 otherwise.
"""
from __future__ import annotations
import json, sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import anwendung as A  # noqa: E402
from auction.less import best_price  # noqa: E402

N = 40


def main(argv):
    base = Path(__file__).resolve().parent.parent
    spec = json.loads((base / "round34" / "spec.json").read_text())
    table = json.loads((base / "round29" / "tabelle.json").read_text())
    assumed = spec["assumed"]
    offer = A.offers(table, assumed)
    auction, bids, _ = A.load(A.announcement(table, N), [A.bid_data(m, offer[m], N, None, A.MEASURED, 3, assumed["fixedSharePct"]) for m in ("gross", "klein")], [])
    cases, bad = [], []
    for e, b in bids:
        for c in [k["id"] for k in table["classes"]]:
            p = offer[e.bidder][c][0]
            fixed = p * assumed["fixedSharePct"][e.bidder] // 100
            for w in (1, 3, 10, 30, 100):
                for a in (1, 2, 5, 15, 60):
                    gain = {}
                    for n in range(1, N + 1):
                        session = best_price(b, {c: n})[0]
                        waiting = sum(w * a * (n - 1 - i) for i in range(n))  # order i arrives at i a, cleared at (n - 1) a
                        gain[n] = Fraction(n * p - session - waiting)
                        formula = Fraction((n - 1) * fixed) - Fraction(w * a * n * (n - 1), 2)
                        if gain[n] != formula:
                            bad.append(("formula", e.bidder, c, w, a, n))
                        if (gain[n] > 0) != (n >= 2 and w * a * n < 2 * fixed):
                            bad.append(("P1", e.bidder, c, w, a, n))
                    rate = {n: gain[n] / (n * a) for n in gain}
                    best = max(rate, key=lambda n: (rate[n], -n))
                    rule = next((n for n in range(1, N + 1) if w * a * n * (n + 1) >= 2 * fixed), None)
                    if rule is not None and rule < N and best != rule:
                        bad.append(("P3", e.bidder, c, w, a, best, rule))
                    cases.append({"supplier": e.bidder, "class": c, "listPrice": p, "fixed": fixed, "w": w, "gap": a,
                                  "bundles": w * a < fixed, "bestSize": rule, "bestSizeTried": best})
    out = {"cases": len(cases), "sizesTried": N, "failed": [list(x) for x in bad],
           "bundlingPays": sum(1 for k in cases if k["bundles"]), "table": cases}
    Path(argv[1]).write_text(json.dumps(out, indent=1) + "\n")
    print(f"{len(cases)} cases, bundle sizes 1 to {N}: {len(bad)} failed; bundling of two pays in {out['bundlingPays']}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
