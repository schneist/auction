#!/usr/bin/env bash
# The answers of a run against what was to be asked, for every cell and model; exit 0 only if none is missing (pruefen.py).
cd "$(dirname "$0")/../.." || exit 2
exec python3 agents/firma/pruefen.py vollstaendig "$@"
