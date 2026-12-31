"""Hat jeder Einwand gegen den Bau von Artikel A eine Antwort? (auction, Flow a5-lesen; Arbeitsverzeichnis ist der Klon)

    einwaende-offen.sh [<ordner-des-baus>]      Vorgabe agents/firma; liest dort einwaende.md

Form der Datei: entweder die eine Zeile „keine Einwände“, oder je Einwand eine Zeile „<Nummer>. <Text>“, fortlaufend ab 1, darunter die
Antwort als eigene Zeile „Antwort (<commit>): <Text>“. Erlaubt sind dazu Leerzeilen, Überschriften (#) und eingerückte Zeilen, die einen
Einwand oder eine Antwort fortsetzen. Alles andere ist ein Mangel: Ein Einwand in einer anderen Form soll nicht als beantwortet durchgehen.

Beantwortet ist ein Einwand, wenn seine letzte Antwort Text hat und ihr Commit auf dem Weg zum HEAD des Klons liegt (der Stand, für den
die Antwort gilt; auch eine Ablehnung nennt ihn). Was in einwaende.md schon committet ist, steht noch da, unverändert und in derselben
Reihenfolge; nur „keine Einwände“ darf wegfallen, wenn ein späteres Lesen etwas findet.
Nicht geprüft: ob die Antwort den Einwand trifft. Das sieht der Agentenschritt, der den Bau noch einmal liest.
"""
import os
import re
import subprocess
import sys

import abnahme

NAME, KEINE = "einwaende-offen", "keine Einwände"
FORM = "Form: „keine Einwände“, oder je Einwand „<Nummer>. <Text>“ ab 1 und darunter „Antwort (<commit>): <Text>“"


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True)


def lesen(zeilen, maengel):
    """[[Nummer, [(Commit, Text)]]] und ob „keine Einwände“ dasteht."""
    einwaende, keine = [], False
    for i, zeile in enumerate(zeilen, 1):
        text = zeile.strip()
        if not text or zeile.startswith("#"):
            continue
        if text == KEINE:
            keine = True
        elif m := re.fullmatch(r"(\d+)\. +(\S.*)", zeile):
            einwaende.append([int(m[1]), []])
        elif einwaende and (m := re.fullmatch(r"Antwort \(([0-9a-f]{7,40})\):(.*)", text)):
            einwaende[-1][1].append((m[1], m[2].strip()))
        elif not (einwaende and zeile[0] in " \t" and not text.startswith("Antwort")):
            maengel.append(f"Zeile {i} ist weder Einwand noch Antwort: {text[:80]}")
    return einwaende, keine


def main(argv):
    datei = abnahme.bau(argv, "einwaende-offen.sh") / "einwaende.md"
    if not datei.is_file() or not datei.read_text().strip():
        abnahme.ende(NAME, [f"{datei} fehlt oder ist leer"], "", FORM)
    if git("rev-parse", "--verify", "HEAD").returncode:
        abnahme.aufruf(f"{NAME}: das Arbeitsverzeichnis ist kein git-Klon mit einem Commit")
    zeilen, maengel = datei.read_text().splitlines(), []
    einwaende, keine = lesen(zeilen, maengel)
    if keine and einwaende:
        maengel.append(f"„{KEINE}“ steht neben {len(einwaende)} Einwänden")
    if not keine and not einwaende:
        maengel.append(f"weder ein Einwand noch „{KEINE}“")
    if [n for n, _ in einwaende] != list(range(1, len(einwaende) + 1)):
        maengel.append(f"die Einwände sind nicht fortlaufend ab 1 nummeriert: {', '.join(str(n) for n, _ in einwaende)}")
    rest = iter(zeilen)
    for alt in git("show", f"HEAD:./{os.path.relpath(datei)}").stdout.splitlines():   # leer, wenn die Datei noch nicht committet ist
        if alt.strip() not in ("", KEINE) and alt not in rest:
            maengel.append(f"committet, aber nicht mehr da oder an anderer Stelle: {alt.strip()[:80]}")
            break
    for n, antworten in einwaende:
        if not antworten:
            maengel.append(f"Einwand {n} hat keine Antwort")
        elif not antworten[-1][1]:
            maengel.append(f"Einwand {n}: die Antwort hat keinen Text")
        elif git("merge-base", "--is-ancestor", antworten[-1][0], "HEAD").returncode:
            maengel.append(f"Einwand {n}: {antworten[-1][0]} ist kein Commit auf dem Weg zum HEAD dieses Klons")
    abnahme.ende(NAME, maengel, KEINE if keine else f"{len(einwaende)} Einwände, jeder beantwortet", FORM)


if __name__ == "__main__":
    main(sys.argv[1:])
