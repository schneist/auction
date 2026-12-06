#!/usr/bin/env bash
# Tests: pytest über test/, Quellen unter src/.
cd "$(dirname "$0")" || exit 2
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 exec python3 -m pytest -q -p no:cacheprovider test
