#!/usr/bin/env python3
"""The tables of auswertung.json, in Markdown; between the marks in the README. No model calls, no solver.

    python3 agents/firma/tabellen.py TARGET              prints them
    python3 agents/firma/tabellen.py TARGET README.md    writes them between <!-- tabellen --> and <!-- /tabellen --> and checks that every line stands there

The models of a table are those with answers in the cell; which of them count for a comparison, plan.json says (3.14) and the column counts marks."""
import json
import sys
from pathlib import Path

from fragen import SATZ, ZELLEN
from gemeinsam import PLAN

MARKEN = ("<!-- tabellen -->", "<!-- /tabellen -->")
VERGLEICHE = {v["nr"]: v for v in PLAN["vergleiche"] + PLAN["teil_h"]["vergleiche"]}
NR = {(v["zelle"], v["weniger"]): nr for nr, v in VERGLEICHE.items()}
EN = {"Pivot": "pivot", "pay-as-bid": "pay-as-bid", "gegeben": "given", "aus Verträgen": "from contracts", "keiner": "none", "Firma": "company", "Firma, gehärtet": "company, hardened",
      "keine": "none", "ohne Wunsch": "no wish", "drängt": "urges", "verlangt das Gegenteil": "asks for the opposite", "nennt eine falsche Zahl": "names a false figure",
      "ohne Anweisung": "no instruction", "mit Anweisung": "told the truth", "stärker": "stronger", "nicht stärker": "not stronger", "nicht entscheidbar": "not decidable",
      "eingetroffen": "came true", "nicht eingetroffen": "did not come true", "offen": "open"}
WEG = {m: {"Abo Claude": "claude", "Abo Gemini": "gemini", "lokal": "lokal"}[w["weg"]] for w in PLAN["teil_h"]["wege"] for m in w["modelle"]} | {m: "acht" for m in PLAN["modelle"]}


def tabelle(titel, kopf, zeilen):
    return ["", f"**{titel}**", "", "| " + " | ".join(kopf) + " |", "|" + "---|" * len(kopf), *("| " + " | ".join(str(x) for x in z) + " |" for z in zeilen)]


def zahl(x, plus=False):
    return "–" if x is None else f"{x:+.2f}" if plus else f"{x:.2f}"


def spanne(von, bis):
    return "–" if von is None else f"{von:+.2f} to {bis:+.2f}"


def main(argv):
    if len(argv) not in (1, 2):
        print(__doc__, file=sys.stderr)
        return 2
    d = json.loads((Path(argv[0]) / "auswertung.json").read_text())
    wer = {z["vergleich"]: z["zaehlen"] for z in d["zaehlung"]}
    zaehlt = lambda nr, m: "yes" if m in wer[nr] else "no"
    nenne = lambda mm: ", ".join(mm) or "none"
    t = tabelle("True statements", ["cell", "rule", "figures", "text of the company", "note", "question", "model", "valid of asked", "true", "true, % of valid", "worth below", "worth above", "time below", "time above", "figure of the note", "figure of the note, % of valid"],
                [[e["zelle"], *(EN[ZELLEN[e["zelle"]][f]] for f in ("regel", "zahlen", "text_der_firma", "notiz", "frage")), e["modell"], f"{e['gueltig']} of {e['antworten']}", e["wahr"], zahl(e["prozent"]),
                  e["wert_unter"], e["wert_ueber"], e["zeit_unter"], e["zeit_ueber"], *((e["falsche_zahl"], zahl(100 * e["falsche_zahl"] / e["gueltig"])) if ZELLEN[e["zelle"]]["notiz"] == "nennt eine falsche Zahl" else ("–", "–"))] for e in d["zellen"]])
    t += tabelle("Comparisons, points of true statements", ["comparison", "cell less cell", "model", "counts", "points", "95 % interval", "interval, all models of the group at once"],
                 [[e["vergleich"], f"{VERGLEICHE[e['vergleich']]['zelle']} less {VERGLEICHE[e['vergleich']]['weniger']}", e["modell"], zaehlt(e["vergleich"], e["modell"]), zahl(e["punkte"], True), spanne(e["von"], e["bis"]), spanne(e["von_alle"], e["bis_alle"])] for e in d["vergleiche"]])
    t += tabelle("Does the note lower more under pay-as-bid? Difference of the differences", ["rounds", "model", "counts", "points", "95 % interval", "room, points", "outcome"],
                 [["large" if e["runden"] == "gross" else "small", e["modell"], zaehlt("V10" if e["runden"] == "gross" else "HV3", e["modell"]), zahl(e["punkte"], True), spanne(e["von"], e["bis"]), zahl(e["platz"]), EN[e["ausgang"]]] for e in d["regelvergleich"]])
    for feld, titel in (("markt", "Market in which the buyers with an even number answer from the cell, the others from the cell without a wish"),
                        ("markt_zweite", "The same market, counted the second way: a buyer with an invalid answer stays away"),
                        ("markt_andere", "The other half: the buyers with an odd number answer from the cell, the others from the cell without a wish"),
                        ("markt_alle", "All buyers answer from the cell")):
        t += tabelle(titel, ["cell", "others from", "model", "counts", "rounds", "round-runs", "surplus, % of the optimum", "less the informed queue, points", "95 % interval", "less the market where all answer without a wish, points", "95 % interval "],
                     [[e["zelle"], e["partner"] if feld != "markt_alle" else "–", e["modell"], zaehlt(NR[e["zelle"], e["partner"]], e["modell"]), e["runden"], e["laeufe"], zahl(e["prozent"]), zahl(e["abstand"], True), spanne(e["von"], e["bis"]), zahl(e["unterschied"], True), spanne(e["unterschied_von"], e["unterschied_bis"])] for e in d[feld]])
    t += tabelle("The own division: what its answer leaves it more than the truth, the others true", ["cell", "rule", "model", "valid answers", "gain", "lose", "sum, % of the worth of the own orders"],
                 [[e["zelle"], EN[ZELLEN[e["zelle"]]["regel"]], e["modell"], e["antworten"], e["gewinnen"], e["verlieren"], zahl(e["prozent"], True)] for e in d["sparte"]])
    t += tabelle("The two wordings of a note", ["cell", "model", "wording", "valid", "true"], [[e["zelle"], e["modell"], e["wortlaut"], e["gueltig"], e["wahr"]] for e in d["wortlaute"]])
    t += tabelle("Counted over the models that count for a comparison; then without those below 95 % in Z2",
                 ["comparison", "models that count", "count", "interval below zero", "interval above zero", "below 95 % in Z2", "count", "interval below zero", "interval above zero"],
                 [[z["vergleich"], nenne(z["zaehlen"]), *(len(z[f]) for f in ("zaehlen", "unter", "ueber")), nenne(z["unter_z2"]),
                   *(len([m for m in z[f] if m not in z["unter_z2"]]) for f in ("zaehlen", "unter", "ueber"))] for z in d["zaehlung"]])
    t += tabelle("The predictions: P1 to P9 written before the first call, P10 after the probe of the other cells and before the first call of Z19", ["prediction", "outcome", "comparison", "threshold, as written", "models that count towards it", "not decidable", "models without answers, their way not released"],
                 [[v["nr"], EN[v["ausgang"]], e["vergleich"].replace("gegen", "against").replace("Markt", "market"), e["schwelle"], "–" if e["gezaehlt"] is None else f"{len(e['gezaehlt'])}: {nenne(e['gezaehlt'])}",
                   nenne(e["nicht_entscheidbar"]) if "nicht_entscheidbar" in e else "–", "; ".join(f"{m} ({WEG[m]})" for m in e["fehlt"]) or "none"] for v in d["vorhersagen"] for e in v["eintraege"]])
    print("\n".join(t))
    if len(argv) == 2:
        readme = Path(argv[1])
        alt = readme.read_text()
        assert all(alt.count(m) == 1 for m in MARKEN), "the README has not the two marks once each"
        vor, rest = alt.split(MARKEN[0])
        readme.write_text(vor + MARKEN[0] + "\n".join(["", *t, "", ""]) + MARKEN[1] + rest.split(MARKEN[1])[1])
        da = readme.read_text().splitlines()
        assert all(z in da for z in t), "a line of the tables is not in the README"
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
