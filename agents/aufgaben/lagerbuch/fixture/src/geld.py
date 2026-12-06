from decimal import Decimal

CENT = Decimal("0.01")


def runde(betrag):
    return Decimal(betrag).quantize(CENT)
