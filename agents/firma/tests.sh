#!/usr/bin/env bash
# The tests of auction, all of them, in three groups at a time as ase tools/auction-commit.sh runs them; then the checks of the solver part of the
# evaluation (proben.py). Keeps the state in stand/tests.sha256. Exit 0 only if every collected test ran and none failed.
set -uo pipefail
cd "$(dirname "$0")/../.." || exit 2
export PYTHONDONTWRITEBYTECODE=1
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
g() { python3 -m pytest -q -p no:cacheprovider "${@:2}" > "$t/$1" 2>&1; echo $? > "$t/$1.rc"; }
lang=tests/test_benders.py
g 1 $lang -k gap_setting & g 2 $lang -k "not gap_setting" & g 3 --ignore=$lang & wait
soll=$(python3 -m pytest --collect-only -q -p no:cacheprovider 2> /dev/null | sed -n 's/^\([0-9][0-9]*\) tests\{0,1\} collected.*/\1/p')
ist=0; rc=0
for f in "$t"/?; do
  z=$(tail -1 "$f"); echo "pytest: $z"; [ "$(cat "$f.rc")" = 0 ] || { rc=1; tail -20 "$f"; }
  for n in $(grep -oE '[0-9]+ (passed|skipped|xfailed|xpassed)' <<< "$z" | grep -oE '[0-9]+'); do ist=$((ist + n)); done
done
echo "pytest: $ist of ${soll:-?} collected tests ran"
[ "$rc" = 0 ] && [ "$ist" -gt 0 ] && [ "$ist" = "$soll" ] || { echo "tests: RED"; exit 1; }
python3 agents/firma/proben.py || { echo "tests: RED, proben.py"; exit 1; }
python3 agents/firma/pruefen.py stand tests && echo "tests: green"
