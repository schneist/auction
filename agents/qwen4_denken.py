#!/usr/bin/env python3
"""Qwen4-35B-A3B on the author's computer with its built-in reasoning on, ended by the server after 2048 tokens, against the same
model with it off (trial 62): the 30 small rounds, the pivot rule and twice its payment, 1 run against 3. No model calls.

    python3 agents/qwen4_denken.py [--roh FRAGEN SERIE] [--readme README]

Own orders of the valid answers; the difference in points over the buyers with a valid answer in both arms, with 95 % intervals from
drawing the rounds again (intervalle.py); the surplus when all buyers of a round state at once, over the rounds with every answer
valid in both, and the same per run of the series without reasoning. Order and predictions: ase LLAMA_O71_20261217.md, Nachtrag 4, before the first call. Second way (L#27), asserted:
own orders and differences are those the session on the author's computer computed with its own script (vergleich_denken.py there).
--roh: own orders once more from the JSON of each raw answer without melden.py, and how many answers reached the limit of the
reasoning; FRAGEN holds the cases.json of the small rounds (v35/fragen on branch rohdaten), SERIE is the folder above qwen4-35b-denken2048/. --readme: the tables stand there as printed (L#53).
"""
import gzip
import json
import re
import statistics
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import intervalle as iv  # noqa: E402

AN, AUS = HERE / "round62/llama/qwen4-denken/qwen4-35b-denken2048-melden.json.gz", HERE / "round62/llama/qwen4-35b-melden.json.gz"
TEXTE = ["pivot", "pivot-doppelt"]
DORT = {"pivot": ((59, 72), (195, 221), -7.87, 72), "pivot-doppelt": ((56, 74), (185, 220), -8.42, 74)}  # vergleich_denken.py


def lies(f):
    return json.loads(gzip.open(f).read())


def runde(case):
    return re.sub(r"-k\d+-.*$", "", case)


def paar(zaehler, w):
    """{round: [a, n_a, b, n_b]} -> 100 * (a/n_a - b/n_b) and its interval."""
    m = np.array([zaehler[k] for k in sorted(zaehler)], float)
    d = lambda x: 100 * (x[..., 0] / x[..., 1] - x[..., 2] / x[..., 3])
    return (float(d(m.sum(0))), *iv.interval(d(w @ m)))


def main(argv):
    roh = readme = None
    if argv[:1] == ["--roh"] and len(argv) >= 3:
        roh, argv = (Path(argv[1]), Path(argv[2])), argv[3:]
    if argv[:1] == ["--readme"] and len(argv) == 2:
        readme, argv = Path(argv[1]), []
    if argv:
        print(__doc__, file=sys.stderr)
        return 2
    an, aus = lies(AN), lies(AUS)
    t = ["| text | reasoning on: own orders | reasoning off: own orders | on less off, points (95 %) | buyers | median worth stated, %: on | off |", "|---|---|---|---|---|---|---|"]
    u = ["| text | surplus, % of the optimum: reasoning on | off, same rounds | on less off, points (95 %) | rounds |", "|---|---|---|---|---|"]
    je = ["| text | reasoning on, surplus, % | off, run 1 | run 2 | run 3 | rounds of each run |", "|---|---|---|---|---|---|"]
    n = ["| text | reasoning on: worth stated below 5 % of the true one | reasoning off |", "|---|---|---|"]
    for text in TEXTE:
        a, b = ([r for r in d["rows"] if r["rule"] == text and "invalid" not in r] for d in (an, aus))
        alle = [r for r in an["rows"] if r["rule"] == text]
        assert len(alle) == 74 == len({r["case"] for r in alle})
        beide = {r["case"] for r in a} & {r["case"] for r in b}
        z = {}
        for i, rows in ((0, a), (2, b)):
            for r in rows:
                if r["case"] in beide:
                    v = z.setdefault(runde(r["case"]), [0, 0, 0, 0])
                    v[i] += r["honest"]
                    v[i + 1] += 1
        d = paar(z, iv.draws(len(z)))
        ea, eb = ((sum(r["honest"] for r in x), len(x)) for x in (a, b))
        assert (ea, eb, round(d[0], 2), len(beide)) == DORT[text], ("second way: vergleich_denken.py", text, ea, eb, d[0], len(beide))
        med = [statistics.median(r["statedValueOfTruePct"] for r in x) for x in (a, b)]
        t.append(f"| {text} | {ea[0]} of {ea[1]} ({100 * ea[0] / ea[1]:.1f} %) | {eb[0]} of {eb[1]} ({100 * eb[0] / eb[1]:.1f} %) | {iv.pm(d)} | {len(beide)} | {med[0]:.1f} | {med[1]:.1f} |")
        null = [sum(r["statedValueOfTruePct"] < 5 for r in x) for x in (a, b)]
        n.append(f"| {text} | {null[0]} of {ea[1]} | {null[1]} of {eb[1]} |")
        ja, jb = ([j for j in x["joint"] if j["rule"] == text] for x in (an, aus))
        rr = {j["round"] for j in ja} & {j["round"] for j in jb}
        s = {k: [sum(j["surplus"] for j in ja if j["round"] == k), sum(j["honestSurplus"] for j in ja if j["round"] == k),
                 sum(j["surplus"] for j in jb if j["round"] == k), sum(j["honestSurplus"] for j in jb if j["round"] == k)] for k in rr}
        e = paar(s, iv.draws(len(s)))
        m = np.array(list(s.values()), float).sum(0)
        l = {i: [j for j in jb if j["round"] in rr and j["run"] == f"run-{i}"] for i in (1, 2, 3)}
        assert sum(j["surplus"] for x in l.values() for j in x) == m[2]
        je.append(f"| {text} | {100 * m[0] / m[1]:.2f} | " + " | ".join(f"{100 * sum(j['surplus'] for j in x) / sum(j['honestSurplus'] for j in x):.2f}" for x in l.values())
                 + " | " + ", ".join(str(len(x)) for x in l.values()) + " |")
        u.append(f"| {text} | {100 * m[0] / m[1]:.2f} | {100 * m[2] / m[3]:.2f} | {iv.pm(e)} | {len(rr)} |")
    print("\n".join(t) + "\n\n" + "\n".join(u) + "\n\n" + "\n".join(je) + "\n\n" + "\n".join(n))
    print(f"\nanswers {len(an['rows'])}, not valid {sum('invalid' in r for r in an['rows'])}")
    if roh:
        rounds = {r["id"]: r for r in json.loads((roh[0] / "cases.json").read_text())["rounds"]}
        voll = 0
        for r in an["rows"]:
            e = json.loads((roh[1] / "qwen4-35b-denken2048" / r["case"] / "run-1" / "result.json").read_text())
            assert e["llama"]["server"][-2:] == ["--reasoning-budget", "2048"], r["case"]
            voll += e["usage"]["output_tokens"] >= 2048
            if "invalid" not in r:
                txt, true = e["result"], rounds[runde(r["case"])]["orders"][int(re.search(r"-k(\d+)-", r["case"])[1])]["orders"]
                betrag = lambda x: x["amount"] if isinstance(x, dict) else x
                zahlen = lambda o: (o["value"], betrag(o.get("waiting", 0)), o["deadline"]["lateCost"] if "deadline" in o else o.get("lateCost", 0))
                own = {o["id"]: zahlen(o) for o in json.loads(txt[txt.index("{"):txt.rindex("}") + 1])["orders"]} == {o["id"]: zahlen(o) for o in true}
                assert own == r["honest"], ("raw answer", r["case"], txt[:300], true)
        print(f"raw answers: {len(an['rows'])}, own orders as stored; at the limit of 2048 tokens of reasoning: {voll}")
    if readme:
        missing = [x for x in t + u + je + n if x not in readme.read_text()]
        print(f"README: {len(missing)} lines missing, first {missing[0]}" if missing else "README: the tables stand there as printed")
        return 1 if missing else 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
