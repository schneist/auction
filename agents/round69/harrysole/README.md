# Versuch 69 auf Harrysole: haiku, sonnet und opus ohne Systemtext und ohne Richtlinien einer Organisation

Auftrag: `CLAUDE_O71_20261222.md` in ase (Zweig `claude/magical-babbage-20unyy`, `6c81b66`), Antwort dort auf dem
Zweig `harrysole-claude-o71-20261222`. Gelaufen mit `knowledge/o71/harrysole-ohne-texte.sh` aus ase (`ASE_SYSTEMTEXT=""`),
Claude Code 2.1.352, im Abo des Claude-Kontos auf Harrysole. Ausgewertet wird in der auction-Sitzung.

- `ohne-texte-harrysole.tgz`: `probe/` (27 Aufrufe) und `serie/` (3624 Aufrufe) mit `result.json`, `stderr.txt`,
  `fehler.json` (drei Abweisungen am 5-Stunden-Limit, alle danach neu gefragt), Logs und Wächter je Teil;
  `fragen/` liegt nicht bei (es sind die gesendeten Fragen aus den Archiven `v61`, `v42`, `v45`, `v67` auf `rohdaten`,
  ausgewählt von `harrysole-ohne-texte.sh fragen`); dazu `verbrauch-*.txt` (Ablesungen von `/usage`) und `.dauer`,
  `.schlaf`, `.fertig` der drei Läufe.
- `bericht.txt`: Ausgabe von `ohne-bericht.py OUT AUCTION --archiv …` (je Teil und Modell Soll, Ergebnisse, Fehler,
  Kosten, Median der Dauer, `vollstaendig.py`); Pfade auf `~` gekürzt. Vor dem Packen sucht das Skript nach Schlüsseln,
  Adressen und dem Namen des Benutzers und bricht bei einem Fund ab (Gegenprobe mit einer eingebauten Adresse: Exit 1, kein Archiv).
