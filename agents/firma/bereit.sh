#!/usr/bin/env bash
# Before every call with an effect: tests, counter-tests and stand-in hold for this state (pruefen.py).
cd "$(dirname "$0")/../.." || exit 2
exec python3 agents/firma/pruefen.py bereit
