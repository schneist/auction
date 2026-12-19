#!/usr/bin/env bash
# Serie Satz 1 (Antwort der ase-Sitzung in LLAMA_O71_20261217.md, Nutzer „Ja“ am 18.12.2026): Qwen4-35B-A3B lokal,
# Versuch 62, Texte pivot, ohne-regel, pivot-doppelt, 74 Käufer, 3 Läufe = 666 Aufrufe.
#   serie-qwen4.sh OUT FRAGEN      unter ase tools/lauf.sh, mit ASE_KOSTEN
# Mit OHNE_WARTEN=1 sofort (Nutzer 18.12. „Can we start“), sonst wartet es, bis keine Gemini-Serie und keine ihrer Auswertungen mehr läuft (höchstens 7 Tage), startet dann den Server,
# fragt Lauf 1 für alle Fälle, dann Lauf 2 und 3 (ein Abbruch hinterlässt ganze Läufe), beendet den Server.
# Ein zweiter Start fragt nur, was fehlt. Exit 0, wenn jeder Aufruf ein Ergebnis hat; 1 sonst; 2 Aufruf; 3 Server.
set -u
: "${ASE_LAUF:?}" "${ASE_KOSTEN:?}"
[ $# -eq 2 ] || { echo "usage: $0 OUT FRAGEN" >&2; exit 2; }
cd "$(dirname "$0")"; out=$1; fragen=$2
gemini() { pgrep -f 'gemini-o71-v62/serie[-.a-z]*\.sh|melden(_gross)?\.py auswerten .*gemini-o71-v62/serie-' > /dev/null; }
ende=$(( $(date +%s) + 7*86400 ))
[ "${OHNE_WARTEN:-0}" = 1 ] || while gemini; do [ "$(date +%s)" -lt $ende ] || { echo "Gemini läuft nach 7 Tagen noch"; exit 2; }; sleep 300; done
echo "START $(date -Is), OHNE_WARTEN=${OHNE_WARTEN:-0}"
mapfile -t faelle < <(python3 - "$fragen/cases.json" <<'P'
import json, sys
for c in json.load(open(sys.argv[1]))["cases"]:
    if c["rule"] in ("pivot", "ohne-regel", "pivot-doppelt"): print(c["id"])
P
)
[ ${#faelle[@]} -eq 222 ] || { echo "erwartet 222 Fälle, gefunden ${#faelle[@]}"; exit 2; }
./llama_dienst.sh qwen4-35b > "$out.dienst.log" 2>&1 < /dev/null & srv=$!
trap 'kill $srv 2>/dev/null; wait $srv 2>/dev/null' EXIT
for i in $(seq 200); do sleep 3; curl -s -m 2 http://127.0.0.1:8091/health | grep -q '"ok"' && break; kill -0 $srv 2>/dev/null || { echo "Server beendet"; exit 3; }; done
rc=0
for n in 1 2 3; do
  t=$(date +%s); python3 llama_melden.py $n "$out" "$fragen" qwen4-35b "${faelle[@]}" || rc=1
  echo "$(date -Is) Lauf $n fertig in $(( $(date +%s) - t )) s, Ergebnisse: $(find "$out" -name result.json | wc -l)"
done
echo "ENDE $(date -Is) Exit $rc, Ergebnisse $(find "$out" -name result.json | wc -l) von 666, Fehler $(find "$out" -name fehler.json | wc -l)"
exit $rc
