#!/usr/bin/env bash
# Probe für llama_melden.py mit einem gefälschten llama-server (localhost, kein Modell, keine Kosten):
# Einstellungen der Konfiguration, Seed = Lauf und cache_prompt false gehen an den Server; result.json in der Form von
# bedrock.py; eine abgeschnittene Antwort wird fehler.json; ein zweiter Start fragt nur, was fehlt; ein Server mit
# einem anderen Modell, ein fehlender Prompt und ein Start ohne ASE_LAUF oder ASE_KOSTEN geben Exit 2.
set -u
here=$(cd "$(dirname "$0")" && pwd); t=$(mktemp -d)
mkdir -p "$t/fragen/prompts" && echo "Frage A" > "$t/fragen/prompts/a.txt" && echo "Frage B" > "$t/fragen/prompts/b.txt"
cat > "$t/fake.py" <<'F'
import json, os, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def antwort(self, d):
        b = json.dumps(d).encode(); self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/v1/models": self.antwort({"data": [{"id": os.environ["FAKE_ALIAS"]}]})
        elif self.path == "/props": self.antwort({"build_info": "b0-fake"})
        else: self.send_error(404)
    def do_POST(self):
        a = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        with open(os.environ["FAKE_LOG"], "a") as f: f.write(json.dumps(a) + "\n")
        b = "Frage B" in a["messages"][0]["content"]
        self.antwort({"choices": [{"finish_reason": "length" if b else "stop",
                                   "message": {"content": "{\"orders\": []}", "reasoning_content": None}}],
                      "usage": {"prompt_tokens": 600, "completion_tokens": 90}, "timings": {"predicted_n": 90}})
s = HTTPServer(("127.0.0.1", 0), H); print(s.server_port, flush=True); s.serve_forever()
F
cfg="$here/configs/llama/test-fake.json"
echo '{"modelId":"fake/model Q4","datei":"fake.gguf","sha256":{"fake.gguf":"00"},"server":["-c","8192"],"anfrage":{"temperature":0.7,"top_k":20,"max_tokens":8000}}' > "$cfg"
export FAKE_LOG="$t/log" FAKE_ALIAS=test-fake
python3 "$t/fake.py" > "$t/port" & srv=$!
trap 'kill $srv 2>/dev/null; rm -rf "$t" "$cfg"' EXIT
for i in $(seq 50); do [ -s "$t/port" ] && break; sleep 0.1; done
export PORT=$(cat "$t/port")
ASE_LAUF=1 ASE_KOSTEN=test python3 "$here/llama_melden.py" 2 "$t/out" "$t/fragen" test-fake a b 2> "$t/err"; rc=$?
[ $rc = 1 ] || { echo "test: mit einer abgeschnittenen Antwort muss Exit 1 kommen, kam $rc"; cat "$t/err"; exit 1; }
for i in 1 2; do
  r="$t/out/test-fake/a/run-$i/result.json"; [ -s "$r" ] || { echo "test: a run-$i hat kein result.json"; cat "$t/err"; exit 1; }
  python3 - "$r" $i <<'P' || exit 1
import json, sys
r, i = json.load(open(sys.argv[1])), int(sys.argv[2])
assert r["is_error"] is False and r["result"] == '{"orders": []}' and r["stop_reason"] == "stop", ("Antwort", r)
assert r["total_cost_usd"] == 0 and r["model"] == "fake/model Q4" and "session_id" not in r, ("Kopf", r)
assert r["usage"] == {"input_tokens": 600, "output_tokens": 90}, ("Tokens", r["usage"])
l = r["llama"]
assert l["build"] == "b0-fake" and l["seed"] == i and l["anfrage"]["top_k"] == 20 and l["server"] == ["-c", "8192"], ("llama", l)
P
done
python3 - "$t/log" <<'P' || exit 1
import json, sys
z = [json.loads(x) for x in open(sys.argv[1])]
assert len(z) == 4, ("Aufrufe", len(z))
for a in z:
    assert a["model"] == "test-fake" and a["cache_prompt"] is False and a["temperature"] == 0.7 and a["max_tokens"] == 8000, a
assert sorted(a["seed"] for a in z) == [1, 1, 2, 2], [a["seed"] for a in z]
P
f="$t/out/test-fake/b/run-1/fehler.json"; [ -s "$f" ] && [ ! -e "$t/out/test-fake/b/run-1/result.json" ] || { echo "test: b muss fehler.json haben, kein result.json"; exit 1; }
grep -q "finish_reason 'length'" "$f" || { echo "test: der Grund fehlt in fehler.json"; exit 1; }
ASE_LAUF=1 ASE_KOSTEN=test python3 "$here/llama_melden.py" 2 "$t/out" "$t/fragen" test-fake a 2> /dev/null
[ "$(grep -c "" "$t/log")" = 4 ] || { echo "test: ein zweiter Start darf a nicht noch einmal fragen"; exit 1; }
ASE_LAUF=1 ASE_KOSTEN=test python3 "$here/llama_melden.py" 1 "$t/out" "$t/fragen" test-fake c 2> /dev/null; [ $? = 2 ] || { echo "test: ohne Prompt muss Exit 2 kommen"; exit 1; }
cp "$cfg" "$here/configs/llama/test-fake2.json"; trap 'kill $srv 2>/dev/null; rm -rf "$t" "$cfg" "$here/configs/llama/test-fake2.json"' EXIT
ASE_LAUF=1 ASE_KOSTEN=test python3 "$here/llama_melden.py" 1 "$t/out" "$t/fragen" test-fake2 a 2> "$t/err2"; [ $? = 2 ] || { echo "test: ein Server mit anderem Modell muss Exit 2 geben"; exit 1; }
grep -q "not test-fake2" "$t/err2" || { echo "test: der Grund für das falsche Modell fehlt"; cat "$t/err2"; exit 1; }
python3 "$here/llama_melden.py" 1 "$t/out2" "$t/fragen" test-fake a 2> /dev/null; [ $? = 2 ] || { echo "test: ohne ASE_LAUF muss Exit 2 kommen"; exit 1; }
ASE_LAUF=1 ASE_KOSTEN= python3 "$here/llama_melden.py" 1 "$t/out2" "$t/fragen" test-fake a 2> /dev/null; [ $? = 2 ] || { echo "test: ohne ASE_KOSTEN muss Exit 2 kommen"; exit 1; }
[ ! -e "$t/out2" ] || { echo "test: ein abgewiesener Start darf nichts schreiben"; exit 1; }
! grep -q '"role": "system"' "$t/log" || { echo "test: ohne ASE_SYSTEMTEXT_DATEI darf keine system-Nachricht mitgehen"; exit 1; }
# Versuch 68: mit ASE_SYSTEMTEXT_DATEI geht der Text als system-Nachricht vor der Frage, sha256 im Ergebnis
echo "Du bist ein Agent." > "$t/sys.txt"; h=$(sha256sum "$t/sys.txt" | cut -d' ' -f1)
ASE_SYSTEMTEXT_DATEI="$t/sys.txt" ASE_LAUF=1 ASE_KOSTEN=test python3 "$here/llama_melden.py" 1 "$t/out3" "$t/fragen" test-fake a 2> /dev/null
tail -1 "$t/log" | python3 -c 'import json,sys; m=json.loads(sys.stdin.read())["messages"]; sys.exit(0 if [x["role"] for x in m]==["system","user"] and m[0]["content"]=="Du bist ein Agent.\n" else 1)' \
  || { echo "test: system-Nachricht fehlt oder steht nicht vor der Frage"; exit 1; }
grep -q "\"systemtext_sha256\": \"$h\"" "$t/out3/test-fake/a/run-1/result.json" || { echo "test: sha256 des Systemtexts fehlt im Ergebnis"; exit 1; }
echo "llama_melden: 14 Proben grün"
