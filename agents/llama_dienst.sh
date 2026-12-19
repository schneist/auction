#!/usr/bin/env bash
# Starts llama-server in the foreground with the model of configs/llama/<BIDDER>.json, on localhost only, one slot.
# Usage: llama_dienst.sh BIDDER      MODELLE (default ~/Modelle): folder of the GGUF files, PORT (default 8091).
# Program: `programm` of the config (default llama-server from PATH). Every file named under sha256 is checked before the start. Exit 2: usage or a file is missing or differs.
set -eu
[ $# -eq 1 ] || { echo "usage: $0 BIDDER" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd); cfg=$here/configs/llama/$1.json; modelle=${MODELLE:-$HOME/Modelle}
[ -f "$cfg" ] || { echo "$cfg missing" >&2; exit 2; }
python3 -c 'import json,sys; [print(f"{h}  {f}") for f,h in json.load(open(sys.argv[1]))["sha256"].items()]' "$cfg" \
  | (cd "$modelle" && sha256sum -c --strict) >&2 || { echo "model files missing or different" >&2; exit 2; }
datei=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["datei"])' "$cfg")
mapfile -t args < <(python3 -c 'import json,sys; print("\n".join(json.load(open(sys.argv[1]))["server"]))' "$cfg")
prog=$(python3 -c 'import json,os,sys; print(os.path.expanduser(json.load(open(sys.argv[1])).get("programm","llama-server")))' "$cfg")
exec "$prog" -m "$modelle/$datei" --alias "$1" --host 127.0.0.1 --port "${PORT:-8091}" -np 1 --no-webui "${args[@]}"
