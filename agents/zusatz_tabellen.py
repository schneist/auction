#!/usr/bin/env python3
"""Tables S1 to S3 of the supplementary material of Paper 1 (ase knowledge/o71/zusatz-paper1.md).

    python3 agents/zusatz_tabellen.py [ZUSATZ]

Reads the tables that `zeitfelder.py` (trials 62 and 64) and `vergleich63.py` (trial 63 A) printed into agents/README.md
and puts them side by side; no counting of its own except shares and differences. S1: departures from the two fields of
time without and with the costs of time explained. S2: worths kept with the costs of time in the question against own
orders without them, as shares of the valid answers. S3: the differences of the crossed arm (`round68/vergleich68.py`). Checked against the differences the README names (L#27). With
ZUSATZ, checks that the tables stand there as printed (L#53).
"""
import re
import sys
from pathlib import Path

MODELS = ["kimi-k2.5", "glm-5", "deepseek-v3.2", "qwen3-235b", "nova-pro", "mistral-large-3", "gpt-oss-120b", "gemma3-27b"]
README = (Path(__file__).resolve().parent / "README.md").read_text()


def tabelle(marke, kopf):
    zeilen = README[README.index(kopf, README.index(marke)):].splitlines()[2:]
    out = []
    for z in zeilen:
        if not z.startswith("|"):
            return out
        out.append([c.strip() for c in z.strip("|").split("|")])


def main(argv):
    kopf = "| model | waiting: fields |"
    vor = {z[0]: z for z in tabelle("**Baseline**, trial 62 under `pivot` on the same buyers", kopf)}
    nach = {z[0]: z for z in tabelle("**How the costs of time are stated** (`zeitfelder.py`, same columns", kopf)}
    t = ["| model | departs from the cost of waiting, % of its fields: as before | explained | departs from the cost of being late, %: as before | explained | cost of being late stated as 0, %: as before | explained |",
         "|---|---|---|---|---|---|---|"]
    for m in MODELS:
        t.append(f"| {m} | " + " | ".join(x for k in (2, 5, 6) for x in (vor[m][k], nach[m][k])) + " |")
    d = {m: [round(float(nach[m][k]) - float(vor[m][k]), 1) for k in (2, 5)] for m in MODELS}
    assert d["nova-pro"] == [-15.8, -21.8] and d["gemma3-27b"] == [-12.5, -59.3] and d["glm-5"][1] == 13.0
    erfuellt = [m for m in MODELS if max(d[m]) < -10 and float(nach[m][6]) < 10]
    rest = [abs(x) for m in MODELS if m not in ("nova-pro", "gemma3-27b") for x in d[m]]
    fuss = [f"criterion met: {', '.join(erfuellt)}; the six others move by at most {max(rest)} points, upward for the cost of being late: "
            + ", ".join(f"{m} {d[m][1]:+.1f}" for m in MODELS if d[m][1] > 0)]
    t2 = ["| model | worths kept with the costs of time in the question | own orders without them | difference, points |", "|---|---|---|---|"]
    diff = {}
    for z in tabelle("`vergleich63.py` (trial 62 with the costs of time, trial 63 A without", "| model | text | with costs of time: valid |"):
        if z[1] == "pivot":
            a, b = int(z[4]) / int(z[2]), int(z[6]) / int(z[5])
            diff[z[0]] = 100 * (b - a)
            t2.append(f"| {z[0]} | {z[4]} of {z[2]} ({100 * a:.1f} %) | {z[6]} of {z[5]} ({100 * b:.1f} %) | {diff[z[0]]:+.1f} |")
    assert list(diff) == MODELS
    fuss.append(f"more often: {sum(x > 2 for x in diff.values())}, within 2 points: {sum(abs(x) <= 2 for x in diff.values())}, less often: {sum(x < -2 for x in diff.values())}")
    t3 = ["| model | buyers | system text | room to reason | both |", "|---|---|---|---|---|"]
    richtung = [[0, 0, 0] for _ in range(3)]  # up, down, zero inside; the eight only
    ab = README.index("Differences in points against a0, paired by buyer")
    for z in README[ab:README.index("\n\n", ab)].splitlines()[1:]:
        m, n, rest = re.fullmatch(r"  (\S+) \((\d+) buyers\): (.*)", z).groups()
        zellen = [x.split(" ", 1)[1] for x in rest.split("; ")]
        t3.append(f"| {m} | {n} | " + " | ".join(zellen) + " |")
        for k, x in enumerate(zellen):
            lo, hi = map(float, re.search(r"\((\S+) to (\S+)\)", x).groups())
            if m in MODELS:
                richtung[k][0 if lo > 0 else 1 if hi < 0 else 2] += 1
    assert len(t3) == 11
    fuss.append("crossed arm, the eight, up / down / zero inside: " + "; ".join(f"{name} {' / '.join(map(str, x))}" for name, x in zip(("system text", "room to reason", "both"), richtung)))
    print("\n".join(t + [""] + t2 + [""] + t3 + [""] + fuss))
    if argv:
        text = Path(argv[0]).read_text()
        fehlt = [z for z in t + t2 + t3 if z not in text]
        if fehlt:
            sys.exit(f"ZUSATZ: {len(fehlt)} lines not there as printed, first: {fehlt[0]}")
        print("ZUSATZ: the three tables stand there as printed")


main(sys.argv[1:])
