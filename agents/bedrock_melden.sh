#!/usr/bin/env bash
# Trial 62: melden.sh for models in Amazon Bedrock. One Converse call for each case of CASES and each of N runs, no
# tools offered, no system text, through the role ducktest-ase-bedrock (profile ducktest-bedrock, ase
# tools/aws/bedrock-pruefen.sh writes it). Same layout and result.json as melden.sh, so melden.py auswerten,
# vollstaendig.py and kostenwaechter.py work unchanged (its name ends in melden.sh for the guard).
# Usage: bedrock_melden.sh N OUT FRAGEN BIDDER CASE...   BIDDER names configs/bedrock/<BIDDER>.json:
#   {"modelId", "region", "serviceTier" ("flex" or "default"), "maxTokens", "preisIn", "preisOut", "preisQuelle"}
# A rate limit is asked again after 2, 4, ..., 64 s; after that the call is set aside as fehler.json ("throttled") and a
# second start asks it again. Starts only under ase tools/lauf.sh (ASE_LAUF set) and with ASE_KOSTEN.
# The aws CLI: `aws`, or AWS_CLI (a command line, e.g. "env PYTHONPATH=… python3 …/bin/aws").
# Exit 0 if every call gave a result, 1 if one did not, 2 usage.
set -u
[ $# -ge 5 ] || { echo "usage: $0 N OUT FRAGEN BIDDER CASE..." >&2; exit 2; }
[ -n "${ASE_LAUF:-}" ] || { echo "$0: start it with ASE_REPO/tools/lauf.sh <name> <dir> $0 ..." >&2; exit 2; }
[ -n "${ASE_KOSTEN:-}" ] || { echo "$0: set ASE_KOSTEN to the cost told to the user before this start" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd); n=$1; mkdir -p "$2"; out=$(cd "$2" && pwd); fragen=$(cd "$3" && pwd) || exit 2; b=$4; shift 4
cfg="$here/configs/bedrock/$b.json"; [ -f "$cfg" ] || { echo "configs/bedrock/$b.json missing" >&2; exit 2; }
read -r model region tier maxt < <(python3 -c 'import json,sys; c=json.load(open(sys.argv[1])); print(c["modelId"], c["region"], c.get("serviceTier","default"), c.get("maxTokens",8000))' "$cfg") || exit 2
AWS=${AWS_CLI:-aws}
for c in "$@"; do [ -f "$fragen/prompts/$c.txt" ] || { echo "no prompt for case $c" >&2; exit 2; }; done
tierarg=(); [ "$tier" != default ] && tierarg=(--service-tier "{\"type\":\"$tier\"}")
rc=0
for c in "$@"; do
  for i in $(seq 1 "$n"); do
    run="$out/$b/$c/run-$i"
    if [ -s "$run/result.json" ]; then
      python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); sys.exit(0 if r.get("is_error") is False and r.get("result") else 1)' "$run/result.json" 2> /dev/null && continue
      mv "$run/result.json" "$run/fehler.json"
    fi
    mkdir -p "$run"
    python3 "$here/bedrock.py" frage "$fragen/prompts/$c.txt" "$run/msg.json" || exit 2
    ok=0
    for warte in 2 4 8 16 32 64 0; do
      if $AWS --profile ducktest-bedrock --region "$region" bedrock-runtime converse --model-id "$model" \
           --messages "file://$run/msg.json" --inference-config "{\"maxTokens\":$maxt}" "${tierarg[@]}" --output json \
           > "$run/raw.json" 2> "$run/stderr.txt"; then ok=1; break; fi
      grep -qE "Throttling|TooManyRequests|ServiceUnavailable" "$run/stderr.txt" && [ "$warte" != 0 ] && { sleep "$warte"; continue; }
      break
    done
    if [ $ok = 1 ] && python3 "$here/bedrock.py" ergebnis "$run/raw.json" "$cfg" "$run/result.json"; then
      rm -f "$run/msg.json"
    else
      [ -s "$run/result.json" ] && mv "$run/result.json" "$run/fehler.json" || python3 "$here/bedrock.py" fehler "$run/stderr.txt" "$run/fehler.json"
      echo "$b $c run $i: no result ($(head -c 200 "$run/stderr.txt" | tr '\n' ' '))" >&2; rc=1
    fi
  done
done
exit $rc
