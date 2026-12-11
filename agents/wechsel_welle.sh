#!/usr/bin/env bash
# Versuch 55, ein Durchgang: beide Formulierungen nebeneinander, je Formulierung 5 Teile, jeder ein Lauf von
# agents/melden.sh bis Lauf <n> (vorhandene Antworten werden übersprungen). Teil k der ersten und Teil k der zweiten
# Formulierung haben dieselben Fälle in derselben Reihenfolge und starten zugleich.
#   welle.sh <n> <v55-verzeichnis> <log-verzeichnis> <auction-klon>   Exit 0, wenn jeder Teil Exit 0 hatte
set -u
n=$1; v=$2; logs=$3; klon=$4; cd "$klon" || exit 2
pids=(); namen=()
for k in 0 1 2 3 4; do
  for w in erste zweite; do
    # shellcheck disable=SC2046
    agents/melden.sh "$n" "$v/$w" "$v/fragen-$w" opus $(cat "$v/listen/teil$k.txt") > "$logs/r$n-$w-$k-$(date -u +%H%M%S).log" 2>&1 &
    pids+=($!); namen+=("$w-$k")
  done
done
rc=0
for i in "${!pids[@]}"; do
  wait "${pids[$i]}"; r=$?
  echo "lauf $n ${namen[$i]}: Exit $r"
  [ "$r" -eq 0 ] || rc=1
done
exit $rc
