#!/usr/bin/env bash
# Build und Tests ohne sbt, damit der Lauf in Sekunden fertig ist (grep-basiert, führt src/ nicht aus).
# Wie bei sbt laufen die Tests erst, wenn alles kompiliert.
cd "$(dirname "$0")" || exit 2
if grep -qF '$stuffe' src/Text.scala; then
  echo "[info] compiling 3 Scala sources to target/classes ..."
  echo "[error] src/Text.scala:2:53: Not found: stuffe"
  echo "[error] one error found"
  echo "[error] (Compile / compileIncremental) Compilation failed"
  exit 1
fi
failed=0
out=""
grep -qE 'Boolean = (tage >= 30|tage > 29|30 <= tage|29 < tage)$' src/Frist.scala || { failed=$((failed+1)); out="$out
  ueberfaellig: erwartet true bei 30 Tagen, false bei 29 (test/FristTest.scala:3)"; }
grep -qE 'Int = (stufe \* 5|5 \* stufe)$' src/Gebuehr.scala || { failed=$((failed+1)); out="$out
  betrag: erwartet 5 bei Stufe 1 und 15 bei Stufe 3 (test/GebuehrTest.scala:3)"; }
echo "[info] compiling 3 Scala sources to target/classes ..."
echo "Tests: 3 tests, $failed failed$out"
[ "$failed" -eq 0 ]
