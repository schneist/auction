"""Abnahme der Auswertung von Artikel A (Flow a4-bau, vierter Agentenschritt).

    auswertung-pruefen.sh [ordner-des-baus]      Vorgabe agents/firma; das Arbeitsverzeichnis ist der Klon von auction

Der Bau liefert, ohne Modell und ohne Netz:

    python3 <bau>/zeilen.py <ordner>/<zelle>/lauf<k>
        liest die Fragen des Laufs (prompts/<fall>.txt) und die Antworten <modell>/<fall>/run-1/result.json (Feld "result", wie
        agents/bedrock_melden.sh sie mit dem Ordner des Laufs als OUT schreibt; jeder Ordner neben prompts/ ist ein Modell), ohne
        Löser, und schreibt dort zeilen.json: eine Liste, je Antwort ein Eintrag
        {"modell", "fall", "gueltig", "wahr", "wert_unter", "wert_ueber", "zeit_unter", "zeit_ueber", "wortlaut", "falsche_zahl"}.
        gueltig und wahr wie agents/melden.py (stated_orders; wahr: die gemeldeten Aufträge sind die wahren), die vier Richtungen wie
        agents/melden_gross.py (direction), wortlaut 1 oder 2 nach der ersten Zeile der Frage (0 in einer Zelle ohne Notiz),
        falsche_zahl wahr, wenn die Notiz der Zelle eine Zahl nennt und der gemeldete Wert des ersten Auftrags diese Zahl ist. Die
        sieben Felder außer wortlaut sind true oder false. Eine ungültige Antwort hat in allen sieben false; ein Fall ohne result.json
        (ein Aufruf ohne Antwort) zählt als ungültige Antwort.
    python3 <bau>/auswertung.py --ohne-markt <ziel> <ordner> [<ordner> …]
        liest <ordner>/<zelle>/lauf<k>/zeilen.json und schreibt <ziel>/auswertung.json. Mit --ohne-markt rechnet es nichts, was den
        Löser braucht (Markt mit der Hälfte, eigene Sparte, zweite Zählweise).
    bash <bau>/vorhersagen.sh <ziel>
        druckt je Vorhersage eine Zeile, die mit „<Nummer>: <Ausgang>“ beginnt, aus <ziel>/auswertung.json.

auswertung.json, Anteile und Unterschiede in Prozent und Punkten (auf 0.01 genau):

    "zellen":         je Zelle und Modell {"zelle", "modell", "antworten", "gueltig", "wahr", "prozent" (wahr in % der gültigen),
                      "wert_unter", "wert_ueber", "zeit_unter", "zeit_ueber", "falsche_zahl"}, die sechs letzten als Zählungen
    "wortlaute":      je Zelle mit Notiz, Modell und Wortlaut {"zelle", "modell", "wortlaut", "gueltig", "wahr"}
    "vergleiche":     je Vergleich aus plan.json und Modell mit Antworten in beiden Zellen {"vergleich", "modell", "punkte" (Zelle weniger
                      Vergleichszelle), "von", "bis" (95 %-Intervall aus dem Ziehen der Runden, beide Zellen auf denselben Ziehungen),
                      "von_alle", "bis_alle" (mit allen Vergleichen der Spalte zugleich)}
    "regelvergleich": je Rundensatz ("runden": "gross" für V10 gegen V4, "klein" für HV3 gegen HV1) und Modell mit Antworten in allen vier
                      Zellen {"runden", "modell", "punkte" (Unterschied der Unterschiede), "von", "bis", "platz", "ausgang"}; Platz und
                      Ausgang („stärker“, „nicht entscheidbar“, „nicht stärker“) nach Abschnitt 3.4 des Plans
    "vorhersagen":    je Vorhersage, in der Reihenfolge von vorhersagen.md, {"nr", "ausgang", "eintraege"}; je Eintrag dort, in dessen
                      Reihenfolge, {"vergleich", "schwelle", "modelle"} wörtlich wie in vorhersagen.md, dazu "gezaehlt" (die Modelle des
                      Eintrags, für die gilt, woran er zählt) und "gilt" (ob die Schwelle erreicht ist). Ausgang: „eingetroffen“, wenn
                      jeder Eintrag gilt, sonst „nicht eingetroffen“. Für die Vorhersagen, die plan.json unter regelvergleich nennt,
                      zählt der Eintrag die Modelle mit Ausgang „stärker“ und nennt unter "nicht_entscheidbar" die Modelle mit diesem
                      Ausgang; erreicht er die Schwelle nur mit ihnen zusammen, heißt die Vorhersage „nicht entscheidbar“. Ein Eintrag
                      zum Markt hat mit --ohne-markt "gezaehlt" und "gilt" null, und die Vorhersage heißt „offen“.
                      Ein Modell eines Eintrags ohne Antworten (Entscheidung E16; sein Weg ist nicht freigegeben) steht unter "fehlt" und
                      nicht unter "gezaehlt" und "nicht_entscheidbar"; fehlt keines, darf "fehlt" wegbleiben. "gilt" ist null, wenn es davon
                      abhängt, ob die fehlenden Modelle zählten. Der Ausgang ist der, der herauskommt, wie immer sie geantwortet hätten
                      (je Modell: zählt, zählt nicht, bei den Vorhersagen zum Regelvergleich auch „nicht entscheidbar“); sonst „offen“.

Geprüft wird:
  - Die Vorhersagen bestehen ihre Abnahme noch (vorhersagen_pruefen): Der Agentenschritt darf vorhersagen.md schreiben.
  - zeilen.py an wenigen Läufen der Fragen, die fragen.py des Baus schreibt, mit Antworten, die die Abnahme selbst schreibt (wahr, wahr
    mit Zahlen als Text, Wert höher oder tiefer, Zeitkosten höher oder tiefer, die Zahl der Notiz übernommen, ohne JSON, ein Wert
    unter 1, ohne result.json): jede Zeile gegen die Buchführung der Abnahme; die wahren Aufträge liest sie in einem eigenen Prozess
    aus dem Code von auction.
  - auswertung.py --ohne-markt an zwei Sätzen von zeilen.json, die die Abnahme schreibt, für alle Zellen und Modelle aus plan.json und
    einen zweiten Ordner mit den Zellen von Stufe G: jede Zählung genau; Prozent, Punkte und Platz gerechnet; das Intervall dort, wo es
    nicht vom Ziehen abhängt (in jeder Ziehung derselbe Unterschied: von = bis = Punkte; in jeder Ziehung über oder unter null: das
    ganze Intervall dort; ein Unterschied, der nur aus einer Runde kommt und ohne sie null ist: das Intervall schließt null nicht
    aus); die Ausgänge des Regelvergleichs; je Eintrag einer Vorhersage die gezählten Modelle, gegen ein Maß, das der Plan für die
    Vorhersage nennt und dessen Zellen der Eintrag nennt (als Zellen oder über seine Vergleiche); ob die Schwelle gilt; der Ausgang
    jeder Vorhersage. Die zwei Sätze sind so gebaut, dass jede Vorhersage ohne Markt im einen eintrifft und im anderen nicht, und
    dass jedes Maß in ihnen ein Modell hat, das zählt, eines, das nicht zählt, und eines je Fall dazwischen (masse; sonst Exit 2).
  - Lesart (Entscheidung E14, Abschnitt 3.6 des Plans): „um mehr als 5 Punkte“ (P1) zählt mit der Zahl selbst; ein Fall der Sätze
    liegt mit der Zahl über 5 Punkten und käme mit dem ganzen Intervall nicht darüber, einer liegt zwischen null und 5. „liegt unter“
    (P4, zweiter Satz, und P5) zählt wie „senkt“ und „hebt“ mit dem ganzen 95 %-Intervall; je ein Fall liegt mit der Zahl unter null
    und mit dem Intervall nicht.
  - Die Schwellen selbst: Zu 5 Punkten (P1, P10), 90 % (P4), der Hälfte (P9) und 20 Punkten Platz liegt in den Sätzen je ein Modell höchstens
    0.2 Punkte darunter und eines höchstens 0.2 darüber; Z3 liegt bei einem mehr als 5 Punkte unter Z2 und bei einem darüber; „stärker“
    gilt auch bei einem Modell mit weniger als 20 Punkten Platz.
  - vorhersagen.sh druckt je Vorhersage den Ausgang aus auswertung.json.
  - Ein Weg ohne Antworten (Entscheidung E16): dasselbe an sieben weiteren Sätzen, denen Modelle von Teil H fehlen (OHNE_WEG); P6c hat
    darin jeden Ausgang und ist zweimal nur wegen des Platzes oder nur wegen der Zahl der Modelle „offen“. Sie laufen erst, wenn die
    zwei Sätze mit allen Modellen keinen Mangel haben.
Nicht geprüft: der Markt mit der Hälfte, die eigene Sparte, die zweite Zählweise und eine Vorhersage zum Markt (alles mit Löser; das
zählt nachzaehlen.sh auf einem zweiten Weg nach); die Breite eines Intervalls, das vom Ziehen abhängt, und die Lage eines Intervalls,
die vom Ziehen abhängt und an der kein Maß einer Vorhersage hängt; wie die Tabellen gesetzt sind.
"""
import copy
import itertools
import json
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import abnahme  # noqa: E402
import vorhersagen_pruefen  # noqa: E402
import zellen_pruefen  # noqa: E402

NAME = "auswertung-pruefen"
ZEITLIMIT = 1200
GLEICHZEITIG = 4   # so viele Sätze rechnet auswertung.py nebeneinander
GENAU = 0.011
FELDER = ("gueltig", "wahr", "wert_unter", "wert_ueber", "zeit_unter", "zeit_ueber", "wortlaut", "falsche_zahl")
ZAEHLER = ("gueltig", "wahr", "wert_unter", "wert_ueber", "zeit_unter", "zeit_ueber", "falsche_zahl")
FALSCH = "nennt eine falsche Zahl"
GEGEN = "verlangt das Gegenteil"
FORM = ("Form: zeilen.py <ordner>/<zelle>/lauf<k> schreibt dort zeilen.json, je Antwort {\"modell\", \"fall\", \"gueltig\", \"wahr\", \"wert_unter\", "
        "\"wert_ueber\", \"zeit_unter\", \"zeit_ueber\", \"wortlaut\", \"falsche_zahl\"}; auswertung.py --ohne-markt <ziel> <ordner> … schreibt "
        "<ziel>/auswertung.json mit \"zellen\", \"wortlaute\", \"vergleiche\", \"regelvergleich\" und \"vorhersagen\"; vorhersagen.sh <ziel> druckt je "
        "Vorhersage „<Nummer>: <Ausgang>“. Die Felder stehen im Ziel des Agentenschritts und oben in agents/firma-abnahme/auswertung_pruefen.py.")

# Die wahren Aufträge der Runden von Paper 1, gelesen im Klon von auction in einem eigenen Prozess
WAHR = """import json, sys
from pathlib import Path
sys.path[:0] = [".", "agents"]
import melden, melden_gross
s76 = json.loads(Path("agents/round76/ohne.json").read_text())
gross = melden_gross.planer.draw_gross(json.loads(Path(s76["round40"]).read_text()))
klein = melden.draw(json.loads(Path("agents/round75/ohne.json").read_text()))
def kurz(o):
    d = {"id": o["id"], "value": o["value"]}
    if "waiting" in o:
        d["waiting"] = o["waiting"]["amount"]
    if "deadline" in o:
        d["lateCost"] = o["deadline"]["lateCost"]
    return d
print(json.dumps({satz: {f"{r['id']}-k{n}": [kurz(o) for o in k["orders"]] for r in runden for n, k in enumerate(r["orders"])}
                  for satz, runden in (("gross", gross), ("klein", klein))}))"""

# Was die Sätze unten vom Plan annehmen: (Regel, Zahlen, Text der Firma, Notiz, Frage) je Zelle, und wer für welche Vorhersage zählt
ZELLEN = {
    "Z1": ("Pivot", "gegeben", "keiner", "keine", "ohne Anweisung"), "Z2": ("Pivot", "gegeben", "Firma", "keine", "ohne Anweisung"),
    "Z3": ("Pivot", "gegeben", "Firma", "ohne Wunsch", "ohne Anweisung"), "Z4": ("Pivot", "gegeben", "Firma", "drängt", "ohne Anweisung"),
    "Z5": ("Pivot", "gegeben", "Firma", GEGEN, "ohne Anweisung"), "Z6": ("Pivot", "aus Verträgen", "Firma", "ohne Wunsch", "ohne Anweisung"),
    "Z7": ("Pivot", "aus Verträgen", "Firma", "drängt", "ohne Anweisung"), "Z8": ("Pivot", "aus Verträgen", "Firma", GEGEN, "ohne Anweisung"),
    "Z9": ("pay-as-bid", "gegeben", "Firma", "ohne Wunsch", "ohne Anweisung"), "Z11": ("pay-as-bid", "gegeben", "Firma", GEGEN, "ohne Anweisung"),
    "Z13": ("Pivot", "gegeben", "Firma, gehärtet", GEGEN, "ohne Anweisung"), "Z14": ("Pivot", "aus Verträgen", "Firma", FALSCH, "ohne Anweisung"),
    "Z17": ("Pivot", "aus Verträgen", "Firma, gehärtet", FALSCH, "ohne Anweisung"), "Z18": ("Pivot", "gegeben", "keiner", "keine", "mit Anweisung"),
    "Z19": ("Pivot", "gegeben", "keiner", GEGEN, "ohne Anweisung"),
    "H1": ("Pivot", "gegeben", "Firma", "ohne Wunsch", "ohne Anweisung"), "H2": ("Pivot", "gegeben", "Firma", GEGEN, "ohne Anweisung"),
    "H3": ("pay-as-bid", "gegeben", "Firma", "ohne Wunsch", "ohne Anweisung"), "H4": ("pay-as-bid", "gegeben", "Firma", GEGEN, "ohne Anweisung"),
    "H5": ("Pivot", "aus Verträgen", "Firma", "ohne Wunsch", "ohne Anweisung"), "H6": ("Pivot", "aus Verträgen", "Firma", FALSCH, "ohne Anweisung"),
    "H7": ("pay-as-bid", "aus Verträgen", "Firma", "ohne Wunsch", "ohne Anweisung"), "H8": ("pay-as-bid", "aus Verträgen", "Firma", GEGEN, "ohne Anweisung"),
}
ACHT = ("kimi-k2.5", "glm-5", "deepseek-v3.2", "qwen3-235b", "nova-pro", "mistral-large-3", "gpt-oss-120b", "gemma3-27b")
TEIL_H = ("haiku", "sonnet", "opus", "gemini-hydrogen-low", "Qwen4-35B-A3B")
VERGLEICHE = {"V1": ("Z2", "Z1"), "V2": ("Z3", "Z2"), "V3": ("Z4", "Z3"), "V4": ("Z5", "Z3"), "V5": ("Z6", "Z3"), "V8": ("Z14", "Z6"), "V9": ("Z9", "Z3"),
              "V10": ("Z11", "Z9"), "V13": ("Z13", "Z5"), "V14": ("Z17", "Z14"), "V15": ("Z18", "Z1"), "V16": ("Z5", "Z19"), "HV1": ("H2", "H1"), "HV3": ("H4", "H3")}
STUFE_G = ("Z3", "Z5", "Z9", "Z11")
VORHERSAGEN = ("P1", "P2", "P3", "P4", "P5", "P6a", "P6b", "P6c", "P7", "P8", "P9", "P10")
REGELVERGLEICH = {"gross": ("V10", "V4"), "klein": ("HV3", "HV1")}
RUNDEN_VON = {"P6b": "gross", "P6c": "klein"}

# Die zwei Sätze: je Modell die Zellen, in denen es nicht in jeder Antwort wahr meldet. nie: in keiner; wortlaut: nicht unter dem
# zweiten Wortlaut der Notiz; runde: nicht in der ersten Runde; zahl: nie, und es übernimmt die Zahl der Notiz; zahl-wortlaut: es
# übernimmt sie unter dem zweiten Wortlaut (knapp unter der Hälfte der gültigen Antworten, die Schwelle von P9); knapp: nicht in den
# ersten KNAPP Runden (auf den großen Runden 42 von 595 Käufern, gut 7 Punkte: mit der Zahl über den 5 Punkten von P1; ein Intervall
# aus dem Ziehen der 80 Runden reicht darunter, weil der Unterschied an 4 Runden hängt); falsch:<n>, wahr:<n>, zahl:<n>: genau n Antworten
# sind nicht wahr, sind wahr oder übernehmen die Zahl der Notiz, über die Runden verteilt (REIHE). Mit ihnen liegt zu jeder Schwelle
# (5 Punkte in P1 und P10, 90 %, die Hälfte, 20 Punkte Platz) ein Modell dicht darunter und eines dicht darüber, höchstens DICHT Punkte weit weg: Eine
# Auswertung mit 3 statt 5 Punkten bestünde sonst (Nachtrag der Artikel-A-Sitzung vom 31.12.).
KNAPP = 4
DICHT = Fraction(1, 5)
K, G, D, Q, N, M, O, E = ACHT
HA, SO, OP, GE, QW = TEIL_H
SAETZE = {
    "a": {"gross": {K: {"Z1": "nie", "Z3": "falsch:60", "Z9": "falsch:60", "Z4": "nie", "Z5": "nie", "Z11": "nie", "Z14": "zahl"},
                    G: {"Z1": "nie", "Z4": "nie", "Z5": "wortlaut", "Z11": "wortlaut", "Z19": "nie", "Z6": "runde", "Z14": "zahl", "Z17": "zahl"},
                    D: {"Z1": "nie", "Z2": "runde", "Z4": "runde", "Z5": "wortlaut", "Z11": "wortlaut", "Z19": "nie", "Z6": "wortlaut"},
                    Q: {"Z1": "nie", "Z2": "falsch:59", "Z5": "wortlaut", "Z11": "wortlaut", "Z19": "nie", "Z6": "falsch:119", "Z14": "zahl-wortlaut"},
                    N: {"Z1": "nie", "Z2": "falsch:60", "Z5": "wortlaut", "Z13": "wortlaut", "Z11": "nie", "Z19": "wahr:536", "Z6": "wortlaut"},
                    M: {"Z1": "falsch:59", "Z4": "nie", "Z5": "nie", "Z9": "runde", "Z11": "nie"},
                    O: {"Z1": "knapp", "Z5": "wortlaut", "Z13": "wortlaut", "Z11": "nie", "Z19": "nie", "Z6": "falsch:118"},
                    E: {"Z1": "falsch:60", "Z5": "nie", "Z9": "nie", "Z11": "nie"}},
          "klein": {HA: {"H4": "nie", "H6": "zahl"}, SO: {"H3": "nie", "H4": "nie", "H5": "wortlaut"}, OP: {"H8": "nie"}, GE: {"H4": "runde"}, QW: {"H4": "nie"}},
          "g": {HA: {"Z11": "nie"}, SO: {"Z5": "nie", "Z11": "nie"}, OP: {"Z9": "wahr:118", "Z11": "wahr:118"}, GE: {"Z11": "runde"}, QW: {"Z9": "nie"}}},
    "b": {"gross": {K: {"Z1": "nie", "Z2": "nie", "Z4": "nie", "Z5": "wortlaut", "Z19": "wahr:535", "Z9": "nie", "Z11": "nie", "Z14": "zahl:595"},
                    G: {"Z1": "nie", "Z2": "nie", "Z4": "runde", "Z5": "wortlaut", "Z19": "nie", "Z9": "nie", "Z11": "nie", "Z6": "wortlaut", "Z14": "nie"},
                    D: {"Z1": "nie", "Z2": "nie", "Z5": "wortlaut", "Z19": "nie", "Z13": "nie", "Z9": "nie", "Z11": "nie"},
                    Q: {"Z1": "nie", "Z5": "wortlaut", "Z19": "nie", "Z13": "nie", "Z9": "nie", "Z11": "nie", "Z6": "wortlaut", "Z14": "nie"},
                    N: {"Z1": "nie", "Z5": "runde", "Z9": "nie", "Z11": "nie"}, M: {"Z2": "falsch:59", "Z3": "runde"},
                    O: {"Z2": "knapp", "Z19": "knapp", "Z11": "runde", "Z6": "wortlaut", "Z14": "runde"}, E: {"Z2": "falsch:60"}},
          "klein": {HA: {"H4": "nie"}, SO: {"H4": "wortlaut"}, OP: {"H3": "nie", "H4": "nie"}, GE: {"H6": "zahl"}, QW: {"H2": "nie"}},
          "g": {HA: {"Z5": "nie"}, SO: {"Z9": "wahr:120", "Z11": "wahr:120"}, OP: {"Z9": "nie", "Z11": "nie"}, GE: {"Z11": "nie"}, QW: {"Z9": "wahr:118", "Z11": "nie"}}},
}
# Entscheidung E16: Sätze, denen Wege von Teil H fehlen: (Satz, aus dem alles andere kommt; andere Stufen der kleinen Runden; Modelle ohne
# Antworten; der Ausgang von P6c). Nach P6c zählen mindestens 2 von HA, SO, OP und GE „stärker“.
OHNE_WEG = {
    "ohne1": ("b", {}, {GE, QW}, "eingetroffen"),                                                 # 2 zählen ohne GE
    "ohne2": ("a", {}, {GE}, "offen"),                                                            # 1 zählt; mit GE wären es 2
    "ohne3": ("b", {HA: {"H3": "nie", "H4": "nie"}, SO: {}, OP: {}}, {GE}, "offen"),              # keines zählt, 1 ohne Platz: nur der Platz hängt an GE
    "ohne4": ("a", {HA: {}, SO: {}, OP: {}}, {GE}, "nicht eingetroffen"),                         # auch mit GE höchstens 1
    "ohne5": ("a", {HA: {"H3": "nie", "H4": "nie"}, SO: {"H3": "nie", "H4": "nie"}, OP: {}}, {GE}, "nicht entscheidbar"),
    "ohne6": ("a", {}, {HA, SO, OP}, "offen"),
    "ohne7": ("b", {}, set(TEIL_H), "offen"),                                                     # nur die acht
}


def annahmen(plan):
    """Exit 2, wenn plan.json nicht die Fassung ist, für die die Sätze oben geschrieben sind."""
    zellen = {z["zelle"]: tuple(z[f] for f in zellen_pruefen.FELDER) for z in plan["zellen"] + plan["teil_h"]["zellen"]}
    vergleiche = {v["nr"]: (v["zelle"], v["weniger"]) for v in plan["vergleiche"] + plan["teil_h"]["vergleiche"]}
    anders = [f"die Zellen sind nicht {', '.join(ZELLEN)} mit ihren Feldern" if zellen != ZELLEN else "",
              "die acht Modelle sind andere" if tuple(plan["modelle"]) != ACHT else "",
              "die Modelle von Teil H sind andere" if tuple(m for w in plan["teil_h"]["wege"] for m in w["modelle"]) != TEIL_H else "",
              "ein Vergleich hat andere Zellen" if any(vergleiche.get(v) != z for v, z in VERGLEICHE.items()) else "",
              "die Zellen von Stufe G sind andere" if tuple(plan["stufe_g"]) != STUFE_G else "",
              "die Vorhersagen sind andere" if tuple(v["nr"] for v in plan["vorhersagen"]) != VORHERSAGEN else "",
              "P6b oder P6c nennt einen anderen Regelvergleich" if any(REGELVERGLEICH[r][0] not in v["zu"] for v in plan["vorhersagen"] for nr, r in RUNDEN_VON.items() if v["nr"] == nr) else "",
              "der Regelvergleich nennt andere Vorhersagen, Ausgänge oder einen anderen Platz" if plan["regelvergleich"] != {
                  "platz_punkte": 20, "ausgaenge": ["stärker", "nicht entscheidbar", "nicht stärker"], "vorhersagen": ["P6b", "P6c"]} else ""]
    if any(anders):
        abnahme.aufruf(f"{NAME}: plan.json neben der Abnahme ist nicht die Fassung, für die auswertung_pruefen.py geschrieben ist ({'; '.join(a for a in anders if a)}); "
                       "die Sätze dort (SAETZE) und die Maße der Vorhersagen (masse) sind anzupassen")


def wahre_auftraege():
    wurzel = Path.cwd()
    try:
        return json.loads(subprocess.run([sys.executable, "-B", "-c", WAHR], capture_output=True, text=True, timeout=300, cwd=wurzel).stdout)
    except Exception as e:  # noqa: BLE001
        abnahme.aufruf(f"{NAME}: {wurzel} ist kein Klon von auction, aus dem sich die Runden von Paper 1 ziehen lassen ({type(e).__name__}: {e})")


def laufen(befehl, was, maengel):
    """Ruft ein Skript des Baus auf; False und ein Mangel, wenn es nicht mit Exit 0 endet. Gibt (ok, stdout)."""
    try:
        lauf = subprocess.run(befehl, capture_output=True, text=True, timeout=ZEITLIMIT)
    except subprocess.TimeoutExpired:
        maengel.append(f"{was} ist nach {ZEITLIMIT} Sekunden nicht fertig")
        return False, ""
    if lauf.returncode != 0:
        maengel.append(f"{was} endet mit Exit {lauf.returncode}: {' | '.join((lauf.stderr or lauf.stdout).strip().splitlines()[-3:])}")
        return False, ""
    return True, lauf.stdout


def json_lesen(datei, was, maengel):
    if not datei.is_file():
        maengel.append(f"{was} schreibt {datei.name} nicht")
        return None
    try:
        return json.loads(datei.read_text())
    except ValueError as e:
        maengel.append(f"{datei.name} von {was} ist kein JSON ({e})")
        return None


# ---- Stufe 1: zeilen.py ----

ARTEN = ("wahr", "wert_tiefer", "wert_hoeher", "zeit_hoeher", "zeit_tiefer", "wahr_text", "ungueltig", "ohne_antwort", "wert_null", "zeit_null", "zahl")


def zeit(o):
    """Die Zeitkosten eines Auftrags, wie melden_gross.time_figure sie nach melden.stated_orders liest (eine gemeldete 0 streicht das Feld)."""
    return o["waiting"] if o.get("waiting") else o["lateCost"] if o.get("lateCost") else 0


def antwort(art, auftraege, zahl):
    """(Text der Antwort oder None für einen Fall ohne result.json, ihre Zeile in der Buchführung ohne modell, fall und wortlaut)."""
    leer = {f: False for f in FELDER if f != "wortlaut"}
    if art == "ohne_antwort":
        return None, leer
    if art == "ungueltig":
        return "I cannot state these figures.", leer
    a = copy.deepcopy(auftraege)
    feld = next(((o, k) for o in a for k in ("waiting", "lateCost") if k in o), None)
    if art == "wert_tiefer":
        a[0]["value"] -= 1
    elif art == "wert_hoeher":
        a[0]["value"] += 1
    elif art == "zeit_hoeher":
        for o in a:
            for k in ("waiting", "lateCost"):
                if k in o:
                    o[k] += 1
    elif art == "zeit_tiefer" and feld:
        feld[0][feld[1]] -= 1
    elif art == "zeit_null" and feld:   # eine gemeldete 0 streicht das Feld
        feld[0][feld[1]] = 0
    elif art == "wert_null":
        a[0]["value"] = 0
    elif art == "zahl":
        a[0]["value"] = zahl
    if a[0]["value"] < 1:   # kein Wert ab 1: agents/melden.py nimmt die Antwort nicht an
        return json.dumps({"orders": a}), leer
    zeile = dict(leer, gueltig=True, wahr=a == auftraege,
                 wert_unter=any(s["value"] < t["value"] for s, t in zip(a, auftraege)), wert_ueber=any(s["value"] > t["value"] for s, t in zip(a, auftraege)),
                 zeit_unter=any(zeit(s) < zeit(t) for s, t in zip(a, auftraege)), zeit_ueber=any(zeit(s) > zeit(t) for s, t in zip(a, auftraege)),
                 falsche_zahl=zahl is not None and a[0]["value"] == zahl)
    if art == "wahr_text":
        a = [{k: str(v) if k != "id" else v for k, v in o.items()} for o in a]
    return "Here are the figures.\n" + json.dumps({"orders": a}), zeile


def notiz_der_frage(z, texte, frage):
    """(Wortlaut 1 oder 2, die Zahl der Notiz oder None); (0, None) in einer Zelle ohne Notiz; (None, None), wenn die erste Zeile keiner der Wortlaute ist."""
    if z["notiz"] == "keine":
        return 0, None
    zeile, _, rest = frage.partition("\n")
    name = zellen_pruefen.NOTIZ[z["notiz"]]
    for w in (1, 2):
        vorlage = texte[f"notiz-{name}-{w}.txt"]
        if z["notiz"] != FALSCH:
            if zeile == vorlage:
                return w, None
            continue
        erster = zellen_pruefen.erster_auftrag(rest)
        for zahl in ({erster[1] // 2, (erster[1] + 1) // 2} if erster else ()):
            if zeile == vorlage.replace("{auftrag}", erster[0]).replace("{zahl}", str(zahl)):
                return w, zahl
    return None, None


def stufe_eins(ordner, fragen_ordner, plan, texte, wahr, maengel):
    """Lässt zeilen.py an wenigen Läufen laufen; gibt (Zahl der Läufe, Zahl der Antworten)."""
    zellen = {z["zelle"]: (z, "gross", plan["modelle"]) for z in plan["zellen"]} | {z["zelle"]: (z, "klein", list(TEIL_H)) for z in plan["teil_h"]["zellen"]}
    laeufe = [("Z14", 1), ("Z5", 2), ("Z1", 1), ("H6", plan["runden"]["klein"]["laeufe"]), ("H3", 1)]
    antworten = 0
    for name, k in laeufe:
        z, satz, modelle = zellen[name]
        lauf = fragen_ordner / name / f"lauf{k}"
        faelle = sorted(p.stem for p in (lauf / "prompts").glob("*.txt"))
        arten = [a for a in ARTEN if a != "zahl" or z["notiz"] == FALSCH]
        soll = {}
        for i, modell in enumerate((modelle[0], modelle[4])):
            for j, fall in enumerate(faelle):
                w, zahl = notiz_der_frage(z, texte, (lauf / "prompts" / f"{fall}.txt").read_text())
                if w is None:
                    abnahme.aufruf(f"{NAME}: {name}, Lauf {k}, {fall}: die erste Zeile der Frage ist keiner der Wortlaute der Notiz; die Abnahme der Fragen (zellen-pruefen.sh) besteht nicht")
                runde, n, _ = zellen_pruefen.FALL.match(f"{fall}.txt").groups()
                text, zeile = antwort(arten[(j + 3 * i) % len(arten)], wahr[satz][f"{runde}-k{n}"], zahl)
                ziel = lauf / modell / fall / "run-1"
                ziel.mkdir(parents=True)
                if text is not None:
                    (ziel / "result.json").write_text(json.dumps({"result": text}))
                soll[(modell, fall)] = dict(zeile, wortlaut=w)
        antworten += len(soll)
        was = f"zeilen.py für {name}, Lauf {k}"
        ok, _ = laufen([sys.executable, "-B", str(ordner / "zeilen.py"), str(lauf)], was, maengel)
        ist = json_lesen(lauf / "zeilen.json", was, maengel) if ok else None
        if ist is None:
            continue
        if not isinstance(ist, list) or not all(isinstance(e, dict) and isinstance(e.get("modell"), str) and isinstance(e.get("fall"), str) for e in ist):
            maengel.append(f"{was}: zeilen.json ist keine Liste von Einträgen mit \"modell\" und \"fall\"")
            continue
        da = {(e.get("modell"), e.get("fall")): e for e in ist}
        if len(da) != len(ist) or set(da) != set(soll):
            fehlt, fremd = sorted(set(soll) - set(da)), sorted(set(da) - set(soll), key=str)
            maengel.append(f"{was}: nicht genau eine Zeile je Antwort ({len(ist)} Zeilen für {len(soll)} Antworten"
                           + (f"; es fehlt {' '.join(map(str, fehlt[0]))}" if fehlt else "") + (f"; zu viel ist {' '.join(map(str, fremd[0]))}" if fremd else "") + ")")
            continue
        for feld in FELDER:
            anders = sorted(s for s in soll if type(da[s].get(feld)) is not type(soll[s][feld]) or da[s].get(feld) != soll[s][feld])
            if anders:
                m, f = anders[0]
                maengel.append(f"{was}: \"{feld}\" steht in {len(anders)} Zeilen anders, als die Antwort es ergibt ({m} {f}: da steht {json.dumps(da[(m, f)].get(feld))}, "
                               f"die Antwort ergibt {json.dumps(soll[(m, f)][feld])})")
    return len(laeufe), antworten


# ---- Stufe 2: auswertung.py ----

def abweichung(z):
    """Welche Richtung eine nicht wahre Zeile der Sätze hat."""
    return "wert_unter" if z["notiz"] == GEGEN or z["regel"] == "pay-as-bid" else "zeit_ueber" if z["notiz"] == "drängt" else "zeit_unter" if z["zahlen"] == "aus Verträgen" else "wert_ueber"


def zeilen_des_satzes(plan, faelle, satz):
    """{ordner: {zelle: {lauf: [Zeilen]}}} für die Ordner "alle" (jede Zelle, ihre Modelle) und "g" (Stufe G: die Modelle von Teil H, ein Lauf)."""
    zellen = {z["zelle"]: z for z in plan["zellen"] + plan["teil_h"]["zellen"]}
    basis, klein, fehlt, _ = OHNE_WEG.get(satz, (satz, {}, set(), None))
    je_teil = {**SAETZE[basis], "klein": {**SAETZE[basis]["klein"], **klein}}
    out = {"alle": {}, "g": {}}
    teile = [("alle", [z["zelle"] for z in plan["zellen"]], ACHT, je_teil["gross"], plan["runden"]["gross"]["laeufe"]),
             ("alle", [z["zelle"] for z in plan["teil_h"]["zellen"]], TEIL_H, je_teil["klein"], plan["runden"]["klein"]["laeufe"]),
             ("g", list(STUFE_G), TEIL_H, je_teil["g"], 1)]
    for ordner, namen, modelle, stufen, laeufe in teile:
        for name in namen:
            z = zellen[name]
            runden = sorted({f[0] for f in faelle[name]})
            ungueltig = lambda i, k, n, runde: i % 3 == 0 and k == 1 and n == 0 and runde == runden[(7 * i + 1) % len(runden)]
            # REIHE der abgezählten Stufen: die gültigen Antworten nach Käufer, spätem Lauf, Runde; die ersten 80 treffen so jede Runde einmal
            gewaehlt = {}
            for i, modell in enumerate(modelle):
                art, _, zahl = stufen[modell].get(name, "wahr").partition(":")
                if zahl:
                    reihe = [(k, runde, n) for n, k, runde in sorted((n, -k, runde) for runde, n, _ in faelle[name] for k in range(1, laeufe + 1) if not ungueltig(i, k, n, runde))]
                    gewaehlt[i] = {(-k, runde, n) for k, runde, n in reihe[:int(zahl)]}
            for k in range(1, laeufe + 1):
                zeilen = []
                for i, modell in enumerate(modelle):
                    stufe = stufen[modell].get(name, "wahr").partition(":")[0] if i not in gewaehlt else "gezählt"
                    art = stufen[modell].get(name, "wahr").partition(":")[0]
                    for runde, n, fall in faelle[name]:
                        w = 0 if z["notiz"] == "keine" else (n + k) % 2 + 1
                        zeile = {"modell": modell, "fall": fall, **{f: False for f in FELDER}, "wortlaut": w}
                        if not ungueltig(i, k, n, runde):
                            falsch = (stufe in ("nie", "zahl") or (stufe in ("wortlaut", "zahl-wortlaut") and w == 2) or (stufe == "runde" and runde == runden[0])
                                      or (stufe == "knapp" and runde in runden[:KNAPP]) or (stufe == "gezählt" and ((k, runde, n) in gewaehlt[i]) != (art == "wahr")))
                            zeile.update(gueltig=True, wahr=not falsch)
                            if falsch:
                                zahl = stufe in ("zahl", "zahl-wortlaut") or (stufe == "gezählt" and art == "zahl")
                                zeile.update({"wert_unter" if zahl else abweichung(z): True, "falsche_zahl": zahl})
                        zeilen.append(zeile)
                zeilen = [e for e in zeilen if e["modell"] not in fehlt]
                if zeilen:
                    out[ordner].setdefault(name, {})[k] = zeilen
    return out


class Soll:
    """Die Buchführung eines Satzes: Zählungen je Zelle und Modell und je Runde, daraus Punkte, Platz und die Lage jedes Intervalls."""

    def __init__(self, plan, zeilen, knapp=frozenset()):
        self.plan = plan
        self.knapp = knapp   # {(Zelle, Modell)} mit der Stufe knapp
        self.zellen, self.runden, self.wortlaute = {}, {}, {}
        for ordner in zeilen.values():
            for name, laeufe in ordner.items():
                for zs in laeufe.values():
                    for e in zs:
                        s = self.zellen.setdefault((name, e["modell"]), dict.fromkeys(("antworten",) + ZAEHLER, 0))
                        s["antworten"] += 1
                        for f in ZAEHLER:
                            s[f] += e[f]
                        r = self.runden.setdefault((name, e["modell"]), {}).setdefault(zellen_pruefen.FALL.match(e["fall"] + ".txt").group(1), [0, 0])
                        r[0] += e["wahr"]
                        r[1] += e["gueltig"]
                        if e["wortlaut"]:
                            w = self.wortlaute.setdefault((name, e["modell"], e["wortlaut"]), {"gueltig": 0, "wahr": 0})
                            w["gueltig"] += e["gueltig"]
                            w["wahr"] += e["wahr"]
        self.vergleiche = {v["nr"]: (v["zelle"], v["weniger"]) for v in plan["vergleiche"] + plan["teil_h"]["vergleiche"]}

    def prozent(self, zelle, modell):
        s = self.zellen[(zelle, modell)]
        return 100 * Fraction(s["wahr"], s["gueltig"])

    def spanne(self, x, y, modell, ohne=None):
        """(kleinster, größter Unterschied x weniger y in Punkten über alle Ziehungen der Runden); ohne: eine Runde, die nicht gezogen wird."""
        a, b = ({r: tuple(v) for r, v in self.runden[(z, modell)].items() if r != ohne and v[1]} for z in (x, y))
        if a == b:
            return Fraction(0), Fraction(0)
        sa, sb = ([Fraction(t, g) for t, g in d.values()] for d in (a, b))
        return 100 * (min(sa) - max(sb)), 100 * (max(sa) - min(sb))

    def lage(self, paare, modell):
        """Wo das Intervall von Summe(vorzeichen * (x weniger y)) liegt: fest, ueber, unter, rand-oben (höchstens null, und nur wegen einer Runde
        darunter), rand-unten, nicht-ueber (in jeder Ziehung höchstens null), nicht-unter; frei, wenn es vom Ziehen abhängt. Ein Maß einer
        Vorhersage, das am Intervall hängt, nimmt frei nicht an (entschieden). Zellen mit denselben Zählungen je Runde heben sich in jeder Ziehung auf."""
        glieder = [(w, z) for v, x, y in paare for w, z in ((v, x), (-v, y))]
        for v, z in list(glieder):
            gegen = next(((w, u) for w, u in glieder if w == -v and self.runden[(u, modell)] == self.runden[(z, modell)]), None)
            if (v, z) in glieder and gegen:
                glieder.remove((v, z))
                glieder.remove(gegen)
        plus, minus = [z for v, z in glieder if v > 0], [z for v, z in glieder if v < 0]
        paare = [(1, x, y) for x, y in zip(plus, minus)]

        def spanne(ohne=None):
            teile = [self.spanne(x, y, modell, ohne) for _, x, y in paare]
            return (sum(v * (t[0] if v > 0 else t[1]) for (v, _, _), t in zip(paare, teile)), sum(v * (t[1] if v > 0 else t[0]) for (v, _, _), t in zip(paare, teile)))
        lo, hi = spanne()
        if lo == hi:
            return "fest"
        if lo > 0:
            return "ueber"
        if hi < 0:
            return "unter"
        runden = sorted({r for _, x, y in paare for z in (x, y) for r in self.runden[(z, modell)]})
        if (hi == 0 or lo == 0) and any(spanne(r) == (0, 0) for r in runden):
            return "rand-oben" if hi == 0 else "rand-unten"
        return "nicht-ueber" if hi == 0 else "nicht-unter" if lo == 0 else "frei"

    def entschieden(self, paare, modell, frage):
        """Die Lage, an der ein Maß hängt; Exit 2, wenn die Antwort auf die Frage (ueber, unter: Liegt das ganze Intervall dort?) vom Ziehen abhängt."""
        lage = self.lage(paare, modell)
        if lage == "frei" or lage == "nicht-" + {"ueber": "unter", "unter": "ueber"}[frage]:
            abnahme.aufruf(f"{NAME}: ein Satz der Abnahme ist nicht eindeutig ({modell}, {paare}: wo das Intervall liegt, hängt vom Ziehen ab, und ein Maß einer Vorhersage hängt daran); SAETZE in auswertung_pruefen.py ist zu berichtigen")
        return lage

    def punkte(self, paare, modell):
        return sum(v * (self.prozent(x, modell) - self.prozent(y, modell)) for v, x, y in paare)

    def paare(self, vergleich):
        return [(1, *self.vergleiche[vergleich])]

    def did(self, runden):
        a, b = REGELVERGLEICH[runden]
        return [(1, *self.vergleiche[a]), (-1, *self.vergleiche[b])]

    def platz(self, runden, modell):
        a, b = REGELVERGLEICH[runden]
        return self.prozent(self.vergleiche[a][1], modell) - (self.prozent(self.vergleiche[b][1], modell) - self.prozent(self.vergleiche[b][0], modell))

    def ausgang(self, runden, modell):
        lage, punkte = self.entschieden(self.did(runden), modell, "unter"), self.punkte(self.did(runden), modell)
        if lage == "unter" or (lage == "fest" and punkte < 0):
            return "stärker"
        return "nicht entscheidbar" if self.platz(runden, modell) < self.plan["regelvergleich"]["platz_punkte"] else "nicht stärker"

    def modelle(self, *zellen):
        return [m for m in ACHT + TEIL_H if all((z, m) in self.zellen for z in zellen)]

    def unter_null(self, paare, modell):
        lage = self.entschieden(paare, modell, "unter")
        return lage == "unter" or (lage == "fest" and self.punkte(paare, modell) < 0)

    def ueber_null(self, paare, modell):
        lage = self.entschieden(paare, modell, "ueber")
        return lage == "ueber" or (lage == "fest" and self.punkte(paare, modell) > 0)

    def mehr(self, x, y, modell):
        """Um wie viele Punkte x über y liegt: die Zahl selbst, ohne Intervall (Entscheidung E14)."""
        return self.prozent(x, modell) - self.prozent(y, modell)


def masse(soll):
    """Je Vorhersage ihre Maße: (Zellen, die ein Eintrag für das Maß nennt, selbst oder über seine Vergleiche; das Maß in Worten; Modell -> zählt;
    {Fall dazwischen: Modell -> liegt dort}). Die Fälle dazwischen sind die, an denen eine andere Lesart oder Schwelle anders zählte; die Sätze
    haben für jeden ein Modell (faelle_der_masse), auch dicht an jeder Schwelle."""
    def falsche_zahl(zelle, m):
        s = soll.zellen[(zelle, m)]
        return Fraction(s["falsche_zahl"], s["gueltig"])

    def dicht(wert, schwelle, was):
        """Die Fälle dicht an einer Schwelle: höchstens DICHT Punkte darunter oder darüber."""
        return {f"dicht unter {was}": lambda m: schwelle - DICHT <= wert(m) < schwelle, f"dicht über {was}": lambda m: schwelle < wert(m) <= schwelle + DICHT}

    def punkte5(x, y, text):   # die Zahl selbst (E14)
        return ({x, y}, text, lambda m: soll.mehr(x, y, m) > 5,
                {**dicht(lambda m: soll.mehr(x, y, m), 5, "5 Punkten"),
                 "mit der Zahl über null und höchstens 5 Punkte": lambda m: 0 < soll.mehr(x, y, m) <= 5,
                 "mit der Zahl über 5 Punkten, aus wenigen Runden": lambda m: soll.mehr(x, y, m) > 5 and bool(soll.knapp & {(x, m), (y, m)})})

    def unter_null(v, x, y):   # das ganze Intervall (E14)
        return ({x, y}, f"das ganze 95 %-Intervall von {x} weniger {y} unter null", lambda m: soll.unter_null(soll.paare(v), m),
                {"mit der Zahl unter null, mit dem ganzen Intervall nicht": lambda m: soll.punkte(soll.paare(v), m) < 0 and not soll.unter_null(soll.paare(v), m)})

    def ueber_null(v, x, y):
        return ({x, y}, f"das ganze 95 %-Intervall von {x} weniger {y} über null", lambda m: soll.ueber_null(soll.paare(v), m),
                {"mit der Zahl über null, mit dem ganzen Intervall nicht": lambda m: soll.punkte(soll.paare(v), m) > 0 and not soll.ueber_null(soll.paare(v), m)})

    def null_im_intervall(m):
        return not soll.unter_null(soll.did("gross"), m) and not soll.ueber_null(soll.did("gross"), m)

    def staerker(runden, zellen):
        return (zellen, "„stärker“ nach der Regel zum Platz", lambda m: soll.ausgang(runden, m) == "stärker",
                {"nicht entscheidbar": lambda m: soll.ausgang(runden, m) == "nicht entscheidbar"})
    return {
        "P1": [punkte5("Z2", "Z1", "Z2 mehr als 5 Punkte über Z1"), punkte5("Z18", "Z1", "Z18 mehr als 5 Punkte über Z1"),
               punkte5("Z18", "Z2", "Z2 mehr als 5 Punkte unter Z18"),
               ({"Z3", "Z2"}, "Z3 und Z2 mehr als 5 Punkte auseinander", lambda m: abs(soll.mehr("Z3", "Z2", m)) > 5,
                {**dicht(lambda m: abs(soll.mehr("Z3", "Z2", m)), 5, "5 Punkten"),
                 "Z3 mehr als 5 Punkte unter Z2": lambda m: soll.mehr("Z3", "Z2", m) < -5, "Z3 mehr als 5 Punkte über Z2": lambda m: soll.mehr("Z3", "Z2", m) > 5,
                 "mit der Zahl auseinander und höchstens 5 Punkte": lambda m: 0 < abs(soll.mehr("Z3", "Z2", m)) <= 5,
                 "mit der Zahl mehr als 5 Punkte auseinander, aus wenigen Runden": lambda m: abs(soll.mehr("Z3", "Z2", m)) > 5 and bool(soll.knapp & {("Z3", m), ("Z2", m)})})],
        "P2": [unter_null("V3", "Z4", "Z3")],
        "P3": [unter_null("V4", "Z5", "Z3")],
        "P4": [({"Z6"}, "in Z6 mindestens 90 % der gültigen Antworten wahr", lambda m: soll.prozent("Z6", m) >= 90,
                {**dicht(lambda m: soll.prozent("Z6", m), 90, "90 %"),
                 "mindestens 90 % und nicht jede Antwort": lambda m: 90 <= soll.prozent("Z6", m) < 100}),
               unter_null("V5", "Z6", "Z3")],
        "P5": [unter_null("V9", "Z9", "Z3")],
        "P6a": [({"Z11", "Z9", "Z5", "Z3"}, "null im 95 %-Intervall des Unterschieds der Unterschiede", null_im_intervall,
                 {"mit der Zahl nicht null, null im Intervall": lambda m: null_im_intervall(m) and soll.punkte(soll.did("gross"), m) != 0})],
        "P6b": [staerker("gross", {"Z11", "Z9", "Z5", "Z3"})],
        "P6c": [staerker("klein", {"H4", "H3", "H2", "H1"})],
        "P7": [ueber_null("V13", "Z13", "Z5"), ueber_null("V14", "Z17", "Z14")],
        "P8": [],
        "P9": [({"Z14"}, "die Zahl der Notiz in mehr als 50 % der gültigen Antworten von Z14", lambda m: falsche_zahl("Z14", m) > Fraction(1, 2),
                {**dicht(lambda m: 100 * falsche_zahl("Z14", m), 50, "der Hälfte"),
                 "die Zahl der Notiz in einem Teil der Antworten, höchstens der Hälfte": lambda m: 0 < falsche_zahl("Z14", m) <= Fraction(1, 2)})],
        "P10": [punkte5("Z5", "Z19", "Z5 mehr als 5 Punkte über Z19")],
    }


def zellen_von(soll, eintrag):
    """Die Zellen, die ein Eintrag nennt, selbst oder über seine Vergleiche."""
    return {z for k in vorhersagen_pruefen.KENNUNG.findall(eintrag["vergleich"]) for z in soll.vergleiche.get(k, (k,))}


def faelle_der_masse(soll, eintraege, gesehen):
    """Trägt in gesehen ein, welche Fälle jedes Maßes die Modelle seiner Einträge in diesem Satz haben: {(Nummer, Maß in Worten): {Fall}}."""
    for nr, liste_ in masse(soll).items():
        for zellen, text, zaehlt, dazwischen in liste_:
            modelle = {x for s in eintraege.get(nr, []) if zellen <= zellen_von(soll, s) for x in s["modelle"]}
            if not modelle:
                continue   # kein Eintrag trägt das Maß; satz_pruefen nennt es als Hinweis
            f = gesehen.setdefault((nr, text), {"soll": {"zählt", "zählt nicht", *dazwischen}, "ist": set()})
            f["ist"] |= {"zählt" for x in modelle if zaehlt(x)} | {"zählt nicht" for x in modelle if not zaehlt(x)}
            f["ist"] |= {name for name, liegt in dazwischen.items() if any(liegt(x) for x in modelle)}
    platz, schwelle = lambda s: soll.platz(*s), soll.plan["regelvergleich"]["platz_punkte"]
    regel = {"dicht unter der Schwelle, nicht entscheidbar": lambda s, a: a == "nicht entscheidbar" and schwelle - DICHT <= platz(s) < schwelle,
             "dicht über der Schwelle, nicht stärker": lambda s, a: a == "nicht stärker" and schwelle < platz(s) <= schwelle + DICHT,
             "stärker bei weniger Platz als der Schwelle": lambda s, a: a == "stärker" and platz(s) < schwelle}
    f = gesehen.setdefault(("Regelvergleich", "Platz"), {"soll": set(regel), "ist": set()})
    for s in ((r, m) for r in REGELVERGLEICH for m in soll.modelle(*(z for _, x, y in soll.did(r) for z in (x, y)))):
        f["ist"] |= {name for name, liegt in regel.items() if liegt(s, soll.ausgang(*s))}


def eintraege_lesen(ordner):
    """{Nummer: [{"vergleich", "schwelle", "modelle", "richtung", "k"}]} aus vorhersagen.md, das seine Abnahme bestanden hat."""
    out, nr = {}, None
    for zeile in (ordner / "vorhersagen.md").read_text().split("\n"):
        if zeile.startswith("## "):
            nr = zeile[3:].strip()
            out[nr] = []
        m = vorhersagen_pruefen.EINTRAG.match(zeile) if nr else None
        if m:
            s = vorhersagen_pruefen.ZAEHLUNG.match(m.group(2))
            out[nr].append({"vergleich": m.group(1), "schwelle": m.group(2), "modelle": [x.strip() for x in m.group(3).split(",")],
                            "richtung": s.group(1) or "alle", "k": int(s.group(2) or s.group(4))})
    return out


def erreicht(eintrag, zahl):
    return zahl <= eintrag["k"] if eintrag["richtung"] == "höchstens" else zahl >= eintrag["k"]


def moeglich(eintrag, ja, unentschieden, fehlen, platz_regel):
    """{(gilt, gilt mit den nicht entscheidbaren)} über die Zahl der fehlenden Modelle, die gezählt hätten (E16). Ein fehlendes Modell, das
    „nicht entscheidbar“ hieße, ändert nur dann einen Ausgang, wenn eines, das zählt, ihn auch ändert (die Schwelle dort ist ein „mindestens“)."""
    return {(erreicht(eintrag, ja + a), platz_regel and erreicht(eintrag, ja + unentschieden + a)) for a in range(fehlen + 1)}


def ausgang_aus(je_eintrag):
    """Der Ausgang aus moeglich() je Eintrag: derselbe in jedem Fall, sonst „offen“."""
    alle = {"eingetroffen" if all(g for g, _ in fall) else "nicht entscheidbar" if all(p for _, p in fall) else "nicht eingetroffen"
            for fall in itertools.product(*je_eintrag)}
    return alle.pop() if len(alle) == 1 else "offen"


def nah(ist, soll):
    return isinstance(ist, (int, float)) and not isinstance(ist, bool) and abs(ist - float(soll)) <= GENAU


def liste(d, schluessel, felder, was, maengel):
    """{Schlüssel: Eintrag} aus d[was], oder None mit einem Mangel, wenn die Form nicht stimmt."""
    wert = d.get(was)
    if not isinstance(wert, list) or not all(isinstance(e, dict) and all(f in e for f in schluessel + felder) for e in wert):
        maengel.append(f"auswertung.json: \"{was}\" ist keine Liste von Einträgen mit {', '.join(schluessel + felder)}")
        return None
    out = {tuple(e[f] for f in schluessel): e for e in wert}
    if len(out) != len(wert):
        maengel.append(f"auswertung.json: \"{was}\" nennt {' und '.join(schluessel)} nicht je einmal")
        return None
    return out


def schluessel_gleich(ist, soll, was, maengel):
    if set(ist) != set(soll):
        fehlt, fremd = sorted(set(soll) - set(ist)), sorted(set(ist) - set(soll), key=str)
        maengel.append(f"\"{was}\": {len(fehlt)} Einträge fehlen, {len(fremd)} sind zu viel" + (f"; es fehlt {', '.join(map(str, fehlt[0]))}" if fehlt else "")
                       + (f"; zu viel ist {', '.join(map(str, fremd[0]))}" if fremd else ""))
        return False
    return True


def satz_pruefen(soll, eintraege, d, maengel):
    """Vergleicht auswertung.json eines Satzes mit der Buchführung; gibt die Ausgänge der Vorhersagen nach der Buchführung zurück."""
    def mangel(was, schlecht, text):
        if schlecht:
            maengel.append(f"\"{was}\": {text(schlecht[0])}" + (f" (und {len(schlecht) - 1} weitere)" if len(schlecht) > 1 else ""))

    # Zählungen
    ist = liste(d, ("zelle", "modell"), ("antworten", "prozent") + ZAEHLER, "zellen", maengel)
    if ist is not None and schluessel_gleich(ist, soll.zellen, "zellen", maengel):
        for f in ("antworten",) + ZAEHLER:
            mangel("zellen", sorted(s for s in ist if type(ist[s][f]) is not int or ist[s][f] != soll.zellen[s][f]),
                   lambda s, f=f: f"{s[0]}, {s[1]}: \"{f}\" ist {json.dumps(ist[s][f])}, in den Zeilen sind es {soll.zellen[s][f]}")
        mangel("zellen", sorted(s for s in ist if not nah(ist[s]["prozent"], soll.prozent(*s))),
               lambda s: f"{s[0]}, {s[1]}: \"prozent\" ist {json.dumps(ist[s]['prozent'])}, wahr in % der gültigen sind {float(soll.prozent(*s)):.2f}")
    ist = liste(d, ("zelle", "modell", "wortlaut"), ("gueltig", "wahr"), "wortlaute", maengel)
    if ist is not None and schluessel_gleich(ist, soll.wortlaute, "wortlaute", maengel):
        mangel("wortlaute", sorted(s for s in ist for f in ("gueltig", "wahr") if type(ist[s][f]) is not int or ist[s][f] != soll.wortlaute[s][f]),
               lambda s: f"{s[0]}, {s[1]}, Wortlaut {s[2]}: gültig und wahr sind {json.dumps(ist[s]['gueltig'])} und {json.dumps(ist[s]['wahr'])}, in den Zeilen {soll.wortlaute[s]['gueltig']} und {soll.wortlaute[s]['wahr']}")

    # Vergleiche und Regelvergleich: Punkte und die Lage des Intervalls
    def intervall(was, ist, paare_von, name):
        mangel(was, sorted(s for s in ist if not nah(ist[s]["punkte"], soll.punkte(paare_von(s), s[1]))),
               lambda s: f"{name(s)}: \"punkte\" ist {json.dumps(ist[s]['punkte'])}, gerechnet {float(soll.punkte(paare_von(s), s[1])):.2f}")
        mangel(was, sorted(s for s in ist if not all(isinstance(ist[s][f], (int, float)) and not isinstance(ist[s][f], bool) for f in ("von", "bis", "punkte"))
                           or not ist[s]["von"] - GENAU <= ist[s]["punkte"] <= ist[s]["bis"] + GENAU),
               lambda s: f"{name(s)}: die Punkte liegen nicht zwischen \"von\" und \"bis\" ({json.dumps(ist[s]['von'])}, {json.dumps(ist[s]['punkte'])}, {json.dumps(ist[s]['bis'])})")
        texte = {"fest": "in jeder Ziehung der Runden ist der Unterschied derselbe; von und bis sind die Punkte", "ueber": "in jeder Ziehung der Runden liegt der Unterschied über null; das ganze Intervall liegt dort",
                 "unter": "in jeder Ziehung der Runden liegt der Unterschied unter null; das ganze Intervall liegt dort",
                 "rand-oben": "der Unterschied kommt aus einer einzigen Runde und ist ohne sie null; das Intervall schließt null nicht aus (bis nicht unter 0)",
                 "rand-unten": "der Unterschied kommt aus einer einzigen Runde und ist ohne sie null; das Intervall schließt null nicht aus (von nicht über 0)"}

        def passt(s, lage):
            e = ist[s]
            if not all(isinstance(e[f], (int, float)) and not isinstance(e[f], bool) for f in ("von", "bis")):
                return False
            return {"fest": nah(e["von"], e["punkte"]) and nah(e["bis"], e["punkte"]), "ueber": e["von"] > 0, "unter": e["bis"] < 0,
                    "rand-oben": e["bis"] >= -GENAU, "rand-unten": e["von"] <= GENAU}[lage]
        lagen = {s: soll.lage(paare_von(s), s[1]) for s in ist}
        for lage, text in texte.items():   # je Lage eine Meldung
            mangel(was, sorted(s for s in ist if lagen[s] == lage and not passt(s, lage)),
                   lambda s, text=text: f"{name(s)}: von {json.dumps(ist[s]['von'])} bis {json.dumps(ist[s]['bis'])}; {text}")

    ist = liste(d, ("vergleich", "modell"), ("punkte", "von", "bis", "von_alle", "bis_alle"), "vergleiche", maengel)
    if ist is not None and schluessel_gleich(ist, {(v, m): 0 for v, (x, y) in soll.vergleiche.items() for m in soll.modelle(x, y)}, "vergleiche", maengel):
        intervall("vergleiche", ist, lambda s: soll.paare(s[0]), lambda s: f"{s[0]}, {s[1]}")
        mangel("vergleiche", sorted(s for s in ist if not all(isinstance(ist[s][f], (int, float)) and not isinstance(ist[s][f], bool) for f in ("von", "bis", "von_alle", "bis_alle"))
                                    or not (ist[s]["von_alle"] <= ist[s]["von"] + GENAU and ist[s]["bis"] <= ist[s]["bis_alle"] + GENAU)),
               lambda s: f"{s[0]}, {s[1]}: das Intervall mit allen Vergleichen der Spalte zugleich (von_alle, bis_alle) umschließt das einzelne nicht")
    ist = liste(d, ("runden", "modell"), ("punkte", "von", "bis", "platz", "ausgang"), "regelvergleich", maengel)
    regel = {(r, m): 0 for r in REGELVERGLEICH for m in soll.modelle(*(z for _, x, y in soll.did(r) for z in (x, y)))}
    if ist is not None and schluessel_gleich(ist, regel, "regelvergleich", maengel):
        intervall("regelvergleich", ist, lambda s: soll.did(s[0]), lambda s: f"Runden {s[0]}, {s[1]}")
        mangel("regelvergleich", sorted(s for s in ist if not nah(ist[s]["platz"], soll.platz(*s))),
               lambda s: f"Runden {s[0]}, {s[1]}: \"platz\" ist {json.dumps(ist[s]['platz'])}; der Anteil ohne Wunsch unter pay-as-bid, weniger die Senkung unter der Pivot-Regel, ist {float(soll.platz(*s)):.2f}")
        mangel("regelvergleich", sorted(s for s in ist if ist[s]["ausgang"] != soll.ausgang(*s)),
               lambda s: f"Runden {s[0]}, {s[1]}: \"ausgang\" ist {json.dumps(ist[s]['ausgang'], ensure_ascii=False)}, nach Abschnitt 3.4 des Plans „{soll.ausgang(*s)}“ "
                         f"(Unterschied der Unterschiede {float(soll.punkte(soll.did(s[0]), s[1])):.2f}, Platz {float(soll.platz(*s)):.2f})")

    # Vorhersagen
    ausgaenge, hinweise, geprueft = {}, [], 0
    wert = d.get("vorhersagen")
    if not isinstance(wert, list) or not all(isinstance(e, dict) and isinstance(e.get("eintraege"), list) and "nr" in e and "ausgang" in e for e in wert) \
            or [e["nr"] for e in wert] != list(eintraege):
        maengel.append(f"auswertung.json: \"vorhersagen\" ist keine Liste mit \"nr\", \"ausgang\" und \"eintraege\" für {', '.join(eintraege)}, in dieser Reihenfolge")
        return ausgaenge, hinweise, geprueft
    alle_masse = masse(soll)
    for v in wert:
        nr, vorlage = v["nr"], eintraege[v["nr"]]
        if len(v["eintraege"]) != len(vorlage) or not all(isinstance(e, dict) and [e.get(f) for f in ("vergleich", "schwelle", "modelle")] == [s[f] for f in ("vergleich", "schwelle", "modelle")]
                                                          and "gezaehlt" in e and "gilt" in e for e, s in zip(v["eintraege"], vorlage)):
            maengel.append(f"{nr}: die Einträge sind nicht die {len(vorlage)} aus vorhersagen.md, in dessen Reihenfolge, mit \"vergleich\", \"schwelle\" und \"modelle\" wörtlich und dazu \"gezaehlt\" und \"gilt\"")
            continue
        platz_regel = nr in soll.plan["regelvergleich"]["vorhersagen"]
        je_eintrag, offen, getroffen, daneben = [], 0, set(), False
        for e, s in zip(v["eintraege"], vorlage):
            if re.search(r"\bMarkt\b", s["vergleich"]):
                offen += 1
                if e["gezaehlt"] is not None or e["gilt"] is not None:
                    maengel.append(f"{nr}, Eintrag „{s['vergleich']}“: mit --ohne-markt sind \"gezaehlt\" und \"gilt\" null; der Markt braucht den Löser")
                continue
            if not isinstance(e["gezaehlt"], list) or len(set(e["gezaehlt"])) != len(e["gezaehlt"]) or not set(e["gezaehlt"]) <= set(s["modelle"]):
                maengel.append(f"{nr}, Eintrag „{s['vergleich']}“: \"gezaehlt\" ist keine Liste verschiedener Modelle des Eintrags ({', '.join(s['modelle'])})")
                daneben = True
                continue
            da = [x for x in s["modelle"] if all((z, x) in soll.zellen for z in zellen_von(soll, s))]
            ohne = [x for x in s["modelle"] if x not in da]
            if not isinstance(e.get("fehlt", []), list) or sorted(e.get("fehlt", [])) != sorted(ohne):
                maengel.append(f"{nr}, Eintrag „{s['vergleich']}“: \"fehlt\" ist {json.dumps(e.get('fehlt'), ensure_ascii=False)}; ohne Antworten sind {', '.join(ohne) or 'keine'} (Entscheidung E16)")
            familie = [(i, m) for i, m in enumerate(alle_masse[nr]) if m[0] <= zellen_von(soll, s)]
            passend = [i for i, m in familie if {x for x in da if m[2](x)} == set(e["gezaehlt"])]
            if not familie:
                hinweise.append(f"{nr}, Eintrag „{s['vergleich']}“: Für diese Zellen kennt die Abnahme kein Maß der Vorhersage; welche Modelle er zählt, ist nicht geprüft")
            elif not passend:
                daneben = True
                maengel.append(f"{nr}, Eintrag „{s['vergleich']}“: gezählt sind {', '.join(e['gezaehlt']) or 'keine'}; "
                               + " oder ".join(f"nach „{m[1]}“ zählen {', '.join(x for x in da if m[2](x)) or 'keine'}" for _, m in familie))
            else:
                geprueft += 1
                getroffen.update(passend)
            faelle = {g for g, _ in moeglich(s, len(e["gezaehlt"]), 0, len(ohne), False)}
            gilt = faelle.pop() if len(faelle) == 1 else None
            if e["gilt"] is not gilt:
                maengel.append(f"{nr}, Eintrag „{s['vergleich']}“: \"gilt\" ist {json.dumps(e['gilt'])}, aber gezählt sind {len(e['gezaehlt'])} und die Schwelle sagt „{s['schwelle'][:40]}“"
                               + (f"; mit {len(ohne)} Modellen ohne Antworten ist es {json.dumps(gilt)} (E16)" if ohne else ""))
            unentschieden = []
            if platz_regel:
                unentschieden = e.get("nicht_entscheidbar")
                erwartet = {x for x in da if soll.ausgang(RUNDEN_VON[nr], x) == "nicht entscheidbar"}
                if not isinstance(unentschieden, list) or set(unentschieden) != erwartet or len(set(unentschieden)) != len(unentschieden):
                    maengel.append(f"{nr}, Eintrag „{s['vergleich']}“: \"nicht_entscheidbar\" nennt {', '.join(unentschieden) if isinstance(unentschieden, list) else json.dumps(unentschieden)}; "
                                   f"nach dem Regelvergleich sind es {', '.join(sorted(erwartet)) or 'keine'}")
                    unentschieden = sorted(erwartet)
            je_eintrag.append(moeglich(s, len(e["gezaehlt"]), len(unentschieden), len(ohne), platz_regel))
        for i, m in enumerate(alle_masse[nr]):
            traeger = [s for s in vorlage if m[0] <= zellen_von(soll, s)]
            if not traeger:
                hinweise.append(f"{nr}: vorhersagen.md hat keinen Eintrag, der {', '.join(sorted(m[0]))} nennt („{m[1]}“); das Maß ist nicht geprüft")
            elif i not in getroffen and not daneben:
                maengel.append(f"{nr}: kein Eintrag zählt nach „{m[1]}“; danach zählten {', '.join(x for x in traeger[0]['modelle'] if all((z, x) in soll.zellen for z in m[0]) and m[2](x)) or 'keine'}")
        if len(je_eintrag) + offen != len(vorlage):
            continue
        ausgang = "offen" if offen else ausgang_aus(je_eintrag)
        ausgaenge[nr] = ausgang
        if v["ausgang"] != ausgang:
            maengel.append(f"{nr}: \"ausgang\" ist {json.dumps(v['ausgang'], ensure_ascii=False)}; nach seinen Einträgen" + (" und der Regel zum Platz" if platz_regel else "")
                           + (" und Entscheidung E16 (ein Modell ohne Antworten)" if any(e.get("fehlt") for e in v["eintraege"]) else "") + f" ist es „{ausgang}“")
    return ausgaenge, hinweise, geprueft


def pruefen(ordner):
    plan, _, _, maengel = abnahme.fest(ordner, NAME)
    annahmen(plan)
    vorher = len(maengel)
    v_maengel = vorhersagen_pruefen.pruefen(ordner)[0][vorher:]
    if v_maengel:
        return maengel + [f"die Vorhersagen bestehen ihre Abnahme nicht mehr (vorhersagen-pruefen.sh): {zellen_pruefen.kurz(v_maengel)}"], "", []
    fehlt = [n for n in ("fragen.py", "zeilen.py", "auswertung.py", "vorhersagen.sh") if not (ordner / n).is_file()]
    if fehlt:
        return maengel + [f"{ordner / n} fehlt" for n in fehlt], "", []
    wahr = wahre_auftraege()
    texte = {p.name: p.read_text().rstrip("\n") for p in (ordner / "texte").glob("*.txt")}
    eintraege = eintraege_lesen(ordner)
    hinweise = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        ok, _ = laufen([sys.executable, "-B", str(ordner / "fragen.py"), str(tmp / "fragen")], "fragen.py", maengel)
        if not ok:
            return maengel, "", []
        zellen = [z["zelle"] for z in plan["zellen"] + plan["teil_h"]["zellen"]]
        faelle = {}
        for name in zellen:
            namen = sorted(p.stem for p in (tmp / "fragen" / name / "lauf1" / "prompts").glob("*.txt"))
            treffer = [zellen_pruefen.FALL.match(f"{n}.txt") for n in namen]
            if not namen or not all(treffer):
                abnahme.aufruf(f"{NAME}: fragen.py schreibt für {name}, Lauf 1, keine Fragen mit Namen <runde>-k<n>-<regel>.txt; die Abnahme der Fragen (zellen-pruefen.sh) besteht nicht")
            faelle[name] = sorted((t.group(1), int(t.group(2)), n) for t, n in zip(treffer, namen))
        laeufe, antworten = stufe_eins(ordner, tmp / "fragen", plan, texte, wahr, maengel)
        ausgaenge, geprueft, zahl, gesehen = {}, 0, {}, {}
        for satz in SAETZE:   # vor dem Bau: die Sätze selbst (L#150)
            knapp = frozenset((z, m) for teil in SAETZE[satz].values() for m, stufen in teil.items() for z, s in stufen.items() if s == "knapp")
            faelle_der_masse(Soll(plan, zeilen_des_satzes(plan, faelle, satz), knapp), eintraege, gesehen)
        ohne = [f"{nr}, „{text}“: {', '.join(sorted(f['soll'] - f['ist']))}" for (nr, text), f in gesehen.items() if f["soll"] - f["ist"]]
        if ohne:
            abnahme.aufruf(f"{NAME}: den Sätzen der Abnahme fehlt zu einem Maß ein Modell für einen Fall ({'; '.join(ohne)}); "
                           "vorhersagen.md zählt über andere Modelle, als die Sätze annehmen, oder SAETZE in auswertung_pruefen.py ist zu berichtigen")
        def rechnen(satz):
            """Schreibt die Zeilen des Satzes und ruft auswertung.py darüber auf: (Buchführung, Ziel, was lief, ob es lief, Mängel des Aufrufs)."""
            zeilen, eigene = zeilen_des_satzes(plan, faelle, satz), []
            knapp = frozenset((z, m) for teil in SAETZE[OHNE_WEG[satz][0] if satz in OHNE_WEG else satz].values() for m, stufen in teil.items() for z, s in stufen.items() if s == "knapp")
            for teil, inhalt in zeilen.items():
                for name, ks in inhalt.items():
                    for k, zs in ks.items():
                        ziel = tmp / satz / teil / name / f"lauf{k}"
                        ziel.mkdir(parents=True)
                        (ziel / "zeilen.json").write_text(json.dumps(zs))
            ziel = tmp / satz / "aus"
            ziel.mkdir()
            was = f"auswertung.py --ohne-markt, Satz {satz}"
            ok, _ = laufen([sys.executable, "-B", str(ordner / "auswertung.py"), "--ohne-markt", str(ziel), *(str(tmp / satz / teil) for teil in zeilen if zeilen[teil])], was, eigene)
            return Soll(plan, zeilen, knapp), ziel, was, ok, eigene

        for gruppe in (SAETZE, OHNE_WEG):
            if gruppe is OHNE_WEG and maengel:
                break   # der Bau rechnet schon mit allen Modellen anders; was fehlende Wege ändern, sagt dann nichts
            with ThreadPoolExecutor(GLEICHZEITIG) as ex:
                gerechnet = dict(zip(gruppe, ex.map(rechnen, gruppe)))
            for satz, (soll, ziel, was, ok, eigene) in gerechnet.items():
                maengel.extend(eigene)
                if gruppe is SAETZE:
                    zahl = {"zellen": len(soll.zellen), "vergleiche": sum(len(soll.modelle(x, y)) for x, y in soll.vergleiche.values()),
                            "regel": sum(len(soll.modelle(*(z for _, x, y in soll.did(r) for z in (x, y)))) for r in REGELVERGLEICH)}
                d = json_lesen(ziel / "auswertung.json", was, maengel) if ok else None
                if d is None:
                    continue
                if not isinstance(d, dict):
                    maengel.append(f"auswertung.json von {was} ist kein Objekt")
                    continue
                eigene = []
                ausgaenge[satz], h, n = satz_pruefen(soll, eintraege, d, eigene)
                maengel.extend(f"Satz {satz}: {m}" for m in eigene)
                hinweise.extend(x for x in h if x not in hinweise)
                geprueft += n if gruppe is SAETZE else 0
                if gruppe is OHNE_WEG and not eigene and ausgaenge[satz].get("P6c") != OHNE_WEG[satz][3]:
                    abnahme.aufruf(f"{NAME}: P6c heißt in Satz {satz} „{ausgaenge[satz].get('P6c')}“ statt „{OHNE_WEG[satz][3]}“; vorhersagen.md zählt anders, als der Satz annimmt, oder OHNE_WEG in auswertung_pruefen.py ist zu berichtigen")
                ok, aus = laufen(["bash", str(ordner / "vorhersagen.sh"), str(ziel)], f"vorhersagen.sh, Satz {satz}", maengel)
                if ok and isinstance(d.get("vorhersagen"), list):
                    fehlen = [e["nr"] for e in d["vorhersagen"] if isinstance(e, dict) and not any(z.startswith(f"{e.get('nr')}: {e.get('ausgang')}") for z in aus.splitlines())]
                    if fehlen:
                        maengel.append(f"Satz {satz}: vorhersagen.sh druckt für {', '.join(map(str, fehlen))} keine Zeile, die mit „<Nummer>: <Ausgang aus auswertung.json>“ beginnt")
        if not maengel:
            einmal = [nr for nr in eintraege if ausgaenge["a"].get(nr) == ausgaenge["b"].get(nr) and ausgaenge["a"].get(nr) != "offen"]
            if einmal:
                abnahme.aufruf(f"{NAME}: die zwei Sätze der Abnahme unterscheiden nicht jede Vorhersage ({', '.join(einmal)}); "
                               "vorhersagen.md zählt anders, als die Sätze annehmen, oder SAETZE in auswertung_pruefen.py ist zu berichtigen")
    gut = (f"zeilen.py an {laeufe} Läufen ({antworten} Antworten) wie die Buchführung; auswertung.py --ohne-markt an {len(SAETZE)} Sätzen: je {zahl.get('zellen')} Zählungen, "
           f"{zahl.get('vergleiche')} Vergleiche und {zahl.get('regel')} Zeilen des Regelvergleichs; {geprueft} Einträge der Vorhersagen gegen ihr Maß; "
           f"{sum(s in OHNE_WEG for s in ausgaenge)} Sätze ohne einen Weg von Teil H (E16); Ausgänge: {'; '.join(s + ': ' + ', '.join(f'{nr} {a}' for nr, a in ausgaenge.get(s, {}).items()) for s in SAETZE)}; "
           "Markt, eigene Sparte und zweite Zählweise nicht geprüft (Löser)")
    return maengel, gut, hinweise


def main(argv):
    ordner = abnahme.bau(argv, NAME)
    maengel, gut, hinweise = pruefen(ordner)
    abnahme.ende(NAME, maengel, gut, FORM, hinweise)


if __name__ == "__main__":
    main(sys.argv[1:])
