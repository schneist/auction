#!/usr/bin/env python3
"""The rest of Tables 2 and 9 without the tool's text and the guidelines: haiku, sonnet and opus on the 472 buyers of the
large rounds that trials 63 B and 69 left out (pivot, pay-as-bid, list prices, 1 run) and on pay-as-bid on the small rounds
(3 runs); 4914 calls on 24 December from a cloud session, not from Harrysole. Order and predictions: ase
CLAUDE_O71_20261224.md, before the first call.

    python3 agents/round69/auswertung_rest.py packen EVAL RAW   EVAL/<g35|g42|g45>-<model>-<rule>/melden.json (melden.py and
                                                                melden_gross.py auswerten; the large ones over all 595 buyers,
                                                                the 123 of Harrysole included) and RAW = serie/ -> rest.json.gz
    python3 agents/round69/auswertung_rest.py [FILE ...]        the tables; exit 1 if a row is not in a FILE

The 16 rounds of trials 63 B and 69 are whole rounds, so in no round do answers of the two places meet. Differences in points
with 95 % intervals from drawing the rounds again (auswertung69.py). Second way (L#27): the answers and joint clearings of
the 16 rounds, evaluated here again, equal what trials 63 B and 69 stored; the counts with the texts are those of Tables 2 and 9.
"""
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import auswertung69 as a69  # noqa: E402
import tabellen_artikel as ta  # noqa: E402
from auswertung69 import CLAUDE, differenz, median, ok, pm, zahl  # noqa: E402

TEIL = {("g35", "pay-as-bid"): "klein-bid", ("g42", "pivot"): "rest-pivot", ("g42", "pay-as-bid"): "rest-bid", ("g45", "list-price"): "rest-liste"}
SOLL = {"klein-bid": 222, "rest-pivot": 472, "rest-bid": 472, "rest-liste": 472}


def alt():
    """Rows and joint clearings that trials 63 B and 69 stored for the 16 rounds."""
    d = {"pivot": ta.lies("round63/harrysole/melden-gross.json.gz"), "pay-as-bid": ta.lies("round69/g42.json.gz"), "list-price": ta.lies("round69/g45.json.gz")}
    return {k: {"rows": [r for r in v["rows"] if r["rule"] == k], "joint": [j for j in v["joint"] if j["rule"] == k]} for k, v in d.items()}


def packen(ev, raw):
    old, rows, joint = alt(), [], []
    for (g, rule), teil in TEIL.items():
        for m in CLAUDE:
            d = json.loads((ev / f"{g}-{m}-{rule}" / "melden.json").read_text())
            assert {(r["bidder"], r["rule"]) for r in d["rows"]} == {(m, rule)}
            here = {p.parent.parent.name for p in (raw / teil / m).glob("*/run-*/result.json")}
            new = [r for r in d["rows"] if r["case"] in here]
            assert len(new) == SOLL[teil], (teil, m, len(new))
            for r in new:
                p = raw / teil / m / r["case"] / r["run"] / "result.json"
                rows.append(dict(r, part=teil, thinkingTokens=json.loads(p.read_text())["usage"]["output_tokens_details"]["thinking_tokens"]))
            if g != "g35":
                key = lambda r: {k: r.get(k) for k in ("case", "honest", "gain", "surplusLost", "statedValueOfTruePct", "invalid")}
                was = sorted((key(r) for r in old[rule]["rows"] if r["bidder"] == m), key=lambda x: x["case"])
                now = sorted((key(r) for r in d["rows"] if r["case"] not in here), key=lambda x: x["case"])
                assert was == now and len(was) == 123, ("second way: the 123 buyers", m, rule)
                j16 = {j["round"]: j["surplus"] for j in old[rule]["joint"] if j["bidder"] == m}
                assert len(j16) == 16 and all(j["surplus"] == j16[j["round"]] for j in d["joint"] if j["round"] in j16), ("second way: 16 rounds", m, rule)
            joint += [dict(j, part=teil) for j in d["joint"]]
    a69.schreiben("rest.json.gz", {"rows": rows, "joint": joint})
    print(f"{len(rows)} answers, {len(joint)} joint clearings")


def anteil(j):
    return 100 * sum(x["surplus"] for x in j) / sum(x["honestSurplus"] for x in j)


def flaeche(new, old, seed):
    """Surplus of the optimum, new less old, in points, over the round-runs valid in both; the rounds drawn again."""
    a, b = ({(x["round"], x["run"]): x for x in j} for j in (new, old))
    rr = {}
    for k in sorted(set(a) & set(b)):
        assert a[k]["honestSurplus"] == b[k]["honestSurplus"], k
        v = rr.setdefault(k[0], [0, 0, 0])
        v[0] += a[k]["surplus"]; v[1] += b[k]["surplus"]; v[2] += a[k]["honestSurplus"]
    v = [rr[k] for k in sorted(rr)]
    d = lambda s: 100 * (sum(x[0] for x in s) - sum(x[1] for x in s)) / sum(x[2] for x in s)
    rng = random.Random(seed)
    w = sorted(d([rng.choice(v) for _ in v]) for _ in range(a69.DRAWS))
    return d(v), w[49], w[1949]


def main(files):
    neu, old16 = ta.lies("round69/rest.json.gz"), alt()
    k35, g42, g45 = ta.lies("round35/serie.json"), ta.lies("round42/serie.json"), ta.lies("round45/serie.json")
    assert ta.eigen(g42, "haiku", "pay-as-bid") == "198 of 594" and ta.eigen(g45, "opus", "list-price") == "48 of 595", "second way: Table 2"
    pick = lambda rows, m, rule: [r for r in rows if r["bidder"] == m and r["rule"] == rule]
    t1 = ["| question | model | own orders, with the texts | without | without less with, points (95 %) | median worth stated, %: with | without |", "|---|---|---|---|---|---|---|"]
    t2 = ["| surplus when all buyers of a round state at once, % of the optimum (round-runs) | model | with the texts | without | without less with, points (95 %) |", "|---|---|---|---|---|"]
    t3 = ["| own orders without the texts, % | model | 123 buyers, Harrysole | 472 buyers, cloud session | with the texts: the 123 | the 472 |", "|---|---|---|---|---|---|"]
    drin, haiku, pivot, gross = [], [], [], []
    pct = lambda rows: f"{100 * sum(r['honest'] for r in ok(rows)) / len(ok(rows)):.1f}"
    for (g, rule), teil in TEIL.items():
        src = {"g35": k35, "g42": g42, "g45": g45}[g]
        name = {"pivot": "pivot", "pay-as-bid": "pay-as-bid", "list-price": "list prices"}[rule]
        for m in CLAUDE:
            cloud = [r for r in neu["rows"] if r["part"] == teil and r["bidder"] == m]
            old = pick(src["rows"], m, rule)
            if g == "g35":
                sets = [(f"small: {name}", old, cloud)]
            else:
                hs = pick(old16[rule]["rows"], m, rule)
                cases = {r["case"] for r in cloud}
                o472 = [r for r in old if r["case"] in cases]
                assert len(o472) == 472 and len(hs) + len(cloud) == 595
                sets = [(f"large, the 64 rounds: {name}", o472, cloud), (f"large, all 80 rounds: {name}", old, hs + cloud)]
                t3.append(f"| {name} | {m} | {pct(hs)} | {pct(cloud)} | {pct([r for r in old if r['case'] not in cases])} | {pct(o472)} |")
            for i, (n, o, w) in enumerate(sets):
                d, lo, hi, k = differenz(w, o, f"rest-{teil}-{i}-{m}")
                t1.append(f"| {n} | {m} | {zahl(o)} | {zahl(w)} | {pm(d)} ({pm(lo)} to {pm(hi)}) | {median(o)} | {median(w)} |")
                if i == 0:
                    if rule == "pivot":
                        pivot.append((m, sum(r["honest"] for r in ok(w)), len(ok(w))))
                    elif m == "haiku" and g != "g35":
                        haiku.append((name, d))
                    else:
                        drin.append((n, m, d))
            jn = [j for j in neu["joint"] if j["part"] == teil and j["bidder"] == m]
            jo = [j for j in src["joint"] if j["bidder"] == m and j["rule"] == rule]
            d, lo, hi = flaeche(jn, jo, f"rest-j-{teil}-{m}")
            if g != "g35":
                gross.append((abs(d), lo > 0 or hi < 0, f"{name}, {m}"))
            t2.append(f"| {'small' if g == 'g35' else 'large, all 80 rounds'}: {name} | {m} | {anteil(jo):.2f} ({len(jo)}) | {anteil(jn):.2f} ({len(jn)}) | {pm(d)} ({pm(lo)} to {pm(hi)}) |")
    print("\n".join(t1) + "\n\n" + "\n".join(t2) + "\n\n" + "\n".join(t3))
    print("\nprediction, at least 99 % own orders under the pivot rule on the 472: " + "; ".join(f"{m} {h} of {n}, {'held' if h >= .99 * n else 'missed'}" for m, h, n in pivot))
    print(f"prediction, at most 10 points either way: {sum(abs(d) <= 10 for _, _, d in drin)} of {len(drin)}; beyond: " + ("; ".join(f"{n}, {m} {pm(d)}" for n, m, d in drin if abs(d) > 10) or "none"))
    print("prediction, haiku fewer own orders on the 472: " + "; ".join(f"{n} {pm(d)}, {'held' if d < 0 else 'missed'}" for n, d in haiku))
    print(f"surplus on the large rounds: largest move {max(gross)[0]:.2f} points ({max(gross)[2]}); interval without zero in {sum(x[1] for x in gross)} of {len(gross)} pairs of model and rule")
    bad = [r for r in neu["rows"] if "invalid" in r]
    print(f"answers not valid: {len(bad)} of {len(neu['rows'])}" + "".join(f"; {r['bidder']} {r['case']} {r['run']}: {r['invalid']}" for r in bad))
    for m in CLAUDE:
        z = [r for r in ok(neu["rows"]) if r["bidder"] == m and r["thinkingTokens"] == 0]
        print(f"{m}: {len(z)} answers without thinking tokens" + (", by part " + ", ".join(f"{t} {sum(r['part'] == t for r in z)} ({sum(r['honest'] for r in z if r['part'] == t)} own)" for t in SOLL) if z else ""))
    return a69.pruefen(files, t1 + t2 + t3)


if __name__ == "__main__":
    if sys.argv[1:2] == ["packen"] and len(sys.argv) == 4:
        packen(*map(Path, sys.argv[2:]))
    elif sys.argv[1:2] != ["packen"]:
        sys.exit(main(sys.argv[1:]))
    else:
        sys.exit(__doc__)
