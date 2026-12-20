#!/usr/bin/env bash
# Serie gemma3-27b lokal (LLAMA_O71_20261217.md, Antwort zu Nachtrag 2; Nutzer „Ja“ am 19.12.2026): Versuch 62, Text pivot,
# 74 Käufer, 3 Läufe = 222 Aufrufe, nur CPU, Einstellungen der Probe (configs/gemma3-27b.json).
#   serie-gemma3.sh OUT FRAGEN      unter ase tools/lauf.sh, mit ASE_KOSTEN; NUR_LISTE=1 druckt nur die Fälle
# Lauf 1 für alle Fälle, dann 2 und 3; je Lauf Runde für Runde abwechselnd aus beiden Gruppen. Ein zweiter Start fragt
# nur, was fehlt. Exit 0, wenn jeder Aufruf ein Ergebnis hat; 1 sonst; 2 Aufruf; 3 Server.
set -u
: "${ASE_LAUF:?}" "${ASE_KOSTEN:?}"
[ $# -eq 2 ] || { echo "usage: $0 OUT FRAGEN" >&2; exit 2; }
cd "$(dirname "$0")"; out=$1; fragen=$2
mapfile -t faelle < <(python3 - "$fragen/cases.json" <<'P'
import json, sys
g = {}
for c in json.load(open(sys.argv[1]))["cases"]:
    if c["rule"] == "pivot":
        k, r = c["round"].rsplit("-", 1); g.setdefault((int(r), k), []).append(c["id"])
for k in sorted(g): print("\n".join(g[k]))
P
)
[ ${#faelle[@]} -eq 74 ] || { echo "erwartet 74 Fälle, gefunden ${#faelle[@]}"; exit 2; }
[ "${NUR_LISTE:-0}" = 1 ] && { printf '%s\n' "${faelle[@]}"; exit 0; }
echo "START $(date -Is), Ergebnisse da: $(find "$out" -name result.json 2>/dev/null | wc -l)"
./llama_dienst.sh gemma3-27b > "$out.dienst.$(date +%s).log" 2>&1 < /dev/null & srv=$!
trap 'kill $srv 2>/dev/null; wait $srv 2>/dev/null' EXIT
ok=0; for i in $(seq 200); do sleep 3; curl -s -m 2 http://127.0.0.1:8091/health | grep -q '"ok"' && { ok=1; break; }; kill -0 $srv 2>/dev/null || break; done
[ $ok = 1 ] || { echo "Server nicht bereit"; exit 3; }
rc=0
for n in 1 2 3; do
  t=$(date +%s); python3 llama_melden.py $n "$out" "$fragen" gemma3-27b "${faelle[@]}" || rc=1
  echo "$(date -Is) Lauf $n fertig in $(( $(date +%s) - t )) s, Ergebnisse: $(find "$out" -name result.json | wc -l)"
  kill -0 $srv 2>/dev/null || { echo "Server beendet"; exit 3; }
done
echo "ENDE $(date -Is) Exit $rc, Ergebnisse $(find "$out" -name result.json | wc -l) von 222, Fehler $(find "$out" -name fehler.json | wc -l)"
exit $rc
