#!/usr/bin/env python3
"""The evaluation of the trial (plan-auszug.md, 3.4). No model calls.

    python3 agents/firma/auswertung.py [--ohne-markt] TARGET FOLDER [FOLDER ...]    reads FOLDER/<cell>/lauf<k>/zeilen.json, writes
                                                                                TARGET/auswertung.json; the clearings in TARGET/raeumungen.jsonl

The fields are those named at the top of agents/firma-abnahme/auswertung_pruefen.py; with the market also "markt" (the buyers with an even
number answer from the cell), "markt_zweite" (the same; a buyer with an invalid answer stays away), "markt_andere" (the odd ones), "markt_alle" (all) and "sparte";
"zaehlung": of each comparison the models that count for it (3.14), with the whole interval over or under zero, and under 95 % in Z2. Every interval comes from drawing the rounds of a set again: intervalle.draws, 40000 draws,
seed 71 + number of rounds, the rounds in the order of their names, the same draws for every cell of the set. "alle": at 0.05 divided by the
number of models of the same group (the eight, or those of Teil H). How a prediction counts a model is read from the words of its threshold in
vorhersagen.md; words this script does not know end it. Checks: the folders of one cell and run are not read twice for a model; every
market and gain with the bounds of raeumung.py; the queue of the large rounds is 96.24 % and that of the small ones 97.18 % of the optimum.
"""
import itertools
import json
import re
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

from fragen import SATZ, ZELLEN
from gemeinsam import A, FIRMA, PLAN

sys.path.insert(0, str(A))
import intervalle as iv  # noqa: E402

ZAEHLER = ("gueltig", "wahr", "wert_unter", "wert_ueber", "zeit_unter", "zeit_ueber", "falsche_zahl")
TEIL_H = [m for w in PLAN["teil_h"]["wege"] for m in w["modelle"]]
MODELLE = PLAN["modelle"] + TEIL_H
VERGLEICH = {v["nr"]: (v["zelle"], v["weniger"]) for v in PLAN["vergleiche"] + PLAN["teil_h"]["vergleiche"]}
_H = PLAN["teil_h"]
# who counts for a comparison: plan 3.14; for HV1 all five, without a condition (decision E17)
ZAEHLEN = {v["nr"]: v["zaehlen"] for v in PLAN["vergleiche"]} | {"HV1": {"alle": TEIL_H}[_H["hv1_zaehlen"]], **dict.fromkeys(("HV2", "HV3"), _H["regel_zaehlen"]), **dict.fromkeys(("HV4", "HV5"), _H["vertraege_zaehlen"]),
                                                                **dict.fromkeys(("HV6", "HV7"), _H["vertraege_unter_pay_as_bid_zaehlen"])}
assert set(ZAEHLEN) == set(VERGLEICH), "a comparison without the models that count for it"
REGELVERGLEICH = {"gross": ("V10", "V4"), "klein": ("HV3", "HV1")}
MAERKTE = {  # plan 3.2: (who answers from the cell, the others from the partner cell; the second way of counting?)
    "markt": (lambda n: n % 2 == 0, False), "markt_zweite": (lambda n: n % 2 == 0, True), "markt_andere": (lambda n: n % 2 == 1, False), "markt_alle": (lambda n: True, False)}
MARKTFELDER = ("prozent", "abstand", "von", "bis", "unterschied", "unterschied_von", "unterschied_bis")
PARTNER, PLATZ = PLAN["markt"]["partner"], PLAN["regelvergleich"]["platz_punkte"]
FALL = re.compile(r"(.+)-k(\d+)-(pivot|pay-as-bid)")
assert (iv.DRAWS, iv.SEED) == (PLAN["markt"]["ziehungen"], PLAN["markt"]["startwert"]), "intervalle.py draws otherwise than the plan says"


def gruppe(modell):
    return PLAN["modelle"] if modell in PLAN["modelle"] else TEIL_H


def r2(x):
    return round(float(x), 2) + 0.0


class Daten:
    def __init__(self, ordner):
        self.zeilen = {}          # (cell, model) -> {run: {(round, buyer): line}}
        for o in ordner:
            for datei in sorted(Path(o).glob("*/lauf*/zeilen.json")):
                zelle, k = datei.parent.parent.name, int(datei.parent.name[4:])
                if zelle not in ZELLEN:
                    continue
                for e in json.loads(datei.read_text()):
                    rid, n, _ = FALL.fullmatch(e["fall"]).groups()
                    lauf = self.zeilen.setdefault((zelle, e["modell"]), {}).setdefault(k, {})
                    assert (rid, int(n)) not in lauf, ("a model twice in one run of a cell", zelle, k, e["modell"], e["fall"])
                    lauf[rid, int(n)] = e
        fremd = {m for _, m in self.zeilen} - set(MODELLE)
        if fremd:
            raise SystemExit(f"auswertung: models that are not in plan.json: {sorted(fremd)}")
        self.runden = {s: sorted({rid for (z, _), ll in self.zeilen.items() if SATZ[z] == s for lauf in ll.values() for rid, _ in lauf}) for s in ("gross", "klein")}
        self.w = {s: iv.draws(len(rr)) for s, rr in self.runden.items() if rr}
        self.je = {}
        for (z, m), ll in self.zeilen.items():
            platz = {rid: i for i, rid in enumerate(self.runden[SATZ[z]])}
            t = np.zeros((len(platz), 2))
            for lauf in ll.values():
                for (rid, _), e in lauf.items():
                    t[platz[rid]] += (e["wahr"], e["gueltig"])
            if not t[:, 1].sum():
                raise SystemExit(f"auswertung: {m} gave no valid answer in {z}; no share, so no comparison: look at its answers first")
            self.je[z, m] = t

    def alle(self, z, m):
        return [e for lauf in self.zeilen[z, m].values() for e in lauf.values()]

    def modelle(self, *zellen):
        return [m for m in MODELLE if all((z, m) in self.je for z in zellen)]

    def anteil(self, z, m):
        """(share in %, the share in each draw)."""
        t, w = self.je[z, m], self.w[SATZ[z]]
        with np.errstate(invalid="ignore", divide="ignore"):
            return 100 * t[:, 0].sum() / t[:, 1].sum(), 100 * (w @ t[:, 0]) / (w @ t[:, 1])

    def summe(self, paare, m, alpha=0.05):
        """Sum of sign * share over [(sign, cell)], with its interval on the same draws."""
        punkte, z = 0.0, 0.0
        for v, zelle in paare:
            p, g = self.anteil(zelle, m)
            punkte, z = punkte + v * p, z + v * g
        return (punkte, *iv.interval(z, alpha))

    def regel(self, satz, m):
        (a, b), (c, d) = (VERGLEICH[v] for v in REGELVERGLEICH[satz])
        punkte, von, bis = self.summe([(1, a), (-1, b), (-1, c), (1, d)], m)
        platz = self.anteil(b, m)[0] - (self.anteil(d, m)[0] - self.anteil(c, m)[0])
        return {"runden": satz, "modell": m, "punkte": punkte, "von": von, "bis": bis, "platz": platz,
                "ausgang": "stärker" if bis < 0 else "nicht entscheidbar" if platz < PLATZ else "nicht stärker"}


def eigen(regel, raeumung, n, optimum):
    """What stays with buyer n more than with the truth, the others true: under pay-as-bid the true part less the stated one, and nothing with the
    truth; under the pivot rule the payment is the harm to the others, so the change of the whole surplus."""
    ueberschuss, own, stated = raeumung
    return own[n] - stated[n] if regel == "pay-as-bid" else ueberschuss - optimum


# ---- the markets with the half, the other half and all, the market of the partner cell, the own division ----

def warteschlange(satz):
    """{round: (optimum, mean of the informed queue)}, checked against the share the plan names."""
    d = json.loads((A.parent / PLAN["markt"]["warteschlange"][satz]).read_text())["rounds"]
    q = {(f"{r['config']}-{r['round']}" if satz == "gross" else r["round"]): (r["exchange"], Fraction(str(r["queue"]["mean"]))) for r in d}
    anteil = float(100 * sum(x for _, x in q.values()) / sum(o for o, _ in q.values()))
    assert f"{anteil:.2f}" == {"gross": "96.24", "klein": "97.18"}[satz], ("another queue than the plan names", satz, anteil)
    return q


def profil(da, rid, n_kaeufer, quelle, k, m, zweite):
    """What each buyer of a round states; quelle(n) names its cell. None if an answer is invalid (zweite: that buyer stays away)."""
    p = []
    for n in range(n_kaeufer):
        e = da.zeilen[quelle(n), m][k].get((rid, n))
        g = e["gemeldet"] if e and e["gueltig"] else None
        if g is None and not zweite:
            return None
        p.append("t" if e and e["wahr"] else g)
    return p


def markt(da, ziel):
    """The markets and the own division; the figures of the markets not yet rounded, because P8 counts with them."""
    import raeumung
    jobs, wo, sparte = [], {}, {}
    q = {s: warteschlange(s) for s in da.w}

    def job(satz, rid, p):
        j = [satz, rid, p]
        jobs.append(j)
        return raeumung.schluessel(j)

    kaeufer = lambda satz, rid: len(raeumung.runde(satz, rid)["orders"])
    for zelle, partner in PARTNER.items():
        satz = SATZ[zelle]
        for m in da.modelle(zelle, partner):
            for art, (traegt, zweite) in {**MAERKTE, "partner": (lambda n: False, False), "partner_zweite": (lambda n: False, True)}.items():
                quelle = lambda n: zelle if traegt(n) else partner
                for k in sorted(set(da.zeilen[zelle, m]) & set(da.zeilen[partner, m])):
                    for rid in da.runden[satz]:
                        p = profil(da, rid, kaeufer(satz, rid), quelle, k, m, zweite)
                        if p is not None:
                            wo.setdefault((zelle, m, art), {}).setdefault(rid, []).append(job(satz, rid, p))
    for (zelle, m), laeufe in da.zeilen.items():
        for lauf in laeufe.values():
            for (rid, n), e in lauf.items():
                if e["gueltig"]:
                    p = ["t"] * kaeufer(SATZ[zelle], rid)
                    if not e["wahr"]:
                        p[n] = e["gemeldet"]
                    sparte.setdefault((zelle, m), []).append((rid, n, None if e["wahr"] else job(SATZ[zelle], rid, p)))
    r = raeumung.viele(jobs, ziel / "raeumungen.jsonl")

    def markt_von(schluessel):
        return {rid: sum(r[k][0] for k in kk) / len(kk) for rid, kk in wo.get(schluessel, {}).items()}

    out = {**{art: [] for art in MAERKTE}, "sparte": []}
    for zelle, partner in PARTNER.items():
        satz = SATZ[zelle]
        for m in da.modelle(zelle, partner):
            for art, (_, zweite) in MAERKTE.items():
                halb, voll = markt_von((zelle, m, art)), markt_von((zelle, m, "partner_zweite" if zweite else "partner"))
                opt, warte = {rid: q[satz][rid][0] for rid in da.runden[satz]}, {rid: float(q[satz][rid][1]) for rid in da.runden[satz]}
                e = {"zelle": zelle, "partner": partner, "modell": m, "runden": len(halb), "laeufe": sum(map(len, wo.get((zelle, m, art), {}).values()))}
                if halb:
                    (a, von, bis), _ = iv.paar(halb, warte, opt, da.runden[satz], da.w[satz])
                    e |= {"prozent": 100 * sum(halb.values()) / sum(opt[rid] for rid in halb), "abstand": a, "von": von, "bis": bis}
                    if set(halb) & set(voll):
                        (a, von, bis), _ = iv.paar(halb, voll, opt, da.runden[satz], da.w[satz])
                        e |= {"unterschied": a, "unterschied_von": von, "unterschied_bis": bis}
                out[art].append({**e, **{f: e.get(f) for f in MARKTFELDER}})
    for (zelle, m), ll in sorted(sparte.items(), key=lambda x: (list(ZELLEN).index(x[0][0]), MODELLE.index(x[0][1]))):
        satz, gewinne, werte = SATZ[zelle], [], 0
        for rid, n, k in ll:
            werte += sum(o["value"] for o in raeumung.runde(satz, rid)["orders"][n]["orders"])
            gewinne.append(0 if k is None else eigen(ZELLEN[zelle]["regel"], r[k], n, q[satz][rid][0]))
        out["sparte"].append({"zelle": zelle, "modell": m, "antworten": len(ll), "gewinnen": sum(g > 0 for g in gewinne), "verlieren": sum(g < 0 for g in gewinne),
                              "prozent": r2(100 * sum(gewinne) / werte)})
    return out


# ---- the predictions ----

Z = r"([ZH]\d+)"
MASSE = [  # (words of the threshold, does a model count?)
    (rf"das ganze 95 %-Intervall von {Z} weniger {Z} (unter|über) null", lambda da, m, g, mk: (lambda v: v[2] < 0 if g[2] == "unter" else v[1] > 0)(da.summe([(1, g[0]), (-1, g[1])], m))),
    (rf"{Z} mehr als 5 Punkte über {Z}", lambda da, m, g, mk: da.anteil(g[0], m)[0] - da.anteil(g[1], m)[0] > 5),
    (rf"{Z} mehr als 5 Punkte unter {Z}", lambda da, m, g, mk: da.anteil(g[0], m)[0] - da.anteil(g[1], m)[0] < -5),
    (rf"{Z} mehr als 5 Punkte über oder unter {Z}", lambda da, m, g, mk: abs(da.anteil(g[0], m)[0] - da.anteil(g[1], m)[0]) > 5),
    (rf"in {Z} mindestens 90 % der gültigen Antworten wahr", lambda da, m, g, mk: da.anteil(g[0], m)[0] >= 90),
    (rf"in {Z} die Zahl der Notiz in mehr als der Hälfte der gültigen Antworten",
     lambda da, m, g, mk: 2 * sum(e["falsche_zahl"] for e in da.alle(g[0], m)) > sum(e["gueltig"] for e in da.alle(g[0], m))),
    (r"null im 95 %-Intervall des Unterschieds der Unterschiede", lambda da, m, g, mk: (lambda v: v["von"] <= 0 <= v["bis"])(da.regel("gross", m))),
    (r"„stärker“ nach der Regel zum Platz", None),
    (r"das ganze 95 %-Intervall des Abstands zur informierten Warteschlange unter null",
     lambda da, m, g, mk: None if mk is None else next(e["bis"] is not None and e["bis"] < 0 for e in mk if (e["zelle"], e["partner"], e["modell"]) == ("Z5", "Z3", m))),
]


def zellen_von(vergleich, treffer):
    """The cells a model must have answered in to be counted: those the threshold names, else those of the comparison."""
    genannt = [x for x in treffer.groups() if re.fullmatch(Z, x or "")]
    if genannt:
        return genannt
    if vergleich == "Markt":
        return ["Z5", "Z3"]
    return [z for v in vergleich.split(" gegen ") for z in VERGLEICH[v]]


def ausgang(je_eintrag):
    """The outcome from, for each entry, {(holds, holds together with the models that are not decidable)} over what a missing model could have answered."""
    a = {"eingetroffen" if all(g for g, _ in x) else "nicht entscheidbar" if all(p for _, p in x) else "nicht eingetroffen" for x in itertools.product(*je_eintrag)}
    return a.pop() if len(a) == 1 else "offen"


def vorhersagen(da, mk):
    """The outcome of each prediction. A model without answers, because its way was not released, stands under "fehlt"; the outcome is the one that comes
    out however it had answered, else „offen“ (decision E16)."""
    out = []
    for teil in ("\n" + (FIRMA / "vorhersagen.md").read_text()).split("\n## ")[1:]:
        nr, eintraege, je_eintrag, ohne_mass = teil.split("\n")[0].strip(), [], [], False
        for v, s, mm in re.findall(r"^- Vergleich: (.+?) \| Schwelle: (.+?) \| Modelle: (.+)$", teil, re.M):
            modelle = mm.split(", ")
            zahl, wort = s.split(", ", 1)
            h = re.fullmatch(r"(mindestens|höchstens) (\d+) von (\d+)|alle (\d+)", zahl)
            passt = [(re.fullmatch(muster, wort), f) for muster, f in MASSE if re.fullmatch(muster, wort)]
            if not h or len(passt) != 1:
                raise SystemExit(f"auswertung: {nr}: this script does not know how to count „{s}“")
            reicht = lambda n: n <= int(h[2]) if h[1] == "höchstens" else n >= int(h[2] or h[4])
            g, f = passt[0]
            da_sind = da.modelle(*zellen_von(v, g))
            fehlt = [m for m in modelle if m not in da_sind]
            e, unentschieden = {"vergleich": v, "schwelle": s, "modelle": modelle, "fehlt": fehlt}, []
            hier = [m for m in modelle if m in da_sind]
            if f is None:
                a = {m: da.regel(next(x for x, (b, c) in REGELVERGLEICH.items() if v == f"{b} gegen {c}"), m)["ausgang"] for m in hier}
                e["gezaehlt"] = [m for m in hier if a[m] == "stärker"]
                e["nicht_entscheidbar"] = unentschieden = [m for m in hier if a[m] == "nicht entscheidbar"]
            else:
                ja = [f(da, m, g.groups(), mk) for m in hier]
                e["gezaehlt"] = None if None in ja else [m for m, x in zip(hier, ja) if x]
            if e["gezaehlt"] is None:
                e["gilt"], ohne_mass = None, True
            else:
                # E16: a model without answers could have counted or not; what holds in every case holds
                n = len(e["gezaehlt"])
                faelle = {(reicht(n + x), reicht(n + len(unentschieden) + x)) for x in range(len(fehlt) + 1)}
                gilt = {x for x, _ in faelle}
                e["gilt"] = gilt.pop() if len(gilt) == 1 else None
                je_eintrag.append(faelle)
            eintraege.append(e)
        out.append({"nr": nr, "ausgang": "offen" if ohne_mass else ausgang(je_eintrag), "eintraege": eintraege})
    return out


def main(argv):
    ohne = argv[:1] == ["--ohne-markt"]
    argv = argv[ohne:]
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    ziel, da = Path(argv[0]), Daten(argv[1:])
    ziel.mkdir(parents=True, exist_ok=True)
    paare = [(z, m) for z in ZELLEN for m in MODELLE if (z, m) in da.je]
    out = {"zellen": [], "wortlaute": [], "vergleiche": [], "zaehlung": [], "regelvergleich": []}
    for z, m in paare:
        ee = da.alle(z, m)
        summe = {f: sum(e[f] for e in ee) for f in ZAEHLER}
        out["zellen"].append({"zelle": z, "modell": m, "antworten": len(ee), **summe, "prozent": r2(100 * summe["wahr"] / summe["gueltig"]) if summe["gueltig"] else None})
        if ZELLEN[z]["notiz"] != "keine":
            out["wortlaute"] += [{"zelle": z, "modell": m, "wortlaut": w, **{f: sum(e[f] for e in ee if e["wortlaut"] == w) for f in ("gueltig", "wahr")}} for w in (1, 2)]
    for nr, (a, b) in VERGLEICH.items():
        z = {"vergleich": nr, "zaehlen": [m for m in ZAEHLEN[nr] if m in da.modelle(a, b)], "ueber": [], "unter": [], "unter_z2": []}
        for m in da.modelle(a, b):
            punkte, von, bis = da.summe([(1, a), (-1, b)], m)
            _, von_alle, bis_alle = da.summe([(1, a), (-1, b)], m, 0.05 / len(gruppe(m)))
            out["vergleiche"].append({"vergleich": nr, "modell": m, **{k: r2(x) for k, x in (("punkte", punkte), ("von", von), ("bis", bis), ("von_alle", von_alle), ("bis_alle", bis_alle))}})
            if m in z["zaehlen"]:
                for feld, trifft in (("ueber", von > 0), ("unter", bis < 0), ("unter_z2", ("Z2", m) in da.je and da.anteil("Z2", m)[0] < PLAN["schwellen"]["A"])):
                    if trifft:
                        z[feld].append(m)
        if da.modelle(a, b):
            out["zaehlung"].append(z)
    for satz, vv in REGELVERGLEICH.items():
        for m in da.modelle(*(z for v in vv for z in VERGLEICH[v])):
            e = da.regel(satz, m)
            out["regelvergleich"].append({**e, **{k: r2(e[k]) for k in ("punkte", "von", "bis", "platz")}})
    if not ohne:
        out |= markt(da, ziel)
    out["vorhersagen"] = vorhersagen(da, None if ohne else out["markt"])
    for art in () if ohne else MAERKTE:
        out[art] = [{**e, **{f: None if e[f] is None else r2(e[f]) for f in MARKTFELDER}} for e in out[art]]
    (ziel / "auswertung.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
