#!/usr/bin/env bash
# Trial 60, one wave: three models, 5 parts a model, each a run of agents/melden.sh up to run <n> (answers that are
# there are skipped). A part holds the cases of DIR/listen/teil<k>.txt, both rules of a buyer in the same part, so
# the two rules are asked side by side. Start it under ase tools/lauf.sh with ASE_KOSTEN, the guard
# (agents/kostenwaechter.py DIR/serie ...) before it.
#   threshold_welle.sh <n> <dir> <log dir> <auction clone>   exit 0 if every part ended with exit 0
set -u
[ $# -eq 4 ] || { echo "usage: $0 N DIR LOGS CLONE" >&2; exit 2; }
n=$1; v=$2; logs=$3; klon=$4; cd "$klon" || exit 2
mkdir -p "$logs"
for k in 0 1 2 3 4; do [ -s "$v/listen/teil$k.txt" ] || { echo "$v/listen/teil$k.txt missing" >&2; exit 2; }; done
pids=(); namen=()
for b in haiku sonnet opus; do
  for k in 0 1 2 3 4; do
    # shellcheck disable=SC2046
    agents/melden.sh "$n" "$v/serie" "$v/fragen" "$b" $(cat "$v/listen/teil$k.txt") > "$logs/r$n-$b-$k-$(date -u +%H%M%S).log" 2>&1 &
    pids+=($!); namen+=("$b-$k")
  done
done
rc=0
for i in "${!pids[@]}"; do
  wait "${pids[$i]}"; r=$?
  echo "run $n ${namen[$i]}: exit $r"
  [ "$r" -eq 0 ] || rc=1
done
exit $rc
