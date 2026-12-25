#!/usr/bin/env python3
"""95 % intervals for Tables 2, 3, 4, 7 and 8 of the article and S3a of its supplement, and the surplus of the payment rules on the same rounds. No model calls.

    python3 agents/intervalle.py [README] [--letzte]

The rounds are drawn again with replacement (40000 draws, seed 71, the same draws for every model and column of a table);
the answers and runs of a round stay together, because its buyers share suppliers and setting. The interval is the 2.5 %
and the 97.5 % point. It holds the answers fixed: how much a further run of the same round would move is not in it.

tab2, tab3, tab3b (30 small rounds), tab4, tab5 (80 large rounds): the numbers of the article's tables with their intervals.
rules: per model the surplus of pay-as-bid and of list prices less that of the pivot rule, in % of the optimum, only over
rounds with a round-run with every answer valid under both rules; a round counts once, with the mean over its valid runs.
A dagger marks an interval without zero that keeps that at the level of strict.
strict: the same 16 differences of the eight with intervals of 1 - 0.05/16 (Bonferroni: all 16 hold at once in 95 %).
queue: the surplus under each rule less that of the queue of trial 40 on the same rounds (its buyers choose by their
true figures). runs: the differences of rules in each run alone, and list prices less pay-as-bid. down: how often a cost of
time or a worth is understated under each rule. ways: gemma3-27b on the small rounds, run locally less through the API. parts: Table 3, the loss by the costs of time alone less the loss by the worths alone.

Second way (L#27), asserted: every point of tab3, tab4 and tab5 is the number tabellen_artikel.py or zerlegung_verlust.py
gives; where every answer of a model is valid under two rules, the paired difference is the difference in Table 2; the
intervals of the pivot columns lie within 1.5 points of those of Figure 3 (abbildung1_neu.py, other draws).
--letzte: the same with the second reading of the answers (nachlesen.py), in a copy of agents/; nothing else is checked
there but the tables. With README, checks that every printed table line stands there (L#53). Exit 1 if not.
"""
import gzip
import json
import shutil
import statistics
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import abbildung1_neu  # noqa: E402
import tabellen_artikel as ta  # noqa: E402

DRAWS, SEED = 40000, 71
TOOL4 = ta.CLAUDE + ["gemini-hydrogen-low"]
RULES = ["pivot", "pay-as-bid", "list-price"]


def draws(n):
    """DRAWS x n: how often each round is drawn."""
    return np.random.default_rng(SEED + n).multinomial(n, [1 / n] * n, size=DRAWS)


def interval(values, alpha=0.05):
    lo, hi = np.nanpercentile(values, [50 * alpha, 100 - 50 * alpha])
    return float(lo), float(hi)


def ratio(num, den, w, alpha=0.05):
    """100 * sum(num) / sum(den) over the rounds, with its interval. num, den: one entry a round."""
    num, den = np.array(num, float), np.array(den, float)
    d = w @ den
    with np.errstate(invalid="ignore", divide="ignore"):
        v = np.where(d > 0, 100 * (w @ num) / d, np.nan)
    return 100 * num.sum() / den.sum(), *interval(v, alpha)


def runde(row):
    return row.get("round") or row["case"].rsplit("-k", 1)[0]


def eigen(d, m, rule, rounds, w):
    ok = [r for r in d["rows"] if r["bidder"] == m and r["rule"] == rule and "invalid" not in r]
    if not ok:
        return None
    n = {k: [0, 0] for k in rounds}
    for r in ok:
        n[runde(r)][0] += r["honest"]
        n[runde(r)][1] += 1
    return ratio([n[k][0] for k in rounds], [n[k][1] for k in rounds], w)


def median(d, m, rule, rounds, w):
    ok = [r for r in d["rows"] if r["bidder"] == m and r["rule"] == rule and "invalid" not in r]
    if not ok:
        return None
    at = {k: i for i, k in enumerate(rounds)}
    ok.sort(key=lambda r: r["statedValueOfTruePct"])
    v, c = np.array([r["statedValueOfTruePct"] for r in ok]), np.cumsum(w[:, [at[runde(r)] for r in ok]], axis=1)
    n = c[:, -1:]
    low, high = (c >= (n + 1) // 2).argmax(axis=1), (c >= n // 2 + 1).argmax(axis=1)
    return statistics.median(v), *interval((v[low] + v[high]) / 2)


def markt(d, m, rule, run=None):
    """{round: [(surplus, optimum) of each round-run with every answer valid]}"""
    out = {}
    for j in d["joint"]:
        if j["bidder"] == m and j["rule"] == rule and run in (None, j["run"]):
            out.setdefault(j["round"], []).append((j["surplus"], j["honestSurplus"]))
    return out


def anteil(d, m, rule, rounds, w, loss=False):
    j = markt(d, m, rule)
    if not j:
        return None
    s, o = [sum(x[0] for x in j.get(k, [])) for k in rounds], [sum(x[1] for x in j.get(k, [])) for k in rounds]
    return ratio([b - a for a, b in zip(s, o)] if loss else s, o, w)


def pm(v):
    """A difference with its interval, no minus before a rounded zero."""
    a, b, c = (f"{x:+.2f}".replace("+0.00", "0.00").replace("-0.00", "0.00") for x in v)
    return f"{a} ({b} to {c})"


def paar(a, b, opt, rounds, w, alpha=0.05):
    """100 * (a - b) / opt over the rounds in both, {round: value} each, with its interval; and the number of rounds."""
    both = [k for k in rounds if k in a and k in b]
    v = ratio([a[k] - b[k] if k in both else 0 for k in rounds], [opt[k] if k in both else 0 for k in rounds], w, alpha)
    return v, len(both)


def show(v, n=1):
    return "–" if v is None else f"{v[0]:.{n}f} ({v[1]:.{n}f} to {v[2]:.{n}f})"


def verdict(v):
    return "above zero" if v[1] > 0 else "below zero" if v[2] < 0 else "zero inside"


def gross(m):
    """The answers of a model on the large rounds: {rule: data}."""
    if m in ta.CLAUDE:
        a, b = "round42/serie.json", "round45/serie.json"
    elif m == "gemini-hydrogen-low":
        a, b = "round44/serie.json", "round62/gemini/hydrogen-low-liste.json.gz"
    elif m == "qwen4-35b":
        a, b = (f"round62/llama/qwen4-gross/qwen4-35b-ec2-{v}.json.gz" for v in ("v42", "v45"))
    else:
        a, b = (f"round62/large/{m}-{v}.json.gz" for v in ("v42", "v45"))
    a, b = ta.lies(a), ta.lies(b)
    return {"pivot": a, "pay-as-bid": a, "list-price": b}


def tables(check=True):
    out = {}
    k61, k63, k62 = ta.lies("round61/serie.json"), ta.ohne_texte(), ta.lies("round62/serie-small.json.gz")
    small = sorted({runde(r) for r in k62["rows"]})
    w = draws(len(small))
    assert len(small) == 30
    rows = [(m, "tool's text", k61, m) for m in ta.CLAUDE] + [(m, "text replaced", k63, m) for m in ta.CLAUDE]
    rows += [(m, "second tool", ta.lies(f"round62/gemini/{f}-fragen.json.gz"), m) for m, f in (("gemini-hydrogen-low", "hydrogen-low"), ("gemini-neon-high", "neon-high"))]
    rows += [(m, "API", k62, m) for m in ta.ACHT] + [("Qwen4-35B-A3B", "locally", ta.lies("round62/llama/qwen4-35b-melden.json.gz"), "qwen4-35b")]
    agy = ta.lies("round66/harrysole/agy-serie-melden.json.gz")
    rows += [(m.replace("claude-", "").replace("-5-5-low", "-low"), "second tool, own agent", agy, m) for m in ("claude-opus-5-5-low", "claude-sonnet-5-5-low")]
    out["tab2"] = ["| model | called through | pivot: true statements, % | no payment described: true statements, % | twice the pivot payment: median % of worth | half: median % of worth |", "|---|---|---|---|---|---|"]
    for name, way, d, m in rows:
        out["tab2"].append(f"| {name} | {way} | " + " | ".join([show(eigen(d, m, r, small, w)) for r in ("pivot", "ohne-regel")] + [show(median(d, m, r, small, w)) for r in ("pivot-doppelt", "pivot-halb")]) + " |")
    three = [k62, ta.lies("round64/serie.json.gz"), ta.lies("round65/serie.json.gz")]
    out["tab3"] = ["| model | true statements, %: JSON only | costs of time explained | room to reason | loss, % of optimum: JSON only | costs of time explained | room to reason |", "|---|---|---|---|---|---|---|"]
    for m in ta.ACHT:
        own, loss = [eigen(d, m, "pivot", small, w) for d in three], [anteil(d, m, "pivot", small, w, True) for d in three]
        assert [f"{v[0]:.1f}" for v in own] == [ta.anteil(d, m, "pivot") for d in three] and [f"{v[0]:.2f}" for v in loss] == [ta.verlust(d, m, "pivot") for d in three], ("second way: Table 7", m)
        out["tab3"].append(f"| {m} | " + " | ".join([show(v) for v in own] + [show(v, 2) for v in loss]) + " |")
    out["tab3b"] = ["| model | true statements, %: neither | system text | room to reason | both |", "|---|---|---|---|---|"]
    for name, f, m in [(m, "serie", m) for m in ta.ACHT] + [("Qwen4-35B-A3B", "qwen4", "qwen4-35b")]:
        out["tab3b"].append(f"| {name} | " + " | ".join(show(eigen(ta.lies(f"round68/{f}-{c}.json.gz"), m, "pivot", small, w)) for c in ("a0", "a1", "a2", "a3")) + " |")

    a, b = (markt(d, "gemma3-27b", "pivot") for d in (ta.lies("round62/llama/gemma3-27b-melden.json.gz"), k62))
    mean = lambda x: sum(s for s, _ in x) / len(x)  # noqa: E731
    v, n = paar({k: mean(x) for k, x in a.items()}, {k: mean(x) for k, x in b.items()}, {k: x[0][1] for k, x in b.items()}, small, w)
    out["ways"] = ["| gemma3-27b, pivot rule, small rounds | locally less API, points | rounds |", "|---|---|---|", f"| surplus | {pm(v)} | {n} |"]

    vgl = {f"{r['config']}-{r['round']}": r for r in json.loads((HERE / "round40/vergleich.json").read_text())["rounds"]}
    large = sorted(vgl)
    w = draws(len(large))
    assert len(large) == 80
    out["tab4"] = ["| model | pivot: true statements, % | pay-as-bid: true statements, % | list prices: true statements, % | surplus, % of optimum: pivot | pay-as-bid | list prices |", "|---|---|---|---|---|---|---|"]
    out["rules"] = ["| model | pay-as-bid less pivot, points | rounds | list prices less pivot, points | rounds |", "|---|---|---|---|---|"]
    out["strict"] = ["| model | pay-as-bid less pivot, 16 at once | list prices less pivot, 16 at once |", "|---|---|---|"]
    out["queue"] = ["| model | pivot less queue, points | rounds | pay-as-bid less queue | rounds | list prices less queue | rounds |", "|---|---|---|---|---|---|---|"]
    out["runs"] = ["| model | pay-as-bid less pivot: run 1 | run 2 | run 3 | list prices less pivot: run 1 | run 2 | run 3 | list prices less pay-as-bid, all runs |", "|---|---|---|---|---|---|---|---|"]
    out["down"] = ["| model | a cost of time understated, % of valid answers: pivot | pay-as-bid | list prices | a worth understated: pivot | pay-as-bid | list prices |", "|---|---|---|---|---|---|---|"]
    counts = {}
    for name, m in [(m, m) for m in TOOL4 + ta.ACHT] + [("Qwen4-35B-A3B", "qwen4-35b")]:
        d = gross(m)
        own, sur = [eigen(d[r], m, r, large, w) for r in RULES], [anteil(d[r], m, r, large, w) for r in RULES]
        assert [f"{v[0]:.2f}" for v in sur] == [ta.ueberschuss(d[r], m, r) for r in RULES], ("second way: Table 2", m)
        if check:
            fig = abbildung1_neu.punkt(name, None, d["pivot"], m, "b")
            for v, a in ((own[0], "x"), (sur[0], "y")):
                assert max(abs(v[1] - fig[a + "_lo"]), abs(v[2] - fig[a + "_hi"])) < 1.5, ("second way: Figure 3", m, v, fig)
        out["tab4"].append(f"| {name} | " + " | ".join([show(v) for v in own] + [show(v, 2) for v in sur]) + " |")
        full = {r: markt(d[r], m, r) for r in RULES}
        opt = {k: next(iter({o for r in RULES for _, o in full[r].get(k, [])}), None) for k in large}
        for k in large:
            assert opt[k] == vgl[k]["exchange"], ("the optimum of trial 40", k)
        j = {r: {k: mean(x) for k, x in full[r].items()} for r in RULES}
        j["queue"] = {k: float(Fraction(vgl[k]["queue"]["mean"])) for k in large}
        cell, strict = [], []
        for r in RULES[1:]:
            v, n = paar(j[r], j["pivot"], opt, large, w)
            u, _ = paar(j[r], j["pivot"], opt, large, w, 0.05 / 16)
            strict.append(f"{u[1]:+.2f} to {u[2]:+.2f}: {verdict(u)}")
            counts.setdefault(("strict " + r, m in ta.ACHT), []).append(verdict(u))
            if all(len(full[x].get(k, [])) == len(full["pivot"][large[0]]) for x in ("pivot", r) for k in large):
                assert abs(v[0] - (sur[RULES.index(r)][0] - sur[0][0])) < 1e-9, ("second way: Table 2, paired", m, r)
                counts["checked"] = counts.get("checked", 0) + 1
            cell += [pm(v) + ("†" if m in ta.ACHT and verdict(u) != "zero inside" else ""), str(n)]
            counts.setdefault((r, m in ta.ACHT), []).append(verdict(v))
        out["rules"].append(f"| {name} | " + " | ".join(cell) + " |")
        cell = []
        for r in RULES:
            v, n = paar(j[r], j["queue"], opt, large, w)
            cell += [pm(v), str(n)]
            counts.setdefault(("queue " + r, m in ta.ACHT), []).append(verdict(v))
        out["queue"].append(f"| {name} | " + " | ".join(cell) + " |")
        if m in ta.ACHT:
            out["strict"].append(f"| {name} | " + " | ".join(strict) + " |")
            one = {(r, n): {k: mean(x) for k, x in markt(d[r], m, r, f"run-{n}").items()} for r in RULES for n in (1, 2, 3)}
            cell = [f"{paar(one[r, n], one['pivot', n], opt, large, w)[0][0]:+.2f}" for r in RULES[1:] for n in (1, 2, 3)]
            v, _ = paar(j["list-price"], j["pay-as-bid"], opt, large, w)
            counts.setdefault(("list less paid", True), []).append(verdict(v))
            out["runs"].append(f"| {name} | " + " | ".join(cell + [pm(v)]) + " |")
            ok = {r: [x for x in d[r]["rows"] if x["bidder"] == m and x["rule"] == r and "invalid" not in x] for r in RULES}
            out["down"].append(f"| {name} | " + " | ".join(f"{100 * sum(x[f] for x in ok[r]) / len(ok[r]):.1f}" for f in ("timeDown", "valueDown") for r in RULES) + " |")
    if check:
        assert counts["checked"], "no model with every answer valid under two rules: the paired difference is not checked"

    out["tab5"] = ["| model | loss, % of optimum | of it: worths | costs of time | costs of time less worths, points | interval |", "|---|---|---|---|---|---|"]
    alle = {}
    for m in ta.ACHT + ["all"]:
        z = [json.loads(x) for x in gzip.open(HERE / f"round62/zerlegung/{m}-pivot.jsonl.gz", "rt")] if m != "all" else sum(alle.values(), [])
        alle[m] = z
        s = {k: {x: 0 for x in ("S", "W", "T", "optimum")} for k in large}
        for x in z:
            for key in s[x["round"]]:
                s[x["round"]][key] += x[key]
        col = {x: [s[k][x] for k in large] for x in ("S", "W", "T", "optimum")}
        S, W, T = (ratio(col[x], col["optimum"], w) for x in "SWT")
        D = ratio([t - v for t, v in zip(col["T"], col["W"])], col["optimum"], w)
        if m != "all":
            assert f"{100 - S[0]:.2f}" == ta.ueberschuss(gross(m)["pivot"], m, "pivot"), ("second way: Table 2 against Table 3", m)
            counts.setdefault(("parts", True), []).append(verdict(D))
        out["tab5"].append(f"| {m} | {show(S, 2)} | {show(W, 2)} | {show(T, 2)} | {pm(D)} | {verdict(D)} |")
    t = ["| of the eight | interval above zero | below zero | zero inside |", "|---|---|---|---|"]
    for key, label in (("pay-as-bid", "surplus under pay-as-bid less pivot"), ("list-price", "surplus under list prices less pivot"),
                       ("strict pay-as-bid", "pay-as-bid less pivot, 16 at once"), ("strict list-price", "list prices less pivot, 16 at once"),
                       ("list less paid", "surplus under list prices less pay-as-bid"),
                       ("queue pivot", "surplus under pivot less queue"), ("queue pay-as-bid", "surplus under pay-as-bid less queue"),
                       ("queue list-price", "surplus under list prices less queue"), ("parts", "loss by costs of time less loss by worths")):
        c = counts[key, True]
        assert len(c) == 8
        t.append(f"| {label} | " + " | ".join(str(c.count(x)) for x in ("above zero", "below zero", "zero inside")) + " |")
    out["counts"] = t
    return out


def main(argv):
    second, argv = "--letzte" in argv, [a for a in argv if a != "--letzte"]
    if second:
        import nachlesen_tabelle as nt
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            shutil.copytree(HERE, t / "agents", ignore=shutil.ignore_patterns("__pycache__", "rohdaten"))
            shutil.copytree(HERE.parent / "auction", t / "auction")
            nt.patched(t / "agents", nt.load(HERE / "nachlesen/delta.json.gz"))
            code = "import sys; sys.path.insert(0, sys.argv[1]); import intervalle as i\nfor n, t in i.tables(False).items(): print('\\n' + n + '\\n' + '\\n'.join(t))"
            r = subprocess.run([sys.executable, "-c", code, str(t / "agents")], capture_output=True, text=True)
        print(r.stdout or r.stderr[-1500:])
        return r.returncode
    out = tables()
    for n, t in out.items():
        print(f"\n{n}\n" + "\n".join(t))
    if argv:
        text = Path(argv[0]).read_text()
        missing = [x for t in out.values() for x in t if x not in text]
        print(f"\nREADME: {len(missing)} lines missing" if missing else "\nREADME: every line stands there")
        return 1 if missing else 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
