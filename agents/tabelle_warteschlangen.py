#!/usr/bin/env python3
"""Table 5 of the article: the pivot market with the figures the eight state, less other uses of the figures: two queues and a
market that keeps the stated worths and puts average amounts in place of the stated costs of time.

    python3 agents/tabelle_warteschlangen.py GEMELDET MITTEL [ENTWURF]

GEMELDET: output of warteschlange_gemeldet.py; MITTEL: output of mittlere_dringlichkeit.py (both print their own checks).
With ENTWURF (ase knowledge/o71/entwurf-paper1.md): exit 1 if a row does not stand there as printed. No model calls.
A dagger: without zero also with all 8 comparisons of the column tested at once; the first column carries none, because
warteschlange_gemeldet.py does not test it so.
"""
import sys
from pathlib import Path

HEADS = ("| model | round-runs | market, stated figures", "| model | round-runs | stated worths and amounts")


def rows(path, head):
    text = Path(path).read_text()
    assert text.count(head) == 1, (path, head)
    lines = text[text.index(head):].split("\n")
    out = {}
    for x in lines[2:]:
        if not x.startswith("| "):
            break
        c = [y.strip() for y in x.strip("|").split("|")]
        out[c[0]] = c[1:]
    assert len(out) == 8, (path, len(out))
    return out


def clear(v):
    lo, hi = v[v.index("(") + 1:-1].split(" to ")
    return float(lo) > 0 or float(hi) < 0


def main(argv):
    a, b = rows(argv[0], HEADS[0]), rows(argv[1], HEADS[1])
    assert list(a) == list(b) and all(a[m][:2] == b[m][:2] for m in a), "round-runs and market in both outputs"
    out = ["| model | market, % of optimum | less the queue with true figures, points | less the queue with the same stated figures | less the market with average amounts for the costs of time |", "|---|---|---|---|---|"]
    for m in a:
        out.append(f"| {m} | {a[m][1]} | {a[m][6]} | {a[m][4]}{'†' * clear(a[m][5])} | {b[m][3]}{'†' * clear(b[m][4])} |")
    print("\n".join(out))
    if len(argv) == 3:
        missing = [x for x in out if x not in Path(argv[2]).read_text()]
        print(f"draft: {len(missing)} lines missing" if missing else "draft: Table 5 stands there as printed")
        return 1 if missing else 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
