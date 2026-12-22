#!/usr/bin/env python3
"""Trial 68 (round68/vorab.md): system text and room to reason, crossed, one day. Per model and cell a0 to a3: own
orders under pivot of the valid answers; differences a1, a2, a3 less a0 paired by buyer with 95 % intervals from 2000
draws of whole rounds (with their buyers and runs; seeded); anchors a0 against trial 62 and a2 against trial 65; the
checks of the predictions as written; `ohne-regel` per cell beside.

    python3 agents/round68/vergleich68.py BEDROCK_DIR [QWEN4_DIR]

BEDROCK_DIR and QWEN4_DIR hold a0/ to a3/, each with the melden.json of `melden.py auswerten` (the Qwen4 answers with
their case ids mapped back from the ending -a2). Anchors: round62/serie-small.json.gz, round65/serie.json.gz,
round62/llama/qwen4-35b-melden.json.gz (Qwen4 on Harrysole, small rounds). Exit 0.
"""
import gzip
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
ACHT = ["kimi-k2.5", "glm-5", "deepseek-v3.2", "qwen3-235b", "nova-pro", "mistral-large-3", "gpt-oss-120b", "gemma3-27b"]
ZELLEN = ["a0", "a1", "a2", "a3"]
DRAWS = 2000


def lies(p):
    p = Path(p)
    return json.loads(gzip.open(p).read() if p.suffix == ".gz" else p.read_text())


def runde(case):
    return case.rsplit("-k", 1)[0]


def kaeufer(case):
    return case.rsplit("-", 1)[0] if case.endswith("-pivot") else case.replace("-ohne-regel", "")


def zeilen(d, m, rule):
    return [r for r in d["rows"] if r["bidder"] == m and r["rule"] == rule and "invalid" not in r]


def anteil(rows):
    return (100 * sum(r["honest"] for r in rows) / len(rows)) if rows else float("nan")


def je_kaeufer(rows):
    out = {}
    for r in rows:
        k = kaeufer(r["case"])
        h, n = out.get(k, (0, 0))
        out[k] = (h + r["honest"], n + 1)
    return out


def differenz(a_rows, b_rows, seed):
    """B less A in points over the buyers valid in both; 95 % interval from drawing whole rounds again."""
    a, b = je_kaeufer(a_rows), je_kaeufer(b_rows)
    ks = sorted(set(a) & set(b))
    runden = sorted({runde(k + "-x") for k in ks})
    by = {r: [k for k in ks if runde(k + "-x") == r] for r in runden}

    def d(sel):
        kk = [k for r in sel for k in by[r]]
        ha, na = sum(a[k][0] for k in kk), sum(a[k][1] for k in kk)
        hb, nb = sum(b[k][0] for k in kk), sum(b[k][1] for k in kk)
        return 100 * hb / nb - 100 * ha / na
    rng = random.Random(seed)
    w = sorted(d([rng.choice(runden) for _ in runden]) for _ in range(DRAWS))
    return d(runden), w[int(0.025 * DRAWS)], w[int(0.975 * DRAWS) - 1], len(ks)


def spearman(x, y):
    def rang(v):
        o = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(o):
            j = i
            while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]:
                j += 1
            for t in range(i, j + 1):
                r[o[t]] = (i + j) / 2
            i = j + 1
        return r
    rx, ry = rang(x), rang(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    c = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    return c / (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5


def main(argv):
    if len(argv) not in (1, 2):
        print(__doc__, file=sys.stderr)
        return 2
    B = {z: lies(Path(argv[0]) / z / "melden.json") for z in ZELLEN}
    Q = {z: lies(Path(argv[1]) / z / "melden.json") for z in ZELLEN} if len(argv) == 2 else None
    v62, v65 = lies(HERE / "round62/serie-small.json.gz"), lies(HERE / "round65/serie.json.gz")
    sys.path.insert(0, str(HERE))
    import tabellen_artikel as ta
    for m in ACHT:   # second way (L#27): the counting here gives the shares of Table 3 for trials 62 and 65
        assert f"{anteil(zeilen(v62, m, 'pivot')):.1f}" == ta.anteil(v62, m, "pivot"), ("Table 3, trial 62", m)
        assert f"{anteil(zeilen(v65, m, 'pivot')):.1f}" == ta.anteil(v65, m, "pivot"), ("Table 3, trial 65", m)
    modelle = [(m, B, m) for m in ACHT] + ([("Qwen4-35B-A3B", Q, "qwen4-35b")] if Q else [])
    print("| model | a0 | a1 system text | a2 room to reason | a3 both | ohne-regel a0 / a1 / a2 / a3 |")
    print("|---|---|---|---|---|---|")
    p = {}
    for name, D, m in modelle:
        c = []
        for z in ZELLEN:
            rows = zeilen(D[z], m, "pivot")
            p[(name, z)] = anteil(rows)
            c.append(f"{sum(r['honest'] for r in rows)} of {len(rows)} ({p[(name, z)]:.1f} %)")
        o = " / ".join(f"{anteil(zeilen(D[z], m, 'ohne-regel')):.1f}" for z in ZELLEN)
        print(f"| {name} | " + " | ".join(c) + f" | {o} |")
    print("\nDifferences in points against a0, paired by buyer, 95 % from drawing whole rounds (2000, seeded):")
    diffs = {}
    for i, (name, D, m) in enumerate(modelle):
        teile = []
        for j, z in enumerate(ZELLEN[1:]):
            dd, lo, hi, n = differenz(zeilen(D["a0"], m, "pivot"), zeilen(D[z], m, "pivot"), 6800 + 10 * i + j)
            diffs[(name, z)] = (dd, lo, hi)
            teile.append(f"{z} {dd:+.2f} ({lo:+.2f} to {hi:+.2f})")
        print(f"  {name} ({n} buyers): " + "; ".join(teile))
    print("\nAnchors (prediction 1: at most 10 points per model):")
    for i, m in enumerate(ACHT):
        d62, lo62, hi62, _ = differenz(zeilen(v62, m, "pivot"), zeilen(B["a0"], m, "pivot"), 6900 + i)
        d65, lo65, hi65, _ = differenz(zeilen(v65, m, "pivot"), zeilen(B["a2"], m, "pivot"), 6950 + i)
        print(f"  {m}: a0 less trial 62 {d62:+.2f} ({lo62:+.2f} to {hi62:+.2f}); a2 less trial 65 {d65:+.2f} ({lo65:+.2f} to {hi65:+.2f})"
              f"{'' if abs(d62) <= 10 and abs(d65) <= 10 else '  <- more than 10'}")
    if Q:
        h = lies(HERE / "round62/llama/qwen4-35b-melden.json.gz")
        dq, loq, hiq, _ = differenz(zeilen(h, "qwen4-35b", "pivot"), zeilen(Q["a0"], "qwen4-35b", "pivot"), 6990)
        print(f"  Qwen4-35B-A3B: a0 (EC2) less Harrysole {dq:+.2f} ({loq:+.2f} to {hiq:+.2f})")
    steigen = [m for m in ACHT if diffs[(m, "a3")][0] > 20]
    neunzig = [(m, z) for m in ACHT for z in ZELLEN if p[(m, z)] >= 90]
    print("\nPrediction 2 (way): from a0 to a3 more than 20 points up: "
          f"{len(steigen)} of 8 {steigen}; 90 % reached in a3 by {[m for m in ACHT if p[(m, 'a3')] >= 90]}")
    if Q:
        q = {z: diffs[("Qwen4-35B-A3B", z)][0] for z in ("a1", "a2")}
        print(f"  Qwen4-35B-A3B: a1 less a0 {q['a1']:+.2f}, a2 less a0 {q['a2']:+.2f} (more than 10 predicted under 'way')")
    rho = {z: spearman([p[(m, "a0")] for m in ACHT], [p[(m, z)] for m in ACHT]) for z in ZELLEN[1:]}
    print(f"Prediction 3 (model): 90 % in any cell: {neunzig if neunzig else 'none'}; Spearman against a0: "
          + ", ".join(f"{z} {r:.2f}" for z, r in rho.items()))
    # beside the predictions (added after the reader of the draft, 22.12.): counts per cell, the order between days,
    # the highest share, invalid answers counted both ways, output tokens
    print("\nBeside the predictions (after the reader, 22.12.):")
    for z in ZELLEN[1:]:
        hoch = [m for m in ACHT if diffs[(m, z)][1] > 0]
        runter = [m for m in ACHT if diffs[(m, z)][2] < 0]
        print(f"  {z} less a0, of the eight: interval above zero {len(hoch)} {hoch}; below zero {len(runter)} {runter}; "
              f"zero inside (bounds included) {8 - len(hoch) - len(runter)}")
    r62 = spearman([anteil(zeilen(v62, m, "pivot")) for m in ACHT], [p[(m, "a0")] for m in ACHT])
    r65 = spearman([anteil(zeilen(v65, m, "pivot")) for m in ACHT], [p[(m, "a2")] for m in ACHT])
    print(f"  Spearman between days, same questions: trial 62 against a0 {r62:.2f}; trial 65 against a2 {r65:.2f}")
    hoechst = max(((p[(m, z)], m, z) for m in ACHT for z in ZELLEN))
    print(f"  highest share of the eight in any cell: {hoechst[0]:.1f} ({hoechst[1]}, {hoechst[2]})")
    for name, D, m in modelle:
        for z in ZELLEN:
            alle = [r for r in D[z]["rows"] if r["bidder"] == m and r["rule"] == "pivot"]
            ung = [r for r in alle if "invalid" in r]
            if len(ung) >= 20:
                h = sum(r.get("honest", 0) for r in alle if "invalid" not in r)
                print(f"  {name} {z}: {len(ung)} of {len(alle)} invalid; own orders {100 * h / len(alle):.1f} % with the "
                      f"invalid counted as departures, {100 * (h + len(ung)) / len(alle):.1f} % counted as own orders")
    print("  median output tokens a call under pivot (valid answers), a0 / a1 / a2 / a3:")
    kurz = {}
    for name, D, m in modelle:
        med = []
        for z in ZELLEN:
            t = sorted(r["outputTokens"] for r in zeilen(D[z], m, "pivot"))
            med.append(f"{(t[(len(t) - 1) // 2] + t[len(t) // 2]) / 2:.0f}")
        print(f"    {name}: " + " / ".join(med))
        kurz[name] = float(med[3]) < float(med[2])
    print(f"  median output tokens lower with both than with room to reason alone: {sum(kurz[m] for m in ACHT)} of 8"
          f"{'; Qwen4-35B-A3B ' + ('lower' if kurz['Qwen4-35B-A3B'] else 'not lower') if Q else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
