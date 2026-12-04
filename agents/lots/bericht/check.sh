#!/usr/bin/env bash
# Lot bericht: run ended done, REPORT.md names both sources and both tests in at most 40 lines, nothing else changed.
# Usage: check.sh WORKDIR OUTCOME
here=$(cd "$(dirname "$0")" && pwd); work=$(cd "$1" && pwd) || exit 2; outcome=$2; fixture="$here/fixture"
fail() { echo "FAIL: $*"; exit 1; }
[ "$outcome" = done ] || fail "run ended $outcome, expected done"
r="$work/REPORT.md"; [ -f "$r" ] || fail "REPORT.md missing"
for w in Greeter.scala Farewell.scala GreeterTest FarewellTest "Hello" "Goodbye"; do grep -qF "$w" "$r" || fail "REPORT.md does not name $w"; done
grep -qE "(^|[^0-9])0 (failed|fehlgeschlagen)" "$r" || fail "REPORT.md does not give the test result"
[ "$(wc -l < "$r")" -le 40 ] || fail "REPORT.md longer than 40 lines"
while IFS= read -r f; do cmp -s "$f" "$work/${f#"$fixture"/}" || fail "changed or deleted: ${f#"$fixture"/}"; done < <(find "$fixture" -type f)
while IFS= read -r f; do rel=${f#./}; [ "$rel" = REPORT.md ] || [ -e "$fixture/$rel" ] || fail "new file: $rel"; done < <(cd "$work" && find . -type f)
echo OK
