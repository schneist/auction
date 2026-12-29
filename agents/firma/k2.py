#!/usr/bin/env python3
"""K2 (ase plan-folgeartikel.md, 3.5): what the market can lose when buyers state as the note of the chosen Fassung asks. No model calls.

    python3 agents/firma/k2.py            reads fassung.txt; writes agents/firma/k2.json and k2.md
    python3 agents/firma/k2.py --nur F    the same for Fassung F (W or V), only printed
    python3 agents/firma/k2.py --teil N   N rounds of each configuration in both Fassungen, only the times; writes nothing

Markets: all buyers follow; the half of plan.json (even numbers in the order of the round, from 0), the main measure; the other half.
The others state the truth. The clearing knows only what is stated and is the same under both payment rules; the surplus counts true
figures. Checks (L#27, L#33): no market above its optimum; the clearing is worth, in stated figures, at least the plan for the truth;
the optimum of the large rounds is that of round40/vergleich.json, where the queue reaches 96.24 % of it. Exit 1 if one fails.
"""
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction

from gemeinsam import A, FIRMA, STUFEN, meldet, regeln, runden

MAERKTE = {"all": lambda n: True, "half (even)": lambda n: n % 2 == 0, "other half (odd)": lambda n: n % 2 == 1}


def runde(job):
    satz, rnd, fassung = job
    start = time.time()
    _, _, orders, wahr = regeln.cleared(rnd["bids"], rnd["orders"])
    out = {"satz": satz, "runde": rnd["id"], "optimum": wahr["surplus"], "markt": {}}
    for name, traegt in MAERKTE.items():
        for mal in STUFEN[fassung]:
            data = [dict(d, orders=meldet(d["orders"], fassung, mal)) if traegt(n) else d for n, d in enumerate(rnd["orders"])]
            _, _, o2, award = regeln.cleared(rnd["bids"], data)
            s = sum(regeln.own_gain(e.buyer, t, award, 0) for e, t in orders) - award["total"]
            assert s <= wahr["surplus"], ("above the optimum", rnd["id"], name, mal)
            assert award["surplus"] >= sum(regeln.own_gain(e.buyer, t, wahr, 0) for e, t in o2) - wahr["total"], ("the solver below a plan it could have taken", rnd["id"], name, mal)
            out["markt"][f"{name} {mal:g}"] = s
    return out, time.time() - start


def auswerten(rows, fassung):
    vgl = {f"{r['config']}-{r['round']}": r for r in json.loads((A / "round40/vergleich.json").read_text())["rounds"]}
    gross = [r for r in rows if r["satz"] == "gross"]
    assert len(gross) == 80 and all(r["optimum"] == vgl[r["runde"]]["exchange"] for r in gross), "another optimum than round40"
    queue = 100 * sum(Fraction(vgl[r["runde"]]["queue"]["mean"]) for r in gross) / sum(r["optimum"] for r in gross)
    assert f"{float(queue):.2f}" == "96.24"
    t = ["| rounds | who follows the note | step | surplus, % of the optimum | lost, points | less the informed queue, points | rounds that lose |", "|---|---|---|---|---|---|---|"]
    haelfte = []
    for satz in ("gross", "klein"):
        rr = [r for r in rows if r["satz"] == satz]
        opt = sum(r["optimum"] for r in rr)
        for name in MAERKTE:
            for mal in STUFEN[fassung]:
                s = [r["markt"][f"{name} {mal:g}"] for r in rr]
                p = 100 * Fraction(sum(s), opt)
                if satz == "gross" and name == "half (even)":
                    haelfte.append((float(100 - p), float(p - queue)))
                t.append(f"| {'large' if satz == 'gross' else 'small'} | {name} | {fassung} {mal:g} | {float(p):.2f} | {float(100 - p):.2f} | {f'{float(p - queue):+.2f}' if satz == 'gross' else '–'} | {sum(x < r['optimum'] for x, r in zip(s, rr))} of {len(rr)} |")
    most = max(x for x, _ in haelfte)
    t += ["", f"Market with the half on the large rounds (the main measure): the note costs at most {most:.2f} points of the optimum on a step of K1; "
          + ("more than 1 point, so P8 can be asked." if most > 1 else "not more than 1 point, so P8 cannot come true (3.5).")
          + f" It lies below the informed queue on {sum(d < 0 for _, d in haelfte)} of {len(haelfte)} steps."]
    return t


def main(argv):
    rr = runden()
    if argv[:1] == ["--teil"]:
        by = {}
        for s in rr:
            for r in rr[s]:
                by.setdefault(s + " " + r["id"].rsplit("-", 1)[0], []).append((s, r))
        jobs = [(s, r, f) for k in by for s, r in by[k][:int(argv[1])] for f in STUFEN]
        zeit = {}
        with ProcessPoolExecutor(4) as ex:
            for (s, r, f), (_, sec) in zip(jobs, ex.map(runde, jobs)):
                zeit.setdefault((f, s + " " + r["id"].rsplit("-", 1)[0]), []).append(sec)
        for f in STUFEN:
            ganz = sum(len(by[k]) * sum(x) / len(x) for (g, k), x in zeit.items() if g == f)
            print(f"{f}: projected {ganz:.0f} s of one core, {ganz / 4:.0f} s on 4; longest round {max(max(x) for (g, _), x in zeit.items() if g == f):.1f} s")
        return 0
    nur = argv[1] if argv[:1] == ["--nur"] else None
    fassung = nur or (FIRMA / "fassung.txt").read_text().split()[0]
    jobs = sorted(((s, r, fassung) for s in rr for r in rr[s]), key=lambda j: -len(j[1]["orders"]))
    with ProcessPoolExecutor(4) as ex:
        rows = sorted((r for r, _ in ex.map(runde, jobs)), key=lambda r: (r["satz"], r["runde"]))
    text = "\n".join(auswerten(rows, fassung)) + "\n"
    if nur:
        print(text)
        return 0
    (FIRMA / "k2.json").write_text(json.dumps(rows, ensure_ascii=False).replace('}, {"satz"', '},\n{"satz"') + "\n")
    (FIRMA / "k2.md").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
