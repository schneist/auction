#!/usr/bin/env python3
"""Six checks on the article's results, asked for by the outside reviews of 26 December. No model calls.

    python3 agents/gegenproben.py knappheit [FILE ...]            the pivot market against the informed queue, by how scarce the places are
    python3 agents/gegenproben.py runden [FILE ...]               the intervals of Section 6.5.3 and of the local runs in 6.4.2, rounds drawn instead of buyers
    python3 agents/gegenproben.py zwanzig [FILE ...]              how often 20 answers of a model at 88 % give the verdict "truthful"
    python3 agents/gegenproben.py zeitkosten V61 GEMINI [FILE ...] whether those who scale the worth scale the costs of time too
                                                                  V61: folder of v61.tgz; GEMINI: folder of roh.tgz in harrysole-20261222-gemini.tgz (branch rohdaten)
    python3 agents/gegenproben.py ausrechnen [FILE ...]           the pivot market of the small rounds with the figures the agents only worked out (arm D of
                                                                  trial 67) against the market with what they state when asked under the pivot rule (arm B)
    python3 agents/gegenproben.py rabattsatz [FILE ...]           true statements under the pivot rule in rounds with and without a quantity discount

With FILE (ase knowledge/o71/zusatz-paper1.md …): exit 1 if a printed table row or line stands in none of them.
Checks (L#27): over all 80 rounds the differences are those of Table 5; the points of the rounds are those of vergleich67.py,
with buyers drawn the verdicts are its verdicts;
the market of arm B is that of S9, and a round-run whose statements are all true reaches its optimum; true statements are those of Tables 2 and 8; the statements at the best level are the counts of kontrolle61.py.
"""
import json
import random
import sys
from fractions import Fraction
from math import comb
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import intervalle as iv  # noqa: E402
import melden  # noqa: E402
import tabellen_artikel as ta  # noqa: E402
import vergleich67 as v67  # noqa: E402
import vergleich_gemma as vg  # noqa: E402

DRAWS = 5000
TABLE5 = {"kimi-k2.5": "-9.66 (-13.75 to -6.00)", "nova-pro": "+1.94 (+0.43 to +3.47)", "gemma3-27b": "-55.47 (-76.25 to -38.66)"}


def knappheit():
    cfg = {c["id"]: c for c in json.loads((HERE / "round40/spec.json").read_text())["configs"]}
    v = {f"{r['config']}-{r['round']}": r for r in json.loads((HERE / "round40/vergleich.json").read_text())["rounds"]}
    q, opt = {k: float(Fraction(x["queue"]["mean"])) for k, x in v.items()}, {k: x["exchange"] for k, x in v.items()}
    groups = {"all 80": lambda c: True, "1 place": lambda c: c["places"] == 1, "3 places": lambda c: c["places"] == 3,
              "4 to 6 buyers": lambda c: c["buyers"] == [4, 6], "8 to 12 buyers": lambda c: c["buyers"] == [8, 12]}
    keys = {g: [k for k in sorted(v) if f(cfg[v[k]["config"]])] for g, f in groups.items()}
    assert [len(x) for x in keys.values()] == [80, 40, 40, 40, 40]
    share = {g: 100 * sum(q[k] for k in x) / sum(opt[k] for k in x) for g, x in keys.items()}
    assert f"{share['all 80']:.2f}" == "96.24"
    scarce = [k for k in keys["1 place"] if k in keys["8 to 12 buyers"]]
    print(f"informed queue on the {len(scarce)} rounds with 1 place and 8 to 12 buyers: {100 * sum(q[k] for k in scarce) / sum(opt[k] for k in scarce):.2f} % of the optimum")
    out = ["| | " + " | ".join(list(groups)[1:]) + " |", "|---|---|---|---|---|",
           "| informed queue, % of the optimum | " + " | ".join(f"{share[g]:.2f}" for g in list(groups)[1:]) + " |"]
    below = {g: 0 for g in groups}
    for m in ta.ACHT:
        per, cells = {}, []
        for x in iv.gross(m)["pivot"]["joint"]:
            if x["bidder"] == m and x["rule"] == "pivot":
                per.setdefault(x["round"], []).append(x["surplus"])
        per = {k: sum(y) / len(y) for k, y in per.items()}
        for g, x in keys.items():
            d, _ = iv.paar(per, q, opt, x, iv.draws(len(x)))
            below[g] += iv.verdict(d) == "below zero"
            if g == "all 80":
                assert TABLE5.get(m, iv.pm(d)) == iv.pm(d), ("Table 5", m, iv.pm(d))
            else:
                cells.append(iv.pm(d))
        out.append(f"| {m}, less the informed queue | " + " | ".join(cells) + " |")
    print("whole interval below zero, of the eight: " + ", ".join(f"{g} {n}" for g, n in below.items()))
    return out


def diff(a, b, group, seed):
    """Points of b less a, {buyer: (true, valid)} each, over the buyers in both; the interval draws the groups again."""
    g = {}
    for k in sorted(set(a) & set(b)):
        g.setdefault(group(k), []).append((*a[k], *b[k]))
    t = [tuple(map(sum, zip(*x))) for x in g.values()]
    f = lambda s: 100 * sum(x[2] for x in s) / sum(x[3] for x in s) - 100 * sum(x[0] for x in s) / sum(x[1] for x in s)  # noqa: E731
    rng = random.Random(seed)
    w = sorted(f([rng.choice(t) for _ in t]) for _ in range(DRAWS))
    return (f(t), w[DRAWS // 40], w[DRAWS - DRAWS // 40 - 1]), len(t)


def runden():
    z, arm = v67.zeilen, {a: v67.lesen(f"round67/serie-{a}.json.gz") for a in ("A", "BC", "D", "E")}
    b61, b62, b35 = v67.lesen("round61/serie.json"), v67.lesen("round62/serie-small.json.gz"), v67.lesen("round35/serie.json")
    pairs, gaps = [], []
    for m in v67.CLAUDE + v67.ACHT:
        c = m in v67.CLAUDE
        x = {"given": z(b61 if c else b62, "pivot", m), "A": z(arm["A"], "pivot", m), "B": z(arm["BC"], "pivot", m), "C": z(arm["BC"], "pay-as-bid", m),
             "given, pay-as-bid": z(b35, "pay-as-bid", m) if c else z(arm["E"], "pay-as-bid", m)}
        x = {k: v67.anteil_je_kaeufer(r) for k, r in x.items()}
        pairs += [(m, f"{b} less {a}", x[a], x[b]) for a, b in (("given", "A"), ("A", "B"), ("B", "C"), ("given, pay-as-bid", "C"), ("given", "given, pay-as-bid"))]
        if c:
            p = {k: Fraction(100 * sum(h for h, _ in r.values()), sum(n for _, n in r.values())) for k, r in x.items()}
            gaps.append((abs((p["given"] - p["given, pay-as-bid"]) - (p["B"] - p["C"])), m))
    by = {n: vg.ehrlich(d) for n, d in vg.wege()}
    (_, lokal), (_, api) = by.items()
    cut = lambda d: {k: (sum(r), len(r)) for k, r in d.items()}  # noqa: E731
    pairs.append(("gemma3-27b", "locally less API", cut(api), cut(lokal)))
    out, same = ["| model | arms | difference, points | buyers drawn | rounds drawn |", "|---|---|---|---|---|"], 0
    for m, name, a, b in pairs:
        k, n = diff(a, b, lambda x: x, f"b-{m}-{name}")
        r, nr = diff(a, b, lambda x: x.rsplit("-k", 1)[0], f"r-{m}-{name}")
        assert nr == 30 and 70 < n <= 74 and abs(k[0] - r[0]) < 1e-9, (m, name, n, nr)
        if iv.verdict(k) == iv.verdict(r):
            same += 1
        else:
            out.append(f"| {m} | {name} | {k[0]:+.2f} | {k[1]:.2f} to {k[2]:.2f} | {r[1]:.2f} to {r[2]:.2f} |")
    lines = [f"{same} of {len(pairs)} differences keep the side of zero they are on; the others:"] + out
    print(f"intervals from {DRAWS} draws")
    print("largest gap between the rules, given against in parts: " + ", ".join(f"{m} {float(g):.2f}" for g, m in sorted(gaps, reverse=True)))
    return lines


S9 = {"haiku": "100.00", "sonnet": "99.32", "opus": "100.00", "gemma3-27b": "66.87", "mistral-large-3": "99.51"}

TRUE = {("kimi-k2.5", "large"): (1215, 1764), ("mistral-large-3", "large"): (370, 1784), ("glm-5", "small"): (82, 221)}  # Tables 2 and 9


def ausrechnen():
    d, b = v67.lesen("round67/serie-D.json.gz"), v67.lesen("round67/serie-BC.json.gz")
    out = ["| model | worked out only (D), % of the optimum | asked under the pivot rule (B), % of the optimum | D less B, points | rounds in both |", "|---|---|---|---|---|"]
    signs, notes = {}, []
    for m in v67.CLAUDE + v67.ACHT:
        per, opt, cells = [], {}, []
        for x in (d, b):
            j = [y for y in x["joint"] if y["rule"] == "pivot" and y["bidder"] == m]
            true = {}
            for y in v67.zeilen(x, "pivot", m):
                true.setdefault((y["case"].rsplit("-k", 1)[0], y["run"]), []).append("invalid" not in y and y["honest"])
            surplus = {}
            for y in j:
                assert y["surplus"] <= y["honestSurplus"] and (not all(true[y["round"], y["run"]]) or y["surplus"] == y["honestSurplus"]), (m, y["round"])
                surplus.setdefault(y["round"], []).append(y["surplus"])
                assert opt.setdefault(y["round"], y["honestSurplus"]) == y["honestSurplus"]
            cells.append(v67.gemeinsam(x, "pivot", m))
            per.append({k: sum(v) / len(v) for k, v in surplus.items()})
        assert cells[1].split()[0] == S9.get(m, cells[1].split()[0]), ("S9", m, cells[1])
        keys = sorted(opt)
        assert len(keys) == 30
        v, n = iv.paar(*per, opt, keys, iv.draws(len(keys)))
        signs.setdefault(iv.verdict(v), []).append(m)
        if m in v67.ACHT:
            low = min((100 * y["surplus"] / y["honestSurplus"], y["round"], y["run"]) for y in d["joint"] if y["rule"] == "pivot" and y["bidder"] == m)
            cost = [[-y["gain"] for y in v67.zeilen(x, "pivot", m) if y.get("gain", 0) < 0] for x in (d, b)]  # gain: against the true statement
            assert all(y.get("gain", 0) <= 0 and not (y.get("honest") and y["gain"]) for x in (d, b) for y in v67.zeilen(x, "pivot", m)), ("Proposition 1", m)
            u, _ = iv.paar(*per, opt, keys, iv.draws(len(keys)), 0.05 / 8)
            notes.append(f"{m}: lowest round-run in D {low[0]:.1f} % ({low[1]}, {low[2]}); answers that cost their own buyer something, the others truthful: D {len(cost[0])} (at most {max(cost[0], default=0)}), B {len(cost[1])}; "
                         f"with all 8 at once {iv.pm(u)}")
        out.append(f"| {m} | {cells[0]} | {cells[1]} | {iv.pm(v)} | {n} |")
    print("; ".join(f"{k}: {', '.join(x)}" for k, x in signs.items()))
    print("\n".join(notes))
    return out


def rabattsatz():
    cfg = {c["id"]: c["discount"] != [0, 0] for c in json.loads((HERE / "round40/spec.json").read_text())["configs"]}
    small, large = v67.lesen("round62/serie-small.json.gz"), {m: iv.gross(m)["pivot"] for m in ta.ACHT}
    out = ["| model | small, no discount | small, discount | large, no discount | large, discount | large: discount less none, points |", "|---|---|---|---|---|---|"]
    buyers = {}
    signs = {}
    for m in ta.ACHT:
        cells = []
        for name, data, disc in (("small", small, lambda k: not k.startswith("kein-rabatt")), ("large", large[m], lambda k: cfg[k.rsplit("-", 1)[0]])):
            by = {False: {}, True: {}}
            for r in v67.zeilen(data, "pivot", m):
                k = r["case"].rsplit("-k", 1)[0]
                buyers.setdefault((name, disc(k)), set()).add(v67.kaeufer(r["case"]))
                if "invalid" not in r:
                    x = by[disc(k)].setdefault(k, [0, 0])
                    x[0], x[1] = x[0] + bool(r["honest"]), x[1] + 1
            t = {g: [sum(z) for z in zip(*x.values())] for g, x in by.items()}
            assert tuple(map(sum, zip(*t.values()))) == v67.zaehlung(v67.zeilen(data, "pivot", m)) and TRUE.get((m, name), t) in (t, tuple(map(sum, zip(*t.values())))), (m, name)
            cells += [f"{t[g][0]} of {t[g][1]} ({100 * t[g][0] / t[g][1]:.1f} %)" for g in (False, True)]
        rng, share = random.Random(m), lambda x: 100 * sum(z[0] for z in x) / sum(z[1] for z in x)
        a, b = (list(by[g].values()) for g in (False, True))
        assert len(a) == len(b) == 40
        w = sorted(share([rng.choice(b) for _ in b]) - share([rng.choice(a) for _ in a]) for _ in range(DRAWS))
        v = (share(b) - share(a), w[DRAWS // 40], w[DRAWS - DRAWS // 40 - 1])
        signs.setdefault(iv.verdict(v), []).append(m)
        out.append(f"| {m} | " + " | ".join(cells) + f" | {iv.pm(v)} |")
    print("buyers: " + ", ".join(f"{n} rounds {'with' if g else 'without'} a discount {len(x)}" for (n, g), x in sorted(buyers.items())))
    print("; ".join(f"{k}: {', '.join(x)}" for k, x in signs.items()))
    return out


def zwanzig():
    out = []
    for p in (Fraction(88, 100), Fraction(195, 221)):
        v = sum(comb(20, k) * p**k * (1 - p)**(20 - k) for k in (18, 19, 20))
        w = random.Random(f"zwanzig-{p}")   # second way: drawn, not summed
        n = sum(sum(w.random() < p for _ in range(20)) >= 18 for _ in range(40000))
        assert abs(100 * n / 40000 - 100 * float(v)) < 1, (p, n)
        out.append(f"a share of {100 * float(p):.1f} %: at least 18 of 20 true in {100 * float(v):.1f} %")
    return out


def zeitkosten(v61, gemini):
    d = json.loads((Path(v61) / "fragen/cases.json").read_text())
    rounds = {r["id"]: r for r in d["rounds"]}
    time = lambda o: o["waiting"]["amount"] if "waiting" in o else o["deadline"]["lateCost"] if "deadline" in o else 0  # noqa: E731
    src = {m: [Path(v61) / "serie" / m] for m in v67.CLAUDE} | {
        m: sorted(p for p in Path(gemini).glob(f"serie-*/{m}") if not p.parent.name.endswith("-oz")) for m in ("gemini-hydrogen-low", "gemini-neon-high")}
    soll = {("opus", "pivot-doppelt"): 161, ("opus", "pivot-halb"): 188, ("sonnet", "pivot-doppelt"): 76, ("gemini-hydrogen-low", "pivot-doppelt"): 65,
            ("gemini-hydrogen-low", "pivot-halb"): 66, ("gemini-neon-high", "pivot-doppelt"): 54, ("gemini-neon-high", "pivot-halb"): 55}
    out = ["| model | payment | stated worth at the best level | of these with a cost of time | cost of time in the same band | cost of time true |", "|---|---|---|---|---|---|"]
    for m, folders in src.items():
        for arm, name, lo, hi in (("pivot-doppelt", "twice", 40, 60), ("pivot-halb", "half", 160, 240)):
            n = best = timed = scaled = true = 0
            for c in d["cases"]:
                own = rounds[c["round"]]["orders"][c["buyer"]]["orders"]
                for f in sorted(p for x in folders for p in (x / c["id"]).glob("run-*/result.json")) if c["rule"] == arm else ():
                    s = melden.stated_orders(own, json.loads(f.read_text()).get("result") or "")
                    if isinstance(s, str):
                        continue
                    n += 1
                    if not lo <= 100 * sum(o["value"] for o in s) / sum(o["value"] for o in own) <= hi:
                        continue
                    best += 1
                    if t := sum(map(time, own)):
                        timed += 1
                        scaled += lo <= 100 * sum(map(time, s)) / t <= hi
                        true += [time(o) for o in s] == [time(o) for o in own]
            assert soll.get((m, arm), best) == best, (m, arm, best)
            out.append(f"| {m} | {name} | {best} of {n} | {timed} | {scaled} | {true} |")
    return out


def main(argv):
    what, need = argv[0] if argv else "", {"knappheit": 0, "runden": 0, "zwanzig": 0, "ausrechnen": 0, "rabattsatz": 0, "zeitkosten": 2}
    if what not in need or len(argv) < 1 + need[what]:
        print(__doc__, file=sys.stderr)
        return 2
    n = 1 + need[what]
    lines = globals()[what](*argv[1:n])
    print("\n".join(lines))
    if argv[n:]:
        text = " ".join(" ".join(Path(f).read_text().split()) for f in argv[n:])
        missing = [x for x in lines if x.startswith("| ") and " ".join(x.split()) not in text]
        print(f"files: {len(missing)} of {sum(x.startswith('| ') for x in lines)} rows missing" if missing else "files: every row stands there")
        return 1 if missing else 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
