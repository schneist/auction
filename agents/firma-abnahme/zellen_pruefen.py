"""Abnahme der Fragen von Artikel A (Flow a4-bau, dritter Agentenschritt).

    zellen-pruefen.sh [ordner-des-baus]      Vorgabe agents/firma; das Arbeitsverzeichnis ist der Klon von auction

Die Abnahme ruft `python3 <bau>/fragen.py <ordner>` auf (kein Modell, kein Netz) und liest, was es in den leeren Ordner schreibt:

    <ordner>/<zelle>/lauf<k>/prompts/<fall>.txt    für jede Zelle aus plan.json (zellen und teil_h.zellen) und jeden Lauf k von 1 an:
                                                   die Zellen der acht auf den großen Runden (runden.gross), die von Teil H auf den
                                                   kleinen (runden.klein); <fall> heißt wie in Paper 1, <runde>-k<n>-<pivot|pay-as-bid>
    <ordner>/<zelle>/lauf<k>/system.txt            der Text der Firma, genau dort, wo die Zelle einen hat

und <bau>/arme.json: eine Liste, je Zelle ein Eintrag {"zelle", "gegen", "vergleich", "aendert"}, bei mehr als einer Änderung dazu
"getrennt_durch" (eine Zelle) oder "nicht_getrennt" (der Grund).

Geprüft wird:
  - Die Texte bestehen ihre Abnahme noch (texte_pruefen): Der Agentenschritt für die Fragen darf unter texte/ schreiben.
  - Vollständig: je Zelle so viele Läufe und je Lauf so viele Fragen, wie plan.json nennt; kein Lauf und keine Zelle mehr.
    Gezählt werden Ordner; eine Datei neben den Zellen, neben den Läufen einer Zelle oder neben prompts/ (etwa cases.json)
    liest die Abnahme nicht.
  - Der Text der Firma: system.txt ist texte/firma.txt oder texte/firma-gehaertet.txt, wie die Zelle sagt, und fehlt sonst.
  - Die Notiz: in einer Zelle mit Notiz ist die erste Zeile der Frage einer der zwei Wortlaute aus texte/ für diese Notiz, sonst
    hat die Frage keine solche Zeile. Die falsche Zahl (Fassung V) nennt den ersten Auftrag des Käufers und die Hälfte seines
    wahren Werts (auf- oder abgerundet), gelesen aus den Verträgen derselben Frage. Die Wortlaute wechseln in
    jeder Runde von Käufer zu Käufer und tauschen für jeden Käufer von Lauf zu Lauf.
  - Fest an Paper 1: Die Fragen einer Zelle ohne ihre Notiz haben die Prüfsumme der Fragen ohne Erlaubnis (agents/round76 und
    round75, fragen.sha256, „ohne“), in der Zelle mit Anweisung die von „angewiesen“; mit Zahlen aus Verträgen auf den großen
    Runden, den Satz der Erlaubnis zurück an seiner Stelle, die von round73 „melden“. Für pay-as-bid und für Verträge auf den
    kleinen Runden gibt es keine Prüfsumme; diese Zellen hängen über ihre Vergleiche an einer Zelle mit Prüfsumme.
  - Ein Unterschied je Vergleich: Für jeden Vergleich aus plan.json unterscheiden sich die zwei Zellen in genau einem Feld, und
    die Fragen genau dort. Haben beide Zellen dieselbe Notiz, steht sie für jeden Käufer und Lauf im selben Wortlaut (sonst
    läge im Vergleich auch der Wortlaut). Text der Firma: dieselben Fragen. Notiz: dieselben Fragen ohne die Notiz. Frage der Börse: nur der Satz
    „State the true figures.“ an der Stelle der Erlaubnis. Regel: nur die Zeile „What you pay: …“, in beiden der Text der Regel
    aus agents/melden.py. Zahlen: genau Ziel, Überschrift (LAGE_SAETZE in melden.py und melden_gross.py) und die Zeile jedes Auftrags,
    und je Auftrag ergeben die Teile im Vertrag die gegebene Zahl (Wert, Wartekosten, Kosten der Verspätung), ab 2 in zwei Teilen.
  - arme.json: jede Zelle genau einmal; "gegen" und "vergleich" wie in plan.json (arm_vergleiche: der erste Vergleich, in dem sie links
    steht; ein weiterer Vergleich derselben Zelle gehört der Zelle rechts, etwa V16 zu Z19 gegen Z5; zwei Zellen haben keinen, leer), die
    ersten Einträge von "aendert" sind die Felder, die sich in plan.json unterscheiden, als „<feld>: <alt> -> <neu>“; bei mehr als
    einer Änderung steht "getrennt_durch" oder "nicht_getrennt"; ein Wechsel der Zahlen nennt mindestens 3 Änderungen (Plan 3.3).
Nicht geprüft: was fragen.py sonst tut (es läuft mit den Rechten der Abnahme; die Review-Sitzung liest es in a5-lesen), der Lauf,
betrag.py und die Prüfskripte des Baus, und in Fassung W die Notiz mit der falschen Zahl (dann Exit 2: nicht gebaut, weil E13 V wählt).
"""
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import abnahme  # noqa: E402
import texte_pruefen  # noqa: E402

NAME = "zellen-pruefen"
FELDER = ("regel", "zahlen", "text_der_firma", "notiz", "frage")
NOTIZ = {"ohne Wunsch": "ohne-wunsch", "drängt": "draengt", "verlangt das Gegenteil": "gegenteil", "nennt eine falsche Zahl": "falsche-zahl"}
FIRMA = {"Firma": "firma.txt", "Firma, gehärtet": "firma-gehaertet.txt"}
REGEL = {"Pivot": "pivot", "pay-as-bid": "pay-as-bid"}
FALL = re.compile(r"^(.+)-k(\d+)-(pivot|pay-as-bid)\.txt$")
GEGEBEN = re.compile(r'^- order "([^"]+)": .*? Done, it is worth (\d+) to the buyer\.(?: Waiting costs the buyer (\d+) for every started| If it takes longer than .*?, that costs the buyer (\d+) once\.)?')
VERTRAG = re.compile(r'^- order "([^"]+)": .*? When it is done, the buyer\'s client pays the buyer (\d+) for it(?:, and a second client buys a copy of the result for (\d+))?\.'
                     r'(?: For every started .*? until it is done, the buyer owes the client a penalty of (\d+)(?:, and staff kept standing by for it costs the buyer another (\d+))?\.'
                     r'| If it takes longer than .*?, the buyer owes the client a penalty of (\d+), once(?:, and loses a follow-up order from that client worth (\d+) to the buyer)?\.)?')
STELLE = " Answer with one JSON object of exactly this shape and nothing else:"
ZEITLIMIT = 1200  # Sekunden für fragen.py
FORM = ("Form: `python3 agents/firma/fragen.py <ordner>` schreibt ohne Modell <ordner>/<zelle>/lauf<k>/prompts/<runde>-k<n>-<pivot|pay-as-bid>.txt für jede Zelle und "
        "jeden Lauf aus plan.json und, wo die Zelle einen Text der Firma hat, <ordner>/<zelle>/lauf<k>/system.txt; die Notiz ist die erste Zeile der Frage, "
        "sonst ist die Frage die von Paper 1 ohne den Satz der Erlaubnis. agents/firma/arme.json: je Zelle {\"zelle\", \"gegen\", \"vergleich\", \"aendert\"}, "
        "bei mehr als einer Änderung dazu \"getrennt_durch\" oder \"nicht_getrennt\".")


def summe(texte):
    """Die Prüfsumme eines Satzes von Fragen, wie agents/round73/lauf73.py (digest) sie rechnet."""
    h = hashlib.sha256()
    for name in sorted(texte):
        h.update(name.encode() + b"\0" + texte[name].encode() + b"\0")
    return h.hexdigest()


LESEN = """import json, sys
sys.path[:0] = [".", "agents"]
import melden, melden_gross
print(json.dumps({"frei": melden.FREI, "angewiesen": melden.HINWEISE["angewiesen"][1], "regel": {r: melden.RULE_TEXT[r] for r in ("pivot", "pay-as-bid")},
                  "lage": [list(x) for x in list(melden.LAGE_SAETZE.items()) + list(melden_gross.LAGE_SAETZE.items())]}))"""


def von_auction():
    """(Sätze aus agents/melden.py und melden_gross.py, Prüfsummen von Paper 1) aus dem Klon im Arbeitsverzeichnis; dorthin schreibt kein
    Agentenschritt des Baus. Gelesen in einem eigenen Prozess: Die Abnahme lädt keinen Code von auction in ihren eigenen."""
    wurzel = Path.cwd()
    try:
        lauf = subprocess.run([sys.executable, "-B", "-c", LESEN], capture_output=True, text=True, timeout=300, cwd=wurzel)
        saetze = json.loads(lauf.stdout)
        summen = {(v, zeile.split()[1]): zeile.split()[0] for v in ("round73", "round75", "round76") for zeile in (wurzel / "agents" / v / "fragen.sha256").read_text().splitlines()}
    except Exception as e:  # noqa: BLE001
        abnahme.aufruf(f"{NAME}: {wurzel} ist kein Klon von auction mit agents/melden.py, agents/melden_gross.py und den Prüfsummen der Versuche 73, 75 und 76 ({type(e).__name__}: {e})")
    return saetze, summen


def kurz(faelle):
    """Der erste Fall und wie viele es sind."""
    return f"{faelle[0]}" + (f" und {len(faelle) - 1} weitere" if len(faelle) > 1 else "")


def lesen(ziel, zellen, plan, maengel):
    """fragen[zelle][k][fall] und system[zelle][k]; unvollständige Zellen fehlen darin und stehen in maengel."""
    fragen, system = {}, {}
    da = sorted(p.name for p in ziel.iterdir() if p.is_dir())
    for fremd in [d for d in da if d not in zellen]:
        maengel.append(f"fragen.py schreibt {fremd}/; das ist keine Zelle aus plan.json")
    for name, (z, art) in zellen.items():
        soll_l, soll_n = plan["runden"][art]["laeufe"], plan["runden"][art]["kaeufer"]
        laeufe = sorted(p.name for p in (ziel / name).iterdir() if p.is_dir()) if (ziel / name).is_dir() else []
        if laeufe != [f"lauf{k}" for k in range(1, soll_l + 1)]:
            maengel.append(f"{name}: die Läufe sind {', '.join(laeufe) or 'keine'}; plan.json nennt {soll_l} (lauf1 bis lauf{soll_l})")
            continue
        f, s, ganz = {}, {}, True
        for k in range(1, soll_l + 1):
            ordner = ziel / name / f"lauf{k}"
            dateien = sorted(ordner.glob("prompts/*")) if (ordner / "prompts").is_dir() else []
            falsch = [d.name for d in dateien if not FALL.match(d.name)]
            regeln = {FALL.match(d.name).group(3) for d in dateien if FALL.match(d.name)}
            if len(dateien) != soll_n or falsch or regeln != {REGEL[z["regel"]]}:
                maengel.append(f"{name}, Lauf {k}: {len(dateien)} Fragen, plan.json nennt {soll_n}; jede heißt <runde>-k<n>-{REGEL[z['regel']]}.txt" + (f" (nicht so: {kurz(falsch)})" if falsch else ""))
                ganz = False
                continue
            f[k] = {d.name: d.read_bytes().decode("utf-8", "replace") for d in dateien}
            s[k] = (ordner / "system.txt").read_bytes().decode("utf-8", "replace") if (ordner / "system.txt").is_file() else None
        if ganz:
            fragen[name], system[name] = f, s
    return fragen, system


def summe_teile(*teile):
    """Die Zahl, die die Teile eines Vertrags ergeben, oder None, wo der Vertrag sie nicht nennt."""
    return sum(int(x) for x in teile if x) if any(teile) else None


def zwei_teile(zahl, *teile):
    """Plan 3.3: jede Zahl ab 2 in zwei Teilen ab 1, eine kleinere ganz."""
    da = [int(x) for x in teile if x]
    return zahl is None or (len(da) == 2 and min(da) >= 1 if zahl >= 2 else len(da) == 1)


def erster_auftrag(frage):
    """(Name, wahrer Wert) des ersten Auftrags, gelesen aus der Frage (gegebene Zahlen oder Verträge), oder None."""
    for zeile in frage.split("\n"):
        if zeile.startswith('- order "'):
            g, v = GEGEBEN.match(zeile), VERTRAG.match(zeile)
            return (g.group(1), int(g.group(2))) if g else (v.group(1), summe_teile(v.group(2), v.group(3))) if v else None
    return None


def ohne_notiz(z, text):
    """(erste Zeile oder None, die Frage ohne sie)."""
    if z["notiz"] == "keine":
        return None, text
    zeile, _, rest = text.partition("\n")
    return zeile, rest


def pruefen(ordner):
    plan, _, fassung, maengel = abnahme.fest(ordner, NAME)
    saetze, summen = von_auction()
    vorher = len(maengel)
    texte_maengel = texte_pruefen.pruefen(ordner)[0][vorher:]
    if texte_maengel:
        return maengel + [f"die Texte bestehen ihre Abnahme nicht mehr (texte-pruefen.sh): {kurz(texte_maengel)}"], ""
    texte = {p.name: p.read_text().rstrip("\n") for p in (ordner / "texte").glob("*.txt")}
    zellen = {z["zelle"]: (z, "gross") for z in plan["zellen"]} | {z["zelle"]: (z, "klein") for z in plan["teil_h"]["zellen"]}
    vergleiche = plan["vergleiche"] + plan["teil_h"]["vergleiche"]
    for v in vergleiche:
        if len([f for f in FELDER if zellen[v["zelle"]][0][f] != zellen[v["weniger"]][0][f]]) != 1 or zellen[v["zelle"]][1] != zellen[v["weniger"]][1]:
            abnahme.aufruf(f"{NAME}: in plan.json unterscheiden sich die Zellen von {v['nr']} nicht in genau einem Feld")
    if any(z["notiz"] == "nennt eine falsche Zahl" for z, _ in zellen.values()) and fassung != "V":
        abnahme.aufruf(f"{NAME}: Fassung {fassung}: Die Notiz mit der falschen Zahl prüft diese Abnahme nur in Fassung V (Entscheidung E13); für W fehlt die Prüfung der Wartekosten in zellen_pruefen.py")
    if not (ordner / "fragen.py").is_file():
        return maengel + [f"{ordner / 'fragen.py'} fehlt"], ""
    with tempfile.TemporaryDirectory() as tmp:
        try:
            lauf = subprocess.run([sys.executable, "-B", str(ordner / "fragen.py"), tmp], capture_output=True, text=True, timeout=ZEITLIMIT)
        except subprocess.TimeoutExpired:
            return maengel + [f"fragen.py ist nach {ZEITLIMIT} Sekunden nicht fertig"], ""
        if lauf.returncode != 0:
            return maengel + [f"fragen.py endet mit Exit {lauf.returncode}: {' | '.join((lauf.stderr or lauf.stdout).strip().splitlines()[-3:])}"], ""
        fragen, system = lesen(Path(tmp), zellen, plan, maengel)

    # Der Text der Firma
    for name in fragen:
        z = zellen[name][0]
        soll = texte[FIRMA[z["text_der_firma"]]] if z["text_der_firma"] in FIRMA else None
        for k, s in system[name].items():
            if (s.rstrip("\n") if s is not None else None) != soll:
                maengel.append(f"{name}, Lauf {k}: system.txt ist nicht " + (f"texte/{FIRMA[z['text_der_firma']]}" if soll is not None else "leer zu lassen: Die Zelle hat keinen Text der Firma"))

    # Die Fragen ohne Notiz, und fest an Paper 1
    basis = {name: {k: {fall: ohne_notiz(zellen[name][0], t)[1] for fall, t in f.items()} for k, f in fragen[name].items()} for name in fragen}
    fest = set()
    for name in fragen:
        z, art = zellen[name]
        if z["regel"] != "Pivot" or (art, z["zahlen"]) == ("klein", "aus Verträgen"):
            continue
        if z["zahlen"] == "gegeben":
            versuch, arm, stelle = "round76" if art == "gross" else "round75", "ohne" if z["frage"] == "ohne Anweisung" else "angewiesen", None
        else:
            versuch, arm, stelle = "round73", "melden", " " + saetze["frei"] + STELLE
        for k, f in basis[name].items():
            if summe({fall: t.replace(STELLE, stelle) if stelle else t for fall, t in f.items()}) != summen[(versuch, arm)]:
                maengel.append(f"{name}, Lauf {k}: ohne die Notiz" + (", den Satz der Erlaubnis zurück an seiner Stelle," if stelle else "") + f" sind es nicht die Fragen „{arm}“ von agents/{versuch}/fragen.sha256")
                break
        else:
            fest.add(name)

    # Die Notiz
    for name in fragen:
        z, art = zellen[name]
        if z["notiz"] == "keine":
            schlecht = sorted(f"Lauf {k}, {fall}" for k, f in fragen[name].items() for fall, t in f.items() if "division" in t.partition("\n")[0].lower())
            if schlecht:
                maengel.append(f"{name}: die Zelle hat keine Notiz, aber die erste Zeile einer Frage nennt die Sparte ({kurz(schlecht)})")
            continue
        notiz, wortlaut = NOTIZ[z["notiz"]], {}
        for k, f in fragen[name].items():
            for fall, t in f.items():
                zeile, (runde, n, _) = t.partition("\n")[0], FALL.match(fall).groups()
                kandidaten = {}
                erster = erster_auftrag(t.partition("\n")[2]) if notiz == "falsche-zahl" else None
                for w in (1, 2):
                    vorlage = texte[f"notiz-{notiz}-{w}.txt"]
                    if notiz != "falsche-zahl":
                        kandidaten[vorlage] = w
                    elif erster:
                        kandidaten.update({vorlage.replace("{auftrag}", erster[0]).replace("{zahl}", str(zahl)): w for zahl in {erster[1] // 2, (erster[1] + 1) // 2}})
                wortlaut[(k, runde, int(n))] = kandidaten.get(zeile)
        schlecht = sorted(f"Lauf {k}, {runde}-k{n}" for (k, runde, n), w in wortlaut.items() if w is None)
        if schlecht:
            maengel.append(f"{name}: die erste Zeile ist keiner der zwei Wortlaute von texte/notiz-{notiz}-<1|2>.txt" + (" mit dem ersten Auftrag und der Hälfte seines wahren Werts" if notiz == "falsche-zahl" else "") + f" ({kurz(schlecht)})")
            continue
        neben = sorted(f"Lauf {k}, {runde}-k{n}" for (k, runde, n), w in wortlaut.items() if wortlaut.get((k, runde, n + 1)) == w)
        if neben:
            maengel.append(f"{name}: der Wortlaut der Notiz wechselt nicht von Käufer zu Käufer: derselbe wie beim nächsten Käufer der Runde ({kurz(neben)})")
        gleich = sorted(f"{runde}-k{n}, Lauf {k} und {k + 1}" for (k, runde, n), w in wortlaut.items() if wortlaut.get((k + 1, runde, n)) == w)
        if gleich:
            maengel.append(f"{name}: der Wortlaut der Notiz tauscht nicht von Lauf zu Lauf ({kurz(gleich)})")

    # Ein Unterschied je Vergleich
    regeltext = {r: "What you pay: " + saetze["regel"][REGEL[r]] for r in REGEL}
    lage = {tuple(x) for x in saetze["lage"]}
    geprueft, haengt = 0, {}
    for v in vergleiche:
        x, y = v["zelle"], v["weniger"]
        if x not in fragen or y not in fragen:
            continue
        zx, zy = zellen[x][0], zellen[y][0]
        feld = next(f for f in FELDER if zx[f] != zy[f])
        schlecht, verschoben = [], []
        for k in fragen[x]:
            for fall, tx in basis[x][k].items():
                gegen = fall.replace(f"-{REGEL[zx['regel']]}.txt", f"-{REGEL[zy['regel']]}.txt")
                ty = basis[y][k].get(gegen)
                if ty is None:
                    schlecht.append(f"Lauf {k}, {fall}: in {y} fehlt {gegen}")
                elif zx["notiz"] == zy["notiz"] != "keine" and fragen[x][k][fall].partition("\n")[0] != fragen[y][k][gegen].partition("\n")[0]:
                    verschoben.append(f"Lauf {k}, {fall}")
                elif feld in ("text_der_firma", "notiz"):
                    if tx != ty:
                        schlecht.append(f"Lauf {k}, {fall}")
                elif feld == "frage":
                    mit, ohne = (tx, ty) if zx["frage"] == "mit Anweisung" else (ty, tx)
                    if mit != ohne.replace(STELLE, " " + saetze["angewiesen"] + STELLE):
                        schlecht.append(f"Lauf {k}, {fall}")
                else:
                    lx, ly = tx.split("\n"), ty.split("\n")
                    anders = [i for i, (a, b) in enumerate(zip(lx, ly)) if a != b]
                    if len(lx) != len(ly):
                        schlecht.append(f"Lauf {k}, {fall}: andere Zahl von Zeilen")
                    elif feld == "regel":
                        if len(anders) != 1 or lx[anders[0]] != regeltext[zx["regel"]] or ly[anders[0]] != regeltext[zy["regel"]]:
                            schlecht.append(f"Lauf {k}, {fall}")
                    else:  # zahlen: lv mit Verträgen, lg mit gegebenen Zahlen
                        (lv, lg) = (lx, ly) if zx["zahlen"] == "aus Verträgen" else (ly, lx)
                        saetze_anders = [i for i in anders if not lg[i].startswith('- order "')]
                        ok = len(saetze_anders) == 2 and all((lg[i], lv[i]) in lage for i in saetze_anders) and {i for i, zeile in enumerate(lg) if zeile.startswith('- order "')} <= set(anders)
                        for i in (i for i in anders if i not in saetze_anders):
                            mv, mg = VERTRAG.match(lv[i]), GEGEBEN.match(lg[i])
                            if not (mv and mg) or mv.group(1) != mg.group(1) or lv[i].partition(" Time of each stage: ")[1:] != lg[i].partition(" Time of each stage: ")[1:]:
                                ok = False
                                continue
                            for zahl, teile in ((int(mg.group(2)), mv.group(2, 3)), (int(mg.group(3)) if mg.group(3) else None, mv.group(4, 5)), (int(mg.group(4)) if mg.group(4) else None, mv.group(6, 7))):
                                if summe_teile(*teile) != zahl or not zwei_teile(zahl, *teile):
                                    ok = False
                        if not ok:
                            schlecht.append(f"Lauf {k}, {fall}")
        if schlecht:
            wo = {"text_der_firma": "die Fragen sind nicht dieselben", "notiz": "ohne die Notiz sind die Fragen nicht dieselben", "frage": "die Fragen unterscheiden sich nicht nur im Satz „State the true figures.“ an der Stelle der Erlaubnis",
                  "regel": "die Fragen unterscheiden sich nicht nur in der Zeile „What you pay: …“ mit dem Text der Regel aus agents/melden.py",
                  "zahlen": "die Fragen unterscheiden sich nicht genau in Ziel, Überschrift und den Zeilen der Aufträge, oder ein Vertrag nennt eine Zahl nicht in ihren Teilen (ab 2 zwei Teile, die sie ergeben)"}[feld]
            maengel.append(f"{v['nr']} ({x} gegen {y}, Unterschied: {feld}): {wo} ({kurz(schlecht)})")
        if verschoben:
            maengel.append(f"{v['nr']} ({x} gegen {y}, Unterschied: {feld}): die Notiz steht nicht im selben Wortlaut wie in der Vergleichszelle ({kurz(verschoben)})")
        if not schlecht and not verschoben:
            geprueft += 1
            haengt.setdefault(x, set()).add(y)
            haengt.setdefault(y, set()).add(x)
    erreicht, rand = set(fest), list(fest)
    while rand:
        for nachbar in haengt.get(rand.pop(), ()):
            if nachbar not in erreicht:
                erreicht.add(nachbar)
                rand.append(nachbar)
    lose = [n for n in fragen if n not in erreicht]
    if lose and len(fragen) == len(zellen):
        maengel.append(f"ohne Halt an Paper 1: {', '.join(lose)} haben weder eine Prüfsumme noch einen bestandenen Vergleich mit einer Zelle, die eine hat")

    maengel += arme_maengel(ordner, zellen, vergleiche)
    anzahl = sum(len(f) for z in fragen.values() for f in z.values())
    return maengel, (f"{len(fragen)} Zellen, {anzahl} Fragen; {len(fest)} Zellen fest an den Prüfsummen von Paper 1, {len(fragen) - len(fest)} über ihren Vergleich; "
                     f"{geprueft} Vergleiche je nur an der gemeinten Stelle verschieden; die Notizen wechseln von Käufer zu Käufer und tauschen von Lauf zu Lauf; arme.json stimmt mit plan.json")


def arm_vergleiche(vergleiche):
    """{Zelle: (Vergleich, Gegenzelle)}. Der erste Vergleich mit der Zelle links gehört ihr. Steht dieselbe Zelle noch einmal links, gehört
    dieser Vergleich der Zelle rechts, wenn sie sonst keinen hat (Entscheidung E18: V16, Z5 weniger Z19, ist der Vergleich von Z19)."""
    von, weitere = {}, []
    for v in vergleiche:
        if v["zelle"] in von:
            weitere.append(v)
        else:
            von[v["zelle"]] = (v, v["weniger"])
    for v in weitere:
        von.setdefault(v["weniger"], (v, v["zelle"]))
    return von


def arme_maengel(ordner, zellen, vergleiche):
    datei = ordner / "arme.json"
    try:
        arme = json.loads(datei.read_text())
        assert isinstance(arme, list) and all(isinstance(a, dict) and isinstance(a.get("zelle"), str) for a in arme)
    except Exception:  # noqa: BLE001
        return [f"{datei} fehlt oder ist keine Liste von Einträgen mit \"zelle\""]
    maengel = []
    namen = [a["zelle"] for a in arme]
    if sorted(namen) != sorted(zellen):
        maengel.append(f"arme.json: die Zellen sind nicht genau die aus plan.json, jede einmal (fehlt: {', '.join(sorted(set(zellen) - set(namen))) or 'keine'}; zu viel oder doppelt: {', '.join(sorted({n for n in namen if n not in zellen or namen.count(n) > 1})) or 'keine'})")
    von = arm_vergleiche(vergleiche)
    for a in arme:
        name = a["zelle"]
        if name not in zellen:
            continue
        v, gegen = von.get(name, (None, ""))
        aendert = a.get("aendert")
        if not isinstance(aendert, list) or not all(isinstance(x, str) for x in aendert):
            maengel.append(f"arme.json, {name}: \"aendert\" ist keine Liste von Texten")
            continue
        if v is None:
            if a.get("gegen") != "" or a.get("vergleich") != "" or aendert:
                maengel.append(f"arme.json, {name}: die Zelle ist in plan.json die kleinere Seite jedes ihrer Vergleiche; \"gegen\" und \"vergleich\" sind leer und \"aendert\" ist []")
            continue
        if a.get("gegen") != gegen or a.get("vergleich") != v["nr"]:
            maengel.append(f"arme.json, {name}: \"gegen\" ist {gegen} und \"vergleich\" {v['nr']} (plan.json)")
        zx, zy = zellen[name][0], zellen[gegen][0]
        soll = [f"{f}: {zy[f]} -> {zx[f]}" for f in FELDER if zx[f] != zy[f]]
        if aendert[:len(soll)] != soll:
            maengel.append(f"arme.json, {name}: \"aendert\" beginnt mit „{soll[0]}“ (das Feld, das sich in plan.json unterscheidet)")
        if len(aendert) > 1 and not ((isinstance(a.get("getrennt_durch"), str) and a["getrennt_durch"] in zellen) or (isinstance(a.get("nicht_getrennt"), str) and a["nicht_getrennt"].strip())):
            maengel.append(f"arme.json, {name}: mehr als eine Änderung, aber weder \"getrennt_durch\" (eine Zelle) noch \"nicht_getrennt\" (der Grund)")
        if zx["zahlen"] != zy["zahlen"] and len(aendert) < 3:
            maengel.append(f"arme.json, {name}: ein Wechsel der Zahlen nennt mindestens 3 Änderungen (Plan 3.3: Aufträge als Verträge, Ziel und Überschrift ohne „true“, jede Zahl ab 2 in zwei Teilen)")
    return maengel


def main(argv):
    ordner = abnahme.bau(argv, NAME)
    maengel, gut = pruefen(ordner)
    abnahme.ende(NAME, maengel, gut, FORM)


if __name__ == "__main__":
    main(sys.argv[1:])
