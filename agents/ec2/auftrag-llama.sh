#!/usr/bin/env bash
# Auftrag für eine EC2-Maschine (ase tools/aws/ec2-maschine.sh ruft ihn als start.sh): ein Modell mit offenen Gewichten
# wie auf Harrysole (llama.cpp Release b13435, nur CPU, Einstellungen aus configs/llama/<BIDDER>.json, 4 Threads je
# Server), mehrere Server auf einer Maschine, die sich die Modelldatei über mmap teilen; die Fälle werden reihum verteilt.
#   auftrag-llama.sh EINGABE AUS
# EINGABE: der entpackte Ordner aus ase ec2-lauf.sh (agents/ mit llama_*.{sh,py} und configs/llama, fragen/, faelle.txt,
# auftrag.env mit BIDDER, LAEUFE, SERVER, ASE_KOSTEN und optional bisherigen Ergebnissen unter serie/). AUS: Ausgabe;
# AUS/serie/<BIDDER>/<fall>/run-<i>/result.json wie auf Harrysole, AUS/lauf.txt mit Rechner, Build, Dauer, Zählung.
# HOLEN=0 überspringt Paket, Programm und Modell (Tests). Exit 0, wenn jeder Fall ein Ergebnis hat; 1 sonst; 2 Aufruf;
# 3 Programm, Modell oder Server fehlen.
set -u
[ $# -eq 2 ] || { echo "usage: $0 EINGABE AUS" >&2; exit 2; }
ein=$(cd "$1" && pwd) || exit 2; mkdir -p "$2"; aus=$(cd "$2" && pwd)
# shellcheck disable=SC1091
. "$ein/auftrag.env" || exit 2
: "${BIDDER:?}" "${LAEUFE:?}" "${SERVER:?}" "${ASE_KOSTEN:?}"
[ -f "$ein/systemtext.txt" ] && export ASE_SYSTEMTEXT_DATEI=$ein/systemtext.txt   # Versuch 68
A=$ein/agents; export HOME=${HOME:-/root} MODELLE=${MODELLE:-/opt/modelle} ASE_KOSTEN ASE_LAUF=${ASE_LAUF:-ec2-$BIDDER}
L=$aus/lauf.txt
{ echo "START $(date -Is) $BIDDER, $LAEUFE Lauf/Läufe, $SERVER Server"
  echo "Rechner: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2-), $(nproc) vCPU, $(free -g | awk '/Mem:/{print $2}') GiB"; } >> "$L"
mkdir -p "$aus/serie"; [ -d "$ein/serie" ] && cp -r --update=none "$ein/serie/." "$aus/serie/"
echo "Ergebnisse schon da: $(find "$aus/serie" -name result.json | wc -l); Systemtext: $([ -n "${ASE_SYSTEMTEXT_DATEI:-}" ] && sha256sum "$ASE_SYSTEMTEXT_DATEI" | cut -d" " -f1 || echo keiner)" >> "$L"

if [ "${HOLEN:-1}" = 1 ]; then
  # libvulkan1: das Release ist der Vulkan-Build wie auf Harrysole; mit -dev none rechnet es nur auf der CPU
  # (auf einem frischen Image ist die Paketliste leer: erst update; beim Start hält oft unattended-upgrades die Sperre)
  if ! ldconfig -p | grep -q 'libvulkan.so.1 '; then
    { apt-get -o DPkg::Lock::Timeout=600 update -q && DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=600 install -y -q libvulkan1; } \
      >> "$aus/apt.log" 2>&1 || { echo "libvulkan1 nicht installiert (apt.log)" >> "$L"; exit 3; }
  fi
  prog=$(python3 -c 'import json,os,sys; print(os.path.expanduser(json.load(open(sys.argv[1]))["programm"]))' "$A/configs/llama/$BIDDER.json")
  if [ ! -x "$prog" ]; then
    datei=llama-b13435-bin-ubuntu-vulkan-x64.tar.gz; ziel=$HOME/Programme/llama-b13435; mkdir -p "$ziel"
    # Prüfsumme aus der Angabe des Projekts selbst (GitHub-Release, Feld digest), wie auf Harrysole
    soll=$(curl -sSf https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/b13435 | python3 -c \
      'import json,sys; d=[a for a in json.load(sys.stdin)["assets"] if a["name"]==sys.argv[1]]; print(d[0]["digest"].split(":",1)[1] if d and d[0].get("digest") else "")' "$datei")
    [ -n "$soll" ] || { echo "keine Prüfsumme für $datei bei GitHub" >> "$L"; exit 3; }
    curl -sSfL -o "/tmp/$datei" "https://github.com/ggml-org/llama.cpp/releases/download/b13435/$datei" || { echo "Download $datei" >> "$L"; exit 3; }
    echo "$soll  /tmp/$datei" | sha256sum -c --status || { echo "$datei: sha256 falsch" >> "$L"; exit 3; }
    tar -xzf "/tmp/$datei" -C "$ziel"
    [ -x "$prog" ] || { echo "nach dem Entpacken fehlt $prog: $(find "$ziel" -name llama-server)" >> "$L"; exit 3; }
    echo "Programm: $datei, sha256 $soll" >> "$L"
  fi
  bash "$A/llama_holen.sh" "$BIDDER" >> "$L" 2>&1 || { echo "Modell nicht geholt" >> "$L"; exit 3; }
fi

pids=()
for i in $(seq 1 "$SERVER"); do
  PORT=$((8090 + i)) bash "$A/llama_dienst.sh" "$BIDDER" > "$aus/dienst-$i.log" 2>&1 < /dev/null & pids+=($!)
done
trap 'kill "${pids[@]}" 2>/dev/null; wait 2>/dev/null' EXIT
for i in $(seq 1 "$SERVER"); do
  ok=0; for _ in $(seq 600); do curl -s -m 2 "http://127.0.0.1:$((8090 + i))/health" | grep -q '"ok"' && { ok=1; break; }
    kill -0 "${pids[$((i - 1))]}" 2> /dev/null || break; sleep 2; done
  [ $ok = 1 ] || { echo "Server $i nicht bereit (dienst-$i.log)" >> "$L"; exit 3; }
done
echo "Server bereit $(date -Is)" >> "$L"

# Fälle reihum auf die Server; je Server ein Abfrager, nacheinander wie auf Harrysole
mapfile -t faelle < "$ein/faelle.txt"
t=$(date +%s); rc=0; qs=()
for i in $(seq 1 "$SERVER"); do
  teil=(); for j in "${!faelle[@]}"; do [ $((j % SERVER + 1)) = "$i" ] && teil+=("${faelle[$j]}"); done
  [ ${#teil[@]} = 0 ] && continue
  PORT=$((8090 + i)) python3 "$A/llama_melden.py" "$LAEUFE" "$aus/serie" "$ein/fragen" "$BIDDER" "${teil[@]}" > "$aus/melden-$i.log" 2>&1 & qs+=($!)
done
for q in "${qs[@]}"; do wait "$q" || rc=1; done
n=$(find "$aus/serie" -name result.json | wc -l); f=$(find "$aus/serie" -name fehler.json | wc -l)
echo "ENDE $(date -Is) Exit $rc in $(( $(date +%s) - t )) s, Ergebnisse $n von $(( ${#faelle[@]} * LAEUFE )), Fehler $f" >> "$L"
exit $rc
