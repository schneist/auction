#!/usr/bin/env python3
"""Trial 72, the series: arm T (state figures, with room to reason in writing) against arm R of trial 71 (choose, with the same room) and
arm S of trial 70 (state, without it). Written while the series ran, before any of its answers was looked at; wording and predictions: ase
knowledge/o71/versuch-wahl-statt-meldung.md, addenda on trial 72.

    python3 agents/round72/auswertung72.py packen OUT FILE.json.gz     every round-run of T with what was answered (no reasoning)
    python3 agents/round72/auswertung72.py [FILE.json.gz [SUPPLEMENT]] tables and the rows of the predictions (default serie.json.gz);
                                                                       exit 1 if a row of a table is not in SUPPLEMENT
    python3 agents/round72/auswertung72.py tabelle ARTICLE             Table 6 of the article alone; exit 1 if a row is not in ARTICLE

T has two runs; R and S enter with their runs 1 and 2 only. Pairs, intervals and the correction for 8 comparisons as in
round71/auswertung71.py: round and run with every answer readable in both arms, a round counts once, 40000 draws of the rounds.
Checks: every round-run is played again from the answers kept and gives the surplus kept, in all three arms; nothing is above the
optimum; an arm T whose figures are all true is the queue with true figures.
"""
import gzip
import json
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent.parent), str(HERE.parent), str(HERE.parent / "round70")]
import auswertung70 as a70  # noqa: E402
import intervalle as iv  # noqa: E402
import tabellen_artikel as ta  # noqa: E402
import warteschlange_gemeldet as wg  # noqa: E402

RUNS, STEP = (1, 2), 5


def main(path, supplement=None, article=None):
    read = lambda p: json.loads(gzip.decompress(p.read_bytes()))
    kept = read(path)
    assert all(c["arm"] == "T" and c["run"] in RUNS for c in kept) and len({(c["model"], c["round"], c["run"]) for c in kept}) == len(kept)
    by = {}
    for c in [c for c in read(HERE.parent / "round70/serie.json.gz") if c["arm"] == "S"] + read(HERE.parent / "round71/serie.json.gz") + kept:
        if c["run"] in RUNS:
            by.setdefault(c["round"], []).append(c)
    with ProcessPoolExecutor(4) as ex:
        rows = [r for x in ex.map(a70.one, ((r, by[r[0]]) for r in wg.rounds() if r[0] in by), chunksize=4) for r in x]
    opt = {f"{r['config']}-{r['round']}": r["exchange"] for r in json.loads((HERE.parent / "round40/vergleich.json").read_text())["rounds"]}
    assert all(r["surplus"] <= opt[r["round"]] for r in rows), "above the optimum"
    keys, w = sorted(opt), iv.draws(len(opt))
    asked = [x for r in rows if r["arm"] == "T" for x in r["seen"]]
    print(f"arm T: {len(kept)} round-runs, {len(asked)} answers, {sum(x['bad'] is not None for x in asked)} not readable; {sum(c['usd'] for c in kept):.4f} USD")
    ok = {(m, a): {(r["round"], r["run"]): r for r in rows if (r["model"], r["arm"]) == (m, a) and r["ok"]} for m in ta.ACHT for a in "RST"}

    def pair(m, a, b, key_b="surplus"):
        both = sorted(set(ok[m, a]) & set(ok[m, b]))
        x, y = a70.per_round([ok[m, a][p] for p in both], "surplus"), a70.per_round([ok[m, b][p] for p in both], key_b)
        share = [100 * sum(v.values()) / sum(opt[k] for k in v) for v in (x, y)]
        return both, share, iv.paar(x, y, opt, keys, w, 0.05)[0], iv.paar(x, y, opt, keys, w, 0.05 / 8)[0]
    n_in = lambda c: f"{len(c[0])} in {len({k for k, _ in c[0]})} rounds"
    first, f = ["| model | pairs of R and T | R, % of optimum | T | R less T, points | for 8 at once | pairs of T and S | T less S | for 8 at once | T less true queue |", "|---" * 10 + "|"], {}
    for m in ta.ACHT:
        r, s, t = pair(m, "R", "T"), pair(m, "T", "S"), pair(m, "T", "T", "true")
        f[m] = {"near": abs(r[2][0]) <= STEP, "R": r[2][0] >= STEP and r[3][1] > 0, "T": r[2][0] <= -STEP and r[3][2] < 0,
                "room": s[2][0] >= STEP and s[3][1] > 0, "harm": s[2][0] <= -STEP and s[3][2] < 0}
        first.append(f"| {m} | {n_in(r)} | {r[1][0]:.2f} | {r[1][1]:.2f} | {iv.pm(r[2])} | {iv.pm(r[3])} | {n_in(s)} | {iv.pm(s[2])} | {iv.pm(s[3])} | {iv.pm(t[2])} |")
    n = lambda x: f"{sum(x)} of {len(x)} ({100 * sum(x) / len(x):.1f} %)"
    second = ["| model | T: all figures true | S: the same | T: cost of time stated as 0 | S: the same | T: median worth, % | S | T: best way | S | R: best way |", "|---" * 10 + "|"]
    for m in ta.ACHT:
        of = {a: [r for r in rows if (r["model"], r["arm"]) == (m, a)] for a in "RST"}
        best = {a: n([x["lost"] == 0 for r in of[a] for x in r["seen"] if x["bad"] is None]) for a in "RST"}
        flat = lambda a, k: [x for r in of[a] for x in r[k]]
        second.append(f"| {m} | {n(flat('T', 'own'))} | {n(flat('S', 'own'))} | {n(flat('T', 'zero'))} | {n(flat('S', 'zero'))} | "
                      f"{statistics.median(flat('T', 'worth')):.1f} | {statistics.median(flat('S', 'worth')):.1f} | {best['T']} | {best['S']} | {best['R']} |")
    print("\n" + "\n".join(first) + "\n\n" + "\n".join(second))
    who = {k: [m for m in f if f[m][k]] for k in ("near", "R", "T", "room", "harm")}
    print("\nPredictions, written before the first call:")
    for row, k, text in ((1, "near", "R and T at most 5 points apart"), (2, "R", "R at least 5 points above T, clear"), (3, "T", "T at least 5 points above R, clear")):
        print(f"row {row}: {'holds' if len(who[k]) >= 5 else 'does not hold'}; {text}: {len(who[k])} of 8 ({', '.join(who[k]) or 'none'})")
    print(f"row 4: {'does not hold' if any(len(who[k]) >= 5 for k in ('near', 'R', 'T')) else 'holds'}")
    print(f"room helps stating (T at least 5 points above S, clear): {len(who['room'])} of 8 ({', '.join(who['room']) or 'none'}); harms it: {len(who['harm'])} ({', '.join(who['harm']) or 'none'})")
    print("\nDecided on after the results: every round-run, an answer that cannot be read leaves its order out; and what a call cost, USD for 1000 calls")
    third = ["| model | R, % of optimum | T | S | C | not readable in T | cost: C | S | R | T |", "|---" * 10 + "|"]
    spent, chose = {}, {}
    for c in read(HERE.parent / "round70/serie.json.gz") + read(HERE.parent / "round71/serie.json.gz") + kept:
        if c["run"] in RUNS:
            x = spent.setdefault((c["model"], c["arm"]), [0.0, 0])
            x[0], x[1] = x[0] + c["usd"], x[1] + len(c["orders"])
            if c["arm"] == "C":
                chose.setdefault(c["model"], []).append(c)
    share = lambda x: f"{100 * sum(r['surplus'] for r in x) / sum(opt[r['round']] for r in x):.2f}"
    for m in ta.ACHT:
        of = {a: [r for r in rows if (r["model"], r["arm"]) == (m, a)] for a in "RTS"} | {"C": chose[m]}
        assert all(len(x) == 160 for x in of.values())
        third.append(f"| {m} | " + " | ".join(share(of[a]) for a in "RTSC") + f" | {sum(x['bad'] is not None for r in of['T'] for x in r['seen'])} | "
                     + " | ".join(f"{1000 * spent[m, a][0] / spent[m, a][1]:.3f}" for a in "CSRT") + " |")
    third.append("| all eight | | | | | | " + " | ".join(f"{1000 * sum(spent[m, a][0] for m in ta.ACHT) / sum(spent[m, a][1] for m in ta.ACHT):.3f}" for a in "CSRT") + " |")
    print("\n".join(third))
    sure = lambda v8: "†" if v8[1] > 0 or v8[2] < 0 else ""
    six = ["| model | choose | state | choose, with room | state, with room | with room: choose less state, points |", "|---" * 6 + "|"]
    for m, row in zip(ta.ACHT, third[2:]):
        R, T, S, C = [x.strip() for x in row.split("|")[2:6]]
        d = pair(m, "R", "T")
        six.append(f"| {m} | {C} | {S} | {R} | {T} | {iv.pm(d[2])}{sure(d[3])} |")
    queue = [100 * sum(r["true"] for r in x) / sum(opt[r["round"]] for r in x) for x in ([r for r in rows if (r["model"], r["arm"]) == (m, "R")] for m in ta.ACHT)]
    print(f"\nTable 6 of the article:\n" + "\n".join(six) + f"\nqueue with the true figures, the same round-runs: {min(queue):.2f} to {max(queue):.2f}")
    if article:
        missing = [x for x in six if x not in article.read_text()]
        print(f"article: {len(missing)} lines missing" if missing else "article: Table 6 stands there as printed", file=sys.stderr)
        return 1 if missing else 0
    missing = [x for x in first + second + third if x not in supplement.read_text()] if supplement else []
    if supplement:
        print(f"supplement: {len(missing)} lines missing" if missing else "supplement: the tables stand there as printed", file=sys.stderr)
    return 1 if missing else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["packen"] and len(sys.argv) == 4:
        a70.packen(Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve())
    elif sys.argv[1:2] == ["tabelle"] and len(sys.argv) == 3:
        sys.exit(main(HERE / "serie.json.gz", article=Path(sys.argv[2])))
    elif len(sys.argv) <= 3:
        sys.exit(main(*(map(Path, sys.argv[1:]) if len(sys.argv) > 1 else (HERE / "serie.json.gz",))))
    else:
        sys.exit(__doc__)
