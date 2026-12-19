#!/usr/bin/env bash
# L#79: the cost guard started on a folder that does not exist yet makes it, writes budget.txt and ends with exit 0 at
# budget.ende. Exit 0: green; 1: red (named). No model calls.
set -u
here=$(cd "$(dirname "$0")" && pwd); T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
python3 "$here/kostenwaechter.py" "$T/serie/neu" 0 1 > "$T/out" 2>&1 & pid=$!
for _ in $(seq 1 20); do [ -e "$T/serie/neu/budget.txt" ] && break; sleep 0.5; done
if [ ! -e "$T/serie/neu/budget.txt" ]; then echo "rot  kein budget.txt: $(tail -1 "$T/out")" >&2; kill "$pid" 2> /dev/null; exit 1; fi
touch "$T/serie/neu/budget.ende"
wait "$pid"; rc=$?
if [ "$rc" -ne 0 ]; then echo "rot  Exit $rc: $(tail -1 "$T/out")" >&2; exit 1; fi
echo "ok   Ordner angelegt, budget.txt geschrieben, Ende mit Exit 0"
