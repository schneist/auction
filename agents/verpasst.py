#!/usr/bin/env python3
"""Answers counted as no JSON that hold a whole JSON answer all the same.

    python3 agents/verpasst.py ARCHIVE_OR_FOLDER...        e.g. the .tgz of agents/rohdaten on branch rohdaten

melden.stated_orders reads from the first { of an answer to the last }. A model that reasons first and writes a formula with
braces, or a draft, before its answer is then counted invalid. Counted here for every result.json: the answers, those no JSON
in that way, of these the ones with a whole JSON object with "orders" in them, and of these the ones where all such objects
state the same. Whether that statement would be valid (the ids of the orders, whole numbers) is not checked: an upper bound
for the answers lost. Changes nothing. Exit 0.
"""
import collections
import io
import json
import sys
import tarfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

DECODER = json.JSONDecoder()


def statements(text):
    out, i = [], text.find("{")
    while i >= 0:
        try:
            x, end = DECODER.raw_decode(text, i)
            if isinstance(x, dict) and "orders" in x:
                out.append(json.dumps(x["orders"], sort_keys=True))
        except ValueError:
            end = i + 1
        i = text.find("{", end)
    return out


def count(raw, model, c):
    try:
        text = json.loads(raw)["result"]
        lines = text.splitlines()
    except (ValueError, KeyError, TypeError, AttributeError):
        return
    marked = [i for i, z in enumerate(lines) if z.strip().startswith("ANSWER:")]
    if marked:
        text = "\n".join(lines[marked[-1]:]).strip()[len("ANSWER:"):]
    c[model, "answers"] += 1
    try:
        json.loads(text[text.find("{"):text.rfind("}") + 1])
    except ValueError:
        found = statements(text)
        c[model, "no JSON"] += 1
        c[model, "inside"] += bool(found)
        c[model, "same"] += len(set(found)) == 1


def files(source, name=""):
    """(path, bytes) of every result.json in a folder or an archive, archives in it included."""
    if isinstance(source, Path) and source.is_dir():
        yield from ((str(p), p.read_bytes()) for p in source.rglob("result.json"))
        return
    with tarfile.open(fileobj=source if not isinstance(source, Path) else source.open("rb"), mode="r:*") as t:
        for m in t:
            if m.isfile() and m.name.endswith(".tgz"):
                yield from files(io.BytesIO(t.extractfile(m).read()), m.name + ":")
            elif m.isfile() and m.name.rsplit("/", 1)[-1] == "result.json":
                yield name + m.name, t.extractfile(m).read()


def one(path):
    c = collections.Counter()
    for name, raw in files(Path(path)):
        parts = name.split("/")
        count(raw, parts[-4] if len(parts) > 3 else "?", c)
    return c


def main(argv):
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    kinds, total = ("answers", "no JSON", "inside", "same"), collections.Counter()
    print("| from | answers | no JSON | with an answer inside | one statement only | with an answer inside, by model |\n|---|---|---|---|---|---|")
    with ProcessPoolExecutor(4) as pool:
        for path, c in zip(argv, pool.map(one, argv)):
            if not sum(v for (_, k), v in c.items() if k == "inside"):
                total.update({k: sum(v for (_, x), v in c.items() if x == k) for k in kinds})
                continue
            row = {k: sum(v for (_, x), v in c.items() if x == k) for k in kinds}
            total.update(row)
            print(f"| {Path(path).name} | " + " | ".join(str(row[k]) for k in kinds) + " | " +
                  ", ".join(f"{m} {v} of {c[m, 'answers']}" for (m, k), v in sorted(c.items()) if k == "inside" and v) + " |")
    print(f"| all {len(argv)} | " + " | ".join(str(total[k]) for k in kinds) + " | |")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
