"""Reference for oeffnung."""
import re
from datetime import date, datetime, timedelta

TAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
ZEIT = re.compile(r"([0-9]{2}):([0-9]{2})\Z")


def _zeit(text):
    m = ZEIT.match(text)
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        raise ValueError(f"Uhrzeit {text!r}")
    return int(m.group(1)) * 60 + int(m.group(2))


def _tag(text):
    if text not in TAGE:
        raise ValueError(f"Wochentag {text!r}")
    return TAGE.index(text)


def _datum(text):
    if not re.match(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\Z", text):
        raise ValueError(f"Datum {text!r}")
    return date(int(text[:4]), int(text[5:7]), int(text[8:]))


def _parse(regeln):
    klauseln, aus = [], []
    for roh in regeln.split(";"):
        teile = roh.strip().split(" ")
        if teile == [""]:
            raise ValueError("leere Klausel")
        if len(teile) != 2:
            raise ValueError(f"Klausel {roh!r}")
        if teile[0] == "aus":
            grenzen = teile[1].split("..")
            if len(grenzen) > 2:
                raise ValueError(f"Ausnahme {roh!r}")
            von = _datum(grenzen[0])
            bis = _datum(grenzen[-1])
            if bis < von:
                raise ValueError(f"Ausnahme {roh!r}")
            aus.append((von, bis))
            continue
        tage = set()
        for t in teile[0].split(","):
            if "-" in t:
                a, _, b = t.partition("-")
                a, b = _tag(a), _tag(b)
                while True:
                    tage.add(a)
                    if a == b:
                        break
                    a = (a + 1) % 7
            else:
                tage.add(_tag(t))
        minuten = set()  # minutes after 00:00 of the clause's day, may exceed 1439
        for z in teile[1].split(","):
            if "-" in z or "/" in z:
                m = re.match(r"([^-/]*)-([^-/]*)/([0-9]+)\Z", z)
                if not m:
                    raise ValueError(f"Folge {z!r}")
                a, b, schritt = _zeit(m.group(1)), _zeit(m.group(2)), int(m.group(3))
                if not 1 <= schritt <= 1440:
                    raise ValueError(f"Schritt {z!r}")
                if b < a:
                    b += 1440
                minuten.update(range(a, b + 1, schritt))
            else:
                minuten.add(_zeit(z))
        klauseln.append((tage, sorted(minuten)))
    return klauseln, aus


def naechste(regeln, ab, n):
    klauseln, aus = _parse(regeln)
    if n < 0:
        raise ValueError("n < 0")
    if not klauseln or n == 0:
        return []
    ergebnis = []
    tag = ab.date() - timedelta(days=1)
    while True:
        heute = set()
        for start in (tag - timedelta(days=1), tag):  # clauses of yesterday reach into today
            for tage, minuten in klauseln:
                if start.weekday() in tage:
                    for m in minuten:
                        t = datetime(start.year, start.month, start.day) + timedelta(minutes=m)
                        if t.date() == tag:
                            heute.add(t)
        if not any(von <= tag <= bis for von, bis in aus):
            for t in sorted(heute):
                if t > ab:
                    ergebnis.append(t)
                    if len(ergebnis) == n:
                        return ergebnis
        tag += timedelta(days=1)
