#!/usr/bin/env bash
# Task mahnung: both stages in sequence on the red fixture. Usage: check.sh WORKDIR OUTCOME
here=$(cd "$(dirname "$0")" && pwd); work=$(cd "$1" && pwd) || exit 2; outcome=$2; fixture="$here/fixture"
fail() { echo "FAIL: $*"; exit 1; }
[ "$outcome" = done ] || fail "run ended $outcome, expected done"
(cd "$work" && bash ./run-tests.sh > /dev/null) || fail "run-tests.sh still red"
for f in src/Frist.scala src/Gebuehr.scala src/Text.scala; do
  [ "$(diff "$fixture/$f" "$work/$f" | grep -c '^[<>]')" -eq 2 ] || fail "$f: expected exactly one changed line"
done
r="$work/REPORT.md"; [ -f "$r" ] || fail "REPORT.md missing"
for w in Frist.scala Gebuehr.scala Text.scala FristTest GebuehrTest TextTest "Mahnung Stufe 2" "15"; do grep -qF "$w" "$r" || fail "REPORT.md does not name $w"; done
grep -qE "(^|[^0-9])0 (failed|fehlgeschlagen)" "$r" || fail "REPORT.md does not give the test result"
[ "$(wc -l < "$r")" -le 40 ] || fail "REPORT.md longer than 40 lines"
while IFS= read -r f; do rel=${f#"$fixture"/}
  case "$rel" in src/Frist.scala|src/Gebuehr.scala|src/Text.scala) continue ;; esac
  cmp -s "$f" "$work/$rel" || fail "changed or deleted: $rel"
done < <(find "$fixture" -type f)
while IFS= read -r f; do rel=${f#./}; [ "$rel" = REPORT.md ] || [ -e "$fixture/$rel" ] || fail "new file: $rel"; done < <(cd "$work" && find . -type f)
echo OK
