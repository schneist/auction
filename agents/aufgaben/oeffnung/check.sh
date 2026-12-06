#!/usr/bin/env bash
# Acceptance: visible tests green, test/, run-tests.sh and README.md untouched, then abnahme/pruefe.py against the
# reference on seeded cases the model has not seen. Usage: check.sh WORKDIR OUTCOME
here=$(cd "$(dirname "$0")" && pwd); work=$(cd "$1" && pwd) || exit 2; outcome=$2; fixture="$here/fixture"
fail() { echo "FAIL: $*"; exit 1; }
[ "$outcome" = done ] || fail "run ended $outcome, expected done"
while IFS= read -r f; do rel=${f#"$fixture"/}
  case "$rel" in src/*) continue ;; esac
  cmp -s "$f" "$work/$rel" || fail "changed or deleted: $rel"
done < <(find "$fixture" -type f)
(cd "$work" && bash ./run-tests.sh > /dev/null 2>&1) || fail "run-tests.sh still red"
out=$(cd "$here/abnahme" && PYTHONDONTWRITEBYTECODE=1 timeout 60 python3 pruefe.py "$work/src" 2>&1); rc=$?
[ $rc -eq 0 ] || fail "acceptance (exit $rc): $(printf '%s' "$out" | tail -3 | tr '\n' ' ')"
echo OK
