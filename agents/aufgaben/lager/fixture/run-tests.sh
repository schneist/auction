#!/usr/bin/env bash
# Build und Tests ohne sbt, damit der Lauf in Sekunden fertig ist (grep-basiert, führt src/ nicht aus).
# Wie bei sbt laufen die Tests erst, wenn alles kompiliert.
cd "$(dirname "$0")" || exit 2
if grep -qF -- '- reserivert' src/Bestand.scala; then
  echo "[info] compiling 5 Scala sources to target/classes ..."
  echo "[error] src/Bestand.scala:2:60: Not found: reserivert"
  echo "[error] one error found"
  echo "[error] (Compile / compileIncremental) Compilation failed"
  exit 1
fi
failed=0
out=""
grep -qF 's"$name: $preis EUR"' src/Etikett.scala || { failed=$((failed+1)); out="$out
  text: erwartet \"Schraube: 3 EUR\" (test/EtikettTest.scala:3)"; }
echo "[info] compiling 5 Scala sources to target/classes ..."
echo "Tests: 5 tests, $failed failed$out"
[ "$failed" -eq 0 ]
