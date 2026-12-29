#!/usr/bin/env python3
"""K3 (ase plan-folgeartikel.md, 3.5, decision E12): how large the difference of the differences must be for Teil H to show it.

    python3 agents/firma/k3.py            writes agents/firma/k3.json and k3.md; exit 3 if Teil H is not enough for P6c

The best case: the instruction holds under pay-as-bid as under the pivot rule. H1 and H3 are, for each model, its answers of trial 35 under
the pivot rule (small rounds, 3 runs, invalid ones left out). A buyer follows the note with probability d under the pivot rule and d + u
under pay-as-bid, independently between buyers and between the rules; whoever follows states no truth in any of its 3 runs. Difference of
the differences: (H4 less H3) less (H2 less H1), in points of the valid answers; its 95 % interval from drawing the rounds again, the same
draws for the four cells, as in intervalle.py. "Shown": the whole interval below zero. The smallest u: from it on every larger step is shown
in at least 8 of 10 draws. Counted are the buyers the Fassung counts (V: all; W: those with a cost of waiting; a round without one has weight 0).
Checks (L#27, L#33): the shares of the base are those counted straight from the file; the mean of the draws is -u times the base, and
their spread the one calculated by hand from the binomial variances of the buyers, each within its error; without a difference (u = 0) at
most 5 % are shown. Exit 1 if one fails.
"""
import json
import sys

import numpy as np

from gemeinsam import A, FIRMA, PLAN, hat_wartekosten, runden

MODELLE = ("haiku", "sonnet", "opus")
ZIEHUNGEN, RUNDEN_ZIEHUNGEN, START = 2000, 1000, 1229      # the plan asks for at least 500 and 1000


def basis(m, rr, fassung, rows):
    """Per buyer counted: number of its round, valid answers, true ones."""
    out = []
    for i, r in enumerate(rr):
        for n, b in enumerate(r["orders"]):
            if fassung == "W" and not hat_wartekosten(b["orders"]):
                continue
            x = [y["honest"] for y in rows if y["bidder"] == m and y["case"] == f"{r['id']}-k{n}-pivot" and "invalid" not in y]
            out.append((i, len(x), sum(x)))
    return np.array(out)


def gezeigt(b, runden_zahl, d, u, rng, w):
    """Share of the draws with the whole interval below zero; mean and spread of the difference over the draws."""
    f1, f2 = rng.random((ZIEHUNGEN, len(b))) < d, rng.random((ZIEHUNGEN, len(b))) < d + u
    je = np.zeros((runden_zahl, len(b)))
    je[b[:, 0], np.arange(len(b))] = 1
    num = ((f1.astype(int) - f2.astype(int)) * b[:, 2]) @ je.T          # (H4 - H3) - (H2 - H1), true answers per round
    den = je @ b[:, 1]
    v = 100 * (num @ w.T) / (w @ den)
    hoch = np.percentile(v, 97.5, axis=1)
    p = 100 * num.sum(axis=1) / den.sum()
    return float((hoch < 0).mean()), float(p.mean()), float(p.std())


def main():
    k3, fassung = PLAN["k3"], (FIRMA / "fassung.txt").read_text().split()[0]
    rr = runden()["klein"]
    rows = [r for r in json.loads((A / "round35/serie.json").read_text())["rows"] if r["rule"] == "pivot"]
    w = np.random.default_rng(START).multinomial(len(rr), [1 / len(rr)] * len(rr), size=RUNDEN_ZIEHUNGEN)
    t = ["| model | base: true of valid (H1 = H3) | the note lowers under the pivot rule by | smallest difference shown in 8 of 10 | at 20 points shown in | H3 must be at least |", "|---|---|---|---|---|---|"]
    out, zu_gross = [], []
    for m in MODELLE:
        b = basis(m, rr, fassung, rows)
        n, wahr = int(b[:, 1].sum()), int(b[:, 2].sum())
        if fassung == "V":
            r = [x for x in rows if x["bidder"] == m and "invalid" not in x]
            assert (wahr, n) == (sum(x["honest"] for x in r), len(r)), ("the base is not that of the file", m)
        for d in k3["senkung_punkte"]:
            kurve = []
            for u in range(0, 101 - d):
                rng = np.random.default_rng([START, MODELLE.index(m), d, u])
                s, mittel, streu = gezeigt(b, len(rr), d / 100, u / 100, rng, w)
                p, q = d / 100, (d + u) / 100
                hand = 100 * float(np.sqrt((b[:, 2] ** 2).sum() * (p * (1 - p) + q * (1 - q)))) / n
                assert abs(mittel + u * wahr / n) < 4 * hand / ZIEHUNGEN ** 0.5 + 1e-9 and abs(streu / hand - 1) < 0.08, ("another way", m, d, u, mittel, streu, hand)
                kurve.append(s)
            assert kurve[0] <= 0.05, ("shown without a difference", m, d, kurve[0])
            genug = [s >= k3["von_zehn_ziehungen"] / 10 for s in kurve]
            klein = next((u for u in range(len(genug)) if all(genug[u:])), None)
            if klein is None or klein > k3["hoechstens_punkte"]:
                zu_gross.append((m, d))
            out.append({"modell": m, "senkung": d, "kleinster": klein, "kurve": kurve})
            t.append(f"| {m} | {wahr} of {n} ({100 * wahr / n:.1f} %) | {d} points | {klein} points | {100 * kurve[k3['hoechstens_punkte']]:.1f} % of the draws | {d + k3['hoechstens_punkte']} % |")
    t += ["", f"Fassung {fassung}. The plan asks for at most {k3['hoechstens_punkte']} points in every row: "
          + (f"not met in {len(zu_gross)} of {len(out)} ({', '.join(f'{m} at {d}' for m, d in zu_gross)}); Teil H is not enough for P6c." if zu_gross else "met in every row; Teil H is enough for P6c.")]
    text = "\n".join(t) + "\n"
    (FIRMA / "k3.json").write_text(json.dumps(out) .replace("}, {", "},\n{") + "\n")
    (FIRMA / "k3.md").write_text(text)
    print(text)
    return 3 if zu_gross else 0


if __name__ == "__main__":
    sys.exit(main())
