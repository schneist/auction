#!/usr/bin/env bash
# Probe of agents/melden.sh (trial 54): an error left as a result is asked again, a good answer stays, a missing run
# is asked. With a stub in place of the model, no call.   melden_probe.sh <auction clone> <empty working folder>
set -u
klon=$1; T=$2; rm -rf "$T"; mkdir -p "$T/bin" "$T/fragen/prompts" "$T/out/haiku/fall/run-1" "$T/out/haiku/fall/run-2"
echo frage > "$T/fragen/prompts/fall.txt"
echo '{"is_error": true, "result": "limit", "total_cost_usd": 0}' > "$T/out/haiku/fall/run-1/result.json"
echo '{"is_error": false, "result": "alt und gut", "total_cost_usd": 0}' > "$T/out/haiku/fall/run-2/result.json"
printf '#!/usr/bin/env bash\necho "{\\"is_error\\": false, \\"result\\": \\"neu von der Attrappe\\", \\"total_cost_usd\\": 0}"\n' > "$T/bin/claude"; chmod +x "$T/bin/claude"
PATH=$T/bin:$PATH ASE_LAUF=1 ASE_KOSTEN='0 USD, Attrappe statt Modell' "$klon/agents/melden.sh" 3 "$T/out" "$T/fragen" haiku fall || { echo "melden.sh: Exit nicht 0"; exit 1; }
grep -q "neu von der Attrappe" "$T/out/haiku/fall/run-1/result.json" || { echo "ROT: der Fehler in run-1 wurde nicht neu gefragt: $(cat "$T/out/haiku/fall/run-1/result.json")"; exit 1; }
grep -q "limit" "$T/out/haiku/fall/run-1/fehler.json" || { echo "ROT: der Fehler wurde nicht beiseitegelegt"; exit 1; }
grep -q "alt und gut" "$T/out/haiku/fall/run-2/result.json" || { echo "ROT: eine gute Antwort wurde überschrieben"; exit 1; }
grep -q "neu von der Attrappe" "$T/out/haiku/fall/run-3/result.json" || { echo "ROT: run-3 fehlt"; exit 1; }
echo "melden-test: grün"
