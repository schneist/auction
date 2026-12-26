#!/usr/bin/env python3
"""Does another question raise the surplus? The arms of Section 6.4 of the draft on the small rounds, pivot rule, all
buyers of a round stating at once: surplus of the arm less that of the plain question, in points of the optimum, paired
by round, each round once, 95 % intervals from 40000 draws of the rounds. No model calls.

    python3 agents/frage_ueberschuss.py [ZUSATZ]     with ZUSATZ (ase knowledge/o71/zusatz-paper1.md): exit 1 if a row does not stand there (Table S3c)

Check: with one round-run of the plain question against itself every difference is 0; the mean loss of each arm over
its round-runs is that of tabelle62/Table 7 (printed beside it for the reader to compare).
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import intervalle as iv  # noqa: E402
import tabellen_artikel as ta  # noqa: E402

ARMS = (("costs of time explained", "round62/serie-small.json.gz", "round64/serie.json.gz"),
        ("room to reason", "round62/serie-small.json.gz", "round65/serie.json.gz"),
        ("system text, one day", "round68/serie-a0.json.gz", "round68/serie-a1.json.gz"),
        ("room to reason, one day", "round68/serie-a0.json.gz", "round68/serie-a2.json.gz"),
        ("both, one day", "round68/serie-a0.json.gz", "round68/serie-a3.json.gz"))


def mean(x):
    return sum(s for s, _ in x) / len(x)


def main(files):
    text = "".join(Path(f).read_text() for f in files)
    missing = []
    data = {p: ta.lies(p) for _, a, b in ARMS for p in (a, b)}
    rounds = sorted({iv.runde(r) for r in data[ARMS[0][1]]["rows"]})
    w = iv.draws(len(rounds))
    print("| model | " + " | ".join(f"{a} | rounds" for a, *_ in ARMS) + " |\n|" + "---|" * (1 + 2 * len(ARMS)))
    count = {a: [] for a, *_ in ARMS}
    for m in ta.ACHT:
        cells = []
        for name, base, arm in ARMS:
            a, b = iv.markt(data[base], m, "pivot"), iv.markt(data[arm], m, "pivot")
            opt = {k: x[0][1] for d in (a, b) for k, x in d.items()}
            a, b = {k: mean(x) for k, x in a.items()}, {k: mean(x) for k, x in b.items()}
            zero, _ = iv.paar(a, a, opt, rounds, w)
            assert zero[0] == zero[1] == zero[2] == 0
            v, n = iv.paar(b, a, opt, rounds, w)
            count[name].append((iv.verdict(v), m))
            cells += [iv.pm(v), str(n)]
        row = f"| {m} | " + " | ".join(cells) + " |"
        print(row)
        missing += [m] * (row not in text)
    for name, v in count.items():
        print(f"{name}: " + "; ".join(f"{k} {sum(x == k for x, _ in v)} ({', '.join(m for x, m in v if x == k)})" for k in ("above zero", "below zero", "zero inside")))
    if files:
        print(f"files: rows missing: {', '.join(missing) or 'none'}")
    return int(bool(files and missing))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
