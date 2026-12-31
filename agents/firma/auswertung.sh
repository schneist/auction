#!/usr/bin/env bash
# The evaluation of the released series (alle-da.sh): zeilen.py for every run, 4 at a time; auswertung.py with the market; the tables into the README.
#   agents/firma/auswertung.sh [ROOT]     ROOT: instead of agents/firma/wege (stand-in); the README then stays as it is
# The clearings are kept in ROOT/auswertung/raeumungen.jsonl: a start that was ended goes on there. Exit 0, or 1 at the first script that fails.
set -euo pipefail
cd "$(dirname "$0")/../.."
wege=${1:-agents/firma/wege}
mapfile -t serien < <(python3 -c 'import sys; sys.path.insert(0, "agents/firma"); import pruefen; from pathlib import Path; print("\n".join(pruefen.serien(Path(sys.argv[1]).resolve())[0]))' "$wege")
[ "${#serien[@]}" -gt 0 ] || { echo "auswertung: no series" >&2; exit 1; }
ordner=(); for s in "${serien[@]}"; do ordner+=("$wege/$s"); done
find "${ordner[@]}" -mindepth 2 -maxdepth 2 -type d -name 'lauf*' -print0 | sort -z | xargs -0 -P 4 -n 1 python3 agents/firma/zeilen.py
python3 agents/firma/auswertung.py "$wege/auswertung" "${ordner[@]}"
if [ $# -eq 0 ]; then python3 agents/firma/tabellen.py "$wege/auswertung" agents/firma/README.md; else python3 agents/firma/tabellen.py "$wege/auswertung"; fi
