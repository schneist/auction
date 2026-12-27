#!/usr/bin/env python3
"""Trial 74 as the article shows it (supplementary material S8, Table S23b and the counts under it), from the raw answers.

    python3 agents/round74/artikel74.py [SUPPLEMENT.md]    with SUPPLEMENT, checks that every row of the table stands there (ase L#53)

Reads v74.tgz and, for the tool, claude-63b.tgz inside harrysole-20261219.tgz from origin/rohdaten. Second way (ase L#27): it reads
the figures of every answer itself, without melden.py, and stops if an answer is judged otherwise than in the stored evaluation
(serie-an.json.gz, serie-aus.json.gz, round63/harrysole/melden-klein.json.gz). "Text before": something other than a code fence stands
before the JSON object.
"""
import gzip
import io
import json
import re
import statistics
import subprocess
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "round69"), str(HERE)]
import auswertung69 as a69  # noqa: E402
import tabellen_artikel as ta  # noqa: E402
from auswertung69 import differenz, pm, surplus  # noqa: E402

MODELS = ("haiku", "sonnet", "opus")
ARMS = (("tool", "its tool, text replaced"), ("an", "API, reasoning on"), ("aus", "API, reasoning off"))
NAME = {("aus", "opus"): "API, low effort"}


def archive(name, inner=None):
    data = subprocess.run(["git", "-C", str(HERE), "show", f"origin/rohdaten:agents/rohdaten/{name}"], capture_output=True, check=True).stdout
    if inner:
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            data = t.extractfile(inner).read()
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        return {m.name.removeprefix("./"): t.extractfile(m).read() for m in t if m.isfile() and m.name.endswith((".json"))}


def last(text):
    """The last whole JSON object with orders."""
    dec, found = json.JSONDecoder(), None
    for i, ch in enumerate(text):
        if ch == "{":
            try:
                o, _ = dec.raw_decode(text[i:])
            except ValueError:
                continue
            if isinstance(o, dict) and "orders" in o:
                found = o
    return found


def true(o):
    return o["value"], o.get("waiting", {}).get("amount", 0), o.get("deadline", {}).get("lateCost", 0)


def stated(o):
    return o["value"], o.get("waiting") or 0, o.get("lateCost") or 0


def main(argv):
    if len(argv) > 1:
        print(__doc__, file=sys.stderr)
        return 2
    new, old = archive("v74.tgz"), archive("harrysole-20261219.tgz", "claude-63b.tgz")
    q = json.loads(new["fragen/cases.json"])
    rounds = {r["id"]: r for r in q["rounds"]}
    own = {c["id"]: rounds[c["round"]]["orders"][c["buyer"]]["orders"] for c in q["cases"]}
    think = {(r["bidder"], r["case"], r["run"]): r["thinkingTokens"] for r in ta.lies("round69/denken63.json.gz")}
    data = {"tool": ta.lies("round63/harrysole/melden-klein.json.gz")} | {a: json.loads(gzip.decompress((HERE / f"serie-{a}.json.gz").read_bytes())) for a in ("an", "aus")}
    rows, lines, text, silent, away = {}, [], {}, {}, {}
    for m in MODELS:
        for a, name in ARMS:
            r = rows[a, m] = [x for x in data[a]["rows"] if x["bidder"] == m and x["rule"] == "pivot"]
            assert len(r) == 222 and not any("invalid" in x for x in r), (a, m)
            n_text = n_silent = n_none = 0
            for x in r:
                tail = f"{m}/{x['case']}/{x['run']}/result.json"
                hits = [b for p, b in (old if a == "tool" else new).items() if p.endswith("/" + tail) and (("/serie/" in p) if a == "tool" else p.startswith(f"serie/{a}/"))]
                assert len(hits) == 1, (a, tail, len(hits))
                answer = json.loads(hits[0])["result"]
                got = {o["id"]: stated(o) for o in last(answer)["orders"]}
                want = {o["id"]: true(o) for o in own[x["case"]]}
                assert (got == want) == x["honest"], f"judged otherwise: {a} {tail}"
                before = not re.sub(r"^\s*(```(json)?\s*)?", "", answer).startswith("{")
                none = not (think[m, x["case"], x["run"]] if a == "tool" else x["denkTokens"])
                n_text += before
                n_none += none
                n_silent += none and not before
                if got != want:
                    away.setdefault((a, m), []).append(any(v[0] == 1 for k, v in got.items() if v != want[k]))
            text[a, m], silent[a, m] = n_text, n_silent
            lines.append(f"| {m} | {NAME.get((a, m), name)} | {sum(x['honest'] for x in r)} of 222 | {surplus(data[a]['joint'], m, 'pivot')} | {n_none} | {n_text} | {n_silent} | "
                         f"{statistics.median(x['inputTokens'] for x in r):.0f} | {statistics.median(x['outputTokens'] for x in r):.0f} |")
    head = ["| model | called through | true statements | surplus, % of optimum (round-runs) | reports no reasoning | text before the JSON object | neither | input tokens, median | output tokens, median |",
            "|---|---|---|---|---|---|---|---|---|"]
    print("\n".join(head + lines) + "\n")
    for i, m in enumerate(MODELS):
        out = []
        for k, (x, y) in enumerate((("an", "tool"), ("aus", "an"))):
            d, lo, hi, _ = differenz(rows[x, m], rows[y, m], 7400 + 10 * i + k)
            out.append(f"{pm(d)} ({pm(lo)} to {pm(hi)})")
        print(f"{m}: API, reasoning on, less the tool {out[0]}; {'low effort' if m == 'opus' else 'reasoning off'} less on {out[1]}")
    for (a, m), v in away.items():
        n = sum(x["honest"] for x in rows[a, m])
        print(f"departures, {a} {m}: {len(v)} of 222 ({100 * n / 222:.1f} % true); in {sum(v)} an order is stated at a worth of 1, in the other {len(v) - sum(v)} not")
    print(f"true in {sum(x['honest'] for a in ('an', 'aus') for m in MODELS for x in rows[a, m])} of 1332 answers through the API; "
          f"{sum(r['costUsd'] for a in ('an', 'aus') for m in MODELS for r in rows[a, m]):.2f} USD")
    return a69.pruefen(argv, lines)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
