#!/usr/bin/env bash
# Any other agent on the tasks of eigen.sh: CMD ARG... runs in a copy of TASK/fixture, with the goal of TASK/goal.txt in
# place of every argument {goal} (appended as last argument if none is named), checked by TASK/check.sh. For agents this
# repository has no CLI for (another vendor, an open model). Runs one after the other; keeps stdout.txt, stderr.txt,
# seconds.txt, exit.txt, check.txt and the work copy under OUT/<name>/run-<i>, so OUT can lie where the agent may write.
# Usage: fremd.sh N OUT TASK NAME CMD [ARG...]   Starts only under ase tools/lauf.sh (ASE_LAUF set).
# Exit 0 if every run was started and checked (pass or fail), 1 if CMD could not be started in a run, 2 usage.
set -u
[ $# -ge 5 ] || { echo "usage: $0 N OUT TASK NAME CMD [ARG...]" >&2; exit 2; }
[ -n "${ASE_LAUF:-}" ] || { echo "$0: start it with ASE_REPO/tools/lauf.sh <name> <dir> $0 ..." >&2; exit 2; }
[ -n "${ASE_KOSTEN:-}" ] || { echo "$0: set ASE_KOSTEN to the cost told to the user before this start, e.g. ASE_KOSTEN='0.60 USD, said 07:10' (also for one probe run)" >&2; exit 2; }
n=$1; mkdir -p "$2"; out=$(cd "$2" && pwd); task=$(cd "$3" && pwd) || exit 2; name=$4; shift 4
[ -d "$task/fixture" ] && [ -f "$task/check.sh" ] && [ -f "$task/goal.txt" ] || { echo "$task incomplete" >&2; exit 2; }
goal=$(cat "$task/goal.txt"); cmd=(); named=no
for a in "$@"; do if [ "$a" = "{goal}" ]; then cmd+=("$goal"); named=yes; else cmd+=("$a"); fi; done
[ $named = yes ] || cmd+=("$goal")
rc=0
for i in $(seq 1 "$n"); do
  run="$out/$name/run-$i"; work="$run/work"; check=fail
  [ ! -e "$run" ] || { echo "$run exists" >&2; exit 2; }
  mkdir -p "$run"; cp -a "$task/fixture" "$work"; start=$(date +%s.%N)
  (cd "$work" && "${cmd[@]}" < /dev/null > "$run/stdout.txt" 2> "$run/stderr.txt"); code=$?
  python3 -c 'import sys,time; print(round(time.time()-float(sys.argv[1]),1))' "$start" > "$run/seconds.txt"; echo $code > "$run/exit.txt"
  if [ $code -eq 126 ] || [ $code -eq 127 ]; then echo "$name run $i: command not started (exit $code)" >&2; rc=1; continue; fi
  if bash "$task/check.sh" "$work" done > "$run/check.txt" 2>&1; then check=ok; fi
  echo "$name run $i: exit $code, check $check, $(cat "$run/seconds.txt") s" >&2
done
exit $rc
