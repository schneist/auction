#!/usr/bin/env bash
# Carries out one order stage by stage, each stage repeated until it is accepted (trial 13).
# Usage: bis-abnahme.sh ASE_REPO OUT TASK ASSIGNMENT [MAX]
#   TASK        directory with fixture/, check.sh and belegung-<ASSIGNMENT>.folge.json (as for belegung.sh)
#   MAX         attempts per stage at most, default 6
# Every attempt of a stage starts from the workspace as the stage before left it; a failed attempt is
# thrown away. Writes OUT/<stage>/attempt-<k>/ (plan, run, record, summary) and OUT/result.json:
# per stage the attempts and whether it was accepted, and the check of the whole order at the end.
# Exit 0 if the order ran to an end (accepted or given up after MAX), 1 if a run could not be started, 2 usage.
# Starts only under ase tools/lauf.sh (ASE_LAUF set), as belegung.sh.
set -u
[ $# -eq 4 ] || [ $# -eq 5 ] || { echo "usage: $0 ASE_REPO OUT TASK ASSIGNMENT [MAX]" >&2; exit 2; }
[ -n "${ASE_LAUF:-}" ] || { echo "$0: start it with ASE_REPO/tools/lauf.sh <name> <dir> $0 ... (detached, once per name)" >&2; exit 2; }
[ -n "${ASE_KOSTEN:-}" ] || { echo "$0: set ASE_KOSTEN to the cost told to the user before this start, e.g. ASE_KOSTEN='0.60 USD, said 07:10' (also for one probe run)" >&2; exit 2; }
repo=$(cd "$1" && pwd) || exit 2; mkdir -p "$2"; out=$(cd "$2" && pwd); task=$(cd "$3" && pwd) || exit 2; asg=$4; max=${5:-6}
folge="$task/belegung-$asg.folge.json"
[ -d "$task/fixture" ] && [ -f "$task/check.sh" ] && [ -f "$folge" ] || { echo "$task: no fixture/, check.sh or belegung-$asg.folge.json" >&2; exit 2; }
mkdir -p "$repo/target"
cp=$(cd "$repo" && flock target/belegung-sbt.lock sbt -batch -error "export runner/Runtime/fullClasspath" | tail -1)
case $cp in *.jar*) ;; *) echo "no classpath from sbt: $cp" >&2; exit 1 ;; esac
ase() { java -cp "$cp" ase.runner.Main "$@"; }
git -C "$repo" rev-parse HEAD > "$out/ase-commit.txt" || exit 1
tmp=$(mktemp -d); work="$tmp/work"; cp -a "$task/fixture" "$work"
# one sequence file per stage, with the paths of the original made absolute
python3 - "$folge" "$out" <<'PY' || exit 1
import json, sys
from pathlib import Path
src = Path(sys.argv[1]); f = json.loads(src.read_text(encoding="utf-8"))
names = []
for st in f["stufen"]:
    one = dict(st, **{k: str((src.parent / st[k]).resolve()) for k in ("flow", "envelope", "config")})
    d = Path(sys.argv[2]) / st["name"]; d.mkdir(parents=True, exist_ok=True)
    (d / "stufe.folge.json").write_text(json.dumps(dict(f, stufen=[one]), indent=2) + "\n", encoding="utf-8")
    names.append(st["name"])
(Path(sys.argv[2]) / "stages.txt").write_text("\n".join(names) + "\n", encoding="utf-8")
PY
stages_json=""; given_up=0
while read -r stage; do
  k=0; done_=false
  while [ "$k" -lt "$max" ] && [ "$done_" = false ]; do
    k=$((k + 1)); run="$out/$stage/attempt-$k"; mkdir -p "$run"; try="$tmp/try"; rm -rf "$try"; cp -a "$work" "$try"
    ase plan --folge "$out/$stage/stufe.folge.json" --out "$run/plan.json" > "$run/plan.txt" 2>&1 || { echo "$stage attempt $k: plan failed" >&2; rm -rf "$tmp"; exit 1; }
    hash=$(sed -n 's/^folge-hash \([0-9a-f]\{64\}\)$/\1/p' "$run/plan.txt" | head -1)
    ase run --plan "$run/plan.json" --workspace "$try" --approve "$hash" --record "$run/record.log" --summary "$run/summary.json" --no-ask > "$run/run.txt" 2>&1
    rc=$?
    [ -f "$run/summary-$stage.json" ] || { echo "$stage attempt $k: no summary (exit $rc)" >&2; rm -rf "$tmp"; exit 1; }
    if [ "$rc" -eq 0 ]; then done_=true; rm -rf "$work"; mv "$try" "$work"; fi
    echo "$stage attempt $k: exit $rc" >&2
  done
  stages_json="$stages_json${stages_json:+,}{\"stage\":\"$stage\",\"attempts\":$k,\"accepted\":$done_}"
  [ "$done_" = true ] || { given_up=1; break; }
done < "$out/stages.txt"
check=fail
if [ "$given_up" -eq 0 ] && bash "$task/check.sh" "$work" done > "$out/check.txt" 2>&1; then check=ok; fi
printf '{"assignment":"%s","stages":[%s],"check":"%s"}\n' "$asg" "$stages_json" "$check" > "$out/result.json"
echo "order: check $check" >&2; rm -rf "$tmp"
exit 0
