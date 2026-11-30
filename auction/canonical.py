"""Canonical JSON and the bid hash.

The language admits only objects, lists, strings and integers (no floats), and all
object keys are ASCII identifiers. For that subset, sorted keys with compact
separators equal RFC 8785 (JCS), the canonical form ase uses for its term hash.
"""

from __future__ import annotations

import hashlib
import json


def canonical(data: object) -> bytes:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def bid_hash(data: object) -> str:
    return "sha256:" + hashlib.sha256(canonical(data)).hexdigest()
