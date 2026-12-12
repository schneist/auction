#!/usr/bin/env bash
# Trial 57, the series: for each run 1..N and each bidder, the four arms of the three tasks side by side
# (verbund57.sh: 12 at once, 15 sessions), so that the arms of a run of a bidder see the same minutes; one bidder
# after the other, one run after the other. The control session of a task reports on the task after it in
# verbund57.py ROTATION.
# VERBUND_ARMS names other arms than the four of trial 57 (trial 58: "zusammen daneben fremd", 9 sessions at once).
# Usage: verbund57_serie.sh OUT N LIMIT CAP_HAIKU CAP_SONNET CAP_OPUS [BIDDER ...]   (bidders default: haiku sonnet opus)
# LIMIT in USD, by the CLI's own count: no run starts if what is spent under OUT plus 1.5 times the dearest run so
# far would pass it (the first run always starts; a session cannot pass its CAP).
# Start agents/kostenwaechter.py OUT 0 LIMIT before it as well: it writes OUT/budget.stop at the limit in USD or at the
# first call the account refuses; no session starts after that, and this script ends with 3.
# Exit 0 all runs done (OUT/budget.ende written), 1 a session gave no result, 3 stopped by the cost guard.
set -u
[ $# -ge 6 ] || { echo "usage: $0 OUT N LIMIT CAP_HAIKU CAP_SONNET CAP_OPUS [BIDDER ...]" >&2; exit 2; }
[ -n "${ASE_LAUF:-}" ] || { echo "$0: start it with ASE_REPO/tools/lauf.sh <name> <dir> ..." >&2; exit 2; }
[ -n "${ASE_KOSTEN:-}" ] || { echo "$0: set ASE_KOSTEN to the cost told to the user before this start" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd); mkdir -p "$1"; out=$(cd "$1" && pwd); n=$2; limit=$3
declare -A cap=([haiku]=$4 [sonnet]=$5 [opus]=$6); shift 6
[ $# -gt 0 ] || set -- haiku sonnet opus
for b in "$@"; do [ -n "${cap[$b]:-}" ] || { echo "no cap for bidder $b" >&2; exit 2; }; done
mapfile -t rotation < <(cd "$here" && python3 -c 'import verbund57 as v
for a, b in v.ROTATION: print(v.TASKS[a], v.TASKS[b])') || exit 2
[ "${#rotation[@]}" -eq 3 ] || { echo "no rotation of three tasks" >&2; exit 2; }
spent() { python3 -c 'import json,sys,glob
s = 0.0
for f in glob.glob(sys.argv[1] + "/*/*/run-*/result.json") + glob.glob(sys.argv[1] + "/*/*/run-*/fehler.json"):
    try:
        s += json.load(open(f)).get("total_cost_usd") or 0
    except ValueError:
        pass  # a session that left no JSON (set aside as fehler.json): no cost known, the series goes on
print(f"{s:.4f}")' "$out"; }
rc=0; dearest=0
for i in $(seq 1 "$n"); do
  [ -e "$out/budget.stop" ] && { echo "run $i: stopped by the cost guard" >&2; exit 3; }
  before=$(spent) || exit 1
  python3 -c 'import sys; sys.exit(0 if float(sys.argv[1]) + 1.5 * float(sys.argv[2]) <= float(sys.argv[3]) else 1)' "$before" "$dearest" "$limit" \
    || { echo "run $i: $before USD spent, the dearest run $dearest, limit $limit: not started" >&2; echo "$before USD, Grenze $limit (verbund57_serie.sh vor Lauf $i)" > "$out/budget.stop"; exit 3; }
  for b in "$@"; do
    pids=()
    for pair in "${rotation[@]}"; do
      read -r task other <<< "$pair"
      for arm in ${VERBUND_ARMS:-zusammen getrennt fremd bericht}; do bash "$here/verbund57.sh" "$arm" "$out" "$here/$task" "$here/$other" "$b" "$i" "${cap[$b]}" & pids+=($!); done
    done
    for p in "${pids[@]}"; do wait "$p"; s=$?; [ $s -eq 0 ] || { [ $s -eq 3 ] && rc=3 || { [ $rc -eq 3 ] || rc=1; }; }; done
    [ $rc -eq 3 ] && { echo "run $i: stopped by the cost guard" >&2; exit 3; }
    # a call the account's usage limit refused (HTTP 429): asking on brings nothing (trial 54), whatever the guard has seen so far
    if grep -lE '"api_error_status": *429' "$out"/*/"$b"/run-"$i"/fehler.json > /dev/null 2>&1; then
      echo "run $i: the account's usage limit refused a call, stopped" >&2; echo "Limit des Kontos in Lauf $i (verbund57_serie.sh)" > "$out/budget.stop"; exit 3; fi
  done
  after=$(spent) || exit 1
  dearest=$(python3 -c 'import sys; print(f"{max(float(sys.argv[1]), float(sys.argv[3]) - float(sys.argv[2])):.4f}")' "$dearest" "$before" "$after")
done
touch "$out/budget.ende"; exit $rc
