#!/usr/bin/env python3
"""Trial 73: the pivot market of the 80 large rounds with figures the agents only worked out (rechnen, gemeldet) against what they
state on the exchange with the same contracts (melden), against the informed queue and against Table 2 (figures given).

    python3 agents/round73/auswertung73.py [--steht-in README] [FOLDER]      FOLDER with serie-<arm>.json.gz or serie-<arm>-<model>.json.gz (default agents/round73)

Files of `melden_gross.py auswerten`. Shares and differences in % of the optimum as Table 3 (intervalle.paar, rounds drawn again);
a round counts with the mean of its runs in which every answer is valid. --steht-in: exit 1 if a printed table row
stands not in that file (ase L#53). Checks: the queue is 96.24 % of the optimum and the
surplus with the figures given is that of Table 3; no round is above its optimum, and one whose answers are all true reaches it.
"""
import gzip
import json
import sys
from fractions import Fraction
from pathlib import Path

A = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(A.parent), str(A)]
import intervalle as iv  # noqa: E402
import tabellen_artikel as ta  # noqa: E402

ARMS = ("melden", "rechnen", "gemeldet")


def lies(folder, arm, m):
    one = folder / f"serie-{arm}-{m}.json.gz"
    return json.loads(gzip.open(one if one.exists() else folder / f"serie-{arm}.json.gz").read())


def runden(data, m, opt):
    true, per = {}, {}
    for r in data["rows"]:
        if r["bidder"] == m and r["rule"] == "pivot":
            true.setdefault((r["round"], r["run"]), []).append("invalid" not in r and r["honest"])
    for j in data["joint"]:
        if j["bidder"] == m and j["rule"] == "pivot":
            assert j["honestSurplus"] == opt[j["round"]] and j["surplus"] <= opt[j["round"]], (m, j["round"], "optimum")
            assert not all(true[j["round"], j["run"]]) or j["surplus"] == opt[j["round"]], (m, j["round"], "all true")
            per.setdefault(j["round"], []).append(j["surplus"])
    ok = [r for r in data["rows"] if r["bidder"] == m and r["rule"] == "pivot" and "invalid" not in r]
    low = min((100 * s / opt[k] for k, v in per.items() for s in v), default=None)
    total = 100 * sum(s for v in per.values() for s in v) / sum(opt[k] * len(v) for k, v in per.items())
    return {k: sum(v) / len(v) for k, v in per.items()}, sum(r["honest"] for r in ok), len(ok), low, f"{total:.2f}", sum(map(len, per.values()))


def main(argv):
    readme = None
    if argv[:1] == ["--steht-in"]:
        readme, argv = Path(argv[1]).read_text().splitlines(), argv[2:]
    folder = Path(argv[0]) if argv else A / "round73"
    v = {f"{r['config']}-{r['round']}": r for r in json.loads((A / "round40/vergleich.json").read_text())["rounds"]}
    keys = sorted(v)
    opt, queue = {k: x["exchange"] for k, x in v.items()}, {k: float(Fraction(x["queue"]["mean"])) for k, x in v.items()}
    w = iv.draws(len(keys))
    assert len(keys) == 80 and f"{100 * sum(queue.values()) / sum(opt.values()):.2f}" == "96.24"
    a = ["| model | true statements: given | contracts, on the exchange (B) | only worked out (D) | worked out, told of the exchange (D') |", "|---|---|---|---|---|"]
    b = ["| model | surplus: given | B | D | D' | lowest round in D |", "|---|---|---|---|---|---|"]
    c = ["| model | D less B | D less informed queue | D' less informed queue | D' less D | D less given |", "|---|---|---|---|---|---|"]
    signs = {}
    for m in ta.ACHT:
        old = runden(iv.gross(m)["pivot"], m, opt)
        assert old[4] == ta.ueberschuss(iv.gross(m)["pivot"], m, "pivot"), ("Table 3", m)
        x = {arm: runden(lies(folder, arm, m), m, opt) for arm in ARMS}
        a.append(f"| {m} | " + " | ".join(f"{y[1]} of {y[2]} ({100 * y[1] / y[2]:.1f} %)" for y in (old, *x.values())) + " |")
        b.append(f"| {m} | " + " | ".join(f"{y[4]} ({y[5]})" for y in (old, *x.values())) + f" | {x['rechnen'][3]:.1f} |")
        pairs = {"D less B": (x["rechnen"][0], x["melden"][0]), "D less informed queue": (x["rechnen"][0], queue), "D' less informed queue": (x["gemeldet"][0], queue),
                 "D' less D": (x["gemeldet"][0], x["rechnen"][0]), "D less given": (x["rechnen"][0], old[0])}
        cells = []
        for name, (p, q) in pairs.items():
            d, n = iv.paar(p, q, opt, keys, w)
            u, _ = iv.paar(p, q, opt, keys, w, 0.05 / 8)
            signs.setdefault(name, {}).setdefault(iv.verdict(d), []).append(m + ("" if iv.verdict(u) == iv.verdict(d) else " (not with all 8 at once)"))
            cells.append(f"{iv.pm(d)}" + (f" [{n}]" if n < 80 else ""))
        c.append(f"| {m} | " + " | ".join(cells) + " |")
    print("\n".join(a + [""] + b + ["", "Round-runs with every answer valid in brackets."] + [""] + c + ["", "Points of the optimum with 95 % intervals; [n]: rounds valid in both, where fewer than 80.", ""]))
    for name, s in signs.items():
        print(f"{name}: " + "; ".join(f"{k} {len(x)} ({', '.join(x)})" for k, x in s.items()))
    usd = {arm: [r["costUsd"] for m in ta.ACHT for r in lies(folder, arm, m)["rows"] if r["bidder"] == m] for arm in ("melden", "rechnen", "gemeldet")}
    cost = {arm: 1000 * sum(v) / len(v) for arm, v in usd.items()}
    print("cost of 1000 calls, USD: " + ", ".join(f"{arm} {x:.2f}" for arm, x in cost.items()))
    missing = [z for z in a + b + c if readme is not None and z not in readme]
    for z in missing:
        print("not in the README:", z)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
