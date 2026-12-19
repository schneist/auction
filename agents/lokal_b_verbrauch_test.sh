#!/usr/bin/env bash
# round63/lokal-b.sh starts only with a fresh reading of /usage in ASE_VERBRAUCH (ase L#84). A fake claude in PATH counts
# the calls; no model call. Exit 0: 6 probes green; 1: one red (named).
set -u
here=$(cd "$(dirname "$0")" && pwd); T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; rc=0; export T
cat > "$T/claude" <<'C'
#!/usr/bin/env bash
echo x >> "$T/calls"; echo '{"is_error": false, "result": "{}", "total_cost_usd": 0}'
C
chmod +x "$T/claude"; mkdir -p "$T/f/prompts"; g=$(head -1 "$here/round63/faelle-gross-pivot-16.txt")
for c in kein-rabatt-0-k0-pivot kein-rabatt-0-k0-ohne-regel "$g"; do echo frage > "$T/f/prompts/$c.txt"; done
echo '{"cases": []}' > "$T/f/cases.json"
probe() {  # name exit calls reading
  rm -rf "$T/calls" "$T/out"
  env PATH="$T:$PATH" ASE_LAUF=test ASE_KOSTEN=0 ASE_VERBRAUCH="$4" bash "$here/round63/lokal-b.sh" probe "$T/out" "$T/f" "$T/f" > "$T/log" 2>&1
  e=$?; n=$(cat "$T/calls" 2> /dev/null | wc -l)
  if [ $e = "$2" ] && [ "$n" = "$3" ]; then echo "ok   $1"; else echo "rot  $1: exit $e, $n calls: $(tail -1 "$T/log")" >&2; rc=1; fi
}
am() { date -d "$1" '+%Y-%m-%d %H:%M'; }
probe fehlt 2 0 ""
probe form 2 0 "Sitzung 10 %"
probe alt 2 0 "$(am '2 hours ago'), Sitzung 10 %, Woche 30 %"
probe zukunft 2 0 "$(am '10 minutes'), Sitzung 10 %, Woche 30 %"
probe frisch 0 9 "$(am '5 minutes ago'), Sitzung 10 %, Woche 30 %"
if grep -q '^vorher .*Woche 30 %; Start ' "$T/out/verbrauch.txt" && grep -q 'nachher: fehlt' "$T/out/verbrauch.txt" && grep -q 'NOW read /usage' "$T/log"
then echo "ok   datei"; else echo "rot  datei" >&2; rc=1; fi
exit $rc
