# Die übrigen Fragen ohne Systemtext: haiku, sonnet und opus (Rohdaten, nicht ausgewertet)

Auftrag und Antwort: `CLAUDE_O71_20261224.md` in ase (Zweig `claude/gallant-fermi-be1cq8`). Gelaufen mit
`knowledge/o71/harrysole-ohne-texte.sh … rest` aus ase (`a250261`, `ASE_SYSTEMTEXT=""`), Claude Code 2.1.358.
**Ort: eine Cloud-Sitzung auf claude.ai, nicht Harrysole;** der Ordner heißt so, weil der Auftrag ihn so nennt.

- `claude-huelle.sh`: stand als `claude` vorn im PATH und schaltet die Commit- und Proxy-Hinweise der Cloud-Umgebung ab.
  Gilt für die Probe im Archiv und für die Serie. Es bleiben E-Mail-Adresse des Kontos, Umgebung und Dateihinweise.
- `rest-harrysole.tgz`: `probe/`, `serie/`, `verbrauch-*.txt` und `.dauer`, `.schlaf`, `.fertig` der fertigen Läufe.
  Solange `bericht.txt` fehlende Antworten nennt, ist es ein Zwischenstand der laufenden Serie. `fragen/` liegt nicht bei
  (aus `v35`, `v42`, `v45` auf `rohdaten`, erzeugt mit `harrysole-ohne-texte.sh fragen … rest`).
- `erste-probe.tgz`: 12 Aufrufe vor dem Abschalten der Hinweise, anderer Text vor der Frage; nicht mit der Serie mischen.
- `bericht.txt`: Ausgabe von `rest-bericht.py OUT AUCTION --archiv …` (Soll, Ergebnisse, Fehler, Kosten je Teil und Modell).
