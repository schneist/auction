#!/usr/bin/env python3
"""One arm of a local model against another on the same buyers and texts (thinking against no thinking).

    python3 vergleich_denken.py NEW.json[.gz] OLD.json[.gz] [RAW]      melden.json of both arms; RAW: the results of NEW

For each text: own orders of the valid answers in both arms, and the difference in points over the buyers valid in
both, with a 95 % interval from drawing whole rounds (2000, seeded). Also with every answer that is
missing or invalid in NEW counted as a departure. With RAW: how many calls reached the thinking budget of the config.
Check: trial 68, a0 on EC2 against Harrysole, pivot, gives +1.40 (-3.67 to +6.31) in agents/README.md on boerse.
"""
import collections, gzip, json, random, statistics, sys
from pathlib import Path


def lade(p):
    d = json.loads(gzip.open(p).read() if p.endswith(".gz") else Path(p).read_text())
    z = collections.defaultdict(lambda: collections.defaultdict(list))   # rule -> buyer -> [True/False/None (not valid)]
    for r in d["rows"]:
        g = r.get("statedValueOfTruePct") is not None
        z[r["rule"]][r["case"].removesuffix("-" + r["rule"])].append((bool(r["honest"]) if g else None, r.get("statedValueOfTruePct")))
    for s in {x["rule"] for x in d["summary"]}:
        v = sum(x["valid"] for x in d["summary"] if x["rule"] == s); h = sum(x["honest"] for x in d["summary"] if x["rule"] == s)
        al = [a for k in z[s].values() for a, _ in k]
        assert (v, h) == (sum(a is not None for a in al), al.count(True)), ("counts differ from the summary", s, v, h)
    return z


def paar(neu, alt, streng):
    """NEW less OLD, own orders of the valid answers of the buyers valid in both, as `differenz` of round68/vergleich68.py."""
    def zahl(w):
        w = [a for a, _ in w if a is not None]
        return sum(w), len(w)
    d = collections.defaultdict(list)
    for k in sorted(alt):
        n = [(bool(x), y) for x, y in neu.get(k, [])] or [(False, None)] if streng else neu.get(k, [])
        a, n = zahl(alt[k]), zahl(n)
        if a[1] and n[1]:
            d[k.rsplit("-", 1)[0]].append(n + a)
    runden = sorted(d)

    def m(rs):
        hn, nn, ha, na = (sum(s) for s in zip(*(x for r in rs for x in d[r])))
        return 100 * hn / nn - 100 * ha / na
    rnd = random.Random(1)
    b = sorted(m(rnd.choices(runden, k=len(runden))) for _ in range(2000))
    return f"{m(runden):+.2f} ({b[50]:+.2f} to {b[1949]:+.2f}), {sum(map(len, d.values()))} buyers"


def main(neu, alt, roh=None):
    n, a = lade(neu), lade(alt)
    print("| text | new: own orders | median stated, % | old: own orders | median stated, % | difference paired by buyer, points |\n|---|---|---|---|---|---|")
    for r in ("pivot", "pivot-doppelt"):
        if r not in n:
            continue
        f = []
        for z in (n[r], a[r]):
            al = [x for k in z.values() for x in k if x[0] is not None]
            h = sum(x[0] for x in al); f.append(f"{h} of {len(al)} ({100 * h / len(al):.1f} %) | {statistics.median(x[1] for x in al):.1f}")
        print(f"| {r} | {f[0]} | {f[1]} | {paar(n[r], a[r], False)} |")
        print(f"  {r}, missing or invalid counted as departure: {paar(n[r], a[r], True)}", file=sys.stdout)
    if roh:
        e = [json.loads(p.read_text()) for p in Path(roh).rglob("result.json")]
        s = e[0]["llama"]["server"]; b = int(s[s.index("--reasoning-budget") + 1])
        t = sorted(x["usage"]["output_tokens"] for x in e)
        print(f"{len(e)} results; {sum(x >= b for x in t)} with at least {b} output tokens (thinking budget); output tokens {t[0]} to {t[-1]}, median {statistics.median(t)}")
        q = sorted(x["llama"]["seconds"] for x in e); print(f"{sum(q) / 3600:.2f} hours in the calls, median {statistics.median(q):.1f} s, longest {q[-1]:.1f} s")


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    main(*sys.argv[1:])
