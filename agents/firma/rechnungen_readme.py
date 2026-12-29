#!/usr/bin/env python3
"""The tables of K1 to K3 stand in the README as the scripts printed them (ase L#53), and each calculation agrees with another way.

    python3 agents/firma/rechnungen_readme.py      reads k1.md, k2.md, k3.md and their .json, fassung.txt and README.md; exit 1 if one fails

Other ways: K1 at V 0.9 finds as many small buyers with a better statement under pay-as-bid as agents/gegenbeispiele.py printed for its
own grid (agents/README.md); K2 has the optimum that K1's truthful buyers of the same rounds were measured against, no market above it
(bound for the solver); K3 against the normal approximation by hand: 2.80 standard errors of the difference, where 74 buyers follow or do
not (0.84 for 8 of 10, 1.96 for the interval), at most 2 points apart. The checks inside the scripts stand in their heads.
"""
import json
import re
import sys

from gemeinsam import A, FIRMA, PLAN


def main():
    text = (FIRMA / "README.md").read_text()
    fehlt = [z for k in ("k1", "k2", "k3") for z in (FIRMA / f"{k}.md").read_text().splitlines() if z.strip() and z not in text.splitlines()]
    for z in fehlt:
        print("not in the README:", z)
    k1, k2, k3 = (json.loads((FIRMA / f"{k}.json").read_text()) for k in ("k1", "k2", "k3"))
    klein = [r for r in k1 if r["satz"] == "klein"]
    hier = f"{sum(r['gewinn']['V 0.9']['pay-as-bid'] > 0 for r in klein)} of {len(klein)}"
    dort = re.search(r"^\| truthful \|(?:[^|]*\|){3} (\d+ of \d+) \|", (A / "README.md").read_text(), re.M)[1]
    assert hier == dort, ("K1 against gegenbeispiele.py", hier, dort)
    assert len(k2) == 110 and {r["runde"] for r in k2} == {r["runde"] for r in k1} and all(x <= r["optimum"] for r in k2 for x in r["markt"].values()), "K2: a round is missing or a market lies above its optimum"
    n, ab = PLAN["runden"]["klein"]["kaeufer"], []
    if (FIRMA / "fassung.txt").read_text().split()[0] == "V":
        for z in k3:
            d = z["senkung"] / 100
            hand = next(u for u in range(1, 101) if u / 100 >= 2.80 * ((d * (1 - d) + (d + u / 100) * (1 - d - u / 100)) / n) ** 0.5)
            ab.append(abs(hand - z["kleinster"]))
        assert max(ab) <= 2, ("K3 against the calculation by hand", ab)
    for k in ("k1", "k2", "k3"):
        print((FIRMA / f"{k}.md").read_text())
    print(f"rechnungen-readme: K1 {hier} small buyers as gegenbeispiele.py; K2 {len(k2)} rounds, none above its optimum; K3 at most {max(ab, default=0)} points from the calculation by hand; {len(fehlt)} rows missing in the README")
    return 1 if fehlt else 0


if __name__ == "__main__":
    sys.exit(main())
