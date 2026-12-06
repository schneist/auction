from datetime import datetime as dt

import pytest
from oeffnung import naechste

MO = dt(2026, 12, 7, 0, 0)  # ein Montag


def test_einzelner_termin():
    assert naechste("Mi 09:30", MO, 2) == [dt(2026, 12, 9, 9, 30), dt(2026, 12, 16, 9, 30)]


def test_echt_nach_ab():
    assert naechste("Mo 00:00", MO, 1) == [dt(2026, 12, 14, 0, 0)]


def test_bereich_und_folge():
    assert naechste("Sa-Mo 10:00-11:00/30", MO, 4) == [
        dt(2026, 12, 7, 10, 0), dt(2026, 12, 7, 10, 30), dt(2026, 12, 7, 11, 0), dt(2026, 12, 12, 10, 0)]


def test_ueber_mitternacht():
    assert naechste("Fr 22:00-01:00/60", MO, 4) == [
        dt(2026, 12, 11, 22, 0), dt(2026, 12, 11, 23, 0), dt(2026, 12, 12, 0, 0), dt(2026, 12, 12, 1, 0)]


def test_ausnahme_und_doppelte():
    assert naechste("Mo,Di 08:00; Di 08:00,12:00; aus 2026-12-08", MO, 3) == [
        dt(2026, 12, 7, 8, 0), dt(2026, 12, 14, 8, 0), dt(2026, 12, 15, 8, 0)]


def test_nur_ausnahme():
    assert naechste("aus 2026-12-24..2026-12-26", MO, 3) == []


@pytest.mark.parametrize("regeln", ["", "Mo 08:00;", "Xx 08:00", "Mo 24:00", "Mo 08:00-09:00", "Mo 08:00-09:00/0",
                                    "aus 2026-02-30", "aus 2026-12-26..2026-12-24", "Mo"])
def test_fehler(regeln):
    with pytest.raises(ValueError):
        naechste(regeln, MO, 1)
