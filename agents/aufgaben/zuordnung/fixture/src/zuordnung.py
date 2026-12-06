def zuordne(kosten, kapazitaet):
    frei = list(kapazitaet)
    ergebnis = []
    for zeile in kosten:
        bester = None
        for j, preis in enumerate(zeile):
            if preis is None or frei[j] == 0:
                continue
            if bester is None or preis < zeile[bester]:
                bester = j
        if bester is None:
            raise ValueError("keine vollständige Zuordnung")
        frei[bester] -= 1
        ergebnis.append(bester)
    return ergebnis
