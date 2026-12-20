#!/usr/bin/env bash
# Trial 67 on Harrysole: arms B (zusammen, pivot) and C (zusammen, pay-as-bid) for haiku, sonnet and opus through the
# CLI in a Claude account without an organisation's guidelines, the CLI's own system text kept (ASE_SYSTEMTEXT unset):
# the cloud series of trial 67 had the same text plus the organisation's guidelines before every question (L#82), so
# the two differ in those guidelines (and in account and CLI version, which the result.json files name).
#   lokal-67.sh probe OUT FRAGEN   kein-rabatt-0-k0 and grosser-rabatt-0-k0 in B and C, once per model: 12 calls
#   lokal-67.sh serie OUT FRAGEN   the 148 cases of B and C, one run, per model: 444 calls
# FRAGEN: `python3 agents/melden.py fragen agents/round67/zusammen.json FRAGEN`; the prompts are checked against the
# ones of the cloud series (sha256 below) before any call. Per model two processes (pivot, pay-as-bid), so that a
# series ended early leaves every model and both rules with a part. The cost guard (kostenwaechter.py) runs on OUT with
# the limit GRENZE (USD at list price; default 8 for serie, 0.5 for probe) and ends the calls at the first refusal of
# the account's usage limit. Start under ase tools/lauf.sh with ASE_KOSTEN.
# ASE_VERBRAUCH: the user's reading of /usage just before the start, 'YYYY-MM-DD HH:MM, Sitzung N %, Woche N %', at most
# 60 minutes old; without it nothing starts (ase L#84). It goes to OUT/verbrauch.txt with the times of start and end.
set -u
[ $# -eq 3 ] || { echo "usage: $0 probe|serie OUT FRAGEN" >&2; exit 2; }
art=$1; out=$2; fr=$3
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
soll=eba585ebbb1bb7aef792146797dc6d5adac2e4e96a5f63ce9ef02d8835bed897
ist=$(cd "$fr/prompts" 2>/dev/null && ls | LC_ALL=C sort | xargs cat | sha256sum | cut -d' ' -f1)
[ "$ist" = "$soll" ] || { echo "$fr/prompts: not the prompts of the cloud series (sha256 $ist); write them with melden.py fragen round67/zusammen.json" >&2; exit 2; }
unset ASE_SYSTEMTEXT
case "$art" in
  probe) piv="kein-rabatt-0-k0-pivot grosser-rabatt-0-k0-pivot"; pab="kein-rabatt-0-k0-pay-as-bid grosser-rabatt-0-k0-pay-as-bid"; grenze=${GRENZE:-0.5} ;;
  serie) piv=$(ls "$fr/prompts" | sed -n 's/\.txt$//; /-pivot$/p'); pab=$(ls "$fr/prompts" | sed -n 's/\.txt$//; /-pay-as-bid$/p'); grenze=${GRENZE:-8} ;;
  *) echo "probe or serie" >&2; exit 2 ;;
esac
mkdir -p "$out"; out=$(cd "$out" && pwd)
echo "vorher ${ASE_VERBRAUCH}; Start $(date '+%F %H:%M') ($art, Grenze $grenze USD)" >> "$out/verbrauch.txt"
rm -f "$out/budget.ende" "$out/budget.stop"   # left by a run before: would end the new guard at once (Harrysole, 20.12.)
python3 "$A/kostenwaechter.py" "$out" 0 "$grenze" > "$out/waechter.txt" 2>&1 & w=$!
rc=0; pids=()
for m in haiku sonnet opus; do
  bash "$A/melden.sh" 1 "$out" "$fr" "$m" $piv > "$out/log-$m-pivot.txt" 2>&1 & pids+=($!)
  bash "$A/melden.sh" 1 "$out" "$fr" "$m" $pab > "$out/log-$m-pay-as-bid.txt" 2>&1 & pids+=($!)
done
for p in "${pids[@]}"; do wait "$p" || rc=1; done
touch "$out/budget.ende"; wait "$w" || rc=1
cat "$out/waechter.txt"
n=$(find "$out" -name result.json | wc -l)
echo "Ende $(date '+%F %H:%M'), $n result.json, Exit $rc; nachher: fehlt" >> "$out/verbrauch.txt"
echo "$n result.json in $out. NOW read /usage again and put it into $out/verbrauch.txt (nachher)"
exit $rc
