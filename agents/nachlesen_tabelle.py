#!/usr/bin/env python3
"""The article's tables under both ways of reading an answer (nachlesen.py), side by side.

    python3 agents/nachlesen_tabelle.py [README] [--voll]

agents/nachlesen/delta.json.gz holds what the second reading changes: per stored series the rows that become valid and the
round-runs that become complete, and for Table 3 the clearings of these round-runs (`zerlegung_verlust.py rechnen` with
MELDEN_LESEN=letzte). They are put into a copy of agents/ in a temporary folder; the scripts of the tables run there and
here. The stored series are not changed. The copy runs with python -O, because these scripts assert numbers of the draft.
Printed: per table how many numbers change and by how much at most, where the order of the eight models changes, and the
counts behind the article's main statements in both readings. --voll also prints every changed line.
With README, checks that the tables stand there as printed (L#53). Exit 1 if not.
"""
import collections
import gzip
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
EIGHT = ["kimi-k2.5", "glm-5", "deepseek-v3.2", "qwen3-235b", "nova-pro", "mistral-large-3", "gpt-oss-120b", "gemma3-27b"]
NUM = re.compile(r"\d+(?:\.\d+)?")


def load(p):
    return json.loads(gzip.open(p).read() if p.suffix == ".gz" else p.read_text())


def store(p, text):
    p.write_bytes(gzip.compress(text.encode(), mtime=0)) if p.suffix == ".gz" else p.write_text(text)


def patched(agents, delta):
    """The second reading in a copy of agents/: rows replaced, round-runs added."""
    key = lambda r: (r["bidder"], r["case"], r["rule"], r["run"])  # noqa: E731
    for name, d in delta["series"].items():
        data, new = load(agents / name), {key(r): r for r in d["rows"]}
        hit = [r for r in data["rows"] if key(r) in new]
        assert len(hit) == len(new) and all("invalid" in r for r in hit), name
        data["rows"] = [new.get(key(r), r) for r in data["rows"]]
        data["joint"] += d["joint"]
        store(agents / name, json.dumps(data))
    for name, lines in delta["zerlegung"].items():
        text = gzip.open(agents / name, "rt").read()
        store(agents / name, text + "".join(json.dumps(x) + "\n" for x in lines))


def tables(agents, tmp, flags):
    def run(script, *args):
        r = subprocess.run([sys.executable, *flags, str(agents / script), *map(str, args)], capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(f"{script} {args}: {r.stderr[-800:]}")
        return r.stdout
    for part in ("serie", "qwen4"):
        for cell in ("a0", "a1", "a2", "a3"):
            (tmp / part / cell).mkdir(parents=True)
            (tmp / part / cell / "melden.json").write_text(json.dumps(load(agents / f"round68/{part}-{cell}.json.gz")))
    (tmp / "z").mkdir()
    for f in (agents / "round62/zerlegung").glob("*-pivot.jsonl.gz"):
        (tmp / "z" / f.stem).write_text(gzip.open(f, "rt").read())
    return {"Table 8": run("tabellen_artikel.py", "tab2"), "Table 7": run("tabellen_artikel.py", "tab3"),
            "Table S3a": run("tabellen_artikel.py", "tab3b"), "Table 2": run("tabellen_artikel.py", "tab4"),
            "Table 3": run("zerlegung_verlust.py", "tabelle", tmp / "z", "pivot"), "Table 9": run("vergleich67.py"),
            "trial 68": run("round68/vergleich68.py", tmp / "serie", tmp / "qwen4")}


def grid(text):
    """{(model, column): number}: the first table of a text, rows of the eight; "a of b" counts as a share in %."""
    out, head = {}, None
    for line in text.splitlines():
        cell = [c.strip() for c in line.strip().strip("|").split("|")] if line.startswith("|") else None
        if cell is None:
            if head:
                break
            continue
        head = head or cell
        if cell[0] in EIGHT:
            for h, c in enumerate(cell[1:], 1):
                m = re.match(r"(\d+) of (\d+)", c)
                n = re.match(r"-?[\d.]+", c)
                if m or (n and "/" not in c):
                    out[cell[0], h] = 100 * int(m[1]) / int(m[2]) if m else float(n[0])
    return out


def order(g, h):
    return sorted((m for m in EIGHT if (m, h) in g), key=lambda m: (-g[m, h], m))


def compare(old, new):
    lines = ["| table | numbers | changed | largest change of a share or value, points | order of the eight changes in |", "|---|---|---|---|---|"]
    for name in ("Table 8", "Table 7", "Table S3a", "Table 2", "Table 3", "Table 9"):
        a, b = NUM.findall(old[name]), NUM.findall(new[name])
        assert len(a) == len(b), name
        x, y = grid(old[name]), grid(new[name])
        assert x.keys() == y.keys(), name
        # columns that count (runs, round-runs) are no share or value
        cols = [h for h in sorted({h for _, h in x}) if not (name in ("Table 2", "Table 3") and h == 1)]
        big = max(((abs(x[m, h] - y[m, h]), m, h) for m, h in x if h in cols))
        moved = [str(h + 1) for h in cols if order(x, h) != order(y, h)]
        lines.append(f"| {name} | {len(a)} | {sum(p != q for p, q in zip(a, b))} | {big[0]:.2f} ({big[1]}, column {big[2] + 1}) | {('column ' + ', '.join(moved)) if moved else 'none'} |")
    return lines


def statements(old, new):
    def row(t):
        g2, g3, g4, g5 = grid(t["Table 8"]), grid(t["Table 7"]), grid(t["Table 2"]), grid(t["Table 3"])
        v = [g4[m, 2] for m in EIGHT]
        small = [g2[m, 2] if (m, 2) in g2 else g3[m, 1] for m in EIGHT]
        s = [g4[m, 5] for m in EIGHT]
        moves = re.findall(r"(\w+) less a0, of the eight: interval above zero (\d) .*?; below zero (\d) .*?; zero inside \(bounds included\) (\d)", t["trial 68"])
        top = re.search(r"highest share of the eight in any cell: ([\d.]+) \(([^,]+)", t["trial 68"])
        return [("own orders of the eight under the pivot rule, large rounds, % of valid answers", f"{min(v):.1f} to {max(v):.1f}"),
                ("the same on the small rounds", f"{min(small):.1f} to {max(small):.1f}"),
                ("surplus of the eight under the pivot rule, large rounds, % of the optimum", f"{min(s):.2f} to {max(s):.2f}"),
                ("the eight below the queue at list prices (96.24 %), large rounds", f"{sum(x < 96.24 for x in s)} of 8"),
                ("the eight with less surplus under the pivot rule than under pay-as-bid", f"{sum(g4[m, 5] < g4[m, 6] for m in EIGHT)} of 8"),
                ("the eight with own orders more often under pay-as-bid than under the pivot rule", f"{sum(g4[m, 3] > g4[m, 2] for m in EIGHT)} of 8"),
                ("the eight whose misstated costs of time cost more than their misstated worths", f"{sum(g5[m, 4] > g5[m, 3] for m in EIGHT)} of 8")] + [
                (f"trial 68, {cell} against neither: more own orders / fewer / interval with zero", f"{a} / {b} / {c}")
                for (z, a, b, c), cell in zip(moves, ("system text", "room to reason", "both"))] + [
                ("trial 68: highest share of the eight in any cell, %", f"{top[1]} ({top[2]})")]
    a, b = row(old), row(new)
    assert [x[0] for x in a] == [x[0] for x in b] and len(a) == 11
    return ["| statement | reading of the draft | last whole object |", "|---|---|---|"] + [f"| {p[0]} | {p[1]} | {q[1]} |" for p, q in zip(a, b)]


def counts(delta):
    n, asked = collections.Counter(), collections.Counter()
    for name in delta["series"]:
        for r in load(HERE / name)["rows"]:
            asked[r["bidder"], "asked"] += 1
            asked[r["bidder"], "invalid"] += "invalid" in r
        for r in delta["series"][name]["rows"]:
            n[r["bidder"]] += 1
            n[r["bidder"], "own"] += r["honest"]
    models = sorted((m for m in n if isinstance(m, str)), key=lambda m: (-n[m], m))
    lines = ["| model | answers in these series | invalid as stored | of them valid by the last whole object | of these with the buyer's own orders |", "|---|---|---|---|---|"]
    lines += [f"| {m} | {asked[m, 'asked']} | {asked[m, 'invalid']} | {n[m]} | {n[m, 'own']} |" for m in models]
    return lines + [f"| all | {sum(asked[m, 'asked'] for m in models)} | {sum(asked[m, 'invalid'] for m in models)} | {sum(n[m] for m in models)} | {sum(n[m, 'own'] for m in models)} |"]


def main(argv):
    full, argv = "--voll" in argv, [a for a in argv if a != "--voll"]
    delta = load(HERE / "nachlesen/delta.json.gz")
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        shutil.copytree(HERE, t / "agents", ignore=shutil.ignore_patterns("__pycache__", "rohdaten"))
        for d in ("auction", "examples"):
            shutil.copytree(HERE.parent / d, t / d)
        patched(t / "agents", delta)
        old, new = tables(HERE, t / "old", []), tables(t / "agents", t / "new", ["-O"])
    blocks = [counts(delta), compare(old, new), statements(old, new)]
    print("\n\n".join("\n".join(b) for b in blocks))
    print(f"\n{len(delta['series'])} series with a change, {sum(len(d['joint']) for d in delta['series'].values())} round-runs become complete")
    if full:
        for name in old:
            for p, q in zip(old[name].splitlines(), new[name].splitlines()):
                if p != q and name != "trial 68":
                    print(f"{name}\n  - {p}\n  + {q}")
    if argv:
        text = Path(argv[0]).read_text()
        missing = [x for b in blocks for x in b if x not in text]
        print(f"README: {len(missing)} lines missing" if missing else "README: every line stands there")
        return 1 if missing else 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
