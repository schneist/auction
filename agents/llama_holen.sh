#!/usr/bin/env bash
# Fetches the files of configs/llama/<BIDDER>.json from a Hugging Face repository (`quelle`) into MODELLE (default
# ~/Modelle), resumes partial files, checks every sha256. Waits up to 24 h for the download host to answer.
# Usage: llama_holen.sh BIDDER       Exit 0: all files there and correct; 1: not.
set -u
[ $# -eq 1 ] || { echo "usage: $0 BIDDER" >&2; exit 2; }
cfg=$(cd "$(dirname "$0")" && pwd)/configs/llama/$1.json; ziel=${MODELLE:-$HOME/Modelle}; mkdir -p "$ziel"; ende=$(( $(date +%s) + 86400 ))
quelle=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["quelle"])' "$cfg")
while read -r hash datei; do
  until [ -f "$ziel/$datei" ]; do
    if curl -sSfL --connect-timeout 10 --speed-limit 10000 --speed-time 60 -C - -o "$ziel/$datei.teil" "$quelle/resolve/main/$datei"; then
      if echo "$hash  $ziel/$datei.teil" | sha256sum -c --status; then mv "$ziel/$datei.teil" "$ziel/$datei"; echo "$(date -Is) $datei ok"
      else echo "$datei: wrong sha256, removed"; rm -f "$ziel/$datei.teil"; exit 1; fi
    else
      [ "$(date +%s)" -lt $ende ] || { echo "gave up after 24 h"; exit 1; }
      sleep 60
    fi
  done
done < <(python3 -c 'import json,sys; [print(h,f) for f,h in sorted(json.load(open(sys.argv[1]))["sha256"].items())]' "$cfg")
