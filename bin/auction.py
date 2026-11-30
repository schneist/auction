#!/usr/bin/env python3
"""Entry point: python3 bin/auction.py <command> <paths…> (see auction/cli.py)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from auction.cli import main  # noqa: E402

sys.exit(main(sys.argv[1:]))
