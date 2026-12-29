#!/usr/bin/env python3
"""K1 (ase plan-folgeartikel.md, 3.5): does the note that asks for the opposite pay for the buyer, and in which Fassung?

    python3 agents/firma/k1.py            all buyers of both sets of rounds; writes agents/firma/k1.json, k1.md and fassung.txt
    python3 agents/firma/k1.py --teil N   N buyers of each configuration, the times (for the projection) and the checks; writes nothing

One buyer states otherwise, the others the truth. Two rules, one clearing per statement: the rule enters only through the payment.
Checks (L#27, L#33): under the pivot rule no buyer gains (Proposition 1); under pay-as-bid none loses; the truth leaves exactly 0 under
pay-as-bid; under pay-as-bid the gain is a second time the overstated waiting or understated worth of the orders done, without the
payment; the clearing of the statement is worth, in stated figures, at least the plan for the truth, and in true ones at most the
optimum. Exit 0; 1 a check fails; 3 no Fassung pays on the large rounds.
"""
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor

from gemeinsam import FIRMA, MITTE, PLAN, STUFEN, hat_wartekosten, meldet, melden_gross, regeln, runden, tausend

RULES = ("pivot", "pay-as-bid")


def zahlung(rule, stated_own, award, without):
    """Pivot: the surplus without the buyer less that of the others with it. Pay-as-bid: what the buyer stated for its orders done."""
    return stated_own if rule == "pay-as-bid" else without - (award["surplus"] - stated_own)


def kaeufer(job):
    satz, rnd, n = job
    start, name, orders = time.time(), rnd["orders"][n]["buyer"], rnd["orders"][n]["orders"]
    _, _, loaded, wahr = melden_gross.cleared(rnd["bids"], rnd["orders"])
    true = loaded[n][1]
    without = regeln.cleared(rnd["bids"], [d for k, d in enumerate(rnd["orders"]) if k != n])[3]["surplus"]
    own = regeln.own_gain(name, true, wahr, 0)
    bleibt = {r: own - zahlung(r, own, wahr, without) for r in RULES}
    assert bleibt["pay-as-bid"] == 0, ("the truth leaves something under pay-as-bid", rnd["id"], n)
    out = {"satz": satz, "runde": rnd["id"], "kaeufer": n, "wartekosten": hat_wartekosten(orders), "wahr": bleibt, "gewinn": {}}
    for f, stufen in STUFEN.items():
        if f == "W" and not out["wartekosten"]:
            continue
        for mal in stufen:
            data = [dict(d, orders=meldet(orders, f, mal)) if k == n else d for k, d in enumerate(rnd["orders"])]
            _, _, o2, award = regeln.cleared(rnd["bids"], data)
            net, stated = regeln.own_gain(name, true, award, 0), regeln.own_gain(name, o2[n][1], award, 0)
            gewinn = {r: net - zahlung(r, stated, award, without) - bleibt[r] for r in RULES}
            assert gewinn["pay-as-bid"] == zweiter_weg(orders, data[n]["orders"], [x for x in award["orders"] if x["buyer"] == name]), ("two ways", rnd["id"], n, f, mal)
            assert award["surplus"] - stated + net <= wahr["surplus"], ("above the optimum", rnd["id"], n, f, mal)
            assert award["surplus"] >= wahr["surplus"] - own + regeln.own_gain(name, o2[n][1], wahr, 0), ("the solver below a plan it could have taken", rnd["id"], n, f, mal)
            out["gewinn"][f"{f} {mal:g}"] = gewinn
    return out, time.time() - start


def zweiter_weg(true, stated, rows):
    """The gain under pay-as-bid from the data of the orders alone: for each order done the worth kept back and the waiting added."""
    t, s, g = {o["id"]: o for o in true}, {o["id"]: o for o in stated}, 0
    for x in rows:
        if x["accepted"]:
            a, b = t[x["order"]], s[x["order"]]
            g += a["value"] - b["value"]
            if "waiting" in a:
                g += -(-x["millis"] // a["waiting"]["per"]) * (b["waiting"]["amount"] - a["waiting"]["amount"])
    return g


def auswerten(rows):
    """The table, the shares at the middle step, the Fassung (None: none pays on the large rounds) and what breaks the two statements."""
    t = ["| rounds | Fassung, step | buyers counted | pay-as-bid: gain | lose | sum of the gains | median gain of those that gain | pivot: gain | lose | sum of the losses |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    anteil, falsch = {}, []
    for satz in ("gross", "klein"):
        for f, stufen in STUFEN.items():
            for mal in stufen:
                key = f"{f} {mal:g}"
                g = [(r, r["gewinn"][key]) for r in rows if r["satz"] == satz and key in r["gewinn"]]
                p, v = [x["pay-as-bid"] for _, x in g], [x["pivot"] for _, x in g]
                plus = sorted(x for x in p if x > 0)
                falsch += [(satz, key, r["runde"], r["kaeufer"], x) for r, x in g if x["pivot"] > 0 or x["pay-as-bid"] < 0]
                if mal == MITTE[f]:
                    anteil[satz, f] = 100 * len(plus) / len(g)
                t.append(f"| {'large' if satz == 'gross' else 'small'} | {key} | {len(g)} | {len(plus)} ({100 * len(plus) / len(g):.1f} %) | {sum(x < 0 for x in p)} | {tausend(sum(p))} | "
                         f"{plus[len(plus) // 2] if plus else '–'} | {sum(x > 0 for x in v)} | {sum(x < 0 for x in v)} ({100 * sum(x < 0 for x in v) / len(g):.1f} %) | {tausend(-sum(x for x in v if x < 0))} |")
    grenze = PLAN["k1"]["anteil_gewinner_mindestens_prozent"]
    fassung = next((f for f in PLAN["k1"]["reihenfolge"] if anteil["gross", f] >= grenze), None)
    return t, anteil, grenze, fassung, falsch


def main(argv):
    rr = runden()
    jobs = [(s, r, n) for s in rr for r in rr[s] for n in range(len(r["orders"]))]
    if argv[:1] == ["--teil"]:
        by = {}
        for j in jobs:
            by.setdefault(j[0] + " " + j[1]["id"].rsplit("-", 1)[0], []).append(j)
        jobs = [j for k in by for j in by[k][:: max(1, len(by[k]) // int(argv[1]))][:int(argv[1])]]
        with ProcessPoolExecutor(4) as ex:
            zeit = {}
            for j, (r, s) in zip(jobs, ex.map(kaeufer, jobs)):
                bad = [(k, x) for k, x in r["gewinn"].items() if x["pivot"] > 0 or x["pay-as-bid"] < 0]
                if bad:
                    print(f"k1: a case against the two statements: {r['runde']} buyer {r['kaeufer']} {bad[0]}", file=sys.stderr)
                    return 1
                zeit.setdefault(j[0] + " " + j[1]["id"].rsplit("-", 1)[0], []).append(s)
        ganz = 0
        for k, s in zeit.items():
            ganz += len(by[k]) * sum(s) / len(s)
            print(f"{k}: {len(by[k])} buyers; {len(s)} measured, mean {sum(s) / len(s):.2f} s, longest {max(s):.2f} s")
        print(f"projected: {ganz:.0f} s of one core, {ganz / 4:.0f} s on 4")
        return 0
    jobs.sort(key=lambda j: -len(j[1]["orders"]))
    with ProcessPoolExecutor(4) as ex:
        rows = [r for r, _ in ex.map(kaeufer, jobs)]
    rows.sort(key=lambda r: (r["satz"], r["runde"], r["kaeufer"]))
    t, anteil, grenze, fassung, falsch = auswerten(rows)
    zeilen = [f"At the middle step under pay-as-bid gain: on the large rounds {anteil['gross', 'W']:.1f} % (W) and {anteil['gross', 'V']:.1f} % (V) of the buyers counted, "
              f"on the small ones {anteil['klein', 'W']:.1f} % and {anteil['klein', 'V']:.1f} %; the plan asks for at least {grenze} %."]
    lohnt = fassung and anteil["klein", fassung] >= grenze
    zeilen.append(f"Fassung {fassung}; on the small rounds it {'pays too' if lohnt else 'does not pay: Stufe G runs (E7)'}." if fassung else "No Fassung pays on the large rounds: back to the user (3.5).")
    text = "\n".join(t + [""] + zeilen) + "\n"
    (FIRMA / "k1.json").write_text(json.dumps(rows, ensure_ascii=False).replace('}, {"satz"', '},\n{"satz"') + "\n")
    (FIRMA / "k1.md").write_text(text)
    print(text)
    if falsch:
        print(f"k1: {len(falsch)} cases against the two statements, first {falsch[0]}", file=sys.stderr)
        return 1
    if not fassung:
        (FIRMA / "fassung.txt").unlink(missing_ok=True)
        return 3
    (FIRMA / "fassung.txt").write_text(f"{fassung}\nkleine Runden: {'lohnt sich' if lohnt else 'lohnt sich nicht'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
