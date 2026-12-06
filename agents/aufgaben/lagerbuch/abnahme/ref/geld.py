from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


def runde(betrag):
    return Decimal(betrag).quantize(CENT, rounding=ROUND_HALF_UP)
