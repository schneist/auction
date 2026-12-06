#!/usr/bin/env bash
# Runs every stage sequence TASK/belegung-*.folge.json N times on the red fixture TASK/fixture and keeps plan, run, summaries
# and check per run under OUT/<assignment>/run-<i>. Unlike `ase series`, stages may use different models.
# Usage: belegung.sh ASE_REPO N OUT [TASK [ONLY]]   TASK is a directory with fixture/, check.sh and the sequences; default folge/.
# ONLY names one assignment (as in belegung-<ONLY>.folge.json); without it every assignment of TASK runs.
# Exit 0 only if every run could be started and checked (pass or fail). Starts only under ase tools/lauf.sh (ASE_LAUF set), also for
# a single probe run: a run started from the session dies with its time limit or its worker (ase L#8, L#19).
set -u
[ $# -ge 3 ] && [ $# -le 5 ] || { echo "usage: $0 ASE_REPO N OUT [TASK [ONLY]]" >&2; exit 2; }
[ -n "${ASE_LAUF:-}" ] || { echo "$0: start it with ASE_REPO/tools/lauf.sh <name> <dir> $0 ... (detached, once per name)" >&2; exit 2; }
[ -n "${ASE_KOSTEN:-}" ] || { echo "$0: set ASE_KOSTEN to the cost told to the user before this start, e.g. ASE_KOSTEN='0.60 USD, said 07:10' (also for one probe run)" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd); repo=$(cd "$1" && pwd) || exit 2; n=$2; mkdir -p "$3"; out=$(cd "$3" && pwd)
task=$(cd "${4:-$here/folge}" && pwd) || exit 2
[ -d "$task/fixture" ] && [ -f "$task/check.sh" ] || { echo "$task: no fixture/ or check.sh" >&2; exit 2; }
# one sbt at a time per ase checkout: two at once collide on the server socket and neither yields a classpath
mkdir -p "$repo/target"
cp=$(cd "$repo" && flock target/belegung-sbt.lock sbt -batch -error "export runner/Runtime/fullClasspath" | tail -1)
case $cp in *.jar*) ;; *) echo "no classpath from sbt: $cp" >&2; exit 1 ;; esac
ase() { java -cp "$cp" ase.runner.Main "$@"; }
git -C "$repo" rev-parse HEAD > "$out/ase-commit.txt" || exit 1
one() {
  local name=$1 f=$2 i=$3 run="$out/$1/run-$3" tmp work hash outcome=error check=fail t0 t1
  mkdir -p "$run"; tmp=$(mktemp -d); work="$tmp/work"; cp -a "$task/fixture" "$work"
  t0=$(date +%s.%N)
  if ase plan --folge "$f" --out "$run/plan.json" > "$run/plan.txt" 2>&1; then
    hash=$(sed -n 's/^folge-hash \([0-9a-f]\{64\}\)$/\1/p' "$run/plan.txt" | head -1)
    ase run --plan "$run/plan.json" --workspace "$work" --approve "$hash" --record "$run/record.log" \
      --summary "$run/summary.json" --no-ask > "$run/run.txt" 2>&1
    case $? in 0) outcome=done ;; 2) outcome=ask ;; 3) outcome=aborted ;; esac
  fi
  t1=$(date +%s.%N)
  if [ "$outcome" != error ] && bash "$task/check.sh" "$work" "$outcome" > "$run/check.txt" 2>&1; then check=ok; fi
  printf '{"outcome":"%s","check":"%s","wallSeconds":%s}\n' "$outcome" "$check" "$(echo "$t1 - $t0" | bc)" > "$run/run.json"
  echo "$name run $i: $outcome, check $check" >&2; rm -rf "$tmp"
}
only=${5:-}
[ -z "$only" ] || [ -f "$task/belegung-$only.folge.json" ] || { echo "$task: no belegung-$only.folge.json" >&2; exit 2; }
rc=0
for f in "$task"/belegung-${only:-*}.folge.json; do
  name=$(basename "$f" .folge.json); name=${name#belegung-}
  for i in $(seq 1 "$n"); do one "$name" "$f" "$i" & done; wait
  [ "$(ls "$out/$name"/run-*/run.json 2>/dev/null | wc -l)" -eq "$n" ] || rc=1
  grep -l '"outcome":"error"' "$out/$name"/run-*/run.json > /dev/null 2>&1 && rc=1
done
exit $rc
