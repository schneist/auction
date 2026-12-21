#!/usr/bin/env bash
# Packt die Eingabe für eine EC2-Maschine (ase tools/aws/ec2-lauf.sh start … EINGABE.tgz): start.sh (= auftrag-llama.sh),
# die llama-Werkzeuge von Harrysole unverändert, die Konfiguration des Modells, die Fragen der genannten Fälle,
# faelle.txt, auftrag.env und, wenn angegeben, die bisherigen Ergebnisse (ein neuer Start fragt nur, was fehlt).
#   eingabe-llama.sh ZIEL.tgz BIDDER LAEUFE SERVER FRAGEN FAELLE.txt [BISHER]
# FRAGEN: Ordner von melden.py/melden_gross.py fragen; FAELLE.txt: eine Fall-ID je Zeile; BISHER: ein Ordner
# <BIDDER>/<fall>/run-<i>/result.json. ASE_KOSTEN muss gesetzt sein (geht in auftrag.env). Exit 0; 2 Aufruf.
set -eu
[ $# -ge 6 ] && [ $# -le 7 ] || { echo "usage: $0 ZIEL.tgz BIDDER LAEUFE SERVER FRAGEN FAELLE.txt [BISHER]" >&2; exit 2; }
ziel=$1 bidder=$2 laeufe=$3 server=$4 fragen=$5 faelle=$6 bisher=${7:-}
: "${ASE_KOSTEN:?ASE_KOSTEN fehlt (L#29)}"
A=$(cd "$(dirname "$0")/.." && pwd)
[ -f "$A/configs/llama/$bidder.json" ] || { echo "configs/llama/$bidder.json fehlt" >&2; exit 2; }
[[ $laeufe =~ ^[1-9][0-9]*$ ]] && [[ $server =~ ^[1-9]$ ]] || { echo "LAEUFE ab 1, SERVER 1 bis 9" >&2; exit 2; }
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
mkdir -p "$t/agents/configs/llama" "$t/fragen/prompts"
cp "$A/ec2/auftrag-llama.sh" "$t/start.sh"
cp "$A/llama_dienst.sh" "$A/llama_holen.sh" "$A/llama_melden.py" "$t/agents/"
cp "$A/configs/llama/$bidder.json" "$t/agents/configs/llama/"
cp "$fragen/cases.json" "$t/fragen/"
n=0; while read -r f; do [ -z "$f" ] && continue
  [ -f "$fragen/prompts/$f.txt" ] || { echo "keine Frage für $f" >&2; exit 2; }
  cp "$fragen/prompts/$f.txt" "$t/fragen/prompts/"; echo "$f" >> "$t/faelle.txt"; n=$((n + 1)); done < "$faelle"
[ "$n" -gt 0 ] || { echo "FAELLE.txt ist leer" >&2; exit 2; }
# Versuch 68: SYSTEMTEXT (Umgebung) nennt eine Datei, die als system-Nachricht vor jeder Frage geht (llama_melden.py)
if [ -n "${SYSTEMTEXT:-}" ]; then cp "$SYSTEMTEXT" "$t/systemtext.txt"; fi
if [ -n "$bisher" ]; then mkdir -p "$t/serie" && cp -r "$bisher/$bidder" "$t/serie/"; fi
printf 'BIDDER=%q\nLAEUFE=%q\nSERVER=%q\nASE_KOSTEN=%q\n' "$bidder" "$laeufe" "$server" "$ASE_KOSTEN" > "$t/auftrag.env"
tar -czf "$ziel" -C "$t" .
echo "$ziel: $bidder, $n Fälle, $laeufe Lauf/Läufe, $server Server, Systemtext $([ -f "$t/systemtext.txt" ] && sha256sum "$t/systemtext.txt" | cut -c1-12 || echo keiner), bisher $(find "$t/serie" -name result.json 2> /dev/null | wc -l) Ergebnisse"
