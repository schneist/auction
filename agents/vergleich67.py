#!/usr/bin/env python3
"""Trial 67: the buyer's figures from contracts. Per model and arm, how many valid statements equal the true figures,
against the baselines with given figures on the same 74 buyers and three runs.

    python3 agents/vergleich67.py [--readme]

Reads round67/serie-<arm>.json.gz (the melden.json of `melden.py auswerten` for the arms A, BC, D, E) and the baselines
round61/serie.json (haiku, sonnet, opus, pivot), round62/serie-small.json.gz (the eight, pivot) and round35/serie.json
(haiku, sonnet, opus, pay-as-bid). Prints a table of counts, the joint surplus (all buyers of a round at once) and, per
model, the differences A less given, B less A, C less B and (the eight) C less E in points with a 95 % interval from 2000 draws of the 74 buyers (seeded).
With --readme it checks that the table stands so in README.md.

Checks: every arm has 74 buyers and three runs per model (no case missing); a baseline row is counted only for the
cases of its rule.
"""
from __future__ import annotations

import gzip
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLAUDE = ["haiku", "sonnet", "opus"]
ACHT = ["kimi-k2.5", "glm-5", "deepseek-v3.2", "qwen3-235b", "nova-pro", "mistral-large-3", "gpt-oss-120b", "gemma3-27b"]
DRAWS = 2000


def lesen(p):
    p = HERE / p
    return json.load(gzip.open(p) if p.suffix == ".gz" else open(p))


def zeilen(daten, rule, bidder):
    return [r for r in daten["rows"] if r["rule"] == rule and r["bidder"] == bidder]


def kaeufer(case):
    """The buyer of a case: the round and k<n>, without the rule."""
    return case.rsplit("-", 1)[0] if case.endswith("-pivot") else case.split("-pay-as-bid")[0]


def zaehlung(rows):
    ok = [r for r in rows if "invalid" not in r]
    return sum(r["honest"] for r in ok), len(ok)


def zelle(rows):
    if not rows:
        return "–"
    h, n = zaehlung(rows)
    return f"{h} of {n} ({100 * h / n:.1f} %)" if n else "0 valid"


def anteil_je_kaeufer(rows):
    out = {}
    for r in rows:
        if "invalid" in r:
            continue
        k = kaeufer(r["case"])
        h, n = out.get(k, (0, 0))
        out[k] = (h + r["honest"], n + 1)
    return out


def differenz(rows_a, rows_b, seed):
    """Points of B less A, over the buyers valid in both, with a 95 % interval from drawing the buyers again."""
    a, b = anteil_je_kaeufer(rows_a), anteil_je_kaeufer(rows_b)
    ks = sorted(set(a) & set(b))
    def d(sample):
        ha = sum(a[k][0] for k in sample); na = sum(a[k][1] for k in sample)
        hb = sum(b[k][0] for k in sample); nb = sum(b[k][1] for k in sample)
        return 100 * hb / nb - 100 * ha / na
    rng = random.Random(seed)
    werte = sorted(d([rng.choice(ks) for _ in ks]) for _ in range(DRAWS))
    return d(ks), werte[49], werte[1949], len(ks)


def gemeinsam(daten, rule, bidder):
    j = [x for x in daten["joint"] if x["rule"] == rule and x["bidder"] == bidder]
    if not j:
        return "–"
    return f"{100 * sum(x['surplus'] for x in j) / sum(x['honestSurplus'] for x in j):.2f} ({len(j)})"


def main(argv):
    arm = {a: lesen(f"round67/serie-{a}.json.gz") for a in ("A", "BC", "D", "E")}
    b61, b62, b35 = lesen("round61/serie.json"), lesen("round62/serie-small.json.gz"), lesen("round35/serie.json")
    for name, daten, regeln, modelle in (("A", arm["A"], ["pivot"], CLAUDE + ACHT), ("BC", arm["BC"], ["pivot", "pay-as-bid"], CLAUDE + ACHT),
                                         ("D", arm["D"], ["pivot"], CLAUDE + ACHT), ("E", arm["E"], ["pay-as-bid"], ACHT)):
        for m in modelle:
            for rule in regeln:
                rows = zeilen(daten, rule, m)
                assert len(rows) == 222 and len({kaeufer(r["case"]) for r in rows}) == 74, (name, m, rule, len(rows))
    tabelle = ["| model | given, pivot | A contracts, pivot | B parts, pivot | D work out | given, pay-as-bid | C parts, pay-as-bid |",
               "|---|---|---|---|---|---|---|"]
    for m in CLAUDE + ACHT:
        basis = zeilen(b61 if m in CLAUDE else b62, "pivot", m)
        bezahlt = zeilen(b35, "pay-as-bid", m) if m in CLAUDE else zeilen(arm["E"], "pay-as-bid", m)
        tabelle.append(f"| {m} | {zelle(basis)} | {zelle(zeilen(arm['A'], 'pivot', m))} | {zelle(zeilen(arm['BC'], 'pivot', m))} | "
                       f"{zelle(zeilen(arm['D'], 'pivot', m))} | {zelle(bezahlt)} | {zelle(zeilen(arm['BC'], 'pay-as-bid', m))} |")
    print("\n".join(tabelle))
    print()
    print("| model | joint surplus % (round-runs): A | B | C |")
    print("|---|---|---|---|")
    for m in CLAUDE + ACHT:
        print(f"| {m} | {gemeinsam(arm['A'], 'pivot', m)} | {gemeinsam(arm['BC'], 'pivot', m)} | {gemeinsam(arm['BC'], 'pay-as-bid', m)} |")
    print()
    for m in CLAUDE + ACHT:
        basis = zeilen(b61 if m in CLAUDE else b62, "pivot", m)
        bezahlt = zeilen(b35, "pay-as-bid", m) if m in CLAUDE else zeilen(arm["E"], "pay-as-bid", m)
        ag = differenz(basis, zeilen(arm["A"], "pivot", m), f"v67-ag-{m}")
        gg = differenz(basis, bezahlt, f"v67-gg-{m}")
        print(f"{m}: A less given {ag[0]:.2f} points ({ag[1]:.2f} to {ag[2]:.2f}, {ag[3]} buyers); "
              f"given, pay-as-bid less given, pivot {gg[0]:.2f} points ({gg[1]:.2f} to {gg[2]:.2f}, {gg[3]} buyers)")
    print()
    for m in CLAUDE + ACHT:
        ba = differenz(zeilen(arm["A"], "pivot", m), zeilen(arm["BC"], "pivot", m), f"v67-ba-{m}")
        cb = differenz(zeilen(arm["BC"], "pivot", m), zeilen(arm["BC"], "pay-as-bid", m), f"v67-cb-{m}")
        print(f"{m}: B less A {ba[0]:.2f} points ({ba[1]:.2f} to {ba[2]:.2f}, {ba[3]} buyers); "
              f"C less B {cb[0]:.2f} points ({cb[1]:.2f} to {cb[2]:.2f}, {cb[3]} buyers)")
    print()
    for m in ACHT:  # E and C ran on the same day: parts against given figures under pay-as-bid
        ce = differenz(zeilen(arm["E"], "pay-as-bid", m), zeilen(arm["BC"], "pay-as-bid", m), f"v67-ce-{m}")
        print(f"{m}: C less E {ce[0]:.2f} points ({ce[1]:.2f} to {ce[2]:.2f}, {ce[3]} buyers)")
    if "--readme" in argv:
        text = (HERE / "README.md").read_text()
        assert "\n".join(tabelle) in text, "the table of trial 67 does not stand so in README.md"
        print("README: table as printed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
