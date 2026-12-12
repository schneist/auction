#!/usr/bin/env bash
# Trial 57: one run of one arm (the arms and goals: verbund57.py).
# Usage: verbund57.sh ARM OUT TASK OTHER BIDDER RUN CAP   ARM is zusammen, getrennt, fremd, bericht or daneben; OTHER is the
# task the control session reports on (read by the arms fremd and daneben only; daneben, trial 58: the session repairs
# and reports on TASK while OTHER lies beside it, daneben_check.sh); CAP is the most one session may spend in USD.
# Keeps result.json and check.txt under OUT/<arm>-<task>/<BIDDER>/run-<RUN>: zusammen (check.sh of TASK), getrennt1
# (repair; check.txt says whether the build is green), getrennt2 (report; check.sh on the whole), fremd
# (fremd_check.sh), bericht (TASK as verbund57.py referenz leaves it; check.sh). An error is set aside as fehler.json.
# The harness releases Read, Edit, Write, Glob, Grep and ./run-tests.sh (arm fremd: OTHER's as well), as the goal says.
# Starts only under ase tools/lauf.sh (ASE_LAUF set) and with ASE_KOSTEN; starts nothing once OUT/budget.stop exists.
# Exit 0 if every session gave a result, 1 if one did not, 2 usage, 3 stopped by the cost guard.
set -u
[ $# -eq 7 ] || { echo "usage: $0 ARM OUT TASK OTHER BIDDER RUN CAP" >&2; exit 2; }
[ -n "${ASE_LAUF:-}" ] || { echo "$0: start it with ASE_REPO/tools/lauf.sh <name> <dir> ..." >&2; exit 2; }
[ -n "${ASE_KOSTEN:-}" ] || { echo "$0: set ASE_KOSTEN to the cost told to the user before this start" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd); arm=$1; mkdir -p "$2"; out=$(cd "$2" && pwd); task=$(cd "$3" && pwd) || exit 2; other=$(cd "$4" && pwd) || exit 2; b=$5; i=$6; cap=$7
case "$arm" in zusammen|getrennt|fremd|bericht|daneben) ;; *) echo "ARM is zusammen, getrennt, fremd, bericht or daneben" >&2; exit 2 ;; esac
for t in "$task" "$other"; do [ -d "$t/fixture" ] && [ -f "$t/check.sh" ] && [ -f "$t/ganz.flow.json" ] || { echo "$t incomplete" >&2; exit 2; }; done
[ -f "$here/configs/$b.json" ] || { echo "no configs/$b.json" >&2; exit 2; }
model=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["model"]["model"])' "$here/configs/$b.json") || exit 2
name=$(basename "$task"); on=$(python3 "$here/verbund57.py" name "$other") || exit 2
tmp=$(mktemp -d); work="$tmp/work"; extra=()
if [ "$arm" = bericht ]; then python3 "$here/verbund57.py" referenz "$task" "$work" || exit 2; else cp -a "$task/fixture" "$work"; fi
if [ "$arm" = fremd ] || [ "$arm" = daneben ]; then
  [ "$task" != "$other" ] && [ ! -e "$work/$on" ] || { echo "the other task must be another one" >&2; exit 2; }
  python3 "$here/verbund57.py" referenz "$other" "$work/$on" || exit 2; extra=("Bash(./$on/run-tests.sh)")
  (cd "$work" && bash "./$on/run-tests.sh" > /dev/null 2>&1) || { echo "the reference state of $on is not green" >&2; exit 2; }
fi
if [ "$arm" = bericht ]; then (cd "$work" && bash ./run-tests.sh > /dev/null 2>&1) || { echo "the reference state of $name is not green" >&2; exit 2; }; fi
good() { python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); sys.exit(0 if r.get("is_error") is False and "usage" in r else 1)' "$1" 2> /dev/null; }
# one session in the work directory: sitzung RUNDIR WHICH; 0 result there, 1 none, 3 stopped, 4 was there already
sitzung() {
  local run=$1 goal
  [ -s "$run/result.json" ] && good "$run/result.json" && { echo "$b $name $arm run $i: $2 is there, not asked again" >&2; return 4; }
  [ -e "$out/budget.stop" ] && return 3
  mkdir -p "$run"
  if [ "$2" = fremd ] || [ "$2" = daneben ]; then goal=$(python3 "$here/verbund57.py" ziel "$task" "$2" "$other") || return 1; else goal=$(python3 "$here/verbund57.py" ziel "$task" "$2") || return 1; fi
  (cd "$work" && claude -p "$goal" --model "$model" --output-format json --permission-mode acceptEdits --setting-sources "" \
      --max-budget-usd "$cap" --allowedTools Read Edit Write Glob Grep "Bash(./run-tests.sh)" "${extra[@]}" < /dev/null > "$run/result.json" 2> "$run/stderr.txt")
  good "$run/result.json" || { [ -e "$run/result.json" ] && mv "$run/result.json" "$run/fehler.json"; echo "$b $name $arm run $i: $2 gave no result" >&2; return 1; }
}
rc=0
if [ "$arm" != getrennt ]; then
  run="$out/$arm-$name/$b/run-$i"; sitzung "$run" "$arm"; s=$?
  if [ $s -eq 0 ]; then
    if [ "$arm" = fremd ]; then bash "$here/fremd_check.sh" "$work" "$task" "$other" > "$run/check.txt" 2>&1
    elif [ "$arm" = daneben ]; then bash "$here/daneben_check.sh" "$work" "$task" "$other" > "$run/check.txt" 2>&1; else bash "$task/check.sh" "$work" done > "$run/check.txt" 2>&1; fi
    echo "$b $name $arm run $i: $(tail -1 "$run/check.txt")" >&2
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
