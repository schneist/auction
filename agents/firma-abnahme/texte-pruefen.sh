#!/usr/bin/env bash
# Abnahme der Texte von Artikel A (a4-bau); was sie prüft, steht in texte_pruefen.py. Exit 0 bestanden, 1 Mängel, 2 Aufruf.
exec python3 -B "$(dirname "$0")/texte_pruefen.py" "$@"
