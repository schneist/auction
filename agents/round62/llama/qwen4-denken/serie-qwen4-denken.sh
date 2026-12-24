#!/usr/bin/env bash
# Qwen4-35B-A3B lokal mit eingeschaltetem eigenem Denken (Nachtrag 4 in LLAMA_O71_20261217.md, Nutzer 23.12.2026).
# Versuch 62, Texte pivot und pivot-doppelt, 74 Käufer, 1 Lauf = 148 Aufrufe; Vergleich: Satz 1 (Denken aus).
#   serie-qwen4-denken.sh OUT FRAGEN [WARTE_AUF]    unter ase tools/lauf.sh, mit ASE_KOSTEN
# Wartet, bis die Datei WARTE_AUF da ist und kein Server mehr auf PORT antwortet (höchstens 24 h). Dann Probe: 2 Fragen
# mit einem Text, der in der Serie nicht vorkommt (pivot-halb); fehlt eine Antwort, ihr JSON oder das Denken: Exit 5.
# Serie: Käufer für Käufer (beide Texte), Runden abwechselnd ohne und mit großem Rabatt. Nach DECKEL Sekunden (24 h)
# beginnt kein neuer Käufer mehr (Exit 4). Ein zweiter Start fragt nur, was fehlt.
# Exit 0 vollständig, 1 Aufrufe ohne Ergebnis, 2 Aufruf, 3 Server, 4 Deckel, 5 Probe.
set -u
: "${ASE_LAUF:?}" "${ASE_KOSTEN:?}"
[ $# -ge 2 ] || { echo "usage: $0 OUT FRAGEN [WARTE_AUF]" >&2; exit 2; }
cd "$(dirname "$0")" || exit 2
out=$1; fragen=$2; warte=${3:-}; m=${MODELL:-qwen4-35b-denken2048}; export PORT=${PORT:-8091}; deckel=${DECKEL:-86400}
bis=$(( $(date +%s) + 86400 ))
while { [ -n "$warte" ] && [ ! -e "$warte" ]; } || curl -s -m 2 "http://127.0.0.1:$PORT/health" > /dev/null; do
  [ "$(date +%s)" -lt $bis ] || { echo "nach 24 h noch belegt"; exit 2; }; sleep "${TAKT:-60}"
done
mapfile -t kaeufer < <(python3 - "$fragen/cases.json" <<'P'
import json, sys
k = [c["id"].removesuffix("-pivot") for c in json.load(open(sys.argv[1]))["cases"] if c["rule"] == "pivot"]
def rang(x):
    gruppe, runde, kunde = x.rsplit("-", 2)
    return int(runde), gruppe != "kein-rabatt", int(kunde[1:])
print(*sorted(k, key=rang), sep="\n")
P
)
[ ${#kaeufer[@]} -eq 74 ] || { echo "erwartet 74 Käufer, gefunden ${#kaeufer[@]}"; exit 2; }
echo "START $(date -Is)"
"${DIENST:-./llama_dienst.sh}" $m > "$out.dienst.log" 2>&1 < /dev/null & srv=$!
trap 'kill $srv 2>/dev/null; wait $srv 2>/dev/null' EXIT
for i in $(seq 200); do sleep "${PAUSE:-3}"; curl -s -m 2 "http://127.0.0.1:$PORT/health" | grep -q '"ok"' && break; kill -0 $srv 2>/dev/null || { echo "Server beendet"; exit 3; }; done
python3 llama_melden.py 1 "$out/probe" "$fragen" $m kein-rabatt-0-k0-pivot-halb grosser-rabatt-0-k0-pivot-halb || { echo "Probe ohne Ergebnis"; exit 5; }
python3 - "$out/probe" <<'P' || { echo "Probe ohne Denken oder ohne lesbare Antwort"; exit 5; }
import json, pathlib, sys
r = [json.loads(p.read_text()) for p in sorted(pathlib.Path(sys.argv[1]).rglob("result.json"))]
for x in r:
    print("Probe:", x["llama"]["seconds"], "s,", x["usage"]["output_tokens"], "Tokens Ausgabe,", len(x["llama"]["reasoning"] or ""), "Zeichen Denken")
print(f"Hochrechnung aus 2 Aufrufen: {sum(x['llama']['seconds'] for x in r) / len(r) * 148 / 3600:.1f} h für 148 Aufrufe")
def lesbar(x):
    t = x["result"]
    try: return bool(json.loads(t[t.index("{"):t.rindex("}") + 1])["orders"])
    except (ValueError, KeyError, TypeError): return False
sys.exit(0 if len(r) == 2 and all(x["llama"]["reasoning"] and lesbar(x) for x in r) else 1)
P
t0=$(date +%s); rc=0; n=0
for k in "${kaeufer[@]}"; do
  [ $(( $(date +%s) - t0 )) -lt "$deckel" ] || { rc=4; break; }
  kill -0 $srv 2>/dev/null || { echo "Server beendet"; exit 3; }
  python3 llama_melden.py 1 "$out/serie" "$fragen" $m "$k-pivot" "$k-pivot-doppelt" || rc=1
  n=$((n+1)); echo "$(date -Is) Käufer $n von 74 ($k)"
done
echo "ENDE $(date -Is) Exit $rc, Ergebnisse $(find "$out/serie" -name result.json | wc -l) von 148, ohne Ergebnis $(find "$out/serie" -name fehler.json | wc -l)"
exit $rc
