#!/usr/bin/env bash
# Probe gemma3-27b lokal (LLAMA_O71_20261217.md, Nachtrag 2): 7 Fragen, dann llama-bench auf der CPU, zuletzt ein Versuch
# mit 8 Schichten auf der Grafik und nur wenn der geht mit allen. Nacheinander, keine Serie. Unter ase tools/lauf.sh.
#   probe-gemma3.sh OUT FRAGEN      Exit 0: 7 Ergebnisse und llama-bench auf der CPU ging; 1 sonst; 3 Server
set -u
: "${ASE_LAUF:?}" "${ASE_KOSTEN:?}"
cd "$(dirname "$0")"; out=$1; fragen=$2; B=~/Programme/llama-b13435/llama-b13435; M=~/Modelle/gemma-3-27b-it-Q4_K_M.gguf; rc=0
mapfile -t faelle < <(python3 -c 'import json,sys; [print(c["id"]) for c in json.load(open(sys.argv[1]))["cases"] if c["id"].startswith("kein-rabatt-0-k0-")]' "$fragen/cases.json")
[ ${#faelle[@]} -eq 7 ] || { echo "erwartet 7 Fälle, gefunden ${#faelle[@]}"; exit 1; }
ram() { echo "$1 $(awk '/^(MemTotal|MemFree|MemAvailable|SwapFree)/{printf "%s %d MiB  ",$1,$2/1024}' /proc/meminfo)"; }
mkdir -p "$out"; echo "START $(date -Is)"; ram "RAM vor dem Laden:"
./llama_dienst.sh gemma3-27b > "$out.dienst.log" 2>&1 < /dev/null & srv=$!
trap 'kill $srv $mess 2>/dev/null; wait $srv 2>/dev/null' EXIT
( while sleep 5; do awk '/^MemAvailable/{print int($2/1024)}' /proc/meminfo; done > "$out.frei" ) & mess=$!
ok=0; for i in $(seq 200); do sleep 3; curl -s -m 2 http://127.0.0.1:8091/health | grep -q '"ok"' && { ok=1; break; }; kill -0 $srv 2>/dev/null || break; done
[ $ok = 1 ] || { echo "Server nicht bereit"; tail -5 "$out.dienst.log"; exit 3; }
ram "RAM nach dem Laden:"
python3 llama_melden.py 1 "$out" "$fragen" gemma3-27b "${faelle[@]}" || rc=1
ram "RAM nach den Fragen:"; grep -E 'VmRSS|RssAnon|RssFile|VmHWM' /proc/$srv/status
echo "kleinstes MemAvailable: $(sort -n "$out.frei" | head -1) MiB"
kill $srv $mess; wait $srv 2>/dev/null; echo "Fragen fertig $(date -Is), Ergebnisse $(find "$out" -name result.json | wc -l) von 7"
"$B/llama-bench" -m "$M" -dev none -t 4 -p 600 -n 32 -r 1 2>/dev/null || { echo "bench CPU Exit $?"; rc=1; }
for n in 8 99; do
  echo "Grafik, -ngl $n"; timeout 900 "$B/llama-bench" -m "$M" -ngl $n -t 4 -p 600 -n 32 -r 1 > "$out.gpu-$n.txt" 2>&1; e=$?
  grep '^|' "$out.gpu-$n.txt"; echo "Exit $e"; [ $e = 0 ] || { tail -4 "$out.gpu-$n.txt"; break; }
done
echo "ENDE $(date -Is) Exit $rc"; exit $rc
