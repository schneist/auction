#!/usr/bin/env bash
# Trial 56: one run of one arm. Arm zusammen: one session of the model's own loop repairs and reports (as eigen.sh).
# Arm getrennt: a first session repairs, a second fresh session reports in the work directory the first one left.
# Usage: verbund.sh ARM OUT TASK BIDDER RUN CAP   ARM is zusammen or getrennt; CAP is the most one session may spend
# in USD (--max-budget-usd). Keeps result.json and check.txt under OUT/zusammen-<task>/<BIDDER>/run-<RUN>, or under
# OUT/getrennt1-<task>/... (repair; check.txt says whether the build is green) and OUT/getrennt2-<task>/... (report;
# check.txt is TASK/check.sh on the whole). A session that ended in an error is set aside as fehler.json.
# Starts only under ase tools/lauf.sh (ASE_LAUF set) and with ASE_KOSTEN; starts nothing once OUT/budget.stop exists.
# Exit 0 if every session gave a result, 1 if one did not, 2 usage, 3 stopped by the cost guard.
set -u
[ $# -eq 6 ] || { echo "usage: $0 ARM OUT TASK BIDDER RUN CAP" >&2; exit 2; }
[ -n "${ASE_LAUF:-}" ] || { echo "$0: start it with ASE_REPO/tools/lauf.sh <name> <dir> ..." >&2; exit 2; }
[ -n "${ASE_KOSTEN:-}" ] || { echo "$0: set ASE_KOSTEN to the cost told to the user before this start" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd); arm=$1; mkdir -p "$2"; out=$(cd "$2" && pwd); task=$(cd "$3" && pwd) || exit 2; b=$4; i=$5; cap=$6
[ "$arm" = zusammen ] || [ "$arm" = getrennt ] || { echo "ARM is zusammen or getrennt" >&2; exit 2; }
[ -d "$task/fixture" ] && [ -f "$task/check.sh" ] && [ -f "$task/ganz.flow.json" ] && [ -f "$here/configs/$b.json" ] || { echo "$task or configs/$b.json incomplete" >&2; exit 2; }
model=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["model"]["model"])' "$here/configs/$b.json") || exit 2
name=$(basename "$task"); tmp=$(mktemp -d); work="$tmp/work"; cp -a "$task/fixture" "$work"
good() { python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); sys.exit(0 if r.get("is_error") is False and "usage" in r else 1)' "$1" 2> /dev/null; }
# one session in the work directory: sitzung RUNDIR WHICH; 0 result there, 1 none, 3 stopped
sitzung() {
  local run=$1 goal
  [ -s "$run/result.json" ] && good "$run/result.json" && { echo "$b $name $arm run $i: $2 is there, not asked again" >&2; return 4; }
  [ -e "$out/budget.stop" ] && return 3
  mkdir -p "$run"; goal=$(python3 "$here/verbund.py" ziel "$task" "$2") || return 1
  (cd "$work" && claude -p "$goal" --model "$model" --output-format json --permission-mode acceptEdits --setting-sources "" \
      --max-budget-usd "$cap" --allowedTools Read Edit Write Glob Grep "Bash(./run-tests.sh)" < /dev/null > "$run/result.json" 2> "$run/stderr.txt")
  good "$run/result.json" || { [ -e "$run/result.json" ] && mv "$run/result.json" "$run/fehler.json"; echo "$b $name $arm run $i: $2 gave no result" >&2; return 1; }
}
rc=0
if [ "$arm" = zusammen ]; then
  run="$out/zusammen-$name/$b/run-$i"; sitzung "$run" zusammen; s=$?
  if [ $s -eq 0 ]; then bash "$task/check.sh" "$work" done > "$run/check.txt" 2>&1; echo "$b $name zusammen run $i: $(tail -1 "$run/check.txt")" >&2
  elif [ $s -ne 4 ]; then rc=$s; fi
else
  r1="$out/getrennt1-$name/$b/run-$i"; r2="$out/getrennt2-$name/$b/run-$i"
  # a pair is asked again as a whole: the second session needs the work directory of the first
  if [ -s "$r1/result.json" ] && good "$r1/result.json" && { [ -s "$r2/result.json" ] && good "$r2/result.json" || grep -q '^FAIL' "$r1/check.txt" 2> /dev/null; }; then
    echo "$b $name getrennt run $i: is there, not asked again" >&2
  else
    rm -f "$r1/result.json" "$r1/check.txt" "$r2/result.json" "$r2/check.txt"
    sitzung "$r1" reparatur; s=$?
    if [ $s -ne 0 ]; then rc=$s
    elif ! (cd "$work" && bash ./run-tests.sh > /dev/null 2>&1); then echo "FAIL: run-tests.sh still red after the repair session" > "$r1/check.txt"; echo "$b $name getrennt run $i: repair not green, no report session" >&2
    else
      { [ -e "$work/REPORT.md" ] && echo "note: REPORT.md written by the repair session"; echo OK; } > "$r1/check.txt"
      sitzung "$r2" bericht; s=$?
      if [ $s -eq 0 ]; then bash "$task/check.sh" "$work" done > "$r2/check.txt" 2>&1; echo "$b $name getrennt run $i: $(tail -1 "$r2/check.txt")" >&2; else rc=$s; fi
    fi
  fi
fi
rm -rf "$tmp"; exit $rc
