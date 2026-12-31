#!/usr/bin/env bash
# Abnahme der Fragen von Artikel A (a4-bau); was sie prüft, steht in zellen_pruefen.py. Exit 0 bestanden, 1 Mängel, 2 Aufruf.
exec python3 -B "$(dirname "$0")/zellen_pruefen.py" "$@"
