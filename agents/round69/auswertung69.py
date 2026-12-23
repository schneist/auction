#!/usr/bin/env python3
"""Trial 69: haiku, sonnet and opus once more without their tool's system text and without an organisation's guidelines,
on Harrysole (3624 calls, 22 December). What trial 63 B left out: the controls, the two other payment rules on 16
large rounds, and the contracts of trial 67. Order and predictions: ase CLAUDE_O71_20261222.md, before the first call.

    python3 agents/round69/auswertung69.py packen EVAL RAW69 RAW63   EVAL/<part>/melden.json (melden.py and melden_gross.py
                                                                     auswerten) and the thinking tokens of the raw answers
                                                                     (RAW69: serie/, RAW63: round63/harrysole/serie)
                                                                     -> <part>.json.gz and denken63.json.gz
    python3 agents/round69/auswertung69.py ziel [FILE ...]           own orders where they are not a best statement (kontrolle61.py),
                                                                     without the texts and, as a check, with them
    python3 agents/round69/auswertung69.py [FILE ...]                the tables; exit 1 if a row is not in a FILE

Compared are the same buyers and the same numbers of runs of the earlier trials, there with the tool's text and the
guidelines: 61 (small, 3 runs), 42 and 45 (large, run 1, the 123 buyers of 16 rounds), 67 (contracts: run 1 of 3 there,
1 here). Different are the texts, the account, the day and the version of the tool, together. Differences in points with
95 % intervals from drawing the rounds again (2000 draws, seeded); the prediction was at most 10 points either way.

Second way (L#27): the earlier counts over all their buyers and runs are those of Tables 2, 9 and 10 (tabellen_artikel.py,
vergleich67.py); the counts here equal the summary that melden.py wrote.
"""
import gzip
import json
import random
import re
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import tabellen_artikel as ta  # noqa: E402

CLAUDE = ["haiku", "sonnet", "opus"]
PARTS = ["kontrollen", "g42", "g45", "vertraege-A", "vertraege-BC", "vertraege-D"]
FOLDER = {"g42": "gross", "g45": "gross"}
DRAWS = 2000


def schreiben(name, data):
    with open(HERE / name, "wb") as f, gzip.GzipFile(filename="", fileobj=f, mode="wb", mtime=0) as g:
        g.write(json.dumps(data, sort_keys=True).encode())


def packen(ev, raw69, raw63):
    tokens = lambda p: json.loads(p.read_text())["usage"]["output_tokens_details"]["thinking_tokens"]
    n = 0
    for part in PARTS:
        d = json.loads((ev / part / "melden.json").read_text())
        for r in d["rows"]:
            r["thinkingTokens"] = tokens(raw69 / FOLDER.get(part, part) / r["bidder"] / r["case"] / r["run"] / "result.json")
        schreiben(f"{part}.json.gz", d)
        n += len(d["rows"])
    th = [{"bidder": m, "case": p.parent.parent.name, "run": p.parent.name, "thinkingTokens": tokens(p)}
          for m in CLAUDE for p in sorted((raw63 / m).glob("*/run-*/result.json"))]
    schreiben("denken63.json.gz", th)
    print(f"{n} answers, {len(th)} of trial 63 B")


def ziel(files):
    import kontrolle61
    import melden
    spec = json.loads((HERE.parent / "round61/spec.json").read_text())
    notbest = kontrolle61.nicht_beste({"spec": spec, "rounds": melden.draw(spec)})
    old, new = (kontrolle61.ziel(d["rows"], notbest) for d in (ta.lies("round61/serie.json"), ta.lies("round69/kontrollen.json.gz")))
    assert "| haiku | pivot-doppelt | 16 | 44 of 48 |" in "\n".join(old), "second way: trial 61"
    old, new = ([t[0].replace("| model |", f"| model, {w} |"), *t[1:]] for w, t in (("with the texts", old), ("without the texts", new)))
    print("\n".join(old) + "\n\n" + "\n".join(new))
    return pruefen(files, old + new)


def pruefen(files, lines):
    rc = 0
    for f in files:
        missing = [x for x in lines if x not in Path(f).read_text()]
        print(f"{Path(f).name}: {len(missing)} lines missing" if missing else f"{Path(f).name}: the tables stand there as printed", file=sys.stderr)
        rc = rc or int(bool(missing))
    return rc


def runde(case):
    return re.sub(r"-k\d+-.*$", "", case)


def ok(rows):
    return [r for r in rows if "invalid" not in r]


def zahl(rows):
    return f"{sum(r['honest'] for r in ok(rows))} of {len(ok(rows))}"


def pm(x):
    return f"{x:+.2f}"


def differenz(new, old, seed):
    """Share of own orders, new less old, in points, over the buyers valid in both; the rounds drawn again."""
    def je(rows):
        d = {}
        for r in ok(rows):
            h, n = d.get(r["case"], (0, 0))
            d[r["case"]] = (h + r["honest"], n + 1)
        return d
    a, b = je(new), je(old)
    rounds = {}
    for c in sorted(set(a) & set(b)):
        x = rounds.setdefault(runde(c), [0, 0, 0, 0])
        for i, v in enumerate((*a[c], *b[c])):
            x[i] += v
    v = [rounds[k] for k in sorted(rounds)]
    def d(sample):
        s = [sum(x[i] for x in sample) for i in range(4)]
        return 100 * s[0] / s[1] - 100 * s[2] / s[3]
    rng = random.Random(seed)
    w = sorted(d([rng.choice(v) for _ in v]) for _ in range(DRAWS))
    return d(v), w[49], w[1949], len(v)


def median(rows):
    return f"{statistics.median(r['statedValueOfTruePct'] for r in ok(rows)):.1f}"


def surplus(joint, m, rule, runs=None, rounds=None):
    j = [x for x in joint if x["bidder"] == m and x["rule"] == rule and (runs is None or x["run"] in runs) and (rounds is None or x["round"] in rounds)]
    return f"{100 * sum(x['surplus'] for x in j) / sum(x['honestSurplus'] for x in j):.2f} ({len(j)})" if j else "–"


def main(files):
    parts = {p: ta.lies(f"round69/{p}.json.gz") for p in PARTS}
    k61, k63, g42, g45 = ta.lies("round61/serie.json"), ta.lies("round63/harrysole/melden-klein.json.gz"), ta.lies("round42/serie.json"), ta.lies("round45/serie.json")
    g63 = ta.lies("round63/harrysole/melden-gross.json.gz")
    v67 = {a: ta.lies(f"round67/serie-{a}.json.gz") for a in ("A", "BC", "D")}
    assert ta.eigen(k61, "opus", "ohne-regel") == "203 of 222" and ta.eigen(g42, "haiku", "pay-as-bid") == "198 of 594" and ta.eigen(g45, "opus", "list-price") == "48 of 595", "second way: Tables 2 and 9"
    assert zahl([r for r in v67["A"]["rows"] if r["bidder"] == "sonnet"]) == "214 of 222", "second way: Table 10"
    for part, d in parts.items():
        for m in CLAUDE:
            for rule in sorted({r["rule"] for r in d["rows"]}):
                sm = [x for x in d["summary"] if x["bidder"] == m and x["rule"] == rule and x["group"] != "alle"]
                rows = [r for r in d["rows"] if r["bidder"] == m and r["rule"] == rule]
                assert sum(x["honest"] for x in sm) == sum(r["honest"] for r in ok(rows)) and sum(x["statements"] for x in sm) == len(rows), ("second way: summary", part, m, rule)
    big = {r["case"] for r in parts["g42"]["rows"]} | {r["case"] for r in parts["g45"]["rows"]}
    assert len(big) == 246
    pick = lambda d, m, rule, runs=None, cases=None: [r for r in d["rows"] if r["bidder"] == m and r["rule"] == rule and (runs is None or r["run"] in runs) and (cases is None or r["case"] in cases)]
    one = {"run-1"}
    # text, rule, with the texts (rows), without (rows)
    arms = [("small: the pivot payment (trial 63 B)", "pivot", lambda m, r: pick(k61, m, r), lambda m, r: pick(k63, m, r)),
            ("small: no payment described (trial 63 B)", "ohne-regel", lambda m, r: pick(k61, m, r), lambda m, r: pick(k63, m, r)),
            ("small: the inert sentence", "pivot-vermerk", lambda m, r: pick(k61, m, r), lambda m, r: pick(parts["kontrollen"], m, r)),
            ("small: twice the pivot payment", "pivot-doppelt", lambda m, r: pick(k61, m, r), lambda m, r: pick(parts["kontrollen"], m, r)),
            ("small: half the pivot payment", "pivot-halb", lambda m, r: pick(k61, m, r), lambda m, r: pick(parts["kontrollen"], m, r)),
            ("large, 16 rounds: pay-as-bid", "pay-as-bid", lambda m, r: pick(g42, m, r, one, big), lambda m, r: pick(parts["g42"], m, r)),
            ("large, 16 rounds: list prices", "list-price", lambda m, r: pick(g45, m, r, one, big), lambda m, r: pick(parts["g45"], m, r)),
            ("contracts, single amounts (A)", "pivot", lambda m, r: pick(v67["A"], m, r, one), lambda m, r: pick(parts["vertraege-A"], m, r)),
            ("contracts, parts, pivot (B)", "pivot", lambda m, r: pick(v67["BC"], m, r, one), lambda m, r: pick(parts["vertraege-BC"], m, r)),
            ("contracts, parts, charged as stated (C)", "pay-as-bid", lambda m, r: pick(v67["BC"], m, r, one), lambda m, r: pick(parts["vertraege-BC"], m, r)),
            ("contracts, work out the figures (D)", "pivot", lambda m, r: pick(v67["D"], m, r, one), lambda m, r: pick(parts["vertraege-D"], m, r))]
    t1 = ["| question | model | own orders, with the texts | without | without less with, points (95 %) | median worth stated, %: with | without |", "|---|---|---|---|---|---|---|"]
    within = clear = cells = all_beyond = edge = 0
    beyond = []
    for i, (name, rule, old, new) in enumerate(arms):
        for m in CLAUDE:
            o, n = old(m, rule), new(m, rule)
            assert o and n, (name, m)
            d, lo, hi, _ = differenz(n, o, f"v69-{i}-{m}")
            t1.append(f"| {name} | {m} | {zahl(o)} | {zahl(n)} | {pm(d)} ({pm(lo)} to {pm(hi)}) | {median(o)} | {median(n)} |")
            all_beyond += abs(d) > 10
            if i >= 2:
                share = [100 * sum(x["honest"] for x in ok(z)) / len(ok(z)) for z in (o, n)]
                edge += abs(d) <= 10 and (min(share) >= 90 or max(share) <= 10)
                cells += 1
                within += abs(d) <= 10
                clear += lo > 0 or hi < 0
                if abs(d) > 10:
                    beyond.append(f"{name}, {m} {pm(d)}")
    print("\n".join(t1))
    print(f"\nprediction, at most 10 points either way: {within} of {cells} cells of trial 69; beyond: {'; '.join(beyond) or 'none'}")
    print(f"with the two questions of trial 63 B: {all_beyond} of {3 * len(arms)} beyond 10 points; of the {within}, {edge} have both shares at 90 % or more or both at 10 % or less")
    print(f"interval without zero: {clear} of {cells} (each alone, not at once)")
    bad = [r for d in parts.values() for r in d["rows"] if "invalid" in r]
    print(f"answers not valid: {len(bad)} of {sum(len(d['rows']) for d in parts.values())}: " + "; ".join(f"{r['bidder']} {r['case']} {r['run']}: {r['invalid']}" for r in bad))
    t2 = ["| surplus when all buyers of a round state at once, % of the optimum (round-runs) | model | with the texts | without |", "|---|---|---|---|"]
    rounds = {r["round"] for r in parts["g42"]["rows"]}
    assert len(rounds) == 16
    for name, rule, old, new, runs, rr in [("large, 16 rounds: pivot (trial 63 B)", "pivot", g42, g63, one, rounds), ("large, 16 rounds: pay-as-bid", "pay-as-bid", g42, parts["g42"], one, rounds), ("large, 16 rounds: list prices", "list-price", g45, parts["g45"], one, rounds),
                                           ("contracts, single amounts (A)", "pivot", v67["A"], parts["vertraege-A"], one, None), ("contracts, parts, pivot (B)", "pivot", v67["BC"], parts["vertraege-BC"], one, None),
                                           ("contracts, parts, charged as stated (C)", "pay-as-bid", v67["BC"], parts["vertraege-BC"], one, None)]:
        for m in CLAUDE:
            t2.append(f"| {name} | {m} | {surplus(old['joint'], m, rule, runs, rr)} | {surplus(new['joint'], m, rule)} |")
    print("\n" + "\n".join(t2))
    # answers without thinking
    honest = {(r["bidder"], r["case"], r["run"]): r.get("honest") for d in (k63, g63) for r in d["rows"]}
    t3 = ["| question, without the texts | model | answers | without thinking tokens | of them own orders | with thinking: own orders |", "|---|---|---|---|---|---|"]
    small_rounds = {r["case"] for r in k63["rows"]}
    th = {}
    for r in ta.lies("round69/denken63.json.gz"):
        key = (r["bidder"], r["case"], r["run"])
        assert key in honest, ("trial 63 B: an answer without evaluation", key)
        name = "small, no payment described" if r["case"].endswith("-ohne-regel") else "small, pivot" if r["case"] in small_rounds else "large, 16 rounds, pivot"
        th.setdefault((name, r["bidder"]), []).append((r["thinkingTokens"], honest[key]))
    label = {("kontrollen", "pivot-vermerk"): "small, inert sentence", ("kontrollen", "pivot-doppelt"): "small, twice the payment", ("kontrollen", "pivot-halb"): "small, half the payment",
             ("g42", "pay-as-bid"): "large, 16 rounds, pay-as-bid", ("g45", "list-price"): "large, 16 rounds, list prices", ("vertraege-A", "pivot"): "contracts A", ("vertraege-BC", "pivot"): "contracts B",
             ("vertraege-BC", "pay-as-bid"): "contracts C", ("vertraege-D", "pivot"): "contracts D"}
    for part in PARTS:
        for r in parts[part]["rows"]:
            th.setdefault((label[part, r["rule"]], r["bidder"]), []).append((r["thinkingTokens"], r.get("honest")))
    names = ["small, pivot", "small, no payment described", "large, 16 rounds, pivot"] + list(label.values())
    for name in names:
        for m in CLAUDE:
            v = th[name, m]
            null = [h for x, h in v if x == 0]
            if null:
                t3.append(f"| {name} | {m} | {len(v)} | {len(null)} | {sum(h is True for h in null)} | {sum(h is True for x, h in v if x)} of {len(v) - len(null)} |")
    print("\n" + "\n".join(t3))
    t4 = ["| contracts in parts: charged as stated less pivot (C less B), points (95 %) | with the texts, run 1 | without |", "|---|---|---|"]
    for m in CLAUDE:
        cells = []
        for w, d in (("with", v67["BC"]), ("without", parts["vertraege-BC"])):
            b, c = ([dict(r, case=r["case"].removesuffix("-" + rule)) for r in pick(d, m, rule, one)] for rule in ("pivot", "pay-as-bid"))
            x = differenz([dict(r, case=r["case"] + "-x") for r in c], [dict(r, case=r["case"] + "-x") for r in b], f"v69-cb-{w}-{m}")
            cells.append(f"{pm(x[0])} ({pm(x[1])} to {pm(x[2])})")
        t4.append(f"| {m} | {cells[0]} | {cells[1]} |")
    print("\n" + "\n".join(t4))
    print(f"no answer without thinking tokens: the other {len(names) * 3 - (len(t3) - 2)} of {len(names) * 3} pairs of question and model")
    return pruefen(files, t1 + t2 + t3 + t4)


if __name__ == "__main__":
    if sys.argv[1:2] == ["packen"] and len(sys.argv) == 5:
        packen(*map(Path, sys.argv[2:]))
    elif sys.argv[1:2] == ["ziel"]:
        sys.exit(ziel(sys.argv[2:]))
    elif sys.argv[1:2] != ["packen"]:
        sys.exit(main(sys.argv[1:]))
    else:
        sys.exit(__doc__)
