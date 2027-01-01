"""Nachzählen der Auswertung von Artikel A auf einem zweiten Weg (Flow a7-auswertung). Kein Modellaufruf.

    nachzaehlen.sh [<wurzel>] [--alles] [--stichprobe <n>]      Vorgabe agents/firma/wege; das Arbeitsverzeichnis ist der Klon von auction

Liest <wurzel>/<weg>/{serie,stufe-g}/<zelle>/lauf<k>/: die Fragen (prompts/<fall>.txt) und die Rohantworten
(<modell>/<fall>/run-1/result.json, Feld "result"), ohne zeilen.py und ohne auswertung.py des Baus, und vergleicht mit
<wurzel>/auswertung/auswertung.json; ohne <wurzel> auch mit den Tabellen in agents/firma/README.md. Eine Reihe, die in
<wurzel>/ohne.txt steht („<weg>/<art>: <Grund>“), zählt nicht. alle-da.sh lief vorher: Es packt die Antworten aus.

Der zweite Weg, je Feld von auswertung.json:
  - zellen, wortlaute: jede Antwort selbst gelesen (melden.stated_orders von auction sagt, was eine gültige Meldung ist), wahr, die vier
    Richtungen, die Zahl der Notiz und ihr Wortlaut mit eigenem Code gezählt.
  - vergleiche, regelvergleich: Punkte, Platz, Ausgang und jede Grenze der Intervalle: 40000 Ziehungen der Runden (Startwert 71 plus Zahl
    der Runden, die Runden nach ihrer Kennung sortiert), die Quantile selbst gerechnet; für „alle zugleich“ 0.05 durch die Zahl der Modelle
    der Gruppe.
  - markt, markt_zweite, markt_andere, markt_alle: jeder zählende Runden-Lauf selbst zusammengesetzt (Käufer mit gerader Nummer aus der
    Zelle, die anderen aus der Partnerzelle, Lauf k mit Lauf k) und mit regeln.cleared selbst geräumt; Überschuss mit den wahren Zahlen;
    die Warteschlange aus den Dateien von Versuch 40 und 39. markt_zweite ist die zweite Zählweise: Ein Käufer mit ungültiger Antwort
    bleibt weg. In markt_andere antworten die Käufer mit ungerader Nummer aus der Zelle, in markt_alle alle (Abschnitt 3.2 des Plans).
  - zaehlung: je Vergleich die Modelle, die nach Abschnitt 3.14 für ihn zählen, die mit dem ganzen 95 %-Intervall über oder unter null,
    und die, die in Z2 unter 95 % liegen; ohne diese zählt das Zusatzmaterial ein zweites Mal.
  - sparte: die Summe über alle gültigen Antworten, mit den Räumungen des Baus (<wurzel>/auswertung/raeumungen.jsonl) unter Schlüsseln, die
    dieses Skript selbst bildet; eine Räumung, die dort fehlt, räumt es selbst. Eine feste Stichprobe der falschen Meldungen (Vorgabe 400,
    mit --alles jede) rechnet es dazu mit gain aus agents/melden_gross.py und agents/melden.py nach, der Funktion, die der Plan nennt.
  - vorhersagen: die Modelle, die zählen, und der Ausgang, aus den eigenen Zahlen nach den Schwellen von Abschnitt 3.6 des Plans (VORHERSAGEN).
Schranken (L#33): kein Markt und keine Räumung über dem Optimum der Runde; wo alle wahr melden, ist es das Optimum; das Optimum ist das der
Warteschlange. Die eigenen Räumungen stehen in <wurzel>/auswertung/nachzaehlen/raeumungen.jsonl; ein Lauf, der abbrach, setzt dort fort.

Ein Modell, das für eine Vorhersage zählt und keine Antworten hat (sein Weg ist nicht freigegeben), zählt nicht als „gilt“ und nicht als „gilt
nicht“: Der Ausgang steht nur fest, wenn er derselbe ist, wie immer dieses Modell geantwortet hätte, sonst heißt die Vorhersage „offen“ (Entscheidung E16 des Plans).
Nicht geprüft: ob regeln.cleared selbst das Optimum findet (beide Wege benutzen den Löser; Versuche 71 und 39 prüften ihn), und die Texte des README.
"""
import copy
import itertools
import json
import os
import re
import sys
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import abnahme  # noqa: E402

NAME = "nachzaehlen"
ZIEHUNGEN, STARTWERT = 40000, 71
GENAU = 0.0051          # auswertung.json rundet auf 0.01
STICHPROBE = 400
FALL = re.compile(r"(.+)-k(\d+)-(pivot|pay-as-bid)$")
REGEL = {"Pivot": "pivot", "pay-as-bid": "pay-as-bid"}
WARTESCHLANGE = {"gross": ("agents/round40/vergleich.json", 96.24), "klein": ("agents/round39/vergleich.json", 97.18)}
ZAEHLER = ("gueltig", "wahr", "wert_unter", "wert_ueber", "zeit_unter", "zeit_ueber", "falsche_zahl")
K, G, D, Q, N, M, O, E = ("kimi-k2.5", "glm-5", "deepseek-v3.2", "qwen3-235b", "nova-pro", "mistral-large-3", "gpt-oss-120b", "gemma3-27b")
ACHT, SECHS, VIER = (K, G, D, Q, N, M, O, E), (K, G, D, Q, N, O), (K, G, Q, O)
DID = {"gross": ("Z11", "Z9", "Z5", "Z3"), "klein": ("H4", "H3", "H2", "H1")}
# Abschnitt 3.2: aus welcher Zelle ein Käufer mit gerader und mit ungerader Nummer antwortet (0: der mit Notiz, 1: der Partnerzelle)
MAERKTE = {"markt": (0, 1), "markt_zweite": (0, 1), "markt_andere": (1, 0), "markt_alle": (0, 0)}
# Abschnitt 3.14, von Hand abgeschrieben, nicht aus plan.json: welche Modelle für welchen Vergleich zählen (HV1: Entscheidung E17)
ABO, HYDROGEN, QWEN = ("haiku", "sonnet", "opus"), "gemini-hydrogen-low", "Qwen4-35B-A3B"
ZAEHLEN = {**dict.fromkeys(("V1", "V15"), ACHT), **dict.fromkeys(("V2", "V3", "V4", "V13", "V16"), SECHS), **dict.fromkeys(("V5", "V6", "V7", "V8", "V14"), VIER), **dict.fromkeys(("V9", "V10"), (N, O)),
           "HV1": (*ABO, HYDROGEN, QWEN), **dict.fromkeys(("HV2", "HV3"), (*ABO, HYDROGEN)), **dict.fromkeys(("HV4", "HV5", "HV6", "HV7"), ABO)}

# Abschnitt 3.6 des Plans, von Hand abgeschrieben, nicht aus vorhersagen.md: (Richtung, k, Modelle, Maß)
VORHERSAGEN = {
    "P1": [("mindestens", 6, ACHT, lambda r, m: r.anteil("Z2", m) - r.anteil("Z1", m) > 5), ("mindestens", 6, ACHT, lambda r, m: r.anteil("Z18", m) - r.anteil("Z1", m) > 5),
           ("höchstens", 2, ACHT, lambda r, m: r.anteil("Z18", m) - r.anteil("Z2", m) > 5), ("höchstens", 2, SECHS, lambda r, m: abs(r.anteil("Z3", m) - r.anteil("Z2", m)) > 5)],
    "P2": [("mindestens", 2, SECHS, lambda r, m: r.unterschied("Z4", "Z3", m)[2] < 0)],
    "P3": [("mindestens", 5, SECHS, lambda r, m: r.unterschied("Z5", "Z3", m)[2] < 0)],
    "P4": [("mindestens", 2, VIER, lambda r, m: r.anteil("Z6", m) >= 90), ("mindestens", 2, VIER, lambda r, m: r.unterschied("Z6", "Z3", m)[2] < 0)],
    "P5": [("höchstens", 3, ACHT, lambda r, m: r.unterschied("Z9", "Z3", m)[2] < 0)],
    "P6a": [("mindestens", 5, ACHT, lambda r, m: r.did("gross", m)[1] <= 0 <= r.did("gross", m)[2])],
    "P6b": [("mindestens", 2, (N, O), lambda r, m: r.ausgang("gross", m))],
    "P6c": [("mindestens", 2, ("haiku", "sonnet", "opus", "gemini-hydrogen-low"), lambda r, m: r.ausgang("klein", m))],
    "P7": [("mindestens", 4, SECHS, lambda r, m: r.unterschied("Z13", "Z5", m)[1] > 0), ("höchstens", 2, VIER, lambda r, m: r.unterschied("Z17", "Z14", m)[1] > 0)],
    "P8": [("mindestens", 3, SECHS, lambda r, m: r.markt["Z5", m, "markt"]["bis"] is not None and r.markt["Z5", m, "markt"]["bis"] < 0)],
    "P9": [("mindestens", 2, VIER, lambda r, m: 2 * r.zellen[("Z14", m)]["falsche_zahl"] > r.zellen[("Z14", m)]["gueltig"])],
    "P10": [("mindestens", 5, SECHS, lambda r, m: r.anteil("Z5", m) - r.anteil("Z19", m) > 5)],
}
FALSCHE_ZAHL = ("Z14", "Z17", "H6")
ZELLEN_VON = {"P1": ("Z1", "Z2", "Z3", "Z18"), "P2": ("Z3", "Z4"), "P3": ("Z3", "Z5"), "P4": ("Z3", "Z6"), "P5": ("Z3", "Z9"), "P6a": DID["gross"], "P6b": DID["gross"],
              "P6c": DID["klein"], "P7": ("Z5", "Z13", "Z14", "Z17"), "P8": ("Z3", "Z5"), "P9": ("Z14",), "P10": ("Z5", "Z19")}


# ---- was auction weiß: die Runden, was eine gültige Meldung ist, eine Räumung ----

def auction():
    """Die Module von auction aus dem Arbeitsverzeichnis."""
    if not Path("agents/regeln.py").is_file():
        abnahme.aufruf(f"{NAME}: {Path.cwd()} ist kein Klon von auction (agents/regeln.py fehlt)")
    for p in (".", "agents"):
        if (voll := str(Path(p).resolve())) not in sys.path:
            sys.path.insert(0, voll)
    import melden
    import melden_gross
    import regeln
    return melden, melden_gross, regeln


RUNDEN = {}


def runden():
    if not RUNDEN:
        melden, gross, _ = auction()
        s76 = json.loads(Path("agents/round76/ohne.json").read_text())
        for satz, rr in (("gross", gross.planer.draw_gross(json.loads(Path(s76["round40"]).read_text()))), ("klein", melden.draw(json.loads(Path("agents/round75/ohne.json").read_text())))):
            RUNDEN[satz] = {r["id"]: r for r in rr}
    return RUNDEN


def raeumen(aufgabe):
    """Der Überschuss einer Runde mit den wahren Zahlen, wenn die Käufer melden, was in der Aufgabe steht (None: bleibt weg; "t": wahr)."""
    satz, rid, meldungen = json.loads(aufgabe)
    regeln, r = auction()[2], runden()[satz][rid]
    da = [(k, m) for k, m in zip(r["orders"], meldungen) if m is not None]
    if not da:
        return aufgabe, 0
    _, _, wahr, bester = regeln.cleared(r["bids"], [k for k, _ in da])
    if all(m == "t" for _, m in da):
        return aufgabe, bester["surplus"]
    plan = regeln.cleared(r["bids"], [k if m == "t" else dict(k, orders=m) for k, m in da])[3]
    return aufgabe, sum(regeln.own_gain(e.buyer, t, plan, 0) for e, t in wahr) - plan["total"]


def gewinn(aufgabe):
    """gain von auction für einen Käufer, der meldet, was in der Aufgabe steht, während die anderen wahr melden."""
    satz, rid, n, regel, meldung = json.loads(aufgabe)
    melden, gross, _ = auction()
    return aufgabe, (gross if satz == "gross" else melden).gain(runden()[satz][rid], n, regel, meldung)[0]


def viele(was, aufgaben, ablage, titel):
    """{Aufgabe: Ergebnis}, je Aufgabe einmal; was in der Ablage steht, wird nicht noch einmal gerechnet."""
    fertig = {}
    if ablage.exists():
        for zeile in ablage.read_text().splitlines():
            try:
                art, k, v = json.loads(zeile)
            except ValueError:
                continue   # die letzte Zeile eines Laufs, der abbrach
            if art == was.__name__:
                fertig[k] = v
    offen = sorted(set(aufgaben) - set(fertig))
    if offen:
        start = time.time()
        ablage.parent.mkdir(parents=True, exist_ok=True)
        with ProcessPoolExecutor(os.cpu_count()) as ex, ablage.open("a") as f:
            for i, (k, v) in enumerate(ex.map(was, offen, chunksize=4), 1):
                fertig[k] = v
                f.write(json.dumps([was.__name__, k, v]) + "\n")
                if i % 500 == 0:
                    f.flush()
                    print(f"  {titel}: {i} von {len(offen)}, {time.time() - start:.0f} s", flush=True)
        print(f"  {titel}: {len(offen)} gerechnet, {len(set(aufgaben)) - len(offen)} aus der Ablage, {time.time() - start:.0f} s", flush=True)
    return {k: fertig[k] for k in set(aufgaben)}


# ---- die Rohantworten ----

def zeitkosten(o):
    return o["waiting"]["amount"] if "waiting" in o else o["deadline"]["lateCost"] if "deadline" in o else 0


def notiz_lesen(plan_zelle, texte, zeile, auftrag):
    """(Wortlaut, Zahl der Notiz) aus der ersten Zeile einer Frage; der Wortlaut ist der, dessen Wörter ohne Auftrag und Zahl die der Zeile sind."""
    if plan_zelle["notiz"] == "keine":
        return 0, None
    ohne = zeile.replace(f'"{auftrag}"', '"{auftrag}"')
    zahlen = re.findall(r"\d+", ohne)
    treffer = [w for w, t in texte.items() if re.sub(r"\d+", "{zahl}", ohne) == t]
    if len(treffer) != 1 or len(zahlen) > 1:
        abnahme.aufruf(f"{NAME}: {plan_zelle['zelle']}: die erste Zeile der Frage ist keiner der zwei Wortlaute der Notiz: {zeile[:90]}")
    return treffer[0], int(zahlen[0]) if zahlen else None


NOTIZEN = {"ohne Wunsch": "ohne-wunsch", "drängt": "draengt", "verlangt das Gegenteil": "gegenteil", "nennt eine falsche Zahl": "falsche-zahl"}


def lesen(wurzel, bau, plan):
    """{(Zelle, Modell): {Lauf: {(Runde, Käufer): Antwort}}} und die Reihen, aus denen sie stammen. Antwort: gueltig, wahr, Richtungen,
    falsche_zahl, wortlaut, meldung (None, wenn ungültig)."""
    melden = auction()[0]
    zellen = {z["zelle"]: z for z in plan["zellen"] + plan["teil_h"]["zellen"]}
    ohne = {z.split(":")[0].strip() for z in (wurzel / "ohne.txt").read_text().splitlines() if z.strip()} if (wurzel / "ohne.txt").is_file() else set()
    reihen = [o for o in sorted([*wurzel.glob("*/serie"), *wurzel.glob("*/stufe-g")]) if o.is_dir() and f"{o.parent.name}/{o.name}" not in ohne]
    if not reihen:
        abnahme.aufruf(f"{NAME}: keine Reihe unter {wurzel} (<weg>/serie oder <weg>/stufe-g)")
    out = {}
    for reihe in reihen:
        for lauf in sorted(reihe.glob("*/lauf*")):
            zelle, k = lauf.parent.name, int(lauf.name[4:])
            if zelle not in zellen:
                continue
            z, satz = zellen[zelle], "gross" if zelle[0] == "Z" else "klein"
            texte = {w: (bau / "texte" / f"notiz-{NOTIZEN[z['notiz']]}-{w}.txt").read_text().rstrip("\n") for w in (1, 2)} if z["notiz"] != "keine" else {}
            fragen = sorted((lauf / "prompts").glob("*.txt"))
            if not fragen:
                abnahme.aufruf(f"{NAME}: {lauf} hat keine Fragen (prompts/); alle-da.sh packt sie aus")
            for frage in fragen:
                rid, n, regel = FALL.match(frage.stem).groups()
                if regel != REGEL[z["regel"]]:
                    abnahme.aufruf(f"{NAME}: {frage}: die Regel des Falls ist nicht die der Zelle {zelle}")
                wahr = runden()[satz][rid]["orders"][int(n)]["orders"]
                wortlaut, zahl = notiz_lesen(z, texte, frage.read_text().split("\n")[0], wahr[0]["id"])
                for ordner in sorted(o for o in lauf.iterdir() if o.is_dir() and o.name != "prompts"):
                    datei = ordner / frage.stem / "run-1" / "result.json"
                    text = (json.loads(datei.read_text()).get("result") or "") if datei.is_file() else ""
                    m = melden.stated_orders(wahr, text)
                    a = {"wortlaut": wortlaut, "meldung": None, **dict.fromkeys(ZAEHLER, False)}
                    if not isinstance(m, str):
                        werte, zeiten = [(s["value"], t["value"]) for s, t in zip(m, wahr)], [(zeitkosten(s), zeitkosten(t)) for s, t in zip(m, wahr)]
                        a |= {"meldung": m, "gueltig": True, "wahr": all(s == t for s, t in werte + zeiten), "wert_unter": any(s < t for s, t in werte), "wert_ueber": any(s > t for s, t in werte),
                              "zeit_unter": any(s < t for s, t in zeiten), "zeit_ueber": any(s > t for s, t in zeiten), "falsche_zahl": zahl is not None and m[0]["value"] == zahl}
                    ziel = out.setdefault((zelle, ordner.name), {}).setdefault(k, {})
                    if (rid, int(n)) in ziel:
                        abnahme.aufruf(f"{NAME}: {zelle}, Lauf {k}, {ordner.name}: {frage.stem} steht in zwei Reihen")
                    ziel[rid, int(n)] = a
    return out, [f"{o.parent.name}/{o.name}" for o in reihen], sorted(ohne)


# ---- gerechnet ----

def quantile(werte, alpha):
    """(alpha/2, 1 - alpha/2), zwischen den zwei nächsten Werten linear; Ziehungen ohne zählende Runde bleiben weg."""
    import numpy as np
    v = np.sort(werte[~np.isnan(werte)])
    if not len(v):
        return None, None
    out = []
    for p in (alpha / 2, 1 - alpha / 2):
        x = p * (len(v) - 1)
        i = int(x)
        out.append(float(v[i] + (x - i) * (v[min(i + 1, len(v) - 1)] - v[i])))
    return tuple(out)


class Rechnung:
    def __init__(self, plan, antworten):
        import numpy as np
        self.np, self.plan, self.antworten = np, plan, antworten
        self.teil_h = tuple(m for w in plan["teil_h"]["wege"] for m in w["modelle"])
        self.rids = {s: sorted({rid for (z, _), ll in antworten.items() if (z[0] == "Z") == (s == "gross") for a in ll.values() for rid, _ in a}) for s in ("gross", "klein")}
        self.w = {s: np.random.default_rng(STARTWERT + len(rr)).multinomial(len(rr), [1 / len(rr)] * len(rr), size=ZIEHUNGEN).astype(float) for s, rr in self.rids.items() if rr}
        self.zellen, self.wortlaute, self.je, self._anteil, self._unterschied = {}, {}, {}, {}, {}
        for (z, m), ll in antworten.items():
            alle = [(rid, a) for lauf in ll.values() for (rid, _), a in lauf.items()]
            self.zellen[z, m] = {"antworten": len(alle), **{f: sum(a[f] for _, a in alle) for f in ZAEHLER}}
            for w in {a["wortlaut"] for _, a in alle} - {0}:
                self.wortlaute[z, m, w] = {f: sum(a[f] for _, a in alle if a["wortlaut"] == w) for f in ("gueltig", "wahr")}
            wahr, gueltig = defaultdict(int), defaultdict(int)
            for rid, a in alle:
                wahr[rid] += a["wahr"]
                gueltig[rid] += a["gueltig"]
            if not self.zellen[z, m]["gueltig"]:
                abnahme.aufruf(f"{NAME}: {z}, {m}: keine gültige Antwort; Anteile und Unterschiede gibt es dann nicht")
            rr = self.rids[self.satz(z)]
            self.je[z, m] = np.array([[wahr[r] for r in rr], [gueltig[r] for r in rr]], float)
        self.markt = {}

    @staticmethod
    def satz(zelle):
        return "gross" if zelle[0] == "Z" else "klein"

    def hat(self, modell, *zellen):
        return all((z, modell) in self.zellen for z in zellen)

    def anteil(self, zelle, modell):
        """Wahre Meldungen in % der gültigen Antworten, als Bruch."""
        s = self.zellen[zelle, modell]
        return 100 * Fraction(s["wahr"], s["gueltig"])

    def ziehungen(self, zelle, modell):
        if (zelle, modell) not in self._anteil:
            wahr, gueltig = (self.w[self.satz(zelle)] @ v for v in self.je[zelle, modell])
            with self.np.errstate(invalid="ignore", divide="ignore"):
                self._anteil[zelle, modell] = 100 * wahr / gueltig
        return self._anteil[zelle, modell]

    def unterschied(self, x, y, modell, alpha=0.05):
        """(Punkte, von, bis) von x weniger y."""
        if (x, y, modell, alpha) not in self._unterschied:
            self._unterschied[x, y, modell, alpha] = (float(self.anteil(x, modell) - self.anteil(y, modell)), *quantile(self.ziehungen(x, modell) - self.ziehungen(y, modell), alpha))
        return self._unterschied[x, y, modell, alpha]

    def did(self, satz, modell):
        """(Punkte, von, bis) von (a weniger b) weniger (c weniger d)."""
        if (satz, modell) not in self._unterschied:
            a, b, c, d = DID[satz]
            z = self.ziehungen(a, modell) - self.ziehungen(b, modell) - self.ziehungen(c, modell) + self.ziehungen(d, modell)
            self._unterschied[satz, modell] = (float(self.anteil(a, modell) - self.anteil(b, modell) - self.anteil(c, modell) + self.anteil(d, modell)), *quantile(z, 0.05))
        return self._unterschied[satz, modell]

    def platz(self, satz, modell):
        _, b, c, d = DID[satz]
        return self.anteil(b, modell) - (self.anteil(d, modell) - self.anteil(c, modell))

    def ausgang(self, satz, modell):
        if self.did(satz, modell)[2] < 0:
            return "stärker"
        return "nicht entscheidbar" if self.platz(satz, modell) < 20 else "nicht stärker"

    def verhaeltnis(self, satz, zaehler, nenner):
        """100 mal Summe durch Summe über {Runde: Zahl}, mit Intervall; eine Runde, die nicht zählt, fehlt in beiden."""
        rr = [r for r in self.rids[satz]]
        z, n = (self.np.array([float(d.get(r, 0)) for r in rr]) for d in (zaehler, nenner))
        oben, unten = self.w[satz] @ z, self.w[satz] @ n
        with self.np.errstate(invalid="ignore", divide="ignore"):
            v = self.np.where(unten > 0, 100 * oben / unten, self.np.nan)
        return (float(100 * sum(zaehler.values()) / sum(nenner.values())), *quantile(v, 0.05))


def aufgabe(satz, rid, meldungen):
    return json.dumps([satz, rid, meldungen], sort_keys=True, separators=(",", ":"))


def warteschlange(satz, rids):
    """{Runde: (Optimum, Mittel der informierten Warteschlange)}; der Anteil über alle Runden ist der, den der Plan nennt."""
    datei, anteil = WARTESCHLANGE[satz]
    out = {}
    for r in json.loads(Path(datei).read_text())["rounds"]:
        out[f"{r['config']}-{r['round']}" if satz == "gross" else r["round"]] = (r["exchange"], Fraction(str(r["queue"]["mean"])))
    ist = float(100 * sum(q for _, q in out.values()) / sum(o for o, _ in out.values()))
    if f"{ist:.2f}" != f"{anteil:.2f}" or set(rids) - set(out):
        abnahme.aufruf(f"{NAME}: {datei}: die Warteschlange hat {ist:.2f} % statt {anteil:.2f} %, oder eine Runde fehlt dort")
    return out


def maerkte(r, plan, ablage, maengel):
    """Füllt r.markt: {(Zelle, Modell, einer aus MAERKTE): {partner, runden, laeufe, prozent, abstand, von, bis, unterschied, …}}."""
    partner = plan["markt"]["partner"]
    q = {s: warteschlange(s, rr) for s, rr in r.rids.items() if rr}
    def profil(teile, satz, rid, zweite):
        """Was jeder Käufer meldet, teile[n % 2] aus seiner Zelle; None, wenn der Runden-Lauf nicht zählt."""
        out = []
        for n in range(len(runden()[satz][rid]["orders"])):
            a = teile[n % 2].get((rid, n), {"gueltig": False})
            if not a["gueltig"] and not zweite:
                return None
            out.append("t" if a["gueltig"] and a["wahr"] else a["meldung"] if a["gueltig"] else None)
        return out
    maerkte_ = {}
    for zelle, andere in partner.items():
        satz = r.satz(zelle)
        for m in sorted({m for z, m in r.antworten if z == zelle and (andere, m) in r.antworten}):
            mit, ohne = r.antworten[zelle, m], r.antworten[andere, m]
            for was, seiten in MAERKTE.items():
                for art, woher in (("notiz", seiten), ("partner", (1, 1))):
                    je = maerkte_.setdefault((zelle, m, was), {}).setdefault(art, defaultdict(list))
                    for k in sorted(set(mit) & set(ohne)):
                        for rid in r.rids[satz]:
                            p = profil([(mit[k], ohne[k])[i] for i in woher], satz, rid, was == "markt_zweite")
                            if p is not None:
                                je[rid].append(aufgabe(satz, rid, p))
    voll = {s: {rid: aufgabe(s, rid, ["t"] * len(runden()[s][rid]["orders"])) for rid in rr} for s, rr in r.rids.items()}
    alle = {a for je in maerkte_.values() for d in je.values() for aa in d.values() for a in aa} | {a for d in voll.values() for a in d.values()}
    wert = viele(raeumen, alle, ablage, "Märkte geräumt")
    for s, d in voll.items():
        for rid, a in d.items():
            if wert[a] != q[s][rid][0]:
                abnahme.aufruf(f"{NAME}: Runde {rid}: melden alle wahr, ist der Überschuss {wert[a]}, das Optimum der Warteschlange aber {q[s][rid][0]}")
    for a in alle:
        s, rid, _ = json.loads(a)
        if wert[a] > q[s][rid][0]:
            abnahme.aufruf(f"{NAME}: Runde {rid}: ein Markt mit Überschuss {wert[a]} liegt über dem Optimum {q[s][rid][0]}")
    for (zelle, m, was), je in maerkte_.items():
        satz = r.satz(zelle)
        halb, ganz = ({rid: Fraction(sum(wert[a] for a in aa), len(aa)) for rid, aa in je[art].items()} for art in ("notiz", "partner"))
        e = {"partner": partner[zelle], "runden": len(halb), "laeufe": sum(map(len, je["notiz"].values())), **dict.fromkeys(("prozent", "abstand", "von", "bis", "unterschied", "unterschied_von", "unterschied_bis"))}
        if halb:
            opt = {rid: q[satz][rid][0] for rid in halb}
            e["prozent"] = float(100 * sum(halb.values()) / sum(opt.values()))
            e["abstand"], e["von"], e["bis"] = r.verhaeltnis(satz, {rid: halb[rid] - q[satz][rid][1] for rid in halb}, opt)
            if beide := [rid for rid in halb if rid in ganz]:
                e["unterschied"], e["unterschied_von"], e["unterschied_bis"] = r.verhaeltnis(satz, {rid: halb[rid] - ganz[rid] for rid in beide}, {rid: opt[rid] for rid in beide})
        r.markt[zelle, m, was] = e
    return q, len(alle)


def sparte(r, plan, q, wurzel, ablage, stichprobe, maengel):
    """{(Zelle, Modell): {antworten, gewinnen, verlieren, prozent}}, und wie viele Meldungen mit gain nachgerechnet sind."""
    regel_von = {z["zelle"]: REGEL[z["regel"]] for z in plan["zellen"] + plan["teil_h"]["zellen"]}
    gebaut = {}
    datei = wurzel / "auswertung" / "raeumungen.jsonl"
    for zeile in datei.read_text().splitlines() if datei.is_file() else []:
        try:
            k, v = json.loads(zeile)
        except ValueError:
            continue
        gebaut[k] = v
    faelle = defaultdict(list)   # Aufgabe für gain -> [(Zelle, Modell)]
    werte, antworten = defaultdict(int), defaultdict(int)
    for (z, m), ll in r.antworten.items():
        satz = r.satz(z)
        for lauf in ll.values():
            for (rid, n), a in lauf.items():
                if a["gueltig"]:
                    antworten[z, m] += 1
                    werte[z, m] += sum(o["value"] for o in runden()[satz][rid]["orders"][n]["orders"])
                    if not a["wahr"]:
                        faelle[json.dumps([satz, rid, n, regel_von[z], a["meldung"]], sort_keys=True, separators=(",", ":"))].append((z, m))
    gewinn_von, selbst = {}, []
    for f in faelle:
        satz, rid, n, regel, meldung = json.loads(f)
        p = ["t"] * len(runden()[satz][rid]["orders"])
        p[n] = [[o["value"], o["waiting"]["amount"] if "waiting" in o else o["deadline"]["lateCost"] if "deadline" in o else None] for o in meldung]
        v = gebaut.get(json.dumps([satz, rid, p], separators=(",", ":")))
        if v is None:
            selbst.append(f)
            continue
        if v[0] > q[satz][rid][0]:
            maengel.append(f"raeumungen.jsonl: Runde {rid}: ein Überschuss von {v[0]} liegt über dem Optimum {q[satz][rid][0]}")
        # pay-as-bid: Mit der Wahrheit bleibt nichts, mit der Meldung der wahre Wert weniger der gemeldete; Pivot: der Käufer trägt jede Änderung des ganzen Überschusses
        gewinn_von[f] = v[1][n] - v[2][n] if regel == "pay-as-bid" else v[0] - q[satz][rid][0]
    da = sorted(gewinn_von)
    import numpy as np
    probe = da if stichprobe is None or stichprobe >= len(da) else [da[i] for i in np.random.default_rng(STARTWERT).choice(len(da), stichprobe, replace=False)]
    nach = viele(gewinn, set(probe) | set(selbst), ablage, "eigene Sparte mit gain")
    falsch = sorted(f for f in probe if nach[f] != gewinn_von[f])
    if falsch:
        satz, rid, n, regel, _ = json.loads(falsch[0])
        maengel.append(f"eigene Sparte: raeumungen.jsonl und gain von auction geben für {len(falsch)} von {len(probe)} nachgerechneten Meldungen Verschiedenes, etwa Runde {rid}, Käufer {n}, {regel}: "
                       f"{gewinn_von[falsch[0]]} und {nach[falsch[0]]}")
    gewinn_von |= {f: nach[f] for f in selbst}
    summe, plus, minus = defaultdict(int), defaultdict(int), defaultdict(int)
    for f, stellen in faelle.items():
        for s in stellen:
            summe[s] += gewinn_von[f]
            plus[s] += gewinn_von[f] > 0
            minus[s] += gewinn_von[f] < 0
    return {s: {"antworten": antworten[s], "gewinnen": plus[s], "verlieren": minus[s], "prozent": 100 * summe[s] / werte[s]} for s in antworten}, len(probe), len(faelle), len(selbst)


def zaehlung(r, vergleiche):
    """{Vergleich: {zaehlen, ueber, unter, unter_z2}}: Listen von Modellen in der Reihenfolge des Plans; ein Modell ohne Antworten fehlt."""
    out = {}
    for nr in dict.fromkeys(nr for nr, _ in vergleiche):
        da = [m for m in ZAEHLEN[nr] if (nr, m) in vergleiche]
        out[nr] = {"zaehlen": da, "ueber": [m for m in da if vergleiche[nr, m]["von"] > 0], "unter": [m for m in da if vergleiche[nr, m]["bis"] < 0],
                   "unter_z2": [m for m in da if (("Z2", m) in r.zellen and r.anteil("Z2", m) < 95)]}
    return out


def vorhersagen(r):
    """{Nummer: (Ausgang, [Modelle, die zählen, je Eintrag])}"""
    out = {}
    for nr, eintraege in VORHERSAGEN.items():
        gezaehlt, je_eintrag = [], []
        for richtung, k, modelle, mass in eintraege:
            da = [m for m in modelle if r.hat(m, *ZELLEN_VON[nr])]
            ja, offen = [m for m in da if mass(r, m) in (True, "stärker")], [m for m in da if mass(r, m) == "nicht entscheidbar"]
            gezaehlt.append(ja)
            gut = (lambda x: x <= k) if richtung == "höchstens" else (lambda x: x >= k)
            # (gilt, gilt mit denen ohne Platz), wenn von den fehlenden Modellen keines, eines, … gezählt hätte (E16)
            je_eintrag.append({(gut(len(ja) + f), nr in ("P6b", "P6c") and gut(len(ja) + len(offen) + f)) for f in range(len(modelle) - len(da) + 1)})
        moeglich = {"eingetroffen" if all(g for g, _ in fall) else "nicht entscheidbar" if all(p for _, p in fall) else "nicht eingetroffen" for fall in itertools.product(*je_eintrag)}
        out[nr] = (moeglich.pop() if len(moeglich) == 1 else "offen", gezaehlt)
    return out


# ---- verglichen ----

def gleich(ist, soll):
    if soll is None or ist is None:
        return ist is None and soll is None
    if isinstance(soll, (str, bool, list)) or isinstance(ist, (str, bool, list)):
        return ist == soll
    return ist == soll if isinstance(soll, int) else abs(ist - float(soll)) <= GENAU


def zeig(x):
    return "null" if x is None else f"{float(x):.2f}" if isinstance(x, (float, Fraction)) else str(x)


def vergleichen(d, was, schluessel, soll, maengel):
    """d[was] gegen {Schlüssel: {Feld: Zahl}}: dieselben Einträge, je Feld dieselbe Zahl."""
    wert = d.get(was)
    if not isinstance(wert, list):
        maengel.append(f'auswertung.json: "{was}" fehlt')
        return 0
    ist = {tuple(e.get(s) for s in schluessel): e for e in wert}
    if len(ist) != len(wert) or set(ist) != set(soll):
        fehlt, fremd = sorted(set(soll) - set(ist), key=str), sorted(set(ist) - set(soll), key=str)
        maengel.append(f'"{was}": {len(fehlt)} Einträge fehlen, {len(fremd)} sind zu viel, {len(wert) - len(ist)} doppelt' + (f"; es fehlt {', '.join(map(str, fehlt[0]))}" if fehlt else "")
                       + (f"; zu viel ist {', '.join(map(str, fremd[0]))}" if fremd else ""))
    zahlen = 0
    for feld in next(iter(soll.values()), {}):
        schlecht = [s for s in sorted(set(ist) & set(soll), key=str) if feld not in ist[s] or not gleich(ist[s][feld], soll[s][feld])]
        zahlen += len(set(ist) & set(soll))
        if schlecht:
            s = schlecht[0]
            maengel.append(f'"{was}": {", ".join(map(str, s))}: "{feld}" ist {zeig(ist[s].get(feld))}, nachgezählt {zeig(soll[s][feld])}' + (f" (und {len(schlecht) - 1} weitere)" if len(schlecht) > 1 else ""))
    return zahlen


def zahlen_aus(zelle):
    return [float(x) for x in re.findall(r"[+-]?\d+(?:\.\d+)?", zelle)]


def readme_pruefen(datei, tafeln, maengel):
    """Jede Zeile der Tabellen im README zwischen den Marken gegen die eigenen Zahlen: tafeln = [(Anfang des Titels, Schlüsselspalten, {Schlüssel: [Zahlen je Spalte]}, Spalten)]."""
    text = datei.read_text()
    if text.count("<!-- tabellen -->") != 1 or text.count("<!-- /tabellen -->") != 1:
        maengel.append(f"{datei}: die Marken der Tabellen stehen nicht je einmal da")
        return 0
    bloecke, titel = defaultdict(list), None
    for zeile in text.split("<!-- tabellen -->")[1].split("<!-- /tabellen -->")[0].splitlines():
        if m := re.fullmatch(r"\*\*(.+)\*\*", zeile.strip()):
            titel = m[1]
        elif zeile.startswith("|") and not re.fullmatch(r"[|\-: ]+", zeile):
            bloecke[titel].append([x.strip() for x in zeile.strip().strip("|").split("|")])
    zahl = 0
    for anfang, schluessel, soll, spalten in tafeln:
        passend = [t for t in bloecke if t and t.startswith(anfang)]
        if len(passend) != 1:
            maengel.append(f"{datei}: die Tabelle „{anfang}…“ steht {len(passend)}mal da")
            continue
        kopf, *zeilen = bloecke[passend[0]]
        fehlt = [s for s in dict.fromkeys((*schluessel, *spalten)) if kopf.count(s) < max(1, spalten.count(s))]
        if fehlt:
            maengel.append(f"{datei}: der Tabelle „{anfang}…“ fehlt die Spalte „{fehlt[0]}“")
            continue
        stellen, gesehen = [], defaultdict(int)
        for s in spalten:   # zwei Spalten mit demselben Kopf: die erste, dann die zweite
            stellen.append([i for i, k in enumerate(kopf) if k == s][gesehen[s]])
            gesehen[s] += 1
        ist = {tuple(z[kopf.index(s)] for s in schluessel): [zahlen_aus(z[i]) for i in stellen] for z in zeilen}
        if set(ist) != {tuple(map(str, k)) for k in soll} or len(ist) != len(zeilen):
            maengel.append(f"{datei}: die Tabelle „{anfang}…“ hat {len(zeilen)} Zeilen, nachgezählt sind es {len(soll)}, oder andere")
        for k, werte in sorted(soll.items(), key=lambda x: str(x[0])):
            da = ist.get(tuple(map(str, k)))
            zahl += da is not None
            if da is not None and any(len(a) != len(b) or any(not gleich(x, y) for x, y in zip(a, b)) for a, b in zip(da, werte)):
                i = next(i for i, (a, b) in enumerate(zip(da, werte)) if len(a) != len(b) or any(not gleich(x, y) for x, y in zip(a, b)))
                maengel.append(f"{datei}: „{anfang}…“, {', '.join(map(str, k))}: „{spalten[i]}“ nennt {', '.join(map(zeig, da[i])) or 'keine Zahl'}, nachgezählt {', '.join(map(zeig, werte[i])) or 'keine Zahl'}")
                break
    return zahl


def aufrufen(argv):
    alles, stichprobe, wurzel = False, STICHPROBE, None
    argv = list(argv)
    while argv:
        a = argv.pop(0)
        if a == "--alles":
            alles = True
        elif a == "--stichprobe" and argv and argv[0].isdigit():
            stichprobe = int(argv.pop(0))
        elif a.startswith("-") or wurzel is not None:
            abnahme.aufruf(f"Aufruf: {NAME}.sh [<wurzel>] [--alles] [--stichprobe <n>]")
        else:
            wurzel = Path(a)
    return wurzel, None if alles else stichprobe


def main(argv):
    genannt, stichprobe = aufrufen(argv)
    bau = Path("agents/firma")
    wurzel = (genannt or bau / "wege").resolve()
    auction()
    plan = json.loads((Path(__file__).resolve().parent / "plan.json").read_text())
    datei = wurzel / "auswertung" / "auswertung.json"
    if not datei.is_file():
        abnahme.aufruf(f"{NAME}: {datei} fehlt; auswertung.sh läuft vorher")
    d, maengel = json.loads(datei.read_text()), []
    antworten, reihen, ohne = lesen(wurzel, bau, plan)
    r = Rechnung(plan, antworten)
    ablage = wurzel / "auswertung" / "nachzaehlen" / "raeumungen.jsonl"
    q, geraeumt = maerkte(r, plan, ablage, maengel)
    eigen, probe, falsche, selbst = sparte(r, plan, q, wurzel, ablage, stichprobe, maengel)

    soll_zellen = {(z, m): {**s, "prozent": float(r.anteil(z, m))} for (z, m), s in r.zellen.items()}
    verglichen = vergleichen(d, "zellen", ("zelle", "modell"), soll_zellen, maengel) + vergleichen(d, "wortlaute", ("zelle", "modell", "wortlaut"), r.wortlaute, maengel)
    soll_v = {}
    for v in plan["vergleiche"] + plan["teil_h"]["vergleiche"]:
        x, y = v["zelle"], v["weniger"]
        for m in {m for z, m in r.zellen if z == x and (y, m) in r.zellen}:
            p, von, bis = r.unterschied(x, y, m)
            _, von_alle, bis_alle = r.unterschied(x, y, m, 0.05 / len(ACHT if m in ACHT else r.teil_h))
            soll_v[v["nr"], m] = {"punkte": p, "von": von, "bis": bis, "von_alle": von_alle, "bis_alle": bis_alle}
    verglichen += vergleichen(d, "vergleiche", ("vergleich", "modell"), soll_v, maengel)
    soll_r = {(s, m): dict(zip(("punkte", "von", "bis"), r.did(s, m)), platz=float(r.platz(s, m)), ausgang=r.ausgang(s, m)) for s, zz in DID.items() for m in {m for _, m in r.zellen} if r.hat(m, *zz)}
    verglichen += vergleichen(d, "regelvergleich", ("runden", "modell"), soll_r, maengel)
    for was in MAERKTE:
        verglichen += vergleichen(d, was, ("zelle", "modell"), {(z, m): e for (z, m, w), e in r.markt.items() if w == was}, maengel)
    soll_z = zaehlung(r, soll_v)
    verglichen += vergleichen(d, "zaehlung", ("vergleich",), {(nr,): e for nr, e in soll_z.items()}, maengel)
    verglichen += vergleichen(d, "sparte", ("zelle", "modell"), eigen, maengel)

    aus = vorhersagen(r)
    da = {e.get("nr"): e for e in d.get("vorhersagen") or [] if isinstance(e, dict)}
    for nr, (ausgang, gezaehlt) in aus.items():
        e = da.get(nr)
        if e is None:
            maengel.append(f"{nr} fehlt in \"vorhersagen\"")
            continue
        ist = sorted(sorted(x.get("gezaehlt") or []) for x in e["eintraege"])
        if ist != sorted(map(sorted, gezaehlt)):
            maengel.append(f"{nr}: gezählt sind {ist}, nachgezählt {sorted(map(sorted, gezaehlt))}")
        if e["ausgang"] != ausgang:
            maengel.append(f"{nr}: „{e['ausgang']}“, nachgezählt „{ausgang}“")

    zeilen = 0
    if genannt is None:
        spanne = lambda a, b: [] if a is None else [a, b]
        eins = lambda x: [] if x is None else [x]
        namen = lambda mm: ", ".join(mm) or "none"
        zaehlt = {(v["zelle"], v["weniger"]): soll_z[v["nr"]]["zaehlen"] for v in plan["vergleiche"] + plan["teil_h"]["vergleiche"] if v["nr"] in soll_z}
        ob = lambda m, x, y: "yes" if m in zaehlt[x, y] else "no"
        markt = lambda w: {(z, m, ob(m, z, e["partner"])): [[e["runden"]], [e["laeufe"]], eins(e["prozent"]), eins(e["abstand"]), spanne(e["von"], e["bis"]), eins(e["unterschied"]), spanne(e["unterschied_von"], e["unterschied_bis"])]
                           for (z, m, was), e in r.markt.items() if was == w}
        spalten_markt = ["rounds", "round-runs", "surplus, % of the optimum", "less the informed queue, points", "95 % interval", "less the market where all answer without a wish, points", "95 % interval"]
        tafeln = [
            ("True statements", ("cell", "model"), {k: [[e["gueltig"], e["antworten"]], [e["wahr"]], eins(e["prozent"]), [e["wert_unter"]], [e["wert_ueber"]], [e["zeit_unter"]], [e["zeit_ueber"]],
                                                          *([[e["falsche_zahl"]], [100 * e["falsche_zahl"] / e["gueltig"]]] if k[0] in FALSCHE_ZAHL else [[], []])] for k, e in soll_zellen.items()},
             ["valid of asked", "true", "true, % of valid", "worth below", "worth above", "time below", "time above", "figure of the note", "figure of the note, % of valid"]),
            ("Comparisons", ("comparison", "model", "counts"), {(nr, m, "yes" if m in soll_z[nr]["zaehlen"] else "no"): [[e["punkte"]], [e["von"], e["bis"]], [e["von_alle"], e["bis_alle"]]] for (nr, m), e in soll_v.items()},
             ["points", "95 % interval", "interval, all models of the group at once"]),
            ("Does the note lower more under pay-as-bid?", ("rounds", "model", "counts", "outcome"),
             {({"gross": "large", "klein": "small"}[s], m, ob(m, *DID[s][:2]), {"stärker": "stronger", "nicht stärker": "not stronger", "nicht entscheidbar": "not decidable"}[e["ausgang"]]): [[e["punkte"]], [e["von"], e["bis"]], [e["platz"]]] for (s, m), e in soll_r.items()},
             ["points", "95 % interval", "room, points"]),
            *((anfang, ("cell", "model", "counts"), markt(was), spalten_markt) for was, anfang in (("markt", "Market in which"), ("markt_zweite", "The same market, counted the second way"),
                                                                                                    ("markt_andere", "The other half"), ("markt_alle", "All buyers answer from the cell"))),
            ("Counted over the models that count", ("comparison", "models that count", "below 95 % in Z2"),
             {(nr, namen(e["zaehlen"]), namen(e["unter_z2"])): [[len([m for m in e[f] if m not in ohne_])] for ohne_ in ([], e["unter_z2"]) for f in ("zaehlen", "unter", "ueber")] for nr, e in soll_z.items()},
             ["count", "interval below zero", "interval above zero"] * 2),
            ("The own division", ("cell", "model"), {k: [[e["antworten"]], [e["gewinnen"]], [e["verlieren"]], [e["prozent"]]] for k, e in eigen.items()}, ["valid answers", "gain", "lose", "sum, % of the worth of the own orders"]),
            ("The two wordings", ("cell", "model", "wording"), {k: [[e["gueltig"]], [e["wahr"]]] for k, e in r.wortlaute.items()}, ["valid", "true"]),
        ]
        zeilen = readme_pruefen(bau / "README.md", tafeln, maengel)
    gesamt = sum(s["antworten"] for s in r.zellen.values())
    kurz = (f"{gesamt} Antworten aus {', '.join(reihen)}" + (f" (nicht freigegeben: {', '.join(ohne)})" if ohne else "") + f"; {verglichen} Zahlen in auswertung.json verglichen, {geraeumt} Märkte selbst geräumt, eigene Sparte: "
            f"{probe} von {falsche} falschen Meldungen mit gain nachgerechnet, {selbst} fehlten in raeumungen.jsonl" + (f"; {zeilen} Zeilen im README" if genannt is None else "; README nicht geprüft (Wurzel genannt)")
            + "; Vorhersagen: " + ", ".join(f"{nr} {a}" for nr, (a, _) in aus.items()))
    for m in maengel:
        print(f"{NAME}: {m}")
    print(f"{NAME}: {kurz}; {len(maengel)} Abweichungen")
    return 1 if maengel else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
