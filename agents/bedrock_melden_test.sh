#!/usr/bin/env bash
# Probe für bedrock_melden.sh und bedrock.py mit einem gefälschten aws (kein Netz, keine Kosten): ein Aufruf erst
# gedrosselt, dann beantwortet; die Kosten aus den Tokens; eine Ablehnung wird fehler.json; ohne ASE_KOSTEN kein Start.
set -u
here=$(cd "$(dirname "$0")" && pwd); t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
mkdir -p "$t/fragen/prompts" "$t/bin" && echo "Frage A" > "$t/fragen/prompts/a.txt" && echo "Frage B" > "$t/fragen/prompts/b.txt"
cat > "$t/bin/aws" <<'F'
#!/usr/bin/env bash
echo "$*" >> "$FAKE_LOG"
m=$(echo "$*" | sed -n 's/.*--messages file:\/\/\([^ ]*\).*/\1/p')
if grep -q "Frage B" "$m"; then echo "An error occurred (AccessDeniedException) when calling the Converse operation: model access" >&2; exit 254; fi
if [ ! -e "$FAKE_LOG.gedrosselt" ]; then touch "$FAKE_LOG.gedrosselt"; echo "An error occurred (ThrottlingException): Too many requests" >&2; exit 254; fi
echo '{"output":{"message":{"role":"assistant","content":[{"reasoningContent":{"reasoningText":{"text":"denke"}}},{"text":"{\"orders\": []}"}]}},"stopReason":"end_turn","usage":{"inputTokens":1000,"outputTokens":2000,"totalTokens":3000},"metrics":{"latencyMs":5},"serviceTier":{"type":"flex"}}'
F
chmod +x "$t/bin/aws"
mkdir -p "$here/configs/bedrock" && cfg="$here/configs/bedrock/test-fake.json"
echo '{"modelId":"fake.model","region":"us-east-1","serviceTier":"flex","maxTokens":8000,"preisIn":0.5,"preisOut":2.0,"preisQuelle":"test"}' > "$cfg"
trap 'rm -rf "$t" "$cfg"' EXIT
export FAKE_LOG="$t/log" AWS_CLI="$t/bin/aws"
ASE_LAUF=1 "$here/bedrock_melden.sh" 1 "$t/out" "$t/fragen" test-fake a b 2> "$t/err"; rc=$?
[ $rc = 1 ] || { echo "test: mit einer Ablehnung muss Exit 1 kommen, kam $rc"; exit 1; }
r="$t/out/test-fake/a/run-1/result.json"; [ -s "$r" ] || { echo "test: a hat kein result.json"; exit 1; }
python3 - "$r" <<'P' || exit 1
import json,sys
r=json.load(open(sys.argv[1]))
assert r["is_error"] is False and r["result"] == '{"orders": []}', ("Antwort", r["result"])
assert abs(r["total_cost_usd"] - (1000*0.5 + 2000*2.0)/1e6) < 1e-12, ("Kosten", r["total_cost_usd"])
assert r["usage"] == {"input_tokens": 1000, "output_tokens": 2000} and r["service_tier"] == "flex" and "session_id" not in r
assert r["bedrock"]["reasoning"], "Denkblock aufbewahrt"
P
[ "$(grep -c "fake.model" "$t/log")" = 3 ] || { echo "test: erwartet 3 Aufrufe (a gedrosselt, a, b), waren $(grep -c "" "$t/log")"; exit 1; }
grep -q -- '--service-tier {"type":"flex"}' "$t/log" || { echo "test: flex nicht übergeben"; exit 1; }
f="$t/out/test-fake/b/run-1/fehler.json"; [ -s "$f" ] && [ ! -e "$t/out/test-fake/b/run-1/result.json" ] || { echo "test: b muss fehler.json haben, kein result.json"; exit 1; }
grep -q AccessDenied "$f" || { echo "test: der Grund der Ablehnung fehlt in fehler.json"; exit 1; }
"$here/bedrock_melden.sh" 1 "$t/out2" "$t/fragen" test-fake a 2> /dev/null; [ $? = 2 ] || { echo "test: ohne ASE_LAUF muss Exit 2 kommen"; exit 1; }
ASE_LAUF=1 ASE_KOSTEN= "$here/bedrock_melden.sh" 1 "$t/out2" "$t/fragen" test-fake a 2> /dev/null; [ $? = 2 ] || { echo "test: ohne ASE_KOSTEN muss Exit 2 kommen"; exit 1; }
echo "bedrock_melden: 9 Proben grün"
