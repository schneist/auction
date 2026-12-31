#!/usr/bin/env bash
# Hat jeder Einwand in agents/firma/einwaende.md eine Antwort (Flow a5-lesen)? Form und Regeln stehen in einwaende_offen.py. Exit 0 kein Einwand offen, 1 offen oder nicht lesbar, 2 Aufruf.
exec python3 -B "$(dirname "$0")/einwaende_offen.py" "$@"
