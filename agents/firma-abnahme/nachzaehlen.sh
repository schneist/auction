#!/usr/bin/env bash
# Zählt die Hauptzahlen von Artikel A auf einem zweiten Weg aus den Rohantworten nach (a7-auswertung); was genau, steht in
# nachzaehlen.py. Exit 0 stimmt überein, 1 Abweichungen, 2 Aufruf oder fehlende Daten.
exec python3 -B "$(dirname "$0")/nachzaehlen.py" "$@"
