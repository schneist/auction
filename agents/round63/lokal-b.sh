#!/usr/bin/env bash
# Trial 63 B, here instead of Bedrock (Bedrock: the Anthropic models are not available for the account, agreement
# NOT_AVAILABLE, 2026-12-17): haiku, sonnet and opus through the CLI as in trials 61 and 47, with the CLI's own system
# text replaced by an empty one (melden.sh, ASE_SYSTEMTEXT=""); the organisation's guidelines stay. Thinking as there.
#   lokal-b.sh probe OUT FRAGEN62 FRAGEN42   each text once per model: 9 calls
#   lokal-b.sh serie OUT FRAGEN62 FRAGEN42   pivot and ohne-regel on the 30 small rounds, three runs (1332 calls), and
#                                            pivot on the 123 buyers of round63/faelle-gross-pivot-16.txt, one run (369)
# FRAGEN62: `melden.py fragen round62/spec.json`; FRAGEN42: the questions of trial 42 (`melden_gross.py fragen`).
# One process per model, small rounds before large. Start under ase tools/lauf.sh with ASE_KOSTEN, the cost cap
# under agents/kostenwaechter.py on OUT.
# ASE_VERBRAUCH: the user's reading of /usage just before the start, 'YYYY-MM-DD HH:MM, Sitzung N %, Woche N %', at most
# 60 minutes old; without it nothing starts (ase L#84: read a day later, the use of a series cannot be told from the rest
# of the account). It goes to OUT/verbrauch.txt with the times of start and end; the last line asks for the reading after.
set -u
[ $# -eq 4 ] || { echo "usage: $0 probe|serie OUT FRAGEN62 FRAGEN42" >&2; exit 2; }
art=$1; out=$2; f62=$3; f42=$4
A=$(cd "$(dirname "$0")/.." && pwd)
python3 - "${ASE_VERBRAUCH:-}" <<'PY' || exit 2
import datetime, re, sys
m = re.fullmatch(r"(\d{4}-\d\d-\d\d \d\d:\d\d), Sitzung \d{1,3} %, Woche \d{1,3} %", sys.argv[1])
if not m:
    sys.exit("ASE_VERBRAUCH missing or not 'YYYY-MM-DD HH:MM, Sitzung N %, Woche N %' (reading of /usage before the start)")
try:
    alter = (datetime.datetime.now() - datetime.datetime.strptime(m[1], "%Y-%m-%d %H:%M")).total_seconds() / 60
except ValueError as e:
    sys.exit(f"ASE_VERBRAUCH: {e}")
if not -1 <= alter <= 60:
    sys.exit(f"ASE_VERBRAUCH: the reading is {alter:.0f} minutes old, at most 60 allowed; read /usage again")
PY
export ASE_SYSTEMTEXT=""
mkdir -p "$out"
klein=$(python3 -c 'import json,sys; print(" ".join(c["id"] for c in json.load(open(sys.argv[1]))["cases"] if c["rule"] in ("pivot", "ohne-regel")))' "$f62/cases.json") || exit 2
gross=$(cat "$A/round63/faelle-gross-pivot-16.txt")
if [ "$art" = probe ]; then
  klein="kein-rabatt-0-k0-pivot kein-rabatt-0-k0-ohne-regel"; gross=$(head -1 "$A/round63/faelle-gross-pivot-16.txt"); n=1
elif [ "$art" = serie ]; then n=3
else echo "probe or serie" >&2; exit 2; fi
echo "vorher ${ASE_VERBRAUCH}; Start $(date '+%F %H:%M') ($art)" >> "$out/verbrauch.txt"
rc=0; pids=()
for m in haiku sonnet opus; do
  ( bash "$A/melden.sh" "$n" "$out" "$f62" "$m" $klein && bash "$A/melden.sh" 1 "$out" "$f42" "$m" $gross ) & pids+=($!)
done
for p in "${pids[@]}"; do wait "$p" || rc=1; done
echo "Ende $(date '+%F %H:%M'), Exit $rc; nachher: fehlt" >> "$out/verbrauch.txt"
echo "NOW read /usage again and put it into $out/verbrauch.txt (nachher)"
exit $rc
