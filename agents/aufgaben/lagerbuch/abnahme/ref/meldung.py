def meldungen(bestand_je_artikel, mindest):
    ergebnis = []
    for artikel in sorted(mindest):
        bestand = bestand_je_artikel.get(artikel, 0)
        if bestand <= mindest[artikel]:
            ergebnis.append((artikel, bestand))
    return ergebnis
