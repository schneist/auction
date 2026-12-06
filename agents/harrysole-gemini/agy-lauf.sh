#!/usr/bin/env bash
# Gemini ueber die Antigravity-CLI als Bieter auf den Aufgaben von Versuch 21 (Teil B von GEMINI_REVIEW_O71_20261206.md
# in ase). Aufruf durch fremd.sh:  fremd.sh N OUT TASK NAME bash agy-lauf.sh MODELL {goal}
# Laeuft im Arbeitsordner (cwd). Rechte nur fuer diese Sitzung aus settings.json daneben: Dateien schreiben (accept-edits),
# als Befehl nur genau `bash ./run-tests.sh` (eine Regel mit Argumentmuster griff in agy 1.5.25 nicht).
# Ein verweigerter Befehl beendet den Lauf im Print-Modus; darum nennt der Zusatz zum Ziel den einen erlaubten Befehl.
# Unter Git-Bash auf Windows gestartet, damit `bash` in der PowerShell des Agenten Git-bash ist, nicht WSL.
set -u
[ $# -eq 2 ] || { echo "usage: $0 MODEL GOAL" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd -W 2>/dev/null || pwd)
hint="Hinweis zur Umgebung: Windows, PowerShell. Der einzige erlaubte Shell-Befehl ist genau: bash ./run-tests.sh (ohne Zusatz, ohne Pipe). Jeder andere Shell-Befehl, auch Get-ChildItem oder Get-Content, ist gesperrt und beendet den Lauf. Dateien und Ordner listest, liest und schreibst du nur mit deinen Datei-Werkzeugen."
MSYS_NO_PATHCONV=1 exec agy --print "$2

$hint" --model "$1" --mode accept-edits --output-format json --print-timeout 1800s --settings "$here/settings.json"
