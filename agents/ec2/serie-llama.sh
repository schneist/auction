#!/usr/bin/env bash
# Serie eines llama-Modells auf mehreren EC2-Maschinen (ase tools/aws/ec2-lauf.sh): die Fälle reihum auf TEILE Maschinen,
# je Maschine eine Eingabe (eingabe-llama.sh); beobachtet alle 2 Minuten; eine Maschine, die ohne fertig.txt verschwindet
# (Spot-Einzug), startet mit ihren bisherigen Ergebnissen neu (höchstens zweimal je Teil); am Ende alles geholt.
#   serie-llama.sh NAME REGION ZONEN TYP MINUTEN BIDDER LAEUFE SERVER FRAGEN FAELLE.txt OUT
# ZONEN: durch Komma, je Teil eine (ihre Zahl ist TEILE). FRAGEN: ein Ordner mit prompts/ aller Fälle. OUT: je Teil
# OUT/<name>-<i>/ (aus/ von S3) und OUT/serie/ mit allen result.json. Nur unter ase tools/lauf.sh mit ASE_KOSTEN.
# Exit 0, wenn jeder Fall ein Ergebnis hat; 1 sonst; 2 Aufruf.
set -u
[ $# -eq 11 ] || { echo "usage: $0 NAME REGION ZONEN TYP MINUTEN BIDDER LAEUFE SERVER FRAGEN FAELLE.txt OUT" >&2; exit 2; }
NAME=$1 R=$2 ZONEN=$3 TYP=$4 MIN=$5 BIDDER=$6 LAEUFE=$7 SERVER=$8 FRAGEN=$9 FAELLE=${10} OUT=${11}
: "${ASE_LAUF:?nur unter ase tools/lauf.sh}" "${ASE_KOSTEN:?ASE_KOSTEN fehlt (L#29)}"
A=${AGENTS_EC2:-$(cd "$(dirname "$0")" && pwd)}; L=${EC2_LAUF:-/home/user/agentic-step-engine/tools/aws/ec2-lauf.sh}
IFS=, read -r -a zonen <<< "$ZONEN"; n=${#zonen[@]}
mkdir -p "$OUT/serie"; mapfile -t faelle < "$FAELLE"
for i in $(seq 1 "$n"); do
  : > "$OUT/faelle-$i.txt"; for j in "${!faelle[@]}"; do [ $((j % n + 1)) = "$i" ] && echo "${faelle[$j]}" >> "$OUT/faelle-$i.txt"; done
done
starte() { # teil versuch
  local i=$1 v=$2 bisher=()
  [ -d "$OUT/$NAME-$i/serie/$BIDDER" ] && bisher=("$OUT/$NAME-$i/serie")
  bash "$A/eingabe-llama.sh" "$OUT/eingabe-$i.tgz" "$BIDDER" "$LAEUFE" "$SERVER" "$FRAGEN" "$OUT/faelle-$i.txt" "${bisher[@]}" || return 1
  bash "$L" start "$NAME-$i-$v" "$R" "${zonen[$((i - 1))]}" "$TYP" "$MIN" "$OUT/eingabe-$i.tgz"
}
declare -A versuch fertig
# WEITER=1 (ase L#99): die Maschinen NAME-<i>-1 laufen schon (der Beobachter starb mit dem Container); nicht neu
# starten, nur beobachten, Fertiges holen und Zurückgeholtes neu starten
for i in $(seq 1 "$n"); do versuch[$i]=1; fertig[$i]=0
  [ "${WEITER:-0}" = 1 ] && continue
  starte "$i" 1 || { echo "Teil $i nicht gestartet"; fertig[$i]=2; }; done
ende=$(( $(date +%s) + MIN * 60 + 3600 ))
while [ "$(date +%s)" -lt $ende ]; do
  offen=0
  for i in $(seq 1 "$n"); do
    [ "${fertig[$i]}" = 0 ] || continue
    nm=$NAME-$i-${versuch[$i]}; s=$(bash "$L" stand "$nm" "$R" 2>&1)
    echo "$(date -u +%H:%M) $nm: $(echo "$s" | grep -o '[0-9]* result.json, [a-z ]*fertig' | head -1) $(echo "$s" | awk 'NR==1{print $3}')"
    if echo "$s" | grep -q 'result.json, fertig'; then
      bash "$L" holen "$nm" "$OUT/$NAME-$i" > /dev/null; fertig[$i]=1; continue
    fi
    if ! echo "$s" | grep -q -E 'pending|running'; then   # verschwunden ohne fertig.txt: Spot-Einzug oder Fehler
      bash "$L" holen "$nm" "$OUT/$NAME-$i" > /dev/null
      if [ "${versuch[$i]}" -lt 3 ]; then versuch[$i]=$(( ${versuch[$i]} + 1 )); echo "Teil $i neu, Versuch ${versuch[$i]}"
        starte "$i" "${versuch[$i]}" || fertig[$i]=2
      else echo "Teil $i aufgegeben"; fertig[$i]=2; fi
    fi
    offen=$((offen + 1))
  done
  [ $offen = 0 ] && break
  sleep "${TAKT:-120}"
done
for i in $(seq 1 "$n"); do [ -d "$OUT/$NAME-$i/serie" ] && cp -r "$OUT/$NAME-$i/serie/." "$OUT/serie/"; done
soll=$(( ${#faelle[@]} * LAEUFE )); ist=$(find "$OUT/serie" -name result.json | wc -l)
echo "ENDE $(date -u +%FT%TZ): $ist von $soll result.json; Teile ${fertig[*]} (1 fertig, 2 aufgegeben, 0 offen)"
[ "$ist" = "$soll" ]
