#!/usr/bin/env python3
"""Tables 2 (tab4) and 5 (tab5) of the article (ase knowledge/o71/entwurf-paper1.md) and Tables S3a (tab3b), S39 (tab3), S40 (tab2) and S44 (tab5b) of its
supplement (zusatz-paper1.md), numbers after the rebuild of 27 December. No model calls.

    python3 agents/tabellen_artikel.py tab2|tab3|tab3b|tab4|tab5|tab5b [FILE ...]

tab2, the small rounds (30 rounds, 74 buyers): per model as called, own orders of the valid answers under the pivot
rule and where no payment is described, and the median stated worth in % of the true worth under twice and under half
the pivot payment. haiku, sonnet, opus with their tool's text: trial 61 (round61/serie.json, three runs); with the text
replaced: trial 63 B on Harrysole (round63/harrysole/melden-klein.json.gz, three runs); Gemini: round62/gemini (one
run; neon-high unfinished); the eight: trial 62 (round62/serie-small.json.gz, three runs); Qwen4-35B-A3B locally
(round62/llama/qwen4-35b-melden.json.gz, three runs, the texts pivot, ohne-regel, pivot-doppelt); opus and sonnet at
their low level in a second tool (round66/harrysole/agy-serie-melden.json.gz, one run, the 37 buyers without discount).

tab4, the 80 large rounds (595 buyers): per model, own orders of the valid answers under the three rules, and the true
surplus as a share of the optimum when all buyers of a round state at once, with the number of round-runs with every
answer valid in parentheses (of 80 a run).
haiku, sonnet, opus: trials 42 and 45, one run; gemini-hydrogen-low: trial 44 and round62/gemini (list prices), one
run; the eight: trial 62 (round62/large), three runs; Qwen4-35B-A3B locally, llama.cpp on an EC2 machine (21.12.), all
three rules, one run (round62/llama/qwen4-gross/qwen4-35b-ec2-v42.json.gz, -v45.json.gz).

tab3, the eight on the small rounds under the pivot rule: own orders as a share of the valid answers and the loss when
all state at once, in trial 62 (JSON only), trial 64 (the costs of time explained) and trial 65 (room to write out
reasoning).

tab3b, trial 68 on one day: the eight through the cloud API and Qwen4-35B-A3B on EC2, the small rounds under the pivot
rule, three runs, in four cells (no system text or a neutral one of 139 words, crossed with JSON only or room to write
out reasoning): own orders as a share of the valid answers, and the valid answers a0 / a1 / a2 / a3 (of 222).

Second way (L#27): tab4 gives the counts of Table 1 of the earlier draft (haiku 198 of 594 under pay-as-bid, sonnet 87
and opus 48 of 595 under list prices, surplus 92.81 % for haiku under pay-as-bid), asserted here. Rows from lists.
tab5, trial 76: the eight on the 80 large rounds under the pivot rule in three wordings of the question (one day, two runs), read from what
round76/auswertung76.py prints; † where the interval holds no zero with all 8 at once either.
tab5b, trial 75: the eight on the small rounds in four wordings (round75/serie-*.json.gz, one day, three runs).
With files, checks that every row stands in one of them as printed (L#39, L#53): Qwen4-35B-A3B of tab4 stands in the supplement.
"""
import gzip
import json
import statistics
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ACHT = ["kimi-k2.5", "glm-5", "deepseek-v3.2", "qwen3-235b", "nova-pro", "mistral-large-3", "gpt-oss-120b", "gemma3-27b"]
CLAUDE = ["haiku", "sonnet", "opus"]


def lies(rel):
    p = HERE / rel
    return json.loads(gzip.open(p).read() if p.suffix == ".gz" else p.read_text())


def eigen(d, m, rule):
    ok = [r for r in d["rows"] if r["bidder"] == m and r["rule"] == rule and "invalid" not in r]
    return f"{sum(r['honest'] for r in ok)} of {len(ok)}" if ok else "–"


def anteil(d, m, rule):
    ok = [r for r in d["rows"] if r["bidder"] == m and r["rule"] == rule and "invalid" not in r]
    return f"{100 * sum(r['honest'] for r in ok) / len(ok):.1f}" if ok else "–"


def median(d, m, rule):
    ok = [r["statedValueOfTruePct"] for r in d["rows"] if r["bidder"] == m and r["rule"] == rule and "invalid" not in r]
    return f"{statistics.median(ok):.1f}" if ok else "–"


def ueberschuss(d, m, rule):
    j = [x for x in d["joint"] if x["bidder"] == m and x["rule"] == rule]
    o = sum(x["honestSurplus"] for x in j)
    return f"{100 * sum(x['surplus'] for x in j) / o:.2f}" if o else "–"


def mit_zahl(d, m, rule):
    """The surplus and, in parentheses, over how many round-runs it is taken: those with every answer valid."""
    n = sum(1 for x in d["joint"] if x["bidder"] == m and x["rule"] == rule)
    return f"{ueberschuss(d, m, rule)} ({n})"


def verlust(d, m, rule):
    j = [x for x in d["joint"] if x["bidder"] == m and x["rule"] == rule]
    o = sum(x["honestSurplus"] for x in j)
    return f"{100 - 100 * sum(x['surplus'] for x in j) / o:.2f}" if o else "–"


def ohne_texte():
    """haiku, sonnet and opus on the small rounds without the tool's text: trial 63 B (pivot, no payment) and trial 69 (the controls)."""
    a, b = lies("round63/harrysole/melden-klein.json.gz"), lies("round69/kontrollen.json.gz")
    assert not {r["rule"] for r in a["rows"]} & {r["rule"] for r in b["rows"]}, "a question in both trials"
    return {"rows": a["rows"] + b["rows"], "joint": a["joint"] + b["joint"]}


def tab2():
    k61, k63 = lies("round61/serie.json"), ohne_texte()
    k62 = lies("round62/serie-small.json.gz")
    gem = {"gemini-hydrogen-low": lies("round62/gemini/hydrogen-low-fragen.json.gz"),
           "gemini-neon-high": lies("round62/gemini/neon-high-fragen.json.gz")}
    t = ["| model | called through | pivot: true statements | no payment described: true statements | twice the pivot payment: median % of worth | half: median % of worth |",
         "|---|---|---|---|---|---|"]
    zeilen = [(m, "its tool, with the tool's text", k61, m) for m in CLAUDE]
    zeilen += [(m, "its tool, text replaced", k63, m) for m in CLAUDE]
    zeilen += [(m, "second tool", d, m) for m, d in gem.items()]
    zeilen += [(m, "API", k62, m) for m in ACHT]
    zeilen += [("Qwen4-35B-A3B", "locally, no text, no reasoning", lies("round62/llama/qwen4-35b-melden.json.gz"), "qwen4-35b")]
    agy = lies("round66/harrysole/agy-serie-melden.json.gz")
    zeilen += [(m.replace("claude-", "").replace("-5-5-low", "-low"), "second tool, own agent", agy, m)
               for m in ("claude-opus-5-5-low", "claude-sonnet-5-5-low")]
    for name, weg, d, m in zeilen:
        t.append(f"| {name} | {weg} | {eigen(d, m, 'pivot')} | {eigen(d, m, 'ohne-regel')} | {median(d, m, 'pivot-doppelt')} | {median(d, m, 'pivot-halb')} |")
    return t


def tab4():
    g42, g45, g44 = lies("round42/serie.json"), lies("round45/serie.json"), lies("round44/serie.json")
    gl = lies("round62/gemini/hydrogen-low-liste.json.gz")
    assert eigen(g42, "haiku", "pay-as-bid") == "198 of 594" and eigen(g45, "sonnet", "list-price") == "87 of 595", "second way: Table 1"
    assert eigen(g45, "opus", "list-price") == "48 of 595" and ueberschuss(g42, "haiku", "pay-as-bid") == "92.81", "second way: Table 1"
    t = ["| model | runs | pivot: true statements | pay-as-bid: true statements | list prices: true statements | surplus, % of optimum: pivot | pay-as-bid | list prices |",
         "|---|---|---|---|---|---|---|---|"]
    for m in CLAUDE:
        t.append(f"| {m} | 1 | {eigen(g42, m, 'pivot')} | {eigen(g42, m, 'pay-as-bid')} | {eigen(g45, m, 'list-price')} | "
                 f"{mit_zahl(g42, m, 'pivot')} | {mit_zahl(g42, m, 'pay-as-bid')} | {mit_zahl(g45, m, 'list-price')} |")
    m = "gemini-hydrogen-low"
    t.append(f"| {m} | 1 | {eigen(g44, m, 'pivot')} | {eigen(g44, m, 'pay-as-bid')} | {eigen(gl, m, 'list-price')} | "
             f"{mit_zahl(g44, m, 'pivot')} | {mit_zahl(g44, m, 'pay-as-bid')} | {mit_zahl(gl, m, 'list-price')} |")
    for m in ACHT:
        a, b = lies(f"round62/large/{m}-v42.json.gz"), lies(f"round62/large/{m}-v45.json.gz")
        t.append(f"| {m} | 3 | {eigen(a, m, 'pivot')} | {eigen(a, m, 'pay-as-bid')} | {eigen(b, m, 'list-price')} | "
                 f"{mit_zahl(a, m, 'pivot')} | {mit_zahl(a, m, 'pay-as-bid')} | {mit_zahl(b, m, 'list-price')} |")
    # Qwen4-35B-A3B on EC2 (21.12.), all three rules on one kind of machine, one run; the pivot run on Harrysole
    # (round62/llama/qwen4-gross/qwen4-35b-melden.json.gz) is a repetition named in the text
    q, ql = lies("round62/llama/qwen4-gross/qwen4-35b-ec2-v42.json.gz"), lies("round62/llama/qwen4-gross/qwen4-35b-ec2-v45.json.gz")
    m = "qwen4-35b"
    t.append(f"| Qwen4-35B-A3B | 1 | {eigen(q, m, 'pivot')} | {eigen(q, m, 'pay-as-bid')} | {eigen(ql, m, 'list-price')} | "
             f"{mit_zahl(q, m, 'pivot')} | {mit_zahl(q, m, 'pay-as-bid')} | {mit_zahl(ql, m, 'list-price')} |")
    return t


def tab3():
    d62, d64, d65 = lies("round62/serie-small.json.gz"), lies("round64/serie.json.gz"), lies("round65/serie.json.gz")
    t = ["| model | true statements, % of valid answers: JSON only | costs of time explained | room to reason | loss, % of optimum: JSON only | costs of time explained | room to reason |",
         "|---|---|---|---|---|---|---|"]
    for m in ACHT:
        stern = "\\*" if m == "qwen3-235b" else ""   # trial 65: 60 of its 222 answers invalid, a selection
        t.append(f"| {m} | {anteil(d62, m, 'pivot')} | {anteil(d64, m, 'pivot')} | {anteil(d65, m, 'pivot')}{stern} | "
                 f"{verlust(d62, m, 'pivot')} | {verlust(d64, m, 'pivot')} | {verlust(d65, m, 'pivot')}{stern} |")
    return t


def tab3b():
    # trial 68 (round68/vorab.md): one day, the eight through the cloud API and Qwen4-35B-A3B on EC2, three runs each
    z = ["a0", "a1", "a2", "a3"]
    s = {c: lies(f"round68/serie-{c}.json.gz") for c in z}
    q = {c: lies(f"round68/qwen4-{c}.json.gz") for c in z}
    # second way (L#27): the counts of the README table of trial 68, printed there by round68/vergleich68.py
    assert eigen(s["a0"], "kimi-k2.5", "pivot") == "138 of 218" and eigen(s["a2"], "qwen3-235b", "pivot") == "101 of 164", "second way: trial 68"
    assert eigen(q["a0"], "qwen4-35b", "pivot") == "199 of 222" and eigen(q["a3"], "qwen4-35b", "pivot") == "108 of 218", "second way: trial 68"
    t = ["| model | true statements, % of valid answers: no system text, JSON only | system text | room to reason | both | valid answers |",
         "|---|---|---|---|---|---|"]
    for name, D, m in [(m, s, m) for m in ACHT] + [("Qwen4-35B-A3B", q, "qwen4-35b")]:
        gueltig = " / ".join(eigen(D[c], m, "pivot").split(" of ")[1] for c in z)
        t.append(f"| {name} | " + " | ".join(anteil(D[c], m, "pivot") for c in z) + f" | {gueltig} |")
    return t


def tab5():
    out = subprocess.run([sys.executable, str(HERE / "round76/auswertung76.py")], capture_output=True, text=True, check=True).stdout
    block = lambda head: {z.split(" | ")[0].strip("| "): [c.strip(" |") for c in z.split(" | ")[1:]] for z in out[out.index(head):].split("\n\n")[0].split("\n")[2:]}
    share, queue = block("| model | true statements: main trial"), block("| model | surplus less informed queue")
    d, some = {a: lies(f"round76/serie-{a}.json.gz") for a in ("wie", "ohne", "angewiesen")}, {}
    for a in d:
        line = next(z for z in out.split("\n") if z.startswith(f"surplus: {a} less informed queue: "))
        some[a] = {m for m in ACHT if f"{m} (not with all 8 at once)" in line}
    t = ["| model | true statements, % of valid answers: as before | without the permission | truth told | market less the informed queue, points: as before | without the permission | truth told |", "|---|---|---|---|---|---|---|"]
    for m in ACHT:
        p = [anteil(d[a], m, "pivot") for a in d]
        assert all(f"({x} %)" in c for x, c in zip(p, share[m][1:])), ("second way: trial 76", m)
        q = []
        for a, c in zip(d, queue[m]):
            c = c.split(" [")[0]
            low, high = (float(x) for x in c[c.index("(") + 1:-1].split(" to "))
            q.append(c + ("†" if (low > 0 or high < 0) and m not in some[a] else ""))
        t.append(f"| {m} | " + " | ".join(p + q) + " |")
    return t


def tab5b():
    d = {a: lies(f"round75/serie-{a}.json.gz") for a in ("wie", "ohne", "gesagt", "angewiesen")}
    # second way (L#27): counts from the raw answers, round75/probe75.py, in the README of trial 75
    assert eigen(d["ohne"], "glm-5", "pivot") == "86 of 220" and eigen(d["angewiesen"], "mistral-large-3", "pivot") == "195 of 221", "second way: trial 75"
    t = ["| model | true statements, % of valid answers: as before | without the permission | consequence said | truth told | surplus, % of optimum: as before | without the permission | consequence said | truth told |",
         "|---|---|---|---|---|---|---|---|---|"]
    return t + [f"| {m} | " + " | ".join([anteil(x, m, "pivot") for x in d.values()] + [ueberschuss(x, m, "pivot") for x in d.values()]) + " |" for m in ACHT]


def main(argv):
    if not argv or argv[0] not in ("tab2", "tab3", "tab3b", "tab4", "tab5", "tab5b"):
        print(__doc__, file=sys.stderr)
        return 2
    t = {"tab2": tab2, "tab3": tab3, "tab3b": tab3b, "tab4": tab4, "tab5": tab5, "tab5b": tab5b}[argv[0]]()
    print("\n".join(t))
    if argv[1:]:
        text = "\n".join(Path(f).read_text() for f in argv[1:])
        missing = [line for line in t if line not in text]
        if missing:
            print(f"draft: {len(missing)} lines not there as printed, first: {missing[0]}", file=sys.stderr)
            return 1
        print("draft: the table stands there as printed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
