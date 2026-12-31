#!/usr/bin/env bash
# After a series: the second reading; on this computer: measured duration and sleep (pruefen.py).
cd "$(dirname "$0")/../.." || exit 2
exec python3 agents/firma/pruefen.py danach "$@"
