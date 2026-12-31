#!/usr/bin/env bash
# Before the evaluation: every released way is complete (pruefen.py).
cd "$(dirname "$0")/../.." || exit 2
exec python3 agents/firma/pruefen.py alle-da "$@"
