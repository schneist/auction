#!/usr/bin/env bash
# Versuch 55: <letzter-lauf> Läufe, einer nach dem anderen, danach ein zweiter Durchgang für Aufrufe ohne Ergebnis.
# Endet sofort, wenn einer der beiden Kostenwächter budget.stop geschrieben hat (Exit 3).
#   serie.sh <v55-verzeichnis> <log-verzeichnis> <auction-klon> <letzter-lauf>   Exit 0: alle Antworten da; 1: es fehlen welche
set -u
v=$1; logs=$2; klon=$3; letzter=$4; here=$(cd "$(dirname "$0")" && pwd)
gestoppt() { [ -e "$v/erste/budget.stop" ] || [ -e "$v/zweite/budget.stop" ]; }
for durchgang in 1 2; do
  rc=0
  for n in $(seq 1 "$letzter"); do
    gestoppt && { echo "serie: Kostenwächter hat beendet"; exit 3; }
    "$here/wechsel_welle.sh" "$n" "$v" "$logs" "$klon" || rc=1
    echo "serie: Durchgang $durchgang Lauf $n fertig, $(date -u +%H:%M:%S)"
  done
  [ "$rc" -eq 0 ] && break
done
gestoppt && exit 3
touch "$v/erste/budget.ende" "$v/zweite/budget.ende"
exit $rc
