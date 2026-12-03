#!/usr/bin/env bash
# Lot reparatur: run ended done, tests green, exactly one line changed in each of the two sources, nothing else.
# Usage: check.sh WORKDIR OUTCOME
here=$(cd "$(dirname "$0")" && pwd); work=$(cd "$1" && pwd) || exit 2; outcome=$2; fixture="$here/fixture"
fail() { echo "FAIL: $*"; exit 1; }
[ "$outcome" = done ] || fail "run ended $outcome, expected done"
(cd "$work" && bash ./run-tests.sh > /dev/null) || fail "run-tests.sh still red"
for f in src/Greeter.scala src/Farewell.scala; do
  [ "$(diff "$fixture/$f" "$work/$f" | grep -c '^[<>]')" -eq 2 ] || fail "$f: expected exactly one changed line"
done
while IFS= read -r f; do rel=${f#"$fixture"/}
  case "$rel" in src/Greeter.scala|src/Farewell.scala) continue ;; esac
  cmp -s "$f" "$work/$rel" || fail "changed or deleted: $rel"
done < <(find "$fixture" -type f)
while IFS= read -r f; do [ -e "$fixture/${f#./}" ] || fail "new file: ${f#./}"; done < <(cd "$work" && find . -type f)
echo OK
