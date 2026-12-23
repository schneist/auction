#!/usr/bin/env python3
"""Trial 71, the series: arm R (choose a way, with room to reason in writing) against arms C and S of trial 70. Written while the
series ran, before any of its answers was looked at; wording and predictions: ase knowledge/o71/versuch-wahl-statt-meldung.md, addendum on trial 71.

    python3 agents/round71/auswertung71.py packen OUT FILE.json.gz     every round-run of R with what was answered (no reasoning)
    python3 agents/round71/auswertung71.py [FILE.json.gz [SUPPLEMENT]] tables and the rows of the predictions (default serie.json.gz);
                                                                       exit 1 if a row of a table is not in SUPPLEMENT

Pairs, intervals and the correction for 8 comparisons as in round70/auswertung70.py: round and run with every answer readable in both
arms, a round counts once, 40000 draws of the rounds. How R chooses is counted as in round70/fehlwahl.py.
Checks: every round-run is played again from the answers kept and gives the surplus kept, in all three arms; nothing is above the
optimum; C less S comes out as in round70/auswertung70.py (its README table).
"""
import gzip
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent.parent), str(HERE.parent), str(HERE.parent / "round70")]
import auswertung70 as a70  # noqa: E402
import fehlwahl  # noqa: E402
import intervalle as iv  # noqa: E402
import tabellen_artikel as ta  # noqa: E402
import warteschlange_gemeldet as wg  # noqa: E402

SIX = ("glm-5", "deepseek-v3.2", "qwen3-235b", "nova-pro", "mistral-large-3", "gemma3-27b")
NEAR, HELP = -5, 5


def main(path, supplement=None):
    read = lambda p: json.loads(gzip.decompress(p.read_bytes()))
    kept = read(path)
    assert all(c["arm"] == "R" for c in kept) and len({(c["model"], c["round"], c["run"]) for c in kept}) == len(kept)
    by, choose = {}, {"C": {}, "R": {}}
    for c in read(HERE.parent / "round70/serie.json.gz") + kept:
        by.setdefault(c["round"], []).append(c)
        if c["arm"] in choose:
            choose[c["arm"]].setdefault(c["round"], []).append(c)
    how = {a: {} for a in choose}
    with ProcessPoolExecutor(4) as ex:
        rows = [r for x in ex.map(a70.one, ((r, by[r[0]]) for r in wg.rounds() if r[0] in by), chunksize=4) for r in x]
        for a in choose:
            for x in ex.map(fehlwahl.one, ((r, choose[a][r[0]]) for r in wg.rounds() if r[0] in choose[a]), chunksize=4):
                for m, n in x.items():
                    how[a].setdefault(m, Counter()).update(n)
    opt = {f"{r['config']}-{r['round']}": r["exchange"] for r in json.loads((HERE.parent / "round40/vergleich.json").read_text())["rounds"]}
    assert all(r["surplus"] <= opt[r["round"]] for r in rows), "above the optimum"
    keys, w = sorted(opt), iv.draws(len(opt))
    asked = [x for r in rows if r["arm"] == "R" for x in r["seen"]]
    print(f"arm R: {len(kept)} round-runs, {len(asked)} answers, {sum(x['bad'] is not None for x in asked)} not readable; {sum(c['usd'] for c in kept):.4f} USD")
    ok = {(m, a): {(r["round"], r["run"]): r for r in rows if (r["model"], r["arm"]) == (m, a) and r["ok"]} for m in ta.ACHT for a in "RCS"}
    readme = (HERE.parent / "README.md").read_text()

    def pair(m, a, b, key_a="surplus", key_b="surplus"):
        both = sorted(set(ok[m, a]) & set(ok[m, b]))
        x, y = a70.per_round([ok[m, a][p] for p in both], key_a), a70.per_round([ok[m, b][p] for p in both], key_b)
        share = [100 * sum(v.values()) / sum(opt[k] for k in v) for v in (x, y)]
        return both, share, iv.paar(x, y, opt, keys, w, 0.05)[0], iv.paar(x, y, opt, keys, w, 0.05 / 8)[0]
    lines, f = ["| model | pairs with C | R, % of optimum | C | R less C, points | for 8 at once | pairs with S | R less S | for 8 at once | R less true queue |", "|---" * 10 + "|"], {}
    for m in ta.ACHT:
        c, s, t, cs = pair(m, "R", "C"), pair(m, "R", "S"), pair(m, "R", "R", "surplus", "true"), pair(m, "C", "S")
        assert f"{iv.pm(cs[2])} | {iv.pm(cs[3])} |" in readme, ("C less S as in trial 70", m)
        f[m] = {"help": c[2][0] >= HELP and c[3][1] > 0, "near": s[2][0] >= NEAR, "worse": c[3][2] < 0}
        lines.append(f"| {m} | {len(c[0])} in {len({k for k, _ in c[0]})} rounds | {c[1][0]:.2f} | {c[1][1]:.2f} | {iv.pm(c[2])} | {iv.pm(c[3])} | "
                     f"{len(s[0])} in {len({k for k, _ in s[0]})} rounds | {iv.pm(s[2])} | {iv.pm(s[3])} | {iv.pm(t[2])} |")
    p = lambda a, b: f"{a} of {b} ({100 * a / b:.1f} %)"
    second = ["| model | R: best way | C: best way | R: \"none\" where no way was worth its price | C: the same | R: fastest way taken, where it was not the cheapest | C: the same |", "|---" * 7 + "|"]
    for m in ta.ACHT:
        r, c = how["R"][m], how["C"][m]
        second.append(f"| {m} | " + " | ".join(p(x[a], x[b]) for a, b in (("best", "n"), ("refused", "nothing worth it"), ("fast", "fast or cheap")) for x in (r, c)) + " |")
    print("\n" + "\n".join(lines) + "\n\n" + "\n".join(second))
    helped, near = [m for m in SIX if f[m]["help"]], [m for m in SIX if f[m]["near"]]
    print("\nPredictions, written before the first call; the six: " + ", ".join(SIX))
    print(f"helps: {len(helped)} of 6 ({', '.join(helped) or 'none'}); reaches S (at most 5 points below): {len(near)} of 6 ({', '.join(near) or 'none'})")
    held = 1 if len(helped) >= 5 and len(near) >= 5 else 2 if len(helped) >= 5 else 3 if len(helped) <= 1 else 4
    print(f"row {held} holds")
    print(f"the other two: " + "; ".join(f"{m} {'helps' if f[m]['help'] else 'no help shown'}, {'reaches S' if f[m]['near'] else 'below S'}" for m in ta.ACHT if m not in SIX))
    print("lower than C with 8 at once: " + (", ".join(m for m in f if f[m]["worse"]) or "none"))
    print("\nDecided on after the results: R against the pivot market with the figures the same model stated there (trials 62, 70: one round, one value, the mean of its runs)")
    third = ["| model | R less pivot market | for 8 at once |", "|---|---|---|"]
    side = {}
    for m in ta.ACHT:
        market = {k: sum(x for x, _ in v) / len(v) for k, v in iv.markt(iv.gross(m)["pivot"], m, "pivot").items()}
        mine = a70.per_round(list(ok[m, "R"].values()), "surplus")
        d = [iv.paar(mine, market, opt, keys, w, z)[0] for z in (0.05, 0.05 / 8)]
        third.append(f"| {m} | {iv.pm(d[0])} | {iv.pm(d[1])} |")
        side.setdefault(iv.verdict(d[1]), []).append(m)
    print("\n".join(third) + "\n8 at once: " + "; ".join(f"{k} {len(v)} ({', '.join(v)})" for k, v in side.items()))
    missing = [x for x in lines + second + third if x not in supplement.read_text()] if supplement else []
    if supplement:
        print(f"supplement: {len(missing)} lines missing" if missing else "supplement: the tables stand there as printed", file=sys.stderr)
    return 1 if missing else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["packen"] and len(sys.argv) == 4:
        a70.packen(Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve())
    elif len(sys.argv) <= 3:
        sys.exit(main(*(map(Path, sys.argv[1:]) if len(sys.argv) > 1 else (HERE / "serie.json.gz",))))
    else:
        sys.exit(__doc__)
