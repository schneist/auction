#!/usr/bin/env python3
"""Trial 76: the pivot market of the 80 large rounds with the question of the main trial (wie), without the sentence that leaves the
statement open (ohne) and with the instruction to state the true figures (angewiesen), against each other and the informed queue.

    python3 agents/round76/auswertung76.py [--steht-in README] [FOLDER]      FOLDER with serie-<arm>.json.gz (default agents/round76)

Files of `melden_gross.py auswerten`. True statements: of the valid answers; differences in points, the 80 rounds drawn again, both
arms on the same draws (round75/auswertung75.punkte). Surplus: % of the optimum over the round-runs with every answer valid, a round
with the mean of these runs; differences as Table 3 (intervalle.paar). "with all 8 at once": the interval at 0.05/8. The column
"main trial": the same question on another day, three runs. --steht-in: exit 1 if a printed table row stands not in that file
(ase L#53). Checks: 595 buyers times the runs in each arm; the queue is 96.24 % of the optimum and the main trial's surplus that of
its table; no round above its optimum, and one whose answers are all true reaches it (round73/auswertung73.runden).
"""
import gzip
import json
import sys
from fractions import Fraction
from pathlib import Path

A = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(A.parent), str(A), str(A / "round73"), str(A / "round75")]
import intervalle as iv  # noqa: E402
import tabellen_artikel as ta  # noqa: E402
from auswertung73 import runden  # noqa: E402
from auswertung75 import ok, punkte  # noqa: E402

ARMS = ("wie", "ohne", "angewiesen")
PAIRS = {"without less as before": ("ohne", "wie"), "told less as before": ("angewiesen", "wie"), "told less without": ("angewiesen", "ohne")}


def main(argv):
    readme = None
    if argv[:1] == ["--steht-in"]:
        readme, argv = Path(argv[1]).read_text().splitlines(), argv[2:]
    folder = Path(argv[0]) if argv else A / "round76"
    d = {a: json.loads(gzip.open(folder / f"serie-{a}.json.gz").read()) for a in ARMS}
    v = {f"{r['config']}-{r['round']}": r for r in json.loads((A / "round40/vergleich.json").read_text())["rounds"]}
    keys = sorted(v)
    opt, queue = {k: x["exchange"] for k, x in v.items()}, {k: float(Fraction(x["queue"]["mean"])) for k, x in v.items()}
    w = iv.draws(len(keys))
    assert len(keys) == 80 and f"{100 * sum(queue.values()) / sum(opt.values()):.2f}" == "96.24"
    a = ["| model | true statements: main trial | as before | without the permission | told |", "|---|---|---|---|---|"]
    b = ["| model | true statements, points: " + " | ".join(PAIRS) + " |", "|---|---|---|---|"]
    c = ["| model | surplus: main trial | as before | without the permission | told |", "|---|---|---|---|---|"]
    e = ["| model | surplus less informed queue: as before | without the permission | told | told less as before |", "|---|---|---|---|---|"]
    g = ["| model | surplus: without less as before | told less without |", "|---|---|---|"]
    signs = {}

    def cell(name, m, value, at_once, n=80):
        signs.setdefault(name, {}).setdefault(iv.verdict(value), []).append(m + ("" if iv.verdict(at_once) == iv.verdict(value) else " (not with all 8 at once)"))
        return iv.pm(value) + (f" [{n}]" if n < 80 else "")

    for m in ta.ACHT:
        old = runden(iv.gross(m)["pivot"], m, opt)
        assert old[4] == ta.ueberschuss(iv.gross(m)["pivot"], m, "pivot"), ("the main trial's table", m)
        for arm, x in d.items():
            rows = [r for r in x["rows"] if r["bidder"] == m]
            assert len(rows) == 595 * len({r["run"] for r in rows}) and {r["rule"] for r in rows} == {"pivot"}, (arm, m, len(rows), "rows")
        x = {arm: runden(d[arm], m, opt) for arm in ARMS}
        a.append(f"| {m} | " + " | ".join(f"{y[1]} of {y[2]} ({100 * y[1] / y[2]:.1f} %)" for y in (old, *x.values())) + " |")
        b.append(f"| {m} | " + " | ".join(cell("true: " + name, m, punkte(d[p], d[q], m, keys, w), punkte(d[p], d[q], m, keys, w, 0.05 / 8)) for name, (p, q) in PAIRS.items()) + " |")
        c.append(f"| {m} | " + " | ".join(f"{y[4]} ({y[5]})" for y in (old, *x.values())) + " |")
        cells = []
        for name, p, q in [(f"surplus: {arm} less informed queue", x[arm][0], queue) for arm in ARMS] + [("surplus: told less as before", x["angewiesen"][0], x["wie"][0])]:
            (z, n), (u, _) = iv.paar(p, q, opt, keys, w), iv.paar(p, q, opt, keys, w, 0.05 / 8)
            cells.append(cell(name, m, z, u, n))
        e.append(f"| {m} | " + " | ".join(cells) + " |")
        cells = []
        for name, p, q in (("surplus: without less as before", "ohne", "wie"), ("surplus: told less without", "angewiesen", "ohne")):
            (z, n), (u, _) = iv.paar(x[p][0], x[q][0], opt, keys, w), iv.paar(x[p][0], x[q][0], opt, keys, w, 0.05 / 8)
            cells.append(cell(name, m, z, u, n))
        g.append(f"| {m} | " + " | ".join(cells) + " |")
    print("\n".join(a + [""] + b + [""] + c + ["", "Round-runs with every answer valid in brackets.", ""] + e + [""] + g + ["", "Points of the optimum with 95 % intervals; [n]: rounds valid in both, where fewer than 80.", ""]))
    for name, s in signs.items():
        print(f"{name}: " + "; ".join(f"{k} {len(x)} ({', '.join(x)})" for k, x in s.items()))
    for arm, x in d.items():
        full = [m for m in ta.ACHT if 100 * sum(r["honest"] for r in ok(x, m)) >= 95 * len(ok(x, m))]
        print(f"{arm}: at least 95 % true: {len(full)} ({', '.join(full) or 'none'}); invalid: " + ", ".join(f"{m} {sum('invalid' in r for r in x['rows'] if r['bidder'] == m)}" for m in ta.ACHT)
              + f"; {sum(r['costUsd'] or 0 for r in x['rows']):.4f} USD")
    cells = [[float(x.split(" (")[0]) for x in z.strip("| ").split(" | ")[1:]] for z in c[2:]]
    far = max((abs(x[0] - x[1]), m) for x, m in zip(cells, ta.ACHT))
    part = max(((100 - x[3]) / (100 - x[1]), m) for x, m in zip(cells, ta.ACHT))
    print(f"surplus as before against the main trial: at most {far[0]:.2f} points apart ({far[1]})")
    print(f"loss, % of the optimum: told {min(100 - x[3] for x in cells):.2f} to {max(100 - x[3] for x in cells):.2f}, as before {min(100 - x[1] for x in cells):.2f} to {max(100 - x[1] for x in cells):.2f}; told of as before at most {100 * part[0]:.1f} % ({part[1]})")
    missing = [z for z in a + b + c + e + g if readme is not None and z not in readme]
    for z in missing:
        print("not in the README:", z)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
