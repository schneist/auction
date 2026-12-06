# Gemini als Bieter auf den Aufgaben von Versuch 21 (Harrysole, 06.12.2026)

Teil B von `GEMINI_REVIEW_O71_20261206.md` in ase (Zweig `harrysole-gemini-o71-20261206`, Antwort B dort).
Stand: ase `26c64d1`, auction `974840b`. Rechner Harrysole (Windows 10, Git-Bash), Antigravity CLI `agy` 1.5.25.

- `agy-lauf.sh`, `settings.json`: der Aufruf je Lauf, gestartet durch `../fremd.sh 5 OUT ../aufgaben/<aufgabe> <name> bash agy-lauf.sh gemini-4-<modell> {goal}`
  unter `tools/lauf-waechter.sh` von ase (`tools/lauf.sh` braucht `flock` und `setsid`, die Git-Bash nicht hat).
- `serie/<modell>-<aufgabe>/run-<i>/`: `check.txt`, `seconds.txt`, `exit.txt`, `usage.json` (Tokens, Konversation, verweigerte
  Aktionen aus der JSON-Ausgabe von agy, ohne Antworttext); `serie/serie.json` fasst zusammen.
- `probe/`: der Probelauf je Modell auf `oeffnung` vor der Serie, gleiches Format; zählt nicht zur Serie.
- `sammle.py`: hat `serie/` und `probe/` aus den Laufordnern erzeugt (`python3 sammle.py OUT ZIEL DATEI`).

Keine Arbeitskopien, keine Ausgaben der CLI außer den Zahlen in `usage.json`. `num_turns` ist bei agy die Zahl der
Gesprächsrunden (immer 1), nicht der Werkzeugschritte; Schritte nennt die CLI nicht. Kosten: 0 USD, Kontingent der
Anmeldung (Gemini: Fünfstundenlimit von 92 auf 56 %, Wochenlimit von 97 auf 88 % für Probeläufe und Serie).
