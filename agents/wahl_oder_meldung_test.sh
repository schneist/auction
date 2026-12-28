#!/usr/bin/env bash
# Trial 70 without model calls: the stand-ins, the whole way through bedrock_melden.py, the stop at the amount, the second start.
#   agents/wahl_oder_meldung_test.sh        Exit 0 all probes as expected, 1 not
set -u
here=$(cd "$(dirname "$0")" && pwd); p="python3 $here/wahl_oder_meldung.py"; t=$(mktemp -d); bad=0
export BEDROCK_FAKE=$here/round70/ersatz.py ASE_LAUF=test
say() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "BAD  $1: $2, expected $3"; bad=1; fi; }
$p pruefen > "$t/a" 2>&1; say "right stand-ins equal their reference" $? 0
$p pruefen swapped > "$t/b" 2>&1; say "numbers of the ways swapped: red" "$(grep -q 'AssertionError.*stand-in true gives its reference' "$t/b" && echo red)" red
ASE_KOSTEN= $p laufen "$t/x" 1 probe glm-5 > /dev/null 2>&1; say "without an amount: usage" $? 2
ASE_KOSTEN=9 $p laufen "$t/voll" 1 probe glm-5 nova-pro > "$t/c"; say "all orders asked" $? 0
$p auswerten "$t/voll" > "$t/d"; say "table" $? 0
say "every answer the best way" "$(awk -F'|' '/^\| (glm|nova)/ && $5 == 89 && $6 == 89 && $7 == 89' "$t/d" | wc -l)" 4
say "the surplus is that of the true queue" "$(python3 -c 'import glob,json,sys; print(sum(json.load(open(f))["surplus"]==json.load(open(f))["true"] for f in glob.glob(sys.argv[1]+"/chains/*")))' "$t/voll")" 32
ASE_KOSTEN=0.03 $p laufen "$t/halt" 1 probe glm-5 nova-pro > "$t/e"; say "the amount stops the run" $? 3
say "spent at most the amount" "$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(0 < d["usd"] <= 0.03)' "$t/halt/end.json")" True
ASE_KOSTEN=9 $p laufen "$t/halt" 1 probe glm-5 nova-pro > "$t/f"; say "a second start goes on" $? 0
say "with the same cost in the end" "$(python3 -c 'import json,sys; a,b=(json.load(open(x))["usd"] for x in sys.argv[1:]); print(a==b)' "$t/halt/end.json" "$t/voll/end.json")" True
ERSATZ=worded ASE_KOSTEN=9 $p laufen "$t/wort" 1 probe glm-5 > /dev/null; $p auswerten "$t/wort" > "$t/g"
say "an answer in words is not readable" "$(grep -c 'no JSON object: 89' "$t/g")" 1
ERSATZ=silent ASE_KOSTEN=9 $p laufen "$t/still" 1 probe glm-5 > "$t/h"; say "an answer without text ends no round" $? 0
u=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["usd"])' "$t/still/end.json")
ASE_KOSTEN=9 $p laufen "$t/still" 1 probe glm-5 > /dev/null
say "and is not asked again" "$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["usd"])' "$t/still/end.json")" "$u"
$p auswerten "$t/still" > "$t/i"; say "it is counted as not readable" "$(grep -c 'no JSON object: 89' "$t/i")" 1
ASE_KOSTEN=9 $p laufen "$t/platz" 1 probe:R glm-5 nova-pro > /dev/null; say "arm R alone" $? 0
$p auswerten "$t/platz" > "$t/k"
say "read after the reasoning and a draft, every answer the best way" "$(awk -F'|' '/^\| (glm|nova)/ && $3 ~ /R/ && $5 == 89 && $6 == 89 && $7 == 89' "$t/k" | wc -l)" 2
say "no other arm asked" "$(ls "$t/platz/glm-5" | grep -vc -- '-R-o')" 0
ASE_KOSTEN=9 $p laufen "$t/platzT" 1 probe:T glm-5 > /dev/null; $p auswerten "$t/platzT" > "$t/l"
say "arm T: stated after the reasoning and a draft, every answer the best way" "$(awk -F'|' '/^\| glm/ && $3 ~ /T/ && $5 == 89 && $6 == 89 && $7 == 89' "$t/l" | wc -l)" 1
ASE_KOSTEN=9 $p laufen "$t/zwei" 2 probe glm-5 > /dev/null 2> "$t/e"
say "a bare 2 is refused, it could mean two runs" "$?-$(grep -c 'say 1-2 for 2 runs or 2-2' "$t/e")-$(find "$t/zwei" -name result.json 2> /dev/null | wc -l)" 2-1-0
ASE_KOSTEN=9 $p laufen "$t/s" 1 alle:R glm-5 > /dev/null 2> "$t/e"; say "no series without its probe" "$?-$(grep -c 'ASE_PROBE is not set' "$t/e")" 2-1
ASE_KOSTEN=9 ASE_PROBE="$t/voll" $p laufen "$t/s" 1 alle:R glm-5 > /dev/null 2> "$t/e"; say "the probe of other arms does not do" "$?-$(grep -c 'missing: glm-5 R' "$t/e")" 2-1
ASE_KOSTEN=0.01 ASE_PROBE="$t/platz" $p laufen "$t/s" 1-3 alle:R glm-5 > /dev/null 2> "$t/e"; say "more than the amount by the probe: not started" "$?-$(grep -c 'not started' "$t/e")-$(find "$t/s" -name result.json 2> /dev/null | wc -l)" 2-1-0
ASE_KOSTEN=9 ASE_PROBE="$t/platz" $p laufen "$t/s" 1 alle:R glm-5 > /dev/null 2> "$t/e"; say "no series without its tariff, and the line is named" "$?-$(grep -c 'set ASE_TARIF to it: tariff: flex.*cheaper: no, because' "$t/e")-$(find "$t/s" -name result.json 2> /dev/null | wc -l)" 2-1-0
export ASE_TARIF="$(python3 "$here/tarifzeile.py" bedrock:flex 1)"
ASE_KOSTEN=9 ASE_PROBE="$t/platz" $p laufen "$t/s" 1 alle:R glm-5 > /dev/null 2> "$t/e"; say "a series within the amount runs, and costs no more than projected" "$?-$(python3 -c 'import json,re,sys; print(json.load(open(sys.argv[1]))["usd"] <= float(re.search(r"probe: ([0-9.]+)", open(sys.argv[2]).read())[1]))' "$t/s/end.json" "$t/e")" 0-True
ASE_KOSTEN=9 $p laufen "$t/x" 1 probe:Q glm-5 > /dev/null 2>&1; say "an arm that does not exist: usage" $? 2
rm -rf "$t"; exit $bad
