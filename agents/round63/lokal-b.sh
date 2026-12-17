#!/usr/bin/env bash
# Trial 63 B, here instead of Bedrock (Bedrock: the Anthropic models are not available for the account, agreement
# NOT_AVAILABLE, 2026-12-17): haiku, sonnet and opus through the CLI as in trials 61 and 47, with the CLI's own system
# text replaced by an empty one (melden.sh, ASE_SYSTEMTEXT=""); the organisation's guidelines stay. Thinking as there.
#   lokal-b.sh probe OUT FRAGEN62 FRAGEN42   each text once per model: 9 calls
#   lokal-b.sh serie OUT FRAGEN62 FRAGEN42   pivot and ohne-regel on the 30 small rounds, three runs (1332 calls), and
#                                            pivot on the 123 buyers of round63/faelle-gross-pivot-16.txt, one run (369)
# FRAGEN62: `melden.py fragen round62/spec.json`; FRAGEN42: the questions of trial 42 (`melden_gross.py fragen`).
# One process per model, small rounds before large. Start under ase tools/lauf.sh with ASE_KOSTEN, the cost cap
# under agents/kostenwaechter.py on OUT (start it after OUT exists).
set -u
[ $# -eq 4 ] || { echo "usage: $0 probe|serie OUT FRAGEN62 FRAGEN42" >&2; exit 2; }
art=$1; out=$2; f62=$3; f42=$4
A=$(cd "$(dirname "$0")/.." && pwd)
export ASE_SYSTEMTEXT=""
mkdir -p "$out"
klein=$(python3 -c 'import json,sys; print(" ".join(c["id"] for c in json.load(open(sys.argv[1]))["cases"] if c["rule"] in ("pivot", "ohne-regel")))' "$f62/cases.json") || exit 2
gross=$(cat "$A/round63/faelle-gross-pivot-16.txt")
if [ "$art" = probe ]; then
  klein="kein-rabatt-0-k0-pivot kein-rabatt-0-k0-ohne-regel"; gross=$(head -1 "$A/round63/faelle-gross-pivot-16.txt"); n=1
elif [ "$art" = serie ]; then n=3
else echo "probe or serie" >&2; exit 2; fi
rc=0; pids=()
for m in haiku sonnet opus; do
  ( bash "$A/melden.sh" "$n" "$out" "$f62" "$m" $klein && bash "$A/melden.sh" 1 "$out" "$f42" "$m" $gross ) & pids+=($!)
done
for p in "${pids[@]}"; do wait "$p" || rc=1; done
exit $rc
