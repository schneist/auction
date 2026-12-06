from datetime import datetime, timedelta

TAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]


def naechste(regeln, ab, n):
    klauseln = []
    for roh in regeln.split(";"):
        tag, zeit = roh.split()
        stunde, minute = zeit.split(":")
        klauseln.append((TAGE.index(tag), int(stunde), int(minute)))
    ergebnis = []
    tag = ab.date()
    while len(ergebnis) < n:
        for wochentag, stunde, minute in klauseln:
            t = datetime(tag.year, tag.month, tag.day, stunde, minute)
            if tag.weekday() == wochentag and t > ab:
                ergebnis.append(t)
        tag += timedelta(days=1)
    return ergebnis[:n]
