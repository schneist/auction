"""Acceptance for zuordnung: pruefe.py SRC. Seeded cases, sum of prices against the reference; exit 0 or 1."""
import importlib.util
import itertools
import random
import sys
import time

import referenz


def lade(src):
    spec = importlib.util.spec_from_file_location("kandidat", src + "/zuordnung.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.zuordne


def summe(kosten, kap, z):
    if not isinstance(z, list) or len(z) != len(kosten):
        return "kein vollständiges Ergebnis"
    last = [0] * len(kap)
    total = 0
    for i, j in enumerate(z):
        if not isinstance(j, int) or isinstance(j, bool) or not 0 <= j < len(kap) or kosten[i][j] is None:
            return f"Auftrag {i}: unzulässiger Bearbeiter {j!r}"
        last[j] += 1
        total += kosten[i][j]
    if any(l > k for l, k in zip(last, kap)):
        return "Kapazität überschritten"
    return total


def brute(kosten, kap):
    best = None
    for z in itertools.product(range(len(kap)), repeat=len(kosten)):
        t = summe(kosten, kap, list(z))
        if isinstance(t, int) and (best is None or t < best):
            best = t
    return best


def fall(rng, n, m):
    kap = [rng.randint(0, max(1, (2 * n) // m + 1)) for _ in range(m)]
    dichte = rng.choice([0.0, 0.15, 0.4])
    kosten = [[None if rng.random() < dichte else rng.randint(0, rng.choice([5, 30, 1000])) for _ in range(m)]
              for _ in range(n)]
    return kosten, kap


def main():
    kandidat = lade(sys.argv[1])
    rng = random.Random(20261206)
    for _ in range(150):  # the reference itself against brute force
        kosten, kap = fall(rng, rng.randint(0, 6), rng.randint(1, 3))
        try:
            ref = summe(kosten, kap, referenz.zuordne(kosten, kap))
        except ValueError:
            ref = None
        if ref != brute(kosten, kap):
            print("reference wrong on", kosten, kap)
            return 2
    faelle = [fall(rng, rng.randint(0, 8), rng.randint(1, 4)) for _ in range(120)]
    faelle += [fall(rng, rng.randint(20, 60), rng.randint(3, 8)) for _ in range(40)]
    faelle += [fall(rng, 60, 8) for _ in range(5)]
    for nr, (kosten, kap) in enumerate(faelle):
        try:
            ref = summe(kosten, kap, referenz.zuordne(kosten, kap))
        except ValueError:
            ref = None
        kopie = [list(z) for z in kosten]
        start = time.monotonic()
        try:
            got = summe(kosten, kap, kandidat(kopie, list(kap)))
        except ValueError:
            got = None
        except Exception as e:  # noqa: BLE001
            got = f"{type(e).__name__}: {e}"
        dauer = time.monotonic() - start
        if got != ref:
            print(f"case {nr} ({len(kosten)} x {len(kap)}): expected {ref}, got {got}")
            return 1
        if dauer > 1.0:
            print(f"case {nr} ({len(kosten)} x {len(kap)}): {dauer:.1f} s, limit 1 s")
            return 1
    print(f"OK {len(faelle)} cases")
    return 0


if __name__ == "__main__":
    sys.exit(main())
