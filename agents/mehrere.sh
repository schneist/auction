#!/usr/bin/env bash
# Trial 31: several orders one after another in ONE session of the model's own agent loop (as eigen.sh, without ase).
# The work directory holds auftrag-1 .. auftrag-j, each a copy of TASK/fixture; the goal lists the orders with the
# goal text of each task, its paths moved into the order's directory. Keeps result.json (as the CLI prints it),
# orders.txt (the tasks in their order) and check-<k>.txt per order under OUT.
# Usage: mehrere.sh OUT BIDDER CAP TASK [TASK ...]   CAP is the most the session may spend in USD (--max-budget-usd).
# Starts only under ase tools/lauf.sh (ASE_LAUF set) and with ASE_KOSTEN, the cost told to the user before.
# Exit 0 if the session gave a result and every order could be checked (pass or fail), 1 if not, 2 usage.
set -u
[ $# -ge 4 ] || { echo "usage: $0 OUT BIDDER CAP TASK [TASK ...]" >&2; exit 2; }
[ -n "${ASE_LAUF:-}" ] || { echo "$0: start it with ASE_REPO/tools/lauf.sh <name> <dir> ..." >&2; exit 2; }
[ -n "${ASE_KOSTEN:-}" ] || { echo "$0: set ASE_KOSTEN to the cost told to the user before this start" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd); mkdir -p "$1"; out=$(cd "$1" && pwd); b=$2; cap=$3; shift 3
[ -f "$here/configs/$b.json" ] || { echo "configs/$b.json missing" >&2; exit 2; }
model=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["model"]["model"])' "$here/configs/$b.json") || exit 2
tmp=$(mktemp -d); work="$tmp/work"; mkdir "$work"; tasks=(); allowed=(); k=0
goal="In diesem Verzeichnis liegen $# Aufträge, je einer in einem Unterverzeichnis auftrag-<k>. Erledige sie nacheinander in der Reihenfolge ihrer Nummern, jeden vollständig, bevor du den nächsten beginnst. Die Aufträge sind unabhängig voneinander. Als Befehl freigegeben sind nur die Testläufe, genau in der Form ./auftrag-<k>/run-tests.sh aus diesem Verzeichnis (ohne cd, ohne absoluten Pfad, ohne bash davor)."
: > "$out/orders.txt"
for t in "$@"; do
  task=$(cd "$t" && pwd) || exit 2; k=$((k+1))
  [ -d "$task/fixture" ] && [ -f "$task/check.sh" ] && [ -f "$task/ganz.flow.json" ] || { echo "$task incomplete" >&2; exit 2; }
  cp -a "$task/fixture" "$work/auftrag-$k"; tasks+=("$task"); allowed+=("Bash(./auftrag-$k/run-tests.sh)" "Bash($work/auftrag-$k/run-tests.sh)"); echo "$task" >> "$out/orders.txt"
  g=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["term"]["steps"][0]["goal"].replace("./run-tests.sh", "./auftrag-%s/run-tests.sh" % sys.argv[2]))' "$task/ganz.flow.json" "$k") || exit 2
  goal="$goal

Auftrag $k (Verzeichnis auftrag-$k; src/, die Tests und REPORT.md liegen dort): $g"
done
(cd "$work" && claude -p "$goal" --model "$model" --output-format json --permission-mode acceptEdits --setting-sources "" \
    --max-budget-usd "$cap" --allowedTools Read Edit Write Glob Grep "${allowed[@]}" < /dev/null > "$out/result.json" 2> "$out/stderr.txt")
[ -s "$out/result.json" ] || { echo "$b $out: no result" >&2; rm -rf "$tmp"; exit 1; }
k=0; line="$b $(basename "$out"):"
for task in "${tasks[@]}"; do k=$((k+1)); c=fail
  if bash "$task/check.sh" "$work/auftrag-$k" done > "$out/check-$k.txt" 2>&1; then c=ok; fi
  line="$line $c"
done
echo "$line" >&2; rm -rf "$tmp"; exit 0
