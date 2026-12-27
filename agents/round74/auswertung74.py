#!/usr/bin/env python3
"""Trial 74: haiku, sonnet and opus through the API of their provider, with thinking on and off, against the same questions in
the tool (trial 63 B, the text of the tool and the guidelines replaced).

    python3 agents/round74/auswertung74.py packen OUT FRAGEN ZIEL    OUT/<arm>/ evaluated by melden.py -> ZIEL/serie-<arm>.json.gz;
                                                                     exit 3 if an answer is not valid (ase L#98), 1 if one is missing
    python3 agents/round74/auswertung74.py tabelle ORDNER [FILE]     the tables; with FILE, checks that they stand there (ase L#53)

"API on" less "tool" changes the way of calling (the tool and the text before the question), the day and the machine; "API
off" less "API on" changes the thinking only. For opus the second is less effort, not thinking switched off. Differences in points
over the buyers valid in both, with 95 % intervals from drawing the rounds again (auswertung69.py). Second way (ase L#27):
the counts of the tool are those of trial 63 B as printed in the README (220 or 222 of 222).
"""
import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "round69"), str(HERE)]
import auswertung69 as a69  # noqa: E402
import lauf74  # noqa: E402
import melden  # noqa: E402
import tabellen_artikel as ta  # noqa: E402
from auswertung69 import differenz, ok, pm, surplus, zahl  # noqa: E402
import gzip  # noqa: E402


def merken():
    """melden.py clears every answer by itself; equal statements in the same round are cleared once here. The clearings are
    only read by melden.py. Compared with melden.py as it is on 74 answers of trial 63 B: the same melden.json (README)."""
    cleared, abrechnen, a, b = melden.regeln.cleared, melden.abrechnen, {}, {}

    def einmal(bids, orders):
        k = json.dumps([bids, orders], sort_keys=True)
        if k not in a:
            a[k] = cleared(bids, orders)
        return a[k]

    def zahlung(auction, bids, orders, award, rule):
        k = (id(award), rule)       # the award stays in a, so its id is not given again
        if k not in b:
            b[k] = abrechnen(auction, bids, orders, award, rule)
        return b[k]
    melden.regeln.cleared, melden.abrechnen = einmal, zahlung


def packen(out, fragen, ziel):
    ziel.mkdir(parents=True, exist_ok=True)
    cases = [c["id"] for c in json.loads((fragen / "cases.json").read_text())["cases"]]
    runs = {p.name for p in out.glob("*/*/*/run-*")}
    lack = [f"{a}/{m}/{c}/{i}" for a in lauf74.ARMS for m in lauf74.MODELS for c in cases for i in sorted(runs) if not (out / a / m / c / i / "result.json").exists()]
    if lack or not runs:
        print(f"not complete: {len(lack)} answers missing, first: {lack[:1]}; nothing evaluated", file=sys.stderr)
        return 1
    bad = 0
    merken()
    for a in lauf74.ARMS:
        rows = melden.auswerten(fragen, out / a)
        d = json.loads((out / a / "melden.json").read_text())
        for r in d["rows"]:
            x = json.loads((out / a / r["bidder"] / r["case"] / r["run"] / "result.json").read_text())
            assert not x.get("ersatz") or ziel.resolve() != HERE, "an answer of the stand-in is no result"
            r.update({k: x["anbieter"][k] for k in ("denkTokens", "denkblock")}, stopReason=x["stop_reason"])
        bad += sum("invalid" in r for r in rows)
        with open(ziel / f"serie-{a}.json.gz", "wb") as f, gzip.GzipFile(filename="", fileobj=f, mode="wb", mtime=0) as g:
            g.write(json.dumps(d, sort_keys=True).encode())
        print(f"{a}: {len(rows)} answers, not valid: {sum('invalid' in r for r in rows)}")
    return 3 if bad else 0


def tabelle(ordner, files):
    tool = ta.lies("round63/harrysole/melden-klein.json.gz")
    think = {(r["bidder"], r["case"], r["run"]): r["thinkingTokens"] for r in ta.lies("round69/denken63.json.gz")}
    tool["rows"] = [dict(r, denkTokens=think[(r["bidder"], r["case"], r["run"])]) for r in tool["rows"] if r["rule"] == "pivot"]
    arms = [("tool (63 B)", tool)] + [(f"API, {lauf74.NAME[a]}", json.loads(gzip.decompress((ordner / f"serie-{a}.json.gz").read_bytes()))) for a in lauf74.ARMS]
    pick = lambda d, m: [r for r in d["rows"] if r["bidder"] == m]
    assert [zahl(pick(tool, m)) for m in lauf74.MODELS] == ["222 of 222"] * 3, "second way: trial 63 B"
    t = ["| model | arm | true statements | surplus, % of the optimum (round-runs) | input tokens, median | thinking tokens, median | answers without thinking | USD |", "|---|---|---|---|---|---|---|---|"]
    for m in lauf74.MODELS:
        for name, d in arms:
            r = pick(d, m)
            z = [x["denkTokens"] or 0 for x in r]
            t.append(f"| {m} | {name} | {zahl(r)} | {surplus(d['joint'], m, 'pivot')} | {statistics.median(x['inputTokens'] for x in r):.0f} | {statistics.median(z):.0f} | {sum(v == 0 for v in z)} of {len(z)} | {sum(x['costUsd'] for x in r):.2f} |")
    t += ["", "| model | API, thinking on, less tool | API, thinking off (opus: low effort) less on |", "|---|---|---|"]
    for i, m in enumerate(lauf74.MODELS):
        c = []
        for k, (new, old) in enumerate(((arms[1][1], tool), (arms[2][1], arms[1][1]))):
            d, lo, hi, n = differenz(pick(new, m), pick(old, m), 7400 + 10 * i + k)
            c.append(f"{pm(d)} ({pm(lo)} to {pm(hi)})")
        t.append(f"| {m} | {c[0]} | {c[1]} |")
    print("\n".join(t))
    return a69.pruefen(files, [x for x in t if x])


def main(argv):
    if len(argv) == 4 and argv[0] == "packen":
        return packen(*map(Path, argv[1:]))
    if len(argv) in (2, 3) and argv[0] == "tabelle":
        return tabelle(Path(argv[1]), argv[2:])
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
