#!/usr/bin/env python3
"""Sections 6.4 and 6.1 of the article: the distance between Qwen4-35B-A3B run locally and the nearest of the eight under
the pivot rule, in own orders of the valid answers, on the small rounds (Tables 9 and 7) and on the large rounds (Table 2),
beside the interval of gemma3-27b in two ways (vergleich_gemma.py: 4.50 to 22.07 points on the small rounds).

    python3 agents/abstand_qwen4.py

The shares come from tabellen_artikel.py (the same files as Tables 2, 7 and 9); "nearest" is the one of the eight with the
highest share. Second way (asserted): the small-round distance is the 26.66 points of the draft (195 of 221 against
deepseek-v3.2, 133 of 216).

Then, on the small rounds, an interval of that distance and of the distance less what the way of calling moves gemma3-27b, from drawing
the 30 rounds again, and the same from drawing the 74 buyers (5000 draws each). Second way (asserted): the points without a draw are
26.66 and 13.51, the counts divided. With a file: exit 1 if one of the six intervals does not stand in it.
    python3 agents/abstand_qwen4.py [ZUSATZ]
"""
import random
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tabellen_artikel as ta  # noqa: E402


def zaehlung(d, m):
    ok = [r for r in d["rows"] if r["bidder"] == m and r["rule"] == "pivot" and "invalid" not in r]
    return sum(r["honest"] for r in ok), len(ok)


def abstand(name, q, acht):
    qh, qn = q
    best = max(acht, key=lambda m: acht[m][0] / acht[m][1])
    bh, bn = acht[best]
    d = 100 * qh / qn - 100 * bh / bn
    print(f"{name}: Qwen4-35B-A3B {qh} of {qn} ({100 * qh / qn:.2f} %), nearest of the eight {best} {bh} of {bn} "
          f"({100 * bh / bn:.2f} %), distance {d:.2f} points")
    return d


def je(d, m, key):
    c = defaultdict(lambda: [0, 0])
    for r in d["rows"]:
        if r["bidder"] == m and r["rule"] == "pivot" and "invalid" not in r:
            c[key(r)][0] += r["honest"]
            c[key(r)][1] += 1
    return c


def intervalle(key, seed, n=5000):
    """The distance Qwen4-35B-A3B less deepseek-v3.2, and that less (gemma3-27b locally less through the cloud API), in points."""
    k62, qwen, gemma = (ta.lies(f) for f in ("round62/serie-small.json.gz", "round62/llama/qwen4-35b-melden.json.gz", "round62/llama/gemma3-27b-melden.json.gz"))
    lokal = {r["bidder"] for r in gemma["rows"]}
    assert len(lokal) == 1, lokal
    q, d, g, c = je(qwen, "qwen4-35b", key), je(k62, "deepseek-v3.2", key), je(gemma, lokal.pop(), key), je(k62, "gemma3-27b", key)
    units = sorted(set(q) | set(d) | set(g) | set(c))
    rnd = random.Random(seed)

    def share(x, draw):
        return 100 * sum(x[u][0] for u in draw if u in x) / sum(x[u][1] for u in draw if u in x)

    def beide(draw):
        a = share(q, draw) - share(d, draw)
        return a, a - (share(g, draw) - share(c, draw))
    point = beide(units)
    assert (f"{point[0]:.2f}", f"{point[0] - point[1]:.2f}") == ("26.66", "13.51"), ("second way: the counts", point)
    draws = [beide([rnd.choice(units) for _ in units]) for _ in range(n)]
    out = []
    for i in (0, 1):
        z = sorted(x[i] for x in draws)
        out.append(f"{point[i]:.2f} points ({z[int(0.025 * n)]:.2f} to {z[int(0.975 * n) - 1]:.2f})")
    return len(units), out


def neu_gewaehlt(n=5000, seed=3):
    """Rounds drawn again, and in each draw the nearest of the eight chosen anew (deepseek-v3.2 was chosen after the results)."""
    k62, qwen, gemma = (ta.lies(f) for f in ("round62/serie-small.json.gz", "round62/llama/qwen4-35b-melden.json.gz", "round62/llama/gemma3-27b-melden.json.gz"))

    def key(r):
        return r["case"].rsplit("-k", 1)[0]
    q, g = je(qwen, "qwen4-35b", key), je(gemma, gemma["rows"][0]["bidder"], key)
    acht = {m: je(k62, m, key) for m in ta.ACHT}
    units, rnd = sorted(q), random.Random(seed)

    def share(x, draw):
        return 100 * sum(x[u][0] for u in draw if u in x) / sum(x[u][1] for u in draw if u in x)
    a, b = [], []
    for _ in range(n):
        draw = [rnd.choice(units) for _ in units]
        weit = share(q, draw) - max(share(x, draw) for x in acht.values())
        a.append(weit)
        b.append(weit - share(g, draw) + share(acht["gemma3-27b"], draw))
    return [f"{sorted(z)[int(0.025 * n)]:.2f} to {sorted(z)[int(0.975 * n) - 1]:.2f}" for z in (a, b)]


def main():
    k62 = ta.lies("round62/serie-small.json.gz")
    klein = abstand("small rounds", zaehlung(ta.lies("round62/llama/qwen4-35b-melden.json.gz"), "qwen4-35b"),
                    {m: zaehlung(k62, m) for m in ta.ACHT})
    assert f"{klein:.2f}" == "26.66", ("second way: the draft", klein)
    acht_gross = {m: zaehlung(ta.lies(f"round62/large/{m}-v42.json.gz"), m) for m in ta.ACHT}
    abstand("large rounds, Harrysole", zaehlung(ta.lies("round62/llama/qwen4-gross/qwen4-35b-melden.json.gz"), "qwen4-35b"), acht_gross)
    gross = abstand("large rounds, EC2", zaehlung(ta.lies("round62/llama/qwen4-gross/qwen4-35b-ec2-v42.json.gz"), "qwen4-35b"), acht_gross)
    print(f"gemma3-27b in two ways (small rounds): 13.51 points, 95 % interval 4.50 to 22.07; "
          f"the large-round distance {'lies inside' if 4.50 <= gross <= 22.07 else 'lies outside'} it")
    texte = []
    for name, key, seed in (("rounds", lambda r: r["case"].rsplit("-k", 1)[0], 1), ("buyers", lambda r: r["case"], 2)):
        n, (weite, rest) = intervalle(key, seed)
        assert n == {"rounds": 30, "buyers": 74}[name], (name, n)
        print(f"{name} drawn again ({n}): distance {weite}; less the way of calling {rest}")
        texte += [weite, rest]
    neu = neu_gewaehlt()
    print(f"nearest of the eight chosen anew in each draw of rounds: distance {neu[0]}; less the way of calling {neu[1]}")
    texte += neu
    if len(sys.argv) > 1:
        text = " ".join(Path(sys.argv[1]).read_text().split())
        fehlt = [t for t in texte if t not in text]
        print("\n".join(f"not in {sys.argv[1]}: {t}" for t in fehlt) or "all six intervals stand there")
        return 1 if fehlt else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
