#!/usr/bin/env bash
# Trial 62: melden.sh for models in Amazon Bedrock. One Converse call for each case of CASES and each of N runs, no
# tools offered, no system text, through the role ducktest-ase-bedrock (profile ducktest-bedrock, ase
# tools/aws/bedrock-pruefen.sh writes it). The calls run in bedrock_melden.py, WORKERS at a time (default 4), in one
# process; this script starts it and passes a stop of the cost guard on (its name ends in melden.sh, which the guard
# looks for). Same layout and result.json as melden.sh, so melden.py auswerten, vollstaendig.py and kostenwaechter.py
# work unchanged.
# Usage: bedrock_melden.sh N OUT FRAGEN BIDDER CASE...   BIDDER names configs/bedrock/<BIDDER>.json:
#   {"modelId", "region", "serviceTier" ("flex" or "default"), "maxTokens", "preisIn", "preisOut", "preisQuelle"}
# botocore: the copy inside the aws CLI under AWSCLI_DIR, or an installed one.
# Starts only under ase tools/lauf.sh (ASE_LAUF set) and with ASE_KOSTEN. Exit 0 if every call gave a result, 1 if one
# did not, 2 usage.
set -u
[ $# -ge 5 ] || { echo "usage: $0 N OUT FRAGEN BIDDER CASE..." >&2; exit 2; }
[ -n "${ASE_LAUF:-}" ] || { echo "$0: start it with ASE_REPO/tools/lauf.sh <name> <dir> $0 ..." >&2; exit 2; }
[ -n "${ASE_KOSTEN:-}" ] || { echo "$0: set ASE_KOSTEN to the cost told to the user before this start" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd)
python3 "$here/bedrock_melden.py" "$@" &
kind=$!
trap 'kill "$kind" 2> /dev/null; wait "$kind"; exit 1' TERM INT
wait "$kind"
