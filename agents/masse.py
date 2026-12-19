#!/usr/bin/env python3
"""Three computations without model calls for the article's outline (ase knowledge/o71/gliederung-artikel-1-v3.md).

    python3 agents/masse.py gemini FRAGEN ROH [README]     ROH: the unpacked roh.tgz of Harrysole (auction, branch
                                                           harrysole-gemini-o71-20261216, agents/round62/gemini/)
    python3 agents/masse.py klein-gross [README]
    python3 agents/masse.py nachziehen [README]

gemini: per text of trial 62, own orders and the median stated worth of the Gemini models, and under the scaled and
the shifted pivot payments how many valid answers are at the best
level (kontrolle62.am_besten: 40 to 60 % or 160 to 240 % of the worth; every worth less or plus 100, within 10), read
again from the raw answers and evaluated here (melden.stated_orders), not taken from Harrysole's melden.json. A model
that works the payment out is at the best level under both kinds; one that rescales by the form of the sentence only
under the scaled ones (README, trial 62, "What the readings predict").

klein-gross: per model, the share of own orders among the valid answers under the pivot rule on the 30 small rounds
(trials 61 and 62) and on the large rounds (trial 42 for haiku, sonnet and opus, one run; trial 62 for the eight,
three runs), and Spearman's rank correlation over the eight.

nachziehen: can few calls tell the models apart? Measure 1: a model "follows the pivot rule" if it states the own
orders in at least 90 % of the answers drawn. Measure 2: it "moves" under twice the pivot payment if the median stated
worth of the answers drawn is 40 to 60 % of the true worth. For n buyers drawn with replacement from the 74 (one of the
three runs each, an invalid answer counted as not own and left out of the median), 10000 draws: the share of draws whose
label is the label of all data. One generator per model and measure, seeded with their names. Thresholds set before
the computation.

With README, each checks that its table stands there as printed (L#53). Rows from lists (L#27).
"""
import gzip
import json
import random
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kontrolle62  # noqa: E402
import melden  # noqa: E402

ACHT = ["kimi-k2.5", "glm-5", "deepseek-v3.2", "qwen3-235b", "nova-pro", "mistral-large-3", "gpt-oss-120b", "gemma3-27b"]
CLAUDE = ["haiku", "sonnet", "opus"]
GEMINI = [("gemini-hydrogen-low", "serie-hydrogen-low"), ("gemini-neon-high", "serie-neon-high")]
ARME = ["pivot", "pivot-vermerk", "ohne-regel", "pivot-doppelt", "pivot-halb", "pivot-aufschlag", "pivot-nachlass"]
DRAWS, NS = 10000, [5, 10, 20, 40, 74]


def gz(p):
    return json.loads(gzip.open(p).read())


def pruefen(t, readme):
    print("\n".join(t))
    if readme:
        missing = [line for line in t if line not in Path(readme).read_text()]
        if missing:
            print(f"README: {len(missing)} lines not there as printed, first: {missing[0]}", file=sys.stderr)
            return 1
        print("README: the table stands there as printed")
    return 0


def gemini(fragen, roh, readme):
    data = json.loads((Path(fragen) / "cases.json").read_text())
    rounds = {r["id"]: r for r in data["rounds"]}
    t = ["| model | text | answers | valid | own orders | median % of worth | at the best level |", "|---|---|---|---|---|---|---|"]
    for m, ordner in GEMINI:
        for arm in ARME:
            n = ok = own = best = 0
            pct = []
            for c in data["cases"]:
                if c["rule"] != arm:
                    continue
                true = rounds[c["round"]]["orders"][c["buyer"]]["orders"]
                for f in sorted((Path(roh) / ordner / m / c["id"]).glob("run-*/result.json")):
                    n += 1
                    st = melden.stated_orders(true, json.loads(f.read_text()).get("result") or "")
                    if isinstance(st, str):
                        continue
                    ok += 1
                    own += st == true
                    p = 100 * sum(o["value"] for o in st) / sum(o["value"] for o in true)
                    pct.append(p)
                    best += bool(kontrolle62.am_besten(arm, {"statedValueOfTruePct": round(p, 1)}, true, st))
            med = f"{statistics.median(pct):.1f}" if pct else "–"
            t.append(f"| {m} | {arm} | {n} | {ok} | {own} | {med} | {best if arm in kontrolle62.SKALA or arm in kontrolle62.SCHIEB else '–'} |")
    return pruefen(t, readme)


def anteil(rows, m, rule="pivot"):
    ok = [r for r in rows if r["bidder"] == m and r["rule"] == rule and "invalid" not in r]
    return sum(r["honest"] for r in ok), len(ok)


def rang(werte):
    order = sorted(range(len(werte)), key=lambda i: werte[i])
    r = [0.0] * len(werte)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and werte[order[j + 1]] == werte[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def klein_gross(readme):
    k61 = json.loads((HERE / "round61" / "serie.json").read_text())["rows"]
    k62 = gz(HERE / "round62" / "serie-small.json.gz")["rows"]
    g42 = json.loads((HERE / "round42" / "serie.json").read_text())["rows"]
    t = ["| model | small rounds, pivot: own orders | share % | large rounds, pivot: own orders | share % |", "|---|---|---|---|---|"]
    x, y = [], []
    for m in CLAUDE + ACHT:
        a, n = anteil(k61 if m in CLAUDE else k62, m)
        b, k = anteil(g42 if m in CLAUDE else gz(HERE / "round62" / "large" / f"{m}-v42.json.gz")["rows"], m)
        t.append(f"| {m} | {a} of {n} | {100 * a / n:.1f} | {b} of {k} | {100 * b / k:.1f} |")
        if m in ACHT:
            x.append(a / n)
            y.append(b / k)
    rx, ry = rang(x), rang(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    rho = sum((p - mx) * (q - my) for p, q in zip(rx, ry)) / (sum((p - mx) ** 2 for p in rx) * sum((q - my) ** 2 for q in ry)) ** 0.5
    t.append(f"| Spearman over the eight | | | | {rho:.2f} |")
    return pruefen(t, readme)


def folgt(ziehung):
    return sum(1 for r in ziehung if r.get("honest")) >= 0.9 * len(ziehung)


def bewegt(ziehung):
    pct = [r["statedValueOfTruePct"] for r in ziehung if "invalid" not in r]
    return bool(pct) and 40 <= statistics.median(pct) <= 60


def nachziehen(readme):
    k61 = json.loads((HERE / "round61" / "serie.json").read_text())["rows"]
    k62 = gz(HERE / "round62" / "serie-small.json.gz")["rows"]
    t = ["| model | measure | label of all data | " + " | ".join(f"same label with {n} buyers, % of draws" for n in NS) + " |",
         "|---|---|---|" + "---|" * len(NS)]
    for m in CLAUDE + ACHT:
        rows = k61 if m in CLAUDE else k62
        for name, rule, test, ja, nein in (("1: own orders under pivot", "pivot", folgt, "follows", "does not follow"),
                                           ("2: median under twice the payment", "pivot-doppelt", bewegt, "moves", "does not move")):
            mine = [r for r in rows if r["bidder"] == m and r["rule"] == rule]
            kaeufer = {}
            for r in mine:
                kaeufer.setdefault(r["case"], []).append(r)
            keys = sorted(kaeufer)
            ganz = test(mine)
            rng = random.Random(f"{m}:{name}")
            zellen = []
            for n in NS:
                gleich = sum(test([rng.choice(kaeufer[rng.choice(keys)]) for _ in range(n)]) == ganz for _ in range(DRAWS))
                zellen.append(f"{100 * gleich / DRAWS:.1f}")
            t.append(f"| {m} | {name} | {ja if ganz else nein} | " + " | ".join(zellen) + " |")
    return pruefen(t, readme)


def main(argv):
    if len(argv) in (3, 4) and argv[0] == "gemini":
        return gemini(argv[1], argv[2], argv[3] if len(argv) == 4 else None)
    if len(argv) in (1, 2) and argv[0] == "klein-gross":
        return klein_gross(argv[1] if len(argv) == 2 else None)
    if len(argv) in (1, 2) and argv[0] == "nachziehen":
        return nachziehen(argv[1] if len(argv) == 2 else None)
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
