#!/usr/bin/env bash
# Lays the patterns of the build unchanged under agents/firma/muster/ (skripte.md): the scripts of trial 76 and what they use. For reading only;
# the scripts import from agents/. Prints the list; exit 1 if a copy that is there differs from its source.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 2
rc=0
for f in round76/* round73/lauf73.py melden.py melden_gross.py bedrock.py kostenwaechter.py vollstaendig.py tarifzeile.py; do
  [ -f "$f" ] || { echo "not there: agents/$f"; rc=1; continue; }
  z=firma/muster/$f; mkdir -p "$(dirname "$z")"
  [ -e "$z" ] || cp "$f" "$z"
  if cmp -s "$f" "$z"; then echo "agents/$z"; else echo "DIFFERS: agents/$z from agents/$f"; rc=1; fi
done
exit $rc
