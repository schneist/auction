#!/usr/bin/env bash
# Trial 74: starts anbieter_melden.py and passes a stop of the cost guard on (its name ends in melden.sh, which the guard
# looks for). PYTHON (environment): the Python that has the package anthropic; default python3.
# Usage: anbieter_melden.sh N OUT FRAGEN ARM MODEL CASE...   ARM: an, aus; MODEL: haiku, sonnet, opus (configs/anbieter/).
# Starts only under ase tools/lauf.sh (ASE_LAUF set) and with ASE_KOSTEN. Exits as anbieter_melden.py: 0, 1, 2, 4.
set -u
[ $# -ge 6 ] || { echo "usage: $0 N OUT FRAGEN ARM MODEL CASE..." >&2; exit 2; }
[ -n "${ASE_LAUF:-}" ] || { echo "$0: start it with ASE_REPO/tools/lauf.sh <name> <dir> $0 ..." >&2; exit 2; }
[ -n "${ASE_KOSTEN:-}" ] || { echo "$0: set ASE_KOSTEN to the cost told to the user before this start" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd)
"${PYTHON:-python3}" "$here/anbieter_melden.py" "$@" &
kind=$!
trap 'kill "$kind" 2> /dev/null; wait "$kind"; exit 1' TERM INT
wait "$kind"
