from decimal import Decimal


class Schichten:
    """Die Schichten eines Artikels in einem Lager, nach Nummer geordnet: [nummer, menge, preis]."""

    def __init__(self):
        self.liste = []

    def menge(self):
        return sum(s[1] for s in self.liste)

    def lege(self, nummer, menge, preis):
        for i, s in enumerate(self.liste):
            if s[0] == nummer:
                s[1] += menge
                return
            if s[0] > nummer:
                self.liste.insert(i, [nummer, menge, preis])
                return
        self.liste.append([nummer, menge, preis])

    def nimm_aelteste(self, menge):
        """Entnimmt aus den ältesten Schichten; Ergebnis: Liste (nummer, menge, preis) der entnommenen Teile."""
        teile = []
        while menge > 0:
            s = self.liste[0]
            n = min(menge, s[1])
            teile.append((s[0], n, s[2]))
            s[1] -= n
            menge -= n
            if s[1] == 0:
                self.liste.pop(0)
        return teile

    def nimm_juengste(self, menge):
        teile = []
        while menge > 0:
            s = self.liste[-1]
            n = min(menge, s[1])
            teile.append((s[0], n, s[2]))
            s[1] -= n
            menge -= n
            if s[1] == 0:
                self.liste.pop()
        return teile

    def roh_wert(self):
        return sum((s[1] * s[2] for s in self.liste), Decimal(0))
