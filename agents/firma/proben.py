#!/usr/bin/env python3
"""The part of the evaluation that needs the solver, against another way (L#27). No model calls. Exit 1 if one differs.

    python3 agents/firma/proben.py

1. The own division: for 50 buyers drawn from both sets of rounds and a statement drawn for each (worth and time costs above, below or as they are, or 0),
   the gain under both rules as `gain` in agents/melden_gross.py and agents/melden.py; auswertung.py reaches it without their settlement.
2. The market with the half: where every even buyer halves its worths and the others are true, the surplus of k2.json at V 0.5, which k2.py computed.
3. The two bounds of raeumung.py hold in each of these clearings (assert there).
4. Two cases no buyer and no prediction has (objections 1 and 2 in einwaende.md): a first order worth 1, whose false figure is the true one; a prediction with
   an entry by the rule of the room and an ordinary one.
"""
import copy
import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor

import raeumung
from auswertung import ausgang, eigen
from gemeinsam import FIRMA, meldet, melden, melden_gross, regeln, runden
from zeilen import kurz, uebernommen


def sparte(job):
    satz, rid, n, start = job
    rnd, w = raeumung.runde(satz, rid), random.Random(start)
    gesagt = copy.deepcopy(rnd["orders"][n]["orders"])
    for o in gesagt:
        o["value"] = max(1, o["value"] * w.choice([1, 2, 3, 5]) // w.choice([1, 2, 4]))
        for feld, zahl in (("waiting", "amount"), ("deadline", "lateCost")):
            if feld in o:
                if x := o[feld][zahl] * w.choice([0, 1, 1, 2, 4]) // w.choice([1, 2]):
                    o[feld][zahl] = x
                else:
                    del o[feld]
    profil = ["t"] * len(rnd["orders"])
    profil[n] = kurz(gesagt)
    r = raeumung.raeumen((satz, rid, profil))
    optimum = regeln.cleared(rnd["bids"], rnd["orders"])[3]["surplus"]
    modul = melden_gross if satz == "gross" else melden
    return [(satz, rid, n, regel, modul.gain(rnd, n, regel, gesagt)[0], eigen(regel, r, n, optimum)) for regel in ("pivot", "pay-as-bid")]


def markt(job):
    satz, rid, soll = job
    rnd = raeumung.runde(satz, rid)
    profil = [kurz(meldet(b["orders"], "V", 0.5)) if n % 2 == 0 else "t" for n, b in enumerate(rnd["orders"])]
    return satz, rid, raeumung.raeumen((satz, rid, profil))[0], soll


def main():
    w, rr = random.Random(5), runden()
    jobs = []
    for satz, zahl in (("gross", 10), ("klein", 40)):
        for i in range(zahl):
            r = w.choice(rr[satz])
            jobs.append((satz, r["id"], w.randrange(len(r["orders"])), i))
    k2 = [(r["satz"], r["runde"], r["markt"]["half (even) 0.5"]) for r in json.loads((FIRMA / "k2.json").read_text())]
    with ProcessPoolExecutor() as ex:
        eins = [x for y in ex.map(sparte, jobs) for x in y]
        zwei = list(ex.map(markt, k2))
    falsch = [x for x in eins if x[4] != x[5]] + [x for x in zwei if x[2] != x[3]]
    wert = lambda w: [{"id": "o0", "value": w}]
    erfunden = [("figure of the note", wahr, sagt, zahl, soll) for wahr, sagt, zahl, soll in ((1, 1, 1, False), (10, 5, 5, True), (10, 10, 5, False), (10, 5, None, False))
                if uebernommen(wert(wahr), wert(sagt), zahl) is not soll]
    nur_mit_platz, gilt, gilt_nicht = {(False, True)}, {(True, True)}, {(False, False)}
    erfunden += [("outcome", x, soll) for x, soll in (([nur_mit_platz, gilt], "nicht entscheidbar"), ([nur_mit_platz, gilt_nicht], "nicht eingetroffen"), ([gilt, gilt], "eingetroffen"),
                                                      ([gilt | gilt_nicht], "offen")) if ausgang(x) != soll]
    falsch += erfunden
    for x in falsch[:10]:
        print("  FAULT", x)
    print(f"proben: own division {len(eins)} gains, {sum(x[4] != 0 for x in eins)} of them not 0; market with the half {len(zwei)} rounds as k2.json; 8 made-up cases; {len(falsch)} faults")
    return 1 if falsch or not any(x[4] > 0 for x in eins) or not any(x[4] < 0 for x in eins) else 0


if __name__ == "__main__":
    sys.exit(main())
