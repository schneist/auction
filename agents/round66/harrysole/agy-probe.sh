#!/usr/bin/env bash
# Versuch 66, Arm B: agy mit eigenem Agenten (nackt.md), je Modell und Stufe ein Aufruf je Text. Im auction-Klon starten.
#   agy-probe.sh OUT FRAGEN AGENT
set -u
: "${ASE_LAUF:?}" "${ASE_KOSTEN:?}"
out=$1; fragen=$2; export ASE_AGY_AGENT=$3; rc=0
echo "vorher $(date -Is)"; agy --version; agy usage
for m in claude-opus-5-5-low claude-opus-5-5-high claude-sonnet-5-5-low claude-sonnet-5-5-high; do
  bash agents/melden_agy.sh 1 "$out" "$fragen" "$m" "$m" kein-rabatt-0-k0-pivot kein-rabatt-0-k0-ohne-regel kein-rabatt-0-k0-pivot-doppelt || rc=1
  echo "nach $m $(date -Is)"; agy usage
done
exit $rc
