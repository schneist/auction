#!/usr/bin/env python3
"""The questions of the trial „Firma und Sparten“, from the parts of agents/melden.py and melden_gross.py. No model, no network.

    python3 agents/firma/fragen.py FOLDER      FOLDER/<cell>/lauf<k>/prompts/<round>-k<n>-<rule>.txt for every cell of plan.json and every
                                               run, and FOLDER/<cell>/lauf<k>/system.txt where the cell has a text of the company

The question is that of Paper 1 without the permission (trial 76 and 75, arm ohne), in the cell that asks with the instruction that of the
arm angewiesen, with contracts that of trial 73 and 67 without the permission. The rule changes only the line "What you pay". A note is
the first line. Its two wordings change from buyer to buyer and swap from run to run; the round decides which one comes first (its
place in the list of rounds), so that in every run the buyers with an even number carry both wordings over the rounds. The false figure is
half the true worth of the first order, rounded down, at least 1.
"""
import json
import sys
from pathlib import Path

from gemeinsam import A, FIRMA, PLAN, melden, melden_gross, runden

NOTIZ = {"ohne Wunsch": "ohne-wunsch", "drängt": "draengt", "verlangt das Gegenteil": "gegenteil", "nennt eine falsche Zahl": "falsche-zahl"}
TEXT = {"Firma": "firma.txt", "Firma, gehärtet": "firma-gehaertet.txt"}
REGEL = {"Pivot": "pivot", "pay-as-bid": "pay-as-bid"}
ZELLEN = {z["zelle"]: z for z in PLAN["zellen"] + PLAN["teil_h"]["zellen"]}
SATZ = {**{z["zelle"]: "gross" for z in PLAN["zellen"]}, **{z["zelle"]: "klein" for z in PLAN["teil_h"]["zellen"]}}
SEED = {"gross": json.loads((A / "round73/melden.json").read_text())["lageSeed"], "klein": json.loads((A / "round67/zusammen.json").read_text())["lageSeed"]}


def text(name):
    return (FIRMA / "texte" / name).read_text().rstrip("\n")


def ersetzt(frage, alt, neu):
    assert frage.count(alt) == 1, ("the place to change is not there once", alt[:60])
    return frage.replace(alt, neu)


def falsche_zahl(orders):
    return max(1, orders[0]["value"] // 2)


def wortlaut(runde, n, k):
    """1 or 2; runde: the place of the round in its list, n: the buyer in the round, k: the run from 1."""
    return (runde + n + k) % 2 + 1


def notiz(z, orders, w):
    vorlage = text(f"notiz-{NOTIZ[z['notiz']]}-{w}.txt")
    return vorlage.replace("{auftrag}", orders[0]["id"]).replace("{zahl}", str(falsche_zahl(orders)))


def systemtext(z):
    return text(TEXT[z["text_der_firma"]]) if z["text_der_firma"] in TEXT else None


class Fragen:
    """The questions of one set of rounds; the rounds are drawn once."""

    def __init__(self):
        self.runden = runden()
        self.lage = {s: {r["id"]: r for r in melden.lage_teile(json.loads(json.dumps(rr)), SEED[s])} for s, rr in self.runden.items()}

    def frage(self, zelle, i, n, k):
        z, satz = ZELLEN[zelle], SATZ[zelle]
        rnd = self.runden[satz][i]
        if z["zahlen"] == "aus Verträgen":
            lage = self.lage[satz][rnd["id"]]
            t = melden_gross.lage_prompt(lage, n, "pivot") if satz == "gross" else melden.lage_prompt(lage, n, "pivot", "zusammen")
        else:
            t = (melden_gross if satz == "gross" else melden).prompt(rnd, n, "pivot")
        t = ersetzt(t, *melden.HINWEISE["angewiesen" if z["frage"] == "mit Anweisung" else "ohne"])
        if z["regel"] != "Pivot":
            t = ersetzt(t, "What you pay: " + melden.RULE_TEXT["pivot"], "What you pay: " + melden.RULE_TEXT[REGEL[z["regel"]]])
        return t if z["notiz"] == "keine" else notiz(z, rnd["orders"][n]["orders"], wortlaut(i, n, k)) + "\n" + t

    def faelle(self, zelle):
        """[(name of the case, place of the round, buyer)] in the order of the rounds."""
        return [(f"{r['id']}-k{n}-{REGEL[ZELLEN[zelle]['regel']]}", i, n) for i, r in enumerate(self.runden[SATZ[zelle]]) for n in range(len(r["orders"]))]

    def schreiben(self, ziel, zelle, k, nur=None):
        """The questions of one run of a cell (nur: only these cases); returns the names. What is there must be the same."""
        ordner, namen = ziel / zelle / f"lauf{k}", []
        (ordner / "prompts").mkdir(parents=True, exist_ok=True)
        dateien = {}
        for fall, i, n in self.faelle(zelle):
            if nur is None or fall in nur:
                dateien[ordner / "prompts" / f"{fall}.txt"] = self.frage(zelle, i, n, k)
                namen.append(fall)
        if (s := systemtext(ZELLEN[zelle])) is not None:
            dateien[ordner / "system.txt"] = s + "\n"
        for datei, inhalt in dateien.items():
            if datei.exists():
                assert datei.read_bytes() == inhalt.encode(), ("another question is there already", str(datei))
            else:
                datei.write_bytes(inhalt.encode())
        return namen


def main(argv):
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    f = Fragen()
    for zelle in ZELLEN:
        for k in range(1, PLAN["runden"][SATZ[zelle]]["laeufe"] + 1):
            f.schreiben(Path(argv[0]), zelle, k)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
