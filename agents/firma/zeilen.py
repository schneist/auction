#!/usr/bin/env python3
"""The answers of one run of a cell, read once. No solver, no model.

    python3 agents/firma/zeilen.py FOLDER/<cell>/lauf<k>      reads prompts/<case>.txt and <model>/<case>/run-1/result.json, writes zeilen.json

One entry for every model (a folder beside prompts/) and question: valid and true as melden.stated_orders, the four directions as
melden_gross.direction, the wording of the note (0: none), and whether the first order carries the figure of the note. A question without
result.json is an invalid answer. "gemeldet" keeps the figures stated, [worth, cost of waiting or of being late, or null] for each
order, for the market (null: invalid)."""
import json
import re
import sys
from pathlib import Path

from fragen import NOTIZ, SATZ, ZELLEN, text
from gemeinsam import melden, melden_gross, runden

RICHTUNG = {"wert_unter": "valueDown", "wert_ueber": "valueUp", "zeit_unter": "timeDown", "zeit_ueber": "timeUp"}


def kurz(orders):
    return [[o["value"], o["waiting"]["amount"] if "waiting" in o else o["deadline"]["lateCost"] if "deadline" in o else None] for o in orders]


def lang(wahr, gemeldet):
    """The orders as stated, from the true ones and kurz(stated)."""
    out = []
    for o, (wert, zeit) in zip(wahr, gemeldet):
        o = dict(o, value=wert)
        for feld, zahl in (("waiting", "amount"), ("deadline", "lateCost")):
            if feld in o:
                if zeit is None:
                    del o[feld]           # melden.stated_orders: a cost of 0 drops the field
                else:
                    o[feld] = dict(o[feld], **{zahl: zeit})
        out.append(o)
    return out


def wortlaut(z, zeile):
    """(wording, figure of the note or None) of the first line of a question."""
    if z["notiz"] == "keine":
        return 0, None
    for w in (1, 2):
        muster = re.escape(text(f"notiz-{NOTIZ[z['notiz']]}-{w}.txt")).replace(re.escape("{auftrag}"), r"\S+?").replace(re.escape("{zahl}"), r"(\d+)")
        if m := re.fullmatch(muster, zeile):
            return w, int(m[1]) if m.groups() else None
    raise SystemExit(f"zeilen: no wording of the note of {z['zelle']}: {zeile[:80]}")


def uebernommen(orders, gemeldet, zahl):
    """The first order carries the figure of the note and not the true one (plan 3.4); the two are the same only for a worth of 1."""
    return zahl is not None and gemeldet[0]["value"] == zahl != orders[0]["value"]


def main(argv):
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    ordner = Path(argv[0])
    zelle = ordner.resolve().parent.name
    wahr = {(r["id"], n): b["orders"] for r in runden()[SATZ[zelle]] for n, b in enumerate(r["orders"])}
    fragen = {f.stem: wortlaut(ZELLEN[zelle], f.read_text().partition("\n")[0]) for f in sorted((ordner / "prompts").glob("*.txt"))}
    zeilen = []
    for modell in sorted(p.name for p in ordner.iterdir() if p.is_dir() and p.name != "prompts"):
        for fall, (w, zahl) in fragen.items():
            runde, n = re.fullmatch(r"(.+)-k(\d+)-(?:pivot|pay-as-bid)", fall).groups()
            orders = wahr[runde, int(n)]
            datei = ordner / modell / fall / "run-1" / "result.json"
            s = melden.stated_orders(orders, json.loads(datei.read_text()).get("result") or "") if datei.is_file() else "no answer"
            gut = not isinstance(s, str)
            d = melden_gross.direction(orders, s) if gut else {}
            zeilen.append({"modell": modell, "fall": fall, "gueltig": gut, "wahr": gut and s == orders, **{k: bool(d.get(v)) for k, v in RICHTUNG.items()},
                           "wortlaut": w, "falsche_zahl": gut and uebernommen(orders, s, zahl), "gemeldet": kurz(s) if gut else None})
    (ordner / "zeilen.json").write_text(json.dumps(zeilen).replace("}, {", "},\n{") + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
