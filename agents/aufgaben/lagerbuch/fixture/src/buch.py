from decimal import Decimal

import meldung
from geld import runde
from schichten import Schichten


class Fehlbestand(Exception):
    pass


def _menge(menge, null_erlaubt=False):
    if not isinstance(menge, int) or menge < 0 or (menge == 0 and not null_erlaubt):
        raise ValueError(f"Menge {menge!r}")
    return menge


def _wert(teile):
    return runde(sum((n * preis for _, n, preis in teile), Decimal(0)))


class Lagerbuch:
    def __init__(self):
        self._lager = {}
        self._nummer = 0

    def _schichten(self, lager, artikel):
        return self._lager.setdefault((lager, artikel), Schichten())

    def _neue_nummer(self):
        self._nummer += 1
        return self._nummer

    def eingang(self, lager, artikel, menge, preis):
        _menge(menge)
        nummer = self._neue_nummer()
        preis = Decimal(preis)
        if preis < 0:
            raise ValueError(f"Preis {preis}")
        self._schichten(lager, artikel).lege(nummer, menge, preis)

    def ausgang(self, lager, artikel, menge):
        _menge(menge)
        s = self._schichten(lager, artikel)
        try:
            return _wert(s.nimm_aelteste(menge))
        except IndexError:
            raise Fehlbestand(f"{artikel} in {lager}: {menge} verlangt") from None

    def umbuchung(self, von, nach, artikel, menge):
        _menge(menge)
        if von == nach:
            raise ValueError("von und nach sind gleich")
        s = self._schichten(von, artikel)
        if menge > s.menge():
            raise Fehlbestand(f"{artikel} in {von}: {s.menge()} da, {menge} verlangt")
        ziel = self._schichten(nach, artikel)
        for nummer, n, preis in s.nimm_aelteste(menge):
            ziel.lege(nummer, n, preis)

    def inventur(self, lager, artikel, gezaehlt):
        _menge(gezaehlt, null_erlaubt=True)
        s = self._schichten(lager, artikel)
        differenz = gezaehlt - s.menge()
        if differenz < 0:
            return -_wert(s.nimm_aelteste(-differenz))
        if differenz > 0:
            preis = s.liste[-1][2] if s.liste else Decimal(0)
            s.lege(self._neue_nummer(), differenz, preis)
            return runde(differenz * preis)
        return runde(0)

    def bestand(self, lager, artikel):
        s = self._lager.get((lager, artikel))
        return s.menge() if s else 0

    def wert(self, lager=None):
        return runde(sum((s.roh_wert() for (l, _), s in self._lager.items() if lager is None or l == lager), Decimal(0)))

    def schichten(self, lager, artikel):
        s = self._lager.get((lager, artikel))
        return [tuple(x) for x in s.liste] if s else []

    def meldungen(self, mindest):
        je_artikel = {}
        for (_, artikel), s in self._lager.items():
            je_artikel[artikel] = je_artikel.get(artikel, 0) + s.menge()
        return meldung.meldungen(je_artikel, mindest)
