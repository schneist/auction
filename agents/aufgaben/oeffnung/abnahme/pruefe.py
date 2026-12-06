"""Acceptance for oeffnung: pruefe.py SRC. Seeded rules against the reference; exit 0 or 1."""
import importlib.util
import multiprocessing
import random
import sys
from datetime import datetime, timedelta

import referenz

TAGE = referenz.TAGE


def lade(src):
    spec = importlib.util.spec_from_file_location("kandidat", src + "/oeffnung.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.naechste


def zeit(rng):
    return f"{rng.randint(0, 23):02d}:{rng.choice([0, 0, 15, 30, 45, 59, rng.randint(0, 59)]):02d}"


def klausel(rng, basis):
    if rng.random() < 0.25:
        a = basis.date() + timedelta(days=rng.randint(-2, 20))
        if rng.random() < 0.5:
            return f"aus {a.isoformat()}"
        return f"aus {a.isoformat()}..{(a + timedelta(days=rng.randint(0, 9))).isoformat()}"
    tage = ",".join(rng.choice(TAGE) if rng.random() < 0.5 else f"{rng.choice(TAGE)}-{rng.choice(TAGE)}"
                    for _ in range(rng.randint(1, 3)))
    zeiten = ",".join(zeit(rng) if rng.random() < 0.5 else
                      f"{zeit(rng)}-{zeit(rng)}/{rng.choice([1, 7, 15, 30, 45, 60, 90, 240, 600, 1440, rng.randint(1, 1440)])}"
                      for _ in range(rng.randint(1, 3)))
    return f"{tage} {zeiten}"


FALSCH = ["", " ", ";", "Mo 08:00;", ";Mo 08:00", "Mo 08:00;;Di 09:00", "Xx 08:00", "mo 08:00", "Mo, 08:00", "Mo-",
          "Mo 24:00", "Mo 8:00", "Mo 08:60", "Mo 08:00-09:00", "Mo 08:00-09:00/0", "Mo 08:00-09:00/1441",
          "Mo 08:00-09:00/x", "Mo 08:00-09:00/-5", "Mo 08:00,", "Mo ,08:00", "Mo 08:00 09:00", "Mo", "aus",
          "aus 2026-02-30", "aus 2026-12-26..2026-12-24", "aus 2026-13-01", "aus 26-12-01", "aus 2026-12-01..",
          "Mo 08:00; aus 2026-02-30", "Di 07:00; Mo 08:00-09:00", "Mo-Xx 08:00", "Mo 08:00/30", "Mo 0800",
          "Mo 08:00-09:00/1.5", "aus 2026-12-01 08:00"]


def rufe(f, regeln, ab, n, q=None):
    try:
        r = f(regeln, ab, n)
        r = [t.isoformat() for t in r] if isinstance(r, list) and all(isinstance(t, datetime) for t in r) else repr(r)
    except ValueError:
        r = "ValueError"
    except Exception as e:  # noqa: BLE001
        r = f"{type(e).__name__}: {e}"
    if q is not None:
        q.put(r)
    return r


def spiel(src, faelle, q):
    f = lade(src)
    q.put([rufe(f, *fall) for fall in faelle])


def main():
    rng = random.Random(4711)
    faelle = []
    for _ in range(400):
        basis = datetime(2026, rng.randint(1, 12), rng.randint(1, 28), rng.randint(0, 23), rng.choice([0, 0, 30, 59, 17]))
        regeln = rng.choice(["; ", ";", " ; "]).join(klausel(rng, basis) for _ in range(rng.randint(1, 4)))
        faelle.append((regeln, basis, rng.choice([0, 1, 3, 10, 40])))
    basis = datetime(2026, 12, 7, 0, 0)
    faelle += [(r, basis, 2) for r in FALSCH] + [("Mo 08:00", basis, -1), ("aus 2026-12-08", basis, -1)]
    faelle += [("Mo 00:00", basis, 2), ("So 23:59-00:00/1", basis, 3), ("Di 00:00-23:59/1440", basis, 2),
               ("Mo-So 12:00; aus 2026-12-07..2027-12-06", basis, 2), ("Sa 23:00-02:00/90; aus 2026-12-13", basis, 4),
               ("Sa 23:00-02:00/90; aus 2026-12-12", basis, 4), ("Do-Di 06:15", basis, 8)]
    erwartet = [rufe(referenz.naechste, *fall) for fall in faelle]
    q = multiprocessing.Queue()
    p = multiprocessing.Process(target=spiel, args=(sys.argv[1], faelle, q))
    p.start()
    try:
        bekommen = q.get(timeout=30)
    except Exception:  # noqa: BLE001
        p.kill()
        print("candidate gave no result within 30 s (endless loop?)")
        return 1
    p.join()
    for nr, (fall, e, b) in enumerate(zip(faelle, erwartet, bekommen)):
        if e != b:
            print(f"case {nr}: naechste({fall[0]!r}, {fall[1].isoformat()}, {fall[2]})\nexpected {str(e)[:200]}\ngot      {str(b)[:200]}")
            return 1
    print(f"OK {len(faelle)} cases")
    return 0


if __name__ == "__main__":
    sys.exit(main())
