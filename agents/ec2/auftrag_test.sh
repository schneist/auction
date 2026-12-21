#!/usr/bin/env bash
# Probe für eingabe-llama.sh und auftrag-llama.sh ohne Modell und ohne AWS: ein gefälschter llama-server unter dem
# Pfad der Konfiguration, eine Modelldatei mit Prüfsumme, drei Fälle auf zwei Server. Erwartet: 3 result.json, lauf.txt
# mit ENDE Exit 0; ein zweiter Start mit den Ergebnissen als „bisher“ fragt nichts neu; eine falsche Modelldatei gibt
# Exit 3. Exit 0, wenn alles so ist; 1 sonst.
set -u
A=$(cd "$(dirname "$0")/.." && pwd); t=$(mktemp -d); trap 'rm -rf "$t"; rm -f "$A/configs/llama/test-ec2.json"' EXIT
fehler=0; pruef() { if eval "$2"; then echo "ok   $1"; else echo "FEHLER $1"; fehler=1; fi; }
mkdir -p "$t/home/Programme/x" "$t/modelle" "$t/fragen/prompts"
echo gewichte > "$t/modelle/test.gguf"; h=$(sha256sum "$t/modelle/test.gguf" | cut -d' ' -f1)
cat > "$t/home/Programme/x/llama-server" <<'F'
#!/usr/bin/env python3
import json, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
a = sys.argv; alias = a[a.index("--alias") + 1]; port = int(a[a.index("--port") + 1])
class H(BaseHTTPRequestHandler):
    def log_message(self, *x): pass
    def antwort(self, d):
        b = json.dumps(d).encode(); self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/health": self.antwort({"status": "ok"})
        elif self.path == "/v1/models": self.antwort({"data": [{"id": alias}]})
        elif self.path == "/props": self.antwort({"build_info": f"b0-fake-{port}"})
        else: self.send_error(404)
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        self.antwort({"choices": [{"finish_reason": "stop", "message": {"content": "{\"orders\": []}"}}],
                      "usage": {"prompt_tokens": 600, "completion_tokens": 90}})
HTTPServer(("127.0.0.1", port), H).serve_forever()
F
chmod +x "$t/home/Programme/x/llama-server"
cat > "$A/configs/llama/test-ec2.json" <<J
{"modelId": "test", "datei": "test.gguf", "quelle": "-", "sha256": {"test.gguf": "$h"},
 "server": ["-c", "8192"], "anfrage": {"temperature": 0.7, "max_tokens": 10}, "programm": "~/Programme/x/llama-server"}
J
for f in f1 f2 f3; do echo "Frage $f" > "$t/fragen/prompts/$f.txt"; echo "$f" >> "$t/faelle.txt"; done
echo '{"cases": []}' > "$t/fragen/cases.json"
ASE_KOSTEN="0 USD Test" bash "$A/ec2/eingabe-llama.sh" "$t/e.tgz" test-ec2 1 2 "$t/fragen" "$t/faelle.txt" > /dev/null
mkdir -p "$t/ein" && tar -xzf "$t/e.tgz" -C "$t/ein"
pruef "Eingabe enthält start.sh, Werkzeuge, Konfiguration, 3 Fragen" \
  '[ -f "$t/ein/start.sh" ] && [ -f "$t/ein/agents/llama_melden.py" ] && [ -f "$t/ein/agents/configs/llama/test-ec2.json" ] && [ "$(ls "$t/ein/fragen/prompts" | wc -l)" = 3 ]'
HOME=$t/home MODELLE=$t/modelle HOLEN=0 bash "$t/ein/start.sh" "$t/ein" "$t/aus"; rc=$?
pruef "Lauf Exit 0" '[ $rc = 0 ]'
pruef "3 result.json" '[ "$(find "$t/aus/serie" -name result.json | wc -l)" = 3 ]'
pruef "beide Server gefragt" '[ "$(cat "$t"/aus/serie/test-ec2/*/run-1/result.json | grep -o "b0-fake-809[12]" | sort -u | wc -l)" = 2 ]'
pruef "lauf.txt mit ENDE Exit 0" 'grep -q "ENDE .* Exit 0 .* Ergebnisse 3 von 3" "$t/aus/lauf.txt"'
# zweiter Start mit den Ergebnissen als bisher: nichts neu gefragt (Zeitstempel bleiben)
vorher=$(stat -c %Y "$t"/aus/serie/test-ec2/f1/run-1/result.json)
ASE_KOSTEN="0 USD Test" bash "$A/ec2/eingabe-llama.sh" "$t/e2.tgz" test-ec2 1 2 "$t/fragen" "$t/faelle.txt" "$t/aus/serie" > /dev/null
mkdir -p "$t/ein2" && tar -xzf "$t/e2.tgz" -C "$t/ein2"; sleep 1
HOME=$t/home MODELLE=$t/modelle HOLEN=0 bash "$t/ein2/start.sh" "$t/ein2" "$t/aus2" > /dev/null; rc2=$?
pruef "zweiter Start: Exit 0, Ergebnisse übernommen, nichts neu" \
  '[ $rc2 = 0 ] && grep -q "Ergebnisse schon da: 3" "$t/aus2/lauf.txt" && [ "$(stat -c %Y "$t"/aus2/serie/test-ec2/f1/run-1/result.json)" -le $((vorher + 1)) ]'
# Versuch 68: mit SYSTEMTEXT trägt jede Antwort die sha256 des Textes, lauf.txt nennt sie
echo "Du bist ein Agent." > "$t/sys.txt"; h=$(sha256sum "$t/sys.txt" | cut -d' ' -f1)
SYSTEMTEXT="$t/sys.txt" ASE_KOSTEN="0 USD Test" bash "$A/ec2/eingabe-llama.sh" "$t/e3.tgz" test-ec2 1 2 "$t/fragen" "$t/faelle.txt" > /dev/null
mkdir -p "$t/ein3" && tar -xzf "$t/e3.tgz" -C "$t/ein3"
HOME=$t/home MODELLE=$t/modelle HOLEN=0 bash "$t/ein3/start.sh" "$t/ein3" "$t/aus4" > /dev/null; rc4=$?
pruef "mit Systemtext: Exit 0, sha256 in jeder Antwort und in lauf.txt" \
  '[ $rc4 = 0 ] && [ "$(grep -l "\"systemtext_sha256\": \"$h\"" "$t"/aus4/serie/test-ec2/*/run-1/result.json | wc -l)" = 3 ] && grep -q "Systemtext: $h" "$t/aus4/lauf.txt"'
echo anders > "$t/modelle/test.gguf"
HOME=$t/home MODELLE=$t/modelle HOLEN=0 bash "$t/ein/start.sh" "$t/ein" "$t/aus3" > /dev/null 2>&1; rc3=$?
pruef "falsche Modelldatei: Exit 3" '[ $rc3 = 3 ]'
exit $fehler
