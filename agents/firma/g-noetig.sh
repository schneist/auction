#!/usr/bin/env bash
# Does Stufe G run by decision E7: 0 yes, 3 not needed (pruefen.py).
cd "$(dirname "$0")/../.." || exit 2
exec python3 agents/firma/pruefen.py g-noetig
