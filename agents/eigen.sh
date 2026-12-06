#!/usr/bin/env bash
# The model with its own agent loop, without ase: `claude -p` in a copy of TASK/fixture with read, edit, write and
# ./run-tests.sh, the goal of TASK/goal.txt (or of TASK/ganz.flow.json), checked by TASK/check.sh. Keeps result.json (as the CLI prints it) and
# check.txt per run under OUT/<bidder>/run-<i>. No envelope and no approval: a measurement next to the stage flows only.
# Usage: eigen.sh N OUT TASK BIDDER   BIDDER names configs/<BIDDER>.json. Starts only under ase tools/lauf.sh (ASE_LAUF set).
# Exit 0 if every run could be started and checked (pass or fail), 1 if a run gave no result, 2 usage.
set -u
[ $# -eq 4 ] || { echo "usage: $0 N OUT TASK BIDDER" >&2; exit 2; }
[ -n "${ASE_LAUF:-}" ] || { echo "$0: start it with ASE_REPO/tools/lauf.sh <name> <dir> $0 ..." >&2; exit 2; }
[ -n "${ASE_KOSTEN:-}" ] || { echo "$0: set ASE_KOSTEN to the cost told to the user before this start, e.g. ASE_KOSTEN='0.60 USD, said 07:10' (also for one probe run)" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd); n=$1; mkdir -p "$2"; out=$(cd "$2" && pwd); task=$(cd "$3" && pwd) || exit 2; b=$4
[ -d "$task/fixture" ] && [ -f "$task/check.sh" ] && { [ -f "$task/goal.txt" ] || [ -f "$task/ganz.flow.json" ]; } && [ -f "$here/configs/$b.json" ] || { echo "$task or configs/$b.json incomplete" >&2; exit 2; }
model=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["model"]["model"])' "$here/configs/$b.json") || exit 2
if [ -f "$task/goal.txt" ]; then goal=$(cat "$task/goal.txt"); else
  goal=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["term"]["steps"][0]["goal"])' "$task/ganz.flow.json") || exit 2; fi
one() {
  local run="$out/$b/run-$1" tmp work check=fail; mkdir -p "$run"; tmp=$(mktemp -d); work="$tmp/work"; cp -a "$task/fixture" "$work"
  (cd "$work" && claude -p "$goal" --model "$model" --output-format json --permission-mode acceptEdits --setting-sources "" \
      --allowedTools Read Edit Write Glob Grep "Bash(./run-tests.sh)" < /dev/null > "$run/result.json" 2> "$run/stderr.txt")
  [ -s "$run/result.json" ] || { echo "$b run $1: no result" >&2; rm -rf "$tmp"; return 1; }
  if bash "$task/check.sh" "$work" done > "$run/check.txt" 2>&1; then check=ok; fi
  echo "$b run $1: check $check" >&2; rm -rf "$tmp"
}
rc=0; pids=(); for i in $(seq 1 "$n"); do one "$i" & pids+=($!); done; for p in "${pids[@]}"; do wait "$p" || rc=1; done; exit $rc
