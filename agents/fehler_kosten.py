#!/usr/bin/env python3
"""Under the pivot rule: what does a statement that is not the true one cost the buyer that makes it? No model calls.

    python3 agents/fehler_kosten.py     from the stored gains of the large rounds (iv.gross), the eight, three runs

Each departing answer taken alone, the other buyers stating their own orders (melden.gain). The question and a calculation of its own come from the
review session (ase `knowledge/o71/kosten-eigener-fehler.py`, b9a97f7); here the round's loss is taken from another
source: a departing answer must lose the buyer what it loses the round (surplusLost), and no answer may gain (Proposition 1). 95 % intervals from
drawing the 80 rounds again.
"""
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import numpy as np  # noqa: E402

import intervalle as iv  # noqa: E402
import tabellen_artikel as ta  # noqa: E402


def main():
    rows, all_valid = {}, {}
    for m in ta.ACHT:
        valid = [r for r in iv.gross(m)["pivot"]["rows"] if r["rule"] == "pivot" and "invalid" not in r]
        rows[m], all_valid[m] = [r for r in valid if not r["honest"]], len(valid)
        assert all(r["gain"] == 0 == r["surplusLost"] for r in valid if r["honest"]), ("a true answer costs nothing", m)
        assert all(r["gain"] <= 0 for r in rows[m]), ("no answer gains", m)
        assert all(r["gain"] == -r["surplusLost"] for r in rows[m]), ("the buyer loses what the round loses", m)
    keys = sorted({iv.runde(r) for x in rows.values() for r in x})
    w = iv.draws(len(keys))
    print("| model | departing of valid answers | of these, cost the buyer nothing | 95 %, rounds drawn again | median cost of the others |\n" + "|---" * 5 + "|")
    for m in (*ta.ACHT, "all eight"):
        x = rows.get(m) or [r for y in rows.values() for r in y]
        n, free = {k: 0 for k in keys}, {k: 0 for k in keys}
        for r in x:
            n[iv.runde(r)] += 1
            free[iv.runde(r)] += r["gain"] == 0
        v = w @ np.array([free[k] for k in keys]) / (w @ np.array([n[k] for k in keys])) * 100
        lo, hi = np.quantile(v, [0.025, 0.975])
        f = sum(free.values())
        print(f"| {m} | {len(x)} of {all_valid.get(m) or sum(all_valid.values())} | {f} ({100 * f / len(x):.1f} %) | {lo:.1f} to {hi:.1f} | {statistics.median(-r['gain'] for r in x if r['gain']):g} |")


if __name__ == "__main__":
    main()
