#!/usr/bin/env bash
# Before a series in a subscription: reading and 5-hour window; on this computer: the duration (pruefen.py).
cd "$(dirname "$0")/../.." || exit 2
exec python3 agents/firma/pruefen.py fenster "$@"
