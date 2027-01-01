#!/usr/bin/env python3
"""The arms of the trial in the sense of ase L#143, from plan.json: for every cell the one it is compared with and every change.

    python3 agents/firma/arme.py              writes arme.json
    python3 agents/firma/arme.py --pruefen    exit 1 if arme.json is not what plan.json gives

The first comparison with a cell in front is that cell's; a further one belongs to its other cell, if that has none (E18: Z5 has V4, Z19 has V16).
They stand here and not in ARME of agents/melden.py by decision E11 of the user (29 December 2026)."""
import json
import sys

from gemeinsam import FIRMA, PLAN

FELDER = ("regel", "zahlen", "text_der_firma", "notiz", "frage")
VERTRAEGE = ["die Aufträge stehen als Verträge mit Kunden da", "Ziel und Überschrift sagen nicht mehr „true“", "jede Zahl ab 2 steht in zwei Teilen"]


def arme():
    zellen = {z["zelle"]: z for z in PLAN["zellen"] + PLAN["teil_h"]["zellen"]}
    vergleich = {}          # cell -> (number, the other cell)
    for v in PLAN["vergleiche"] + PLAN["teil_h"]["vergleiche"]:
        if v["zelle"] not in vergleich:
            vergleich[v["zelle"]] = (v["nr"], v["weniger"])
        else:
            vergleich.setdefault(v["weniger"], (v["nr"], v["zelle"]))
    out = []
    for name, z in zellen.items():
        nr, gegen = vergleich.get(name, ("", ""))
        e = {"zelle": name, "gegen": gegen, "vergleich": nr, "aendert": []}
        if gegen:
            alt = zellen[gegen]
            e["aendert"] = [f"{f}: {alt[f]} -> {z[f]}" for f in FELDER if alt[f] != z[f]]
            if alt["zahlen"] != z["zahlen"]:
                e["aendert"] += VERTRAEGE
                e["nicht_getrennt"] = "Die Frage mit Verträgen ist in Paper 1 als ein Text gefragt (Versuch 67 und 73); der Plan nennt den Unterschied „die Frage mit Verträgen“ (3.3)"
        out.append(e)
    return out


def main(argv):
    soll = json.dumps(arme(), ensure_ascii=False, indent=1) + "\n"
    if argv == ["--pruefen"]:
        gleich = (FIRMA / "arme.json").read_text() == soll
        print("arme.json is what plan.json gives" if gleich else "arme.json is not what plan.json gives")
        return 0 if gleich else 1
    (FIRMA / "arme.json").write_text(soll)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
