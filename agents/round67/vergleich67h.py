#!/usr/bin/env python3
"""Trial 67 B and C on Harrysole against the cloud: the same 148 prompts, one run, haiku, sonnet and opus through the
CLI with its own system text; in the cloud with the organisation's guidelines before the question, on Harrysole without.

    python3 agents/round67/vergleich67h.py HARRYSOLE_MELDEN_JSON

HARRYSOLE_MELDEN_JSON: the melden.json (or round67/serie-harrysole.json.gz) of `melden.py auswerten OUT/fragen67 <serie>` on Harrysole's result.json files.
Compared with run 1 of the cloud series (round67/serie-BC.json.gz), buyer by buyer, over the buyers valid in both (a
series ended early has fewer). Prints per model and rule the counts of statements equal to the true figures, the
difference Harrysole less cloud in points with a 95 % interval (2000 draws of the buyers, seeded, as vergleich67.py),
C less B on each side over the buyers Harrysole has under both rules, and the median input tokens of a call.

Checks: Harrysole has only run-1 and only cases of the cloud series; every model has rows.
"""
from __future__ import annotations

import gzip
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from vergleich67 import CLAUDE, differenz, kaeufer, lesen, zaehlung  # noqa: E402

REGELN = ["pivot", "pay-as-bid"]


def main(argv):
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    h = json.load(gzip.open(argv[0]) if argv[0].endswith(".gz") else open(argv[0]))
    w = lesen("round67/serie-BC.json.gz")
    faelle = {r["case"] for r in w["rows"]}
    assert {r["run"] for r in h["rows"]} == {"run-1"}, "Harrysole: only run-1 expected"
    assert {r["case"] for r in h["rows"]} <= faelle, "Harrysole: a case not in the cloud series"
    print("| model | rule | buyers in both | Harrysole | cloud run 1 | Harrysole less cloud, points (95 %) |")
    print("|---|---|---|---|---|---|")
    for m in CLAUDE:
        hr = {g: [r for r in h["rows"] if r["bidder"] == m and r["rule"] == g] for g in REGELN}
        assert any(hr.values()), f"Harrysole: no rows for {m}"
        for i, g in enumerate(REGELN):
            hk = {kaeufer(r["case"]) for r in hr[g] if "invalid" not in r}
            wr = [r for r in w["rows"] if r["bidder"] == m and r["rule"] == g and r["run"] == "run-1"]
            wk = {kaeufer(r["case"]) for r in wr if "invalid" not in r}
            beide = hk & wk
            a = [r for r in wr if kaeufer(r["case"]) in beide and "invalid" not in r]
            b = [r for r in hr[g] if kaeufer(r["case"]) in beide and "invalid" not in r]
            if not beide:
                print(f"| {m} | {g} | 0 | – | – | – |")
                continue
            ha, na = zaehlung(a)
            hb, nb = zaehlung(b)
            d, lo, hi, n = differenz(a, b, 6700 + 10 * CLAUDE.index(m) + i)
            print(f"| {m} | {g} | {n} | {hb} of {nb} | {ha} of {na} | {d:+.2f} ({lo:+.2f} to {hi:+.2f}) |")
    print()
    print("C less B, over the buyers Harrysole has valid under both rules:")
    for m in CLAUDE:
        teile = []
        hm = [r for r in h["rows"] if r["bidder"] == m and "invalid" not in r]
        hk = {kaeufer(r["case"]) for r in hm if r["rule"] == "pivot"} & {kaeufer(r["case"]) for r in hm if r["rule"] == "pay-as-bid"}
        for name, rows in (("Harrysole", hm),
                           ("cloud run 1", [r for r in w["rows"] if r["bidder"] == m and r["run"] == "run-1"])):
            rows = [r for r in rows if kaeufer(r["case"]) in hk]
            p = [r for r in rows if r["rule"] == "pivot" and "invalid" not in r]
            c = [r for r in rows if r["rule"] == "pay-as-bid" and "invalid" not in r]
            if not p or not c:
                teile.append(f"{name} –")
                continue
            d, lo, hi, n = differenz(p, c, 6750 + CLAUDE.index(m))
            teile.append(f"{name} {d:+.2f} ({lo:+.2f} to {hi:+.2f}, {n} buyers)")
        print(f"  {m}: " + "; ".join(teile))
    print()
    print("Median input tokens per call (input, cache creation and cache read, as melden.py counts them), cloud run 1 less Harrysole:")
    for m in CLAUDE:
        teile = []
        for g in REGELN:
            a = statistics.median(r["inputTokens"] for r in w["rows"] if r["bidder"] == m and r["rule"] == g and r["run"] == "run-1")
            b = statistics.median(r["inputTokens"] for r in h["rows"] if r["bidder"] == m and r["rule"] == g)
            teile.append(f"{g} {a} less {b} = {a - b:+.1f}")
        print(f"  {m}: " + "; ".join(teile))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
