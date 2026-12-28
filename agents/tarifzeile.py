#!/usr/bin/env python3
"""The line on the tariff that stands beside the amount of a series (ase L#145: the half price was once not named, and once
promised although the tariff in use already was the half price).

    python3 agents/tarifzeile.py WAY USD        WAY: a key of tarife.json (bedrock:flex, bedrock:default, anbieter, konto)

    tariff: <tariff>; cheaper: <way>, <USD> instead of <USD>
    tariff: <tariff>; cheaper: no, because <reason>

The projection of a series prints it (`zeile`); the series starts only with ASE_TARIF = that line, word for word, so that it was
printed and read before the user was asked (`verlangt`). A new way of calling gets its entry in tarife.json, with its source, before its
first series. tests/test_arms.py: every script of a trial that starts a series asks for the line. Exit 0; 2 usage.
"""
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARIFE = json.loads((HERE / "tarife.json").read_text())


def zeile(way, usd, models=()):
    """The line for an amount in USD; models: those of the series, for an exception of one of them."""
    t = TARIFE[way]
    other = {m: t["except"][m] for m in models if m in t.get("except", {})}
    if other:
        return f"tariff: {t['tariff']}; cheaper: " + ", ".join(f"{m} through {x['way']} at {x['factor']:g} of its price" for m, x in other.items())
    if "cheaper" in t:
        return f"tariff: {t['tariff']}; cheaper: {t['cheaper']['way']}, {usd * t['cheaper']['factor']:.2f} USD instead of {usd:.2f}"
    return f"tariff: {t['tariff']}; cheaper: no, because {t['because']}"


def bedrock(models):
    """The way of a series through Bedrock, from the settings its calls are made with."""
    ways = {"bedrock:" + json.loads((HERE / "configs/bedrock" / f"{m}.json").read_text()).get("serviceTier", "default") for m in models}
    assert len(ways) == 1, ("one tariff a series: ask for the models of each tariff apart", sorted(ways))
    return ways.pop()


def verlangt(line):
    """None if ASE_TARIF is the line; else what to say instead of starting."""
    return None if os.environ.get("ASE_TARIF") == line else f"no series without its tariff; name this line to the user with the amount, then set ASE_TARIF to it: {line}"


def main(argv):
    if len(argv) != 2 or argv[0] not in TARIFE:
        print(__doc__, file=sys.stderr)
        return 2
    print(zeile(argv[0], float(argv[1])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
