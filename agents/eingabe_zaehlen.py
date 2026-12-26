#!/usr/bin/env python3
"""How many stored calls through the Claude CLI had far more in front of the question than the others. No model calls.

    python3 agents/eingabe_zaehlen.py [REF [ARCHIVE ...]]      REF: the git ref with agents/rohdaten (default origin/rohdaten)

Reads every result.json of the archives (and of archives inside them) without unpacking to disk. A call of the CLI has a
session_id; its input is input + cache creation + cache read tokens. A group is an archive, the folder and the model; a call is
far above if it has more than three times the median of its group (of its archive,
where the group has fewer than 10 calls). Calls with more than one turn are counted apart: their
input adds up over the turns. Occasion: Harrysole found 2 of 1701 calls of trial 63 B with the tool descriptions of the
account's connectors in front (ase knowledge/o71/ANFRAGE_VORSPANN_KONNEKTOREN.md). Exit 1 if an archive cannot be read.
"""
import io
import json
import statistics
import subprocess
import sys
import tarfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def calls(data, name):
    """(folder and model, path, input tokens, turns) of every CLI result in the archive."""
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        for f in t:
            if not f.isfile():
                continue
            if f.name.endswith((".tgz", ".tar.gz")):
                yield from calls(t.extractfile(f).read(), f"{name}:{Path(f.name).name}")
            elif Path(f.name).name == "result.json":
                raw = t.extractfile(f).read()
                try:
                    r = json.loads(raw)
                except ValueError:
                    continue
                if not isinstance(r, dict) or not r.get("session_id") or not isinstance(r.get("usage"), dict):
                    continue
                u, p = r["usage"], Path(f.name).parts
                n = sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
                yield name, "/".join(p[:-3]), f.name, n, r.get("num_turns") or 1


def archive(ref, path):
    data = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=ROOT, capture_output=True, check=True).stdout
    return list(calls(data, Path(path).stem))


def main(argv):
    ref = argv[0] if argv else "origin/rohdaten"
    paths = argv[1:] or [x for x in subprocess.run(["git", "ls-tree", "-r", "--name-only", ref, "agents/rohdaten"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split() if x.endswith(".tgz")]
    with ProcessPoolExecutor(4) as pool:
        rows = [r for x in pool.map(archive, [ref] * len(paths), paths) for r in x]
    groups, more = defaultdict(list), defaultdict(int)
    for name, folder, path, n, turns in rows:
        if turns > 1:
            more[name] += 1
        else:
            groups[name, folder].append((n, path))
    total, high = defaultdict(int), defaultdict(list)
    whole = {a: statistics.median(n for (b, _), v in groups.items() if b == a for n, _ in v) for a in {a for a, _ in groups}}
    for (name, folder), v in groups.items():
        med = statistics.median(n for n, _ in v) if len(v) > 9 else whole[name]
        total[name] += len(v)
        high[name] += [(n, med, p) for n, p in v if n > 3 * med]
    print("| archive | calls of one turn | far above | largest input | calls of more turns |\n|---|---|---|---|---|")
    for name in sorted(set(total) | set(more)):
        print(f"| {name} | {total[name]} | {len(high[name])} | {max((n for (a, _), v in groups.items() if a == name for n, _ in v), default=0)} | {more[name]} |")
    for name, v in sorted(high.items()):
        for n, med, p in v:
            print(f"far above: {name}, {p}: {n} tokens, median {med:.0f}")
    print(f"{sum(map(len, high.values()))} of {sum(total.values())} calls of one turn far above, in {sum(1 for n in total.values() if n)} archives; {len(paths)} archives read")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
