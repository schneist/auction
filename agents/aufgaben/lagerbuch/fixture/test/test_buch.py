from decimal import Decimal as D

import pytest
from buch import Fehlbestand, Lagerbuch


def buch():
    b = Lagerbuch()
    b.eingang("nord", "schraube", 10, D("0.50"))
    b.eingang("nord", "schraube", 10, D("0.70"))
    return b


def test_ausgang_aelteste_zuerst():
    b = buch()
    assert b.ausgang("nord", "schraube", 12) == D("6.40")
    assert b.schichten("nord", "schraube") == [(2, 8, D("0.70"))]


def test_fehlbestand_aendert_nichts():
    b = buch()
    with pytest.raises(Fehlbestand):
        b.ausgang("nord", "schraube", 21)
    assert b.bestand("nord", "schraube") == 20
    assert b.schichten("nord", "schraube") == [(1, 10, D("0.50")), (2, 10, D("0.70"))]


def test_wert_rundet_einmal():
    b = Lagerbuch()
    for _ in range(3):
        b.eingang("nord", "draht", 1, D("0.004"))
    assert b.wert("nord") == D("0.01")
    assert b.wert() == D("0.01")


def test_umbuchung_behaelt_preis():
    b = buch()
    b.umbuchung("nord", "sued", "schraube", 4)
    assert b.schichten("sued", "schraube") == [(1, 4, D("0.50"))]
    assert b.bestand("nord", "schraube") == 16


def test_inventur_mehr():
    b = buch()
    assert b.inventur("nord", "schraube", 23) == D("2.10")
    assert b.schichten("nord", "schraube")[-1] == (3, 3, D("0.70"))


def test_meldungen():
    b = buch()
    assert b.meldungen({"schraube": 25, "mutter": 3}) == [("mutter", 0), ("schraube", 20)]
