#!/usr/bin/env bash
# Test of trial 74 without a model: anbieter_melden.sh, round74/lauf74.py and auswertung74.py with the real SDK against a
# stand-in on this machine (round74/ersatz74.py). PYTHON: a Python with the package anthropic. No access is read: every
# ANTHROPIC_ variable is taken away first. The five parts run at the same time, or one of them alone: $0 [1|2|3|4|5].
# Exit 0 all green, 1 a probe that is not.
set -u
here=$(cd "$(dirname "$0")" && pwd); export PYTHON=${PYTHON:-python3}
if [ $# = 0 ]; then
  o=$(mktemp -d); trap 'rm -rf "$o"' EXIT; pids=()
  for i in 1 2 3 4 5; do "$0" $i > "$o/$i" 2>&1 & pids+=($!); done
  rc=0; for p in "${pids[@]}"; do wait "$p" || rc=1; done; cat "$o"/[1-5]
  [ $rc = 0 ] && echo "anbieter_melden: $(awk '/ probes green/ {n += $3} END {print n}' "$o"/[1-5]) probes green in all"; exit $rc
fi
teil=$1; t=$(mktemp -d); srv=""
"$PYTHON" -c 'import anthropic' 2> /dev/null || { echo "test: PYTHON has no package anthropic" >&2; exit 2; }
for v in $(env | grep -o '^ANTHROPIC_[A-Z_]*'); do unset "$v"; done
export NO_PROXY=127.0.0.1 no_proxy=127.0.0.1 HOME="$t"      # HOME: no sign-in of this machine is found
ende() { [ -n "$srv" ] && kill "$srv" 2> /dev/null; rm -rf "$t"; }
trap ende EXIT
rot() { echo "test: $1" >&2; exit 1; }
gruen=0; ok() { gruen=$((gruen + 1)); }
server() {   # KIND: a new stand-in on a free port, its log empty
  [ -n "$srv" ] && { kill "$srv"; wait "$srv" 2> /dev/null; }
  port=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])'); log="$t/log-$1"; : > "$log"
  python3 "$here/round74/ersatz74.py" "$port" "$t/f" "$1" "$log" & srv=$!
  for _ in $(seq 50); do (exec 3<> "/dev/tcp/127.0.0.1/$port") 2> /dev/null && break; sleep 0.1; done
  export ANBIETER_ERSATZ="http://127.0.0.1:$port"
}
m() { ASE_LAUF=1 ASE_KOSTEN=test "$here/anbieter_melden.sh" "$@"; }
lauf() { ASE_LAUF=1 ASE_KOSTEN_USD="${USD:-50}" python3 "$here/round74/lauf74.py" "$@"; }
python3 "$here/melden.py" fragen "$here/round74/spec.json" "$t/f" > /dev/null || rot "the questions"
a=kein-rabatt-0-k0-pivot; b=kein-rabatt-1-k0-pivot

if [ $teil = 1 ]; then
# 1. what is sent, for every model and arm, all of it; nothing else goes along
server richtig
for x in haiku sonnet opus; do for y in an aus; do m 1 "$t/o1/$y" "$t/f" "$y" "$x" $a > /dev/null 2>&1 || rot "$x $y: no answer"; done; done
python3 - "$log" "$t/f/prompts/$a.txt" <<'P' || rot "what is sent is not what the arms say"
import json, sys
q, want = open(sys.argv[2]).read(), []
for m, aus in (("haiku", ("disabled", "medium")), ("sonnet", ("between_tools", "medium")), ("opus", ("adaptive", "low"))):
    for t, e in (("adaptive", "medium"), aus):
        want.append({"path": "/v1/messages", "beta": None, "body": {"model": f"claude-{m}-5-5", "max_tokens": 16000, "messages": [{"role": "user", "content": q}], "thinking": {"type": t}, "output_config": {"effort": e}}})
got = [json.loads(z) for z in open(sys.argv[1])]
assert got == want, (got[:1], want[:1])
P
ok
python3 - "$t/o1/aus/sonnet/$a/run-1/result.json" "$t/o1/an/opus/$a/run-1/result.json" <<'P' || rot "result.json"
import json, sys
s, o = (json.load(open(f)) for f in sys.argv[1:])
u = o["usage"]
assert abs(o["total_cost_usd"] - (u["input_tokens"] * 4 + u["output_tokens"] * 20) / 1e6) < 1e-9, "the cost, by hand"
assert (s["anbieter"]["denkblock"], s["anbieter"]["denkTokens"], o["anbieter"]["denkblock"], o["anbieter"]["denkTokens"]) == (False, 0, True, 100), "thinking"
assert o["is_error"] is False and o["ersatz"] and "session_id" not in o and o["model"] == "claude-opus-5-5"
P
ok
# 2. a second start asks nothing again; no access is in any file
n=$(wc -l < "$log"); m 1 "$t/o1/an" "$t/f" an opus $a > /dev/null 2>&1; [ "$(wc -l < "$log")" = "$n" ] || rot "asked again what has an answer"; ok
fi
if [ $teil = 2 ]; then
# 3. the whole way with right answers: probe, projection, series of 1 run, complete, evaluated, table; the statements are true
server richtig
lauf probe "$t/p" "$t/f" > "$t/aus" 2>&1 || rot "probe: $(tail -3 "$t/aus")"
python3 "$here/round74/lauf74.py" hochrechnen "$t/p" 3 > "$t/hoch" || rot "projection of a good probe: $(tail -1 "$t/hoch")"; ok
ASE_PROBE="$t/p" USD=0.01 lauf serie "$t/s0" "$t/f" 3 2> "$t/err" && rot "a series above the amount started"; grep -q "ask again with this sum" "$t/err" || rot "reason of the amount"; ok
(unset ANBIETER_ERSATZ; ASE_PROBE="$t/p" lauf serie "$t/s0" "$t/f" 3 2> "$t/err") && rot "a series with the probe of the stand-in started"; grep -q "of the stand-in" "$t/err" || rot "reason of the stand-in"; ok
ASE_PROBE="$t/p" lauf serie "$t/s0" "$t/f" 1 2> "$t/err" && rot "a series without its tariff started"; grep -q "no series without its tariff.*batch interface.* USD instead of " "$t/err" || rot "reason of the tariff"; ok
tarif=$(python3 "$here/round74/lauf74.py" hochrechnen "$t/p" 1 | grep '^tariff: ')
ASE_TARIF="$tarif" ASE_PROBE="$t/p" WORKERS=4 lauf serie "$t/s" "$t/f" 1 > "$t/aus" 2>&1 || rot "series: $(tail -3 "$t/aus")"
for y in an aus; do python3 "$here/vollstaendig.py" "$t/f" "$t/s/$y" 1 haiku sonnet opus > "$t/aus" || rot "not complete: $(cat "$t/aus")"; done
python3 "$here/round74/auswertung74.py" packen "$t/s" "$t/f" "$t/z" > "$t/aus" || rot "evaluation of right answers: $(cat "$t/aus")"
python3 "$here/round74/auswertung74.py" tabelle "$t/z" > "$t/tab" || rot "table"
[ "$(grep -c '| API, thinking .* | 74 of 74 | 100.00 (30) |' "$t/tab")" = 6 ] || rot "right answers are not 74 of 74 in 6 rows: $(cat "$t/tab")"; ok
python3 "$here/round74/auswertung74.py" tabelle "$t/z" /dev/null > /dev/null 2>&1 && rot "a table that stands nowhere passed"; ok
fi
if [ $teil = 3 ]; then
# 4. answers that are not true, not readable, declined or cut off: the evaluation sees them, nothing is asked again
alle=$(ls "$t/f/prompts" | sed 's/\.txt$//')
server richtig; for y in an:sonnet an:opus aus:haiku aus:sonnet aus:opus; do m 1 "$t/h/${y%:*}" "$t/f" ${y%:*} ${y#*:} $alle > /dev/null 2>&1 || rot "$y: no answers"; done
server halb; m 1 "$t/h/an" "$t/f" an haiku $alle > /dev/null 2>&1 || rot "halved worths: no answers"
for k in kaputt:sonnet refusal:opus max_tokens:opus; do
  server ${k%%:*}; x=${k#*:}; c=$a; [ $k = max_tokens:opus ] && c=$b; rm -r "$t/h/an/$x/$c"
  m 1 "$t/h/an" "$t/f" an $x $c > /dev/null 2>&1 || rot "$k: is an answer, exit 0 expected"
  m 1 "$t/h/an" "$t/f" an $x $c > /dev/null 2>&1; [ "$(wc -l < "$log")" = 1 ] || rot "$k: asked again"; ok
done
python3 "$here/round74/auswertung74.py" packen "$t/h" "$t/f" "$t/zh" > "$t/aus"; [ $? = 3 ] || rot "answers that are not valid: exit 3 expected"
grep -q "^an: 222 answers, not valid: 3" "$t/aus" && grep -q "^aus: 222 answers, not valid: 0" "$t/aus" || rot "not valid: $(cat "$t/aus")"; ok
python3 "$here/round74/auswertung74.py" tabelle "$t/zh" > "$t/tab"; grep -q "^| haiku | API, thinking on | 0 of 74 |" "$t/tab" && grep -q "^| opus | API, thinking on | 72 of 72 |" "$t/tab" || rot "table: $(cat "$t/tab")"; ok
rm -r "$t/h/an/haiku/$a"; python3 "$here/round74/auswertung74.py" packen "$t/h" "$t/f" "$t/zh" > /dev/null; [ $? = 1 ] || rot "a missing answer: exit 1 expected"; ok
fi
if [ $teil = 4 ]; then
# 5. an error every call would meet: stop, its wording kept, the rest not asked
for k in e400:"a wording to be kept" e401:"invalid x-api-key" fremd:"answered claude-other"; do
  server "${k%%:*}"; WORKERS=1 m 3 "$t/${k%%:*}" "$t/f" an opus $a $b > /dev/null 2>&1; [ $? = 4 ] || rot "$k: exit 4 expected"
  [ "$(wc -l < "$log")" = 1 ] || rot "$k: $(wc -l < "$log") calls instead of 1"
  grep -q "${k#*:}" "$t/${k%%:*}/opus/$a/run-1/fehler.json" || rot "$k: the wording is not kept"; ok
done
# 6. a rate limit is asked again by the SDK
server e429; m 1 "$t/r" "$t/f" an opus $a > /dev/null 2>&1 || rot "after a rate limit: no answer"; [ "$(wc -l < "$log")" = 2 ] || rot "rate limit: 2 calls expected"; ok
fi
if [ $teil = 5 ]; then
# 7. thinking although it is off: no series
server denkt; lauf probe "$t/pd" "$t/f" > /dev/null 2>&1; python3 "$here/round74/lauf74.py" hochrechnen "$t/pd" 3 > "$t/aus" && rot "thought with thinking off, and nothing against a series"
grep -q "aus, haiku: thought with thinking off" "$t/aus" && grep -q "aus, sonnet: thought" "$t/aus" && ! grep -q "opus: thought" "$t/aus" || rot "thinking off: $(tail -1 "$t/aus")"
ASE_PROBE="$t/pd" lauf serie "$t/s1" "$t/f" 3 2> /dev/null && rot "a series started after that"; ok
# 8. no start: without lauf.sh, without an amount, with a variable that logs or diverts, without access
"$here/anbieter_melden.sh" 1 "$t/x" "$t/f" an opus $a 2> /dev/null; [ $? = 2 ] || rot "without ASE_LAUF: exit 2"
ASE_LAUF=1 "$here/anbieter_melden.sh" 1 "$t/x" "$t/f" an opus $a 2> /dev/null; [ $? = 2 ] || rot "without ASE_KOSTEN: exit 2"
unset ANBIETER_ERSATZ
for v in ANTHROPIC_LOG=debug ANTHROPIC_BASE_URL=http://127.0.0.1:9 ANTHROPIC_CUSTOM_HEADERS=a:b; do env "$v" ASE_LAUF=1 ASE_KOSTEN=test "$here/anbieter_melden.sh" 1 "$t/x" "$t/f" an opus $a > /dev/null 2> "$t/err"; [ $? = 2 ] && grep -q "unset ${v%%=*}" "$t/err" || rot "$v: exit 2 expected"; done
m 1 "$t/y" "$t/f" an opus $a > /dev/null 2> "$t/err"; rc=$?; [ $rc = 4 ] || rot "without access: exit 4 expected, was $rc: $(cat "$t/err")"; ok
fi
if grep -rq "ersatz-zugang" "$t"; then rot "an access in a file"; fi; ok
echo "part $teil: $gruen probes green"
