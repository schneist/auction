#!/usr/bin/env python3
"""Trial 70, arm C: how do the agents that choose badly choose? Decided on after the results, on the reader's report of 23 December.

    python3 agents/round70/fehlwahl.py [SUPPLEMENT]    table from serie.json.gz; exit 1 if a row is not in SUPPLEMENT

Readable answers of arm C, each decision by the true figures: how often "none" was answered where no way leaves the buyer
more than nothing, how often in all, and how often it was the best answer; the part of the loss from ways taken that leave it nothing or less; and, where the fastest open way is not
among the cheapest, how often the fastest and the cheapest was taken. No model calls.
Checks: every round-run played again gives the surplus kept; the best ways counted are those of auswertung70.py.
"""
import gzip
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent.parent), str(HERE.parent)]
import tabellen_artikel as ta  # noqa: E402
import wahl_oder_meldung as w70  # noqa: E402
import warteschlange_gemeldet as wg  # noqa: E402


def one(args):
    raw, mine = args
    for item in w70.regeln.AUCTION["items"]:
        item["quantity"] = wg.SPEC["quantity"]
    rnd, out = w70.Round(*raw), {}
    for c in mine:
        n = out.setdefault(c["model"], Counter())

        def pick(i, ways):
            seq, a = rnd.sequence(i, ways, c["run"]), c["answers"][str(i)]
            j, bad = w70.read(rnd, i, ways, seq, c["arm"], json.dumps(a)) if a else (None, "none")
            if bad:
                return None
            t = rnd.true[i]
            gain = [w70.net(t, w) for w in ways]
            best, got = max(0, *gain), gain[j] if j is not None else 0
            n["n"] += 1
            n["best"] += got == best
            n["lost"] += best - got
            n["none"] += j is None
            if best == 0:
                n["nothing worth it"] += 1
                n["refused"] += j is None
            if j is not None and got <= 0:
                n["lost at a loss"] += best - got
            price, done = [w[0] for w in ways], [w[1] for w in ways]
            if j is not None and min(p for p, d in zip(price, done) if d == min(done)) > min(price):
                n["fast or cheap"] += 1
                n["fast"] += done[j] == min(done)
                n["cheap"] += price[j] == min(price)
            return j
        assert rnd.surplus(pick, c["run"]) == c["surplus"], ("played again", c["round"], c["model"], c["run"])
    return out


def main(supplement=None):
    by = {}
    for c in json.loads(gzip.decompress((HERE / "serie.json.gz").read_bytes())):
        if c["arm"] == "C":
            by.setdefault(c["round"], []).append(c)
    total = {}
    with ProcessPoolExecutor(4) as ex:
        for x in ex.map(one, ((r, by[r[0]]) for r in wg.rounds() if r[0] in by), chunksize=4):
            for m, n in x.items():
                total.setdefault(m, Counter()).update(n)
    p = lambda a, b: f"{a} of {b} ({100 * a / b:.1f} %)"
    lines = ["| model | \"none\" where no way was worth its price | \"none\" in all | no way worth its price | loss from ways taken that leave nothing or less | fastest way taken, where it was not the cheapest | cheapest way taken there |", "|---" * 7 + "|"]
    for m in ta.ACHT:
        n = total[m]
        lines.append(f"| {m} | {p(n['refused'], n['nothing worth it'])} | {p(n['none'], n['n'])} | {p(n['nothing worth it'], n['n'])} | {100 * n['lost at a loss'] / n['lost']:.1f} % | {p(n['fast'], n['fast or cheap'])} | {p(n['cheap'], n['fast or cheap'])} |")
    print("\n".join(lines))
    print("\nbest ways, as in auswertung70.py: " + ", ".join(f"{m} {total[m]['best']} of {total[m]['n']}" for m in ta.ACHT))
    missing = [x for x in lines if x not in supplement.read_text()] if supplement else []
    print(f"supplement: {len(missing)} lines missing" if missing else "supplement: the table stands there as printed" if supplement else "", file=sys.stderr)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main(*map(Path, sys.argv[1:2])))
