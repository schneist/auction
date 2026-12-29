#!/usr/bin/env bash
# Tabellen von K1 bis K3 im README und die Gegenproben (Flow a2-rechnungen); Exits stehen in rechnungen_readme.py.
exec python3 "$(dirname "$0")/rechnungen_readme.py"
