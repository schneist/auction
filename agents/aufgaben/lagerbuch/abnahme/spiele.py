"""Plays seeded sequences of calls against the Lagerbuch found on PYTHONPATH and prints one transcript line per call."""
import random
from decimal import Decimal

from buch import Lagerbuch

LAGER = ["nord", "sued", "west"]
ARTIKEL = ["draht", "mutter", "schraube"]
PREISE = ["0.005", "0.015", "0.025", "0.125", "0.335", "1.005", "2.50", "0.70", "3", "0"]
SCHLECHT = [0, -1, True, 2.0, "3", None]


def zeige(x):
    if isinstance(x, Decimal):
        return f"D{x}" if x == x.quantize(Decimal("0.01")) and -x.as_tuple().exponent == 2 else f"D?{x!r}"
    if isinstance(x, (list, tuple)):
        return "[" + ",".join(zeige(y) for y in x) + "]"
    return repr(x)


def ruf(f, *a):
    try:
        return zeige(f(*a))
    except Exception as e:  # noqa: BLE001
        return "!" + type(e).__name__


def zustand(b):
    teile = [zeige(b.wert()), ruf(b.meldungen, {"draht": 5, "mutter": 0, "schraube": 12, "niet": 2})]
    for l in LAGER:
        teile.append(zeige(b.wert(l)))
        for a in ARTIKEL:
            teile.append(f"{b.bestand(l, a)}:" + ",".join(f"{n}/{m}/{p.normalize():f}" for n, m, p in b.schichten(l, a)))
    return " ".join(teile)


def main():
    rng = random.Random(712)
    for folge in range(120):
        b = Lagerbuch()
        for schritt in range(rng.randint(5, 40)):
            l, a = rng.choice(LAGER), rng.choice(ARTIKEL[: rng.choice([1, 3])])
            m = rng.choice(SCHLECHT) if rng.random() < 0.08 else rng.randint(1, 12)
            art = rng.choice(["ein", "ein", "ein", "ein", "ein", "ein", "aus", "aus", "um", "um", "um", "inv", "meld"])
            if art == "ein":
                p = Decimal("-1") if rng.random() < 0.05 else Decimal(rng.choice(PREISE))
                r = ruf(b.eingang, l, a, m, p)
            elif art == "aus":
                r = ruf(b.ausgang, l, a, m)
            elif art == "um":
                r = ruf(b.umbuchung, l, rng.choice(LAGER), a, m)
            elif art == "inv":
                ist = b.bestand(l, a)
                g = m if not isinstance(m, int) or isinstance(m, bool) or m < 0 else rng.choice([ist, max(0, ist - m), ist + m, 0])
                r = ruf(b.inventur, l, a, g)
            else:
                ges = sum(b.bestand(x, a) for x in LAGER)
                r = ruf(b.meldungen, {a: rng.choice([ges, ges + 1, max(0, ges - 1)]), "niet": rng.choice([0, 1])})
            print(f"{folge}.{schritt} {art} {r} | {zustand(b)}")


if __name__ == "__main__":
    main()
