import pytest
from zuordnung import zuordne


def summe(kosten, z):
    return sum(kosten[i][j] for i, j in enumerate(z))


def test_einfach():
    assert zuordne([[1, 5], [4, 2]], [1, 1]) == [0, 1]


def test_leer():
    assert zuordne([], [3]) == []


def test_nicht_gierig():
    kosten = [[1, 2], [1, 10]]
    assert summe(kosten, zuordne(kosten, [1, 1])) == 3


def test_verboten_braucht_umweg():
    kosten = [[1, 3], [2, None]]
    assert zuordne(kosten, [1, 1]) == [1, 0]


def test_unmoeglich():
    with pytest.raises(ValueError):
        zuordne([[1, None], [2, None]], [1, 5])
