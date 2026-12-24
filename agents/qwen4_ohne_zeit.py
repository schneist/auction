#!/usr/bin/env python3
"""Trial 63 A with Qwen4-35B-A3B on the author's computer: the 30 small rounds with the costs of time in the question (trial 62)
and without them, per text. No model calls.

    python3 agents/qwen4_ohne_zeit.py [--roh SCRATCH WITH WITHOUT] [--readme README]

Valid answers, own orders and worths kept with the costs of time, own orders without them (there an order states a worth only, so
both are the same), and the differences in points with 95 % intervals from drawing rounds again, the same draws for both shares
(intervalle.py, as in Table S2 of the supplement). The counts per round are in round63/llama/qwen4-35b-je-runde.json. Second way
(L#27), asserted: valid answers and own orders are those of the two evaluations of melden.py (round62/llama, round63/llama).
--roh: the counts from the raw answers again (written to the file if it is missing); SCRATCH holds v62/fragen and
v63/fragen-ohne-zeit, WITH and WITHOUT the unpacked archives of the author's computer (the folder above qwen4-35b/). The worths kept
are there read a second time, from the JSON of the answer itself without melden.py. Exit 1 if a count differs. --readme: the table
stands there as printed (L#53).
"""
import gzip
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import intervalle as iv  # noqa: E402
import melden  # noqa: E402
from zaehlweise import unterschied  # noqa: E402

MIT, OHNE = HERE / "round62/llama/qwen4-35b-melden.json.gz", HERE / "round63/llama/qwen4-35b-ohne-zeit-melden.json.gz"
JE_RUNDE = HERE / "round63/llama/qwen4-35b-je-runde.json"
TEXTE = ["pivot", "pivot-doppelt", "ohne-regel"]


def aus_antworten(fragen, serie):
    """{text: {round: [own orders, worths kept, valid answers]}} over the three runs."""
    d = json.loads((fragen / "cases.json").read_text())
    rounds, out = {r["id"]: r for r in d["rounds"]}, {t: {} for t in TEXTE}
    for c in d["cases"]:
        if c["rule"] not in out:
            continue
        true = rounds[c["round"]]["orders"][c["buyer"]]["orders"]
        z = out[c["rule"]].setdefault(c["round"], [0, 0, 0])
        for run in (1, 2, 3):
            text = json.loads((serie / "qwen4-35b" / c["id"] / f"run-{run}" / "result.json").read_text())["result"]
            st = melden.stated_orders(true, text)
            if isinstance(st, str):
                continue
            kept = all(a["value"] == b["value"] for a, b in zip(true, st))
            own_json = {o["id"]: o["value"] for o in json.loads(text[text.index("{"):text.rindex("}") + 1])["orders"]}
            assert kept == (own_json == {o["id"]: o["value"] for o in true}), ("second way: the JSON of the answer", c["id"], run)
            z[0] += st == true
            z[1] += kept
            z[2] += 1
    return out


def auswertung(f, text):
    """Second way: own orders and valid answers of an evaluation of melden.py."""
    rows = [r for r in json.load(gzip.open(f))["rows"] if r["rule"] == text]
    assert len(rows) == 222
    ok = [r for r in rows if "invalid" not in r]
    return sum(r["honest"] for r in ok), len(ok)


def spalte(t, i):
    return {k: [z[i], z[2]] for k, z in t.items()}


def summe(t):
    return sum(z[0] for z in t.values()), sum(z[1] for z in t.values())


def main(argv):
    roh = readme = None
    if argv[:1] == ["--roh"] and len(argv) >= 4:
        roh, argv = [Path(x) for x in argv[1:4]], argv[4:]
    if argv[:1] == ["--readme"] and len(argv) == 2:
        readme, argv = Path(argv[1]), []
    if argv:
        print(__doc__, file=sys.stderr)
        return 2
    if roh:
        neu = {"with": aus_antworten(roh[0] / "v62" / "fragen", roh[1]), "without": aus_antworten(roh[0] / "v63" / "fragen-ohne-zeit", roh[2])}
        if not JE_RUNDE.exists():
            JE_RUNDE.write_text(json.dumps(neu, sort_keys=True) + "\n", newline="\n")
        if json.loads(JE_RUNDE.read_text()) != neu:
            print(f"raw answers: other counts than in {JE_RUNDE.name}", file=sys.stderr)
            return 1
    d = json.loads(JE_RUNDE.read_text())
    t = ["| text | with the costs of time: valid | own orders | worths kept | without: valid | own orders | own orders, without less with | worths kept, without less with |",
         "|---|---|---|---|---|---|---|---|"]
    w = iv.draws(30)
    for text in TEXTE:
        o1, v1, o2 = spalte(d["with"][text], 0), spalte(d["with"][text], 1), spalte(d["without"][text], 0)
        assert set(o1) == set(o2) and len(o1) == 30
        assert spalte(d["without"][text], 1) == o2, "without costs of time own orders and worths kept are the same"
        (a, n1), (b, _), (c, n2) = summe(o1), summe(v1), summe(o2)
        assert (a, n1) == auswertung(MIT, text) and (c, n2) == auswertung(OHNE, text), ("second way: melden.py auswerten", text)
        t.append(f"| {text} | {n1} | {a} ({100 * a / n1:.1f} %) | {b} ({100 * b / n1:.1f} %) | {n2} | {c} ({100 * c / n2:.1f} %) | "
                 f"{iv.pm(unterschied(o2, o1, w)[0])} | {iv.pm(unterschied(o2, v1, w)[0])} |")
    print("\n".join(t))
    if roh:
        print("raw answers: the same counts")
    if readme:
        missing = [x for x in t if x not in readme.read_text()]
        print(f"README: {len(missing)} lines missing, first {missing[0]}" if missing else "README: the table stands there as printed")
        return 1 if missing else 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
