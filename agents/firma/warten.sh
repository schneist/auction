#!/usr/bin/env bash
# Waits for a detached run, below the limit of a step: 0 done, 4 still running, 5 ended without being done (pruefen.py).
cd "$(dirname "$0")/../.." || exit 2
exec python3 agents/firma/pruefen.py warten "$@"
