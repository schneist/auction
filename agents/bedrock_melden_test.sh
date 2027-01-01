#!/usr/bin/env bash
# Probe für bedrock_melden.sh, bedrock_melden.py und bedrock.py mit einem gefälschten Bedrock (kein Netz, keine Kosten):
# ein Aufruf erst gedrosselt, dann beantwortet; die Kosten aus den Tokens; eine Ablehnung wird fehler.json; ein zweiter
# Start fragt nur, was fehlt; ohne ASE_LAUF oder ASE_KOSTEN kein Start.
set -u
here=$(cd "$(dirname "$0")" && pwd); t=$(mktemp -d)
mkdir -p "$t/fragen/prompts" && echo "Frage A" > "$t/fragen/prompts/a.txt" && echo "Frage B" > "$t/fragen/prompts/b.txt"
cat > "$t/fake.py" <<'F'
import json, os
class Fehler(Exception):
    def __init__(self, code, text):
        super().__init__(text); self.response = {"Error": {"Code": code}}
class Client:
    def __init__(self, cfg): self.cfg = cfg
    def converse(self, **a):
        log = os.environ["FAKE_LOG"]
        with open(log, "a") as f: f.write(json.dumps({"model": a["modelId"], "tier": a.get("serviceTier"), "text": a["messages"][0]["content"][0]["text"], "system": a.get("system")}) + "\n")
        if "Frage B" in a["messages"][0]["content"][0]["text"]:
            raise Fehler("AccessDeniedException", "model access")
        if not os.path.exists(log + ".gedrosselt"):
            open(log + ".gedrosselt", "w").close(); raise Fehler("ThrottlingException", "Too many requests")
        return {"ResponseMetadata": {}, "output": {"message": {"role": "assistant", "content": [{"reasoningContent": {"reasoningText": {"text": "denke"}}}, {"text": "{\"orders\": []}"}]}},
                "stopReason": "end_turn", "usage": {"inputTokens": 1000, "outputTokens": 2000, "totalTokens": 3000}, "metrics": {"latencyMs": 5}, "serviceTier": {"type": "flex"}}
F
cfg="$here/configs/bedrock/test-fake.json"
echo '{"modelId":"fake.model","region":"us-east-1","serviceTier":"flex","maxTokens":8000,"preisIn":0.5,"preisOut":2.0,"preisQuelle":"test"}' > "$cfg"
trap 'rm -rf "$t" "$cfg"' EXIT
export FAKE_LOG="$t/log" BEDROCK_FAKE="$t/fake.py"
ASE_LAUF=1 ASE_KOSTEN=test "$here/bedrock_melden.sh" 1 "$t/out" "$t/fragen" test-fake a b 2> "$t/err"; rc=$?
[ $rc = 1 ] || { echo "test: mit einer Ablehnung muss Exit 1 kommen, kam $rc"; cat "$t/err"; exit 1; }
r="$t/out/test-fake/a/run-1/result.json"; [ -s "$r" ] || { echo "test: a hat kein result.json"; cat "$t/err"; exit 1; }
python3 - "$r" <<'P' || exit 1
import json,sys
r=json.load(open(sys.argv[1]))
assert r["is_error"] is False and r["result"] == '{"orders": []}', ("Antwort", r["result"])
assert abs(r["total_cost_usd"] - (1000*0.5 + 2000*2.0)/1e6) < 1e-12, ("Kosten", r["total_cost_usd"])
assert r["usage"] == {"input_tokens": 1000, "output_tokens": 2000} and r["service_tier"] == "flex" and "session_id" not in r
assert r["bedrock"]["reasoning"], "Denkblock aufbewahrt"
P
[ "$(grep -c "fake.model" "$t/log")" = 3 ] || { echo "test: erwartet 3 Aufrufe (a gedrosselt, a, b), waren $(grep -c "" "$t/log")"; exit 1; }
grep -q '"tier": {"type": "flex"}' "$t/log" || { echo "test: flex nicht übergeben"; exit 1; }
f="$t/out/test-fake/b/run-1/fehler.json"; [ -s "$f" ] && [ ! -e "$t/out/test-fake/b/run-1/result.json" ] || { echo "test: b muss fehler.json haben, kein result.json"; exit 1; }
grep -q AccessDenied "$f" || { echo "test: der Grund der Ablehnung fehlt in fehler.json"; exit 1; }
ASE_LAUF=1 ASE_KOSTEN=test "$here/bedrock_melden.sh" 1 "$t/out" "$t/fragen" test-fake a 2> /dev/null
[ "$(grep -c "fake.model" "$t/log")" = 3 ] || { echo "test: ein zweiter Start darf a nicht noch einmal fragen"; exit 1; }
"$here/bedrock_melden.sh" 1 "$t/out2" "$t/fragen" test-fake a 2> /dev/null; [ $? = 2 ] || { echo "test: ohne ASE_LAUF muss Exit 2 kommen"; exit 1; }
ASE_LAUF=1 ASE_KOSTEN= "$here/bedrock_melden.sh" 1 "$t/out2" "$t/fragen" test-fake a 2> /dev/null; [ $? = 2 ] || { echo "test: ohne ASE_KOSTEN muss Exit 2 kommen"; exit 1; }
grep -q '"system": null' "$t/log" && ! grep -q '"system": \[' "$t/log" || { echo "test: ohne ASE_SYSTEMTEXT_DATEI darf kein Systemtext mitgehen"; exit 1; }
# Versuch 68: mit ASE_SYSTEMTEXT_DATEI geht der Text als system mit, seine sha256 steht im Ergebnis
echo "Du bist ein Agent." > "$t/sys.txt"; h=$(sha256sum "$t/sys.txt" | cut -d' ' -f1)
ASE_SYSTEMTEXT_DATEI="$t/sys.txt" ASE_LAUF=1 ASE_KOSTEN=test "$here/bedrock_melden.sh" 1 "$t/out3" "$t/fragen" test-fake a 2> /dev/null
tail -1 "$t/log" | grep -q '"system": \[{"text": "Du bist ein Agent.\\n"}\]' || { echo "test: der Systemtext ging nicht mit"; tail -1 "$t/log"; exit 1; }
grep -q "\"systemtext_sha256\": \"$h\"" "$t/out3/test-fake/a/run-1/result.json" || { echo "test: sha256 des Systemtexts fehlt im Ergebnis"; exit 1; }
# Artikel A, Probe der acht (1.1.2027): ein Lese-Timeout hat response None; er darf die übrigen Aufrufe des Blocks nicht mitnehmen
cat > "$t/fake2.py" <<'F'
class Abgelaufen(Exception):
    response = None
class Client:
    def __init__(self, cfg): pass
    def converse(self, **a):
        if "Frage 2" in a["messages"][0]["content"][0]["text"]:
            raise Abgelaufen("Read timeout on endpoint URL")
        return {"output": {"message": {"content": [{"text": "{}"}]}}, "stopReason": "end_turn", "usage": {"inputTokens": 1, "outputTokens": 1}}
F
for i in $(seq 1 20); do echo "Frage $i." | sed 's/Frage 2[.]$/Frage 2/; s/Frage \(1[0-9]\|20\)/Nummer \1/' > "$t/fragen/prompts/t$i.txt"; done
BEDROCK_FAKE="$t/fake2.py" ASE_LAUF=1 ASE_KOSTEN=test "$here/bedrock_melden.sh" 1 "$t/out4" "$t/fragen" test-fake $(seq -f 't%g' 1 20) 2> "$t/err4"; rc=$?
n=$(find "$t/out4" -name result.json | wc -l)
[ $rc = 1 ] && [ "$n" = 19 ] || { echo "test: nach einem Lese-Timeout $n von 19 Antworten, Exit $rc"; tail -1 "$t/err4"; exit 1; }
grep -q '"code": "Abgelaufen"' "$t/out4/test-fake/t2/run-1/fehler.json" || { echo "test: der Lese-Timeout steht nicht in fehler.json"; exit 1; }
echo "bedrock_melden: 15 Proben grün"
