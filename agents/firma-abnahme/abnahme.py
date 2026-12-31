"""Gemeinsames der Abnahmen für den Bau von Artikel A (auction, agents/firma-abnahme/; Quelle: ase, tools/artikel-a/firma-abnahme/).

Die Abnahmen lesen den Plan nicht aus dem Ordner, in den die Agentenschritte des Baus schreiben, sondern aus den Kopien neben sich:
plan.json, plan-auszug.md und fassung.txt, ausgelegt mit tools/artikel-a/firma-abnahme-auslegen.sh von ase. Weicht eine der drei Dateien
im Ordner des Baus von ihrer Kopie ab, ist das ein Mangel: Kein Agentenschritt ändert die Fassung des Plans.

Exit einer Abnahme: 0 bestanden; 1 Mängel (jeder in einer Zeile, dann die Form); 2 Aufruf falsch, oder die Kopien neben der Abnahme fehlen.
"""
import json
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parent
FEST = ("plan.json", "plan-auszug.md", "fassung.txt")


def aufruf(text):
    print(text, file=sys.stderr)
    raise SystemExit(2)


def bau(argv, name):
    """Der Ordner des Baus: das eine erlaubte Argument, sonst agents/firma unter dem Arbeitsverzeichnis."""
    if len(argv) > 1:
        aufruf(f"Aufruf: {name} [ordner-des-baus]   (Vorgabe: agents/firma)")
    ordner = Path(argv[0]) if argv else Path("agents/firma")
    if not ordner.is_dir():
        aufruf(f"{name}: {ordner} ist kein Ordner")
    return ordner


def fest(ordner, name):
    """(Plan, Auszug, Fassung, Mängel): die Kopien neben der Abnahme; Mängel nennt, was im Ordner des Baus davon abweicht."""
    maengel = []
    for datei in FEST:
        kopie = HIER / datei
        if not kopie.is_file():
            aufruf(f"{name}: {kopie} fehlt; die Abnahmen sind nicht ausgelegt (ase: tools/artikel-a/firma-abnahme-auslegen.sh <auction-klon>)")
        im_bau = ordner / datei
        if not im_bau.is_file():
            maengel.append(f"{im_bau} fehlt")
        elif im_bau.read_bytes() != kopie.read_bytes():
            maengel.append(f"{im_bau} ist nicht mehr die Fassung, die neben der Abnahme liegt ({datei}); kein Schritt des Baus ändert sie")
    plan = json.loads((HIER / "plan.json").read_text())
    zeilen = (HIER / "fassung.txt").read_text().split("\n")
    if zeilen[0] not in ("V", "W"):
        aufruf(f"{name}: die erste Zeile von {HIER / 'fassung.txt'} ist weder V noch W")
    return plan, (HIER / "plan-auszug.md").read_text(), zeilen[0], maengel


def ende(name, maengel, gut, form, hinweise=()):
    """Druckt das Ergebnis und endet: ohne Mangel die Zeile gut und Exit 0; sonst jeden Mangel, die Form, Exit 1. Hinweise ändern den Exit nicht."""
    for h in hinweise:
        print(f"{name}: Hinweis: {h}")
    if not maengel:
        print(f"{name}: {gut}, 0 Mängel")
        raise SystemExit(0)
    for m in maengel:
        print(f"{name}: {m}")
    print(form)
    raise SystemExit(1)
