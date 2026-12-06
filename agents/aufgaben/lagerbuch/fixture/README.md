# lagerbuch

Lagerbuch mit Bewertung nach Schichten (zuerst herein, zuerst hinaus). Quellen unter `src/` (`buch.py`, `schichten.py`, `geld.py`, `meldung.py`), Tests unter `test/`, Build und Tests: `./run-tests.sh`.

## Spezifikation

`from buch import Lagerbuch, Fehlbestand`

Jeder Wareneingang bildet eine Schicht: Menge, Preis je Stück und eine laufende Nummer, die im ganzen Lagerbuch nur einmal vergeben wird. Die Schichten eines Artikels in einem Lager sind immer nach dieser Nummer geordnet; die kleinste Nummer ist die älteste Schicht.

Mengen sind ganze Zahlen größer 0 (bei `inventur` 0 oder größer); alles andere, auch `True` oder `2.0`, löst `ValueError` aus. Preise sind `Decimal`, 0 oder größer. Geldbeträge im Ergebnis sind `Decimal` mit zwei Nachkommastellen; gerundet wird kaufmännisch (ab der Hälfte weg von der Null) und genau einmal, am Ende einer Summe.

- `eingang(lager, artikel, menge, preis)`: neue Schicht mit neuer Nummer. Kein Ergebnis.
- `ausgang(lager, artikel, menge) -> Decimal`: nimmt aus den ältesten Schichten zuerst. Ergebnis: der Wert der entnommenen Stücke. Reicht der Bestand nicht, wird `Fehlbestand` ausgelöst, und das Lagerbuch bleibt unverändert.
- `umbuchung(von, nach, artikel, menge)`: nimmt aus den ältesten Schichten von `von` und legt sie mit Preis und Nummer in `nach`; dort ordnen sie sich nach ihrer Nummer ein. Kommt eine Nummer in `nach` schon vor (ein Teil derselben Schicht wurde früher umgebucht), werden die Mengen zusammengelegt. `Fehlbestand` wie bei `ausgang`. `von == nach` löst `ValueError` aus.
- `inventur(lager, artikel, gezaehlt) -> Decimal`: setzt den Bestand auf `gezaehlt`. Fehlen Stücke, werden sie aus den jüngsten Schichten zuerst genommen; Ergebnis ist ihr Wert mit negativem Vorzeichen. Sind es mehr, entsteht eine neue Schicht mit neuer Nummer zum Preis der jüngsten Schicht dieses Artikels in diesem Lager (ohne Schicht: Preis 0); Ergebnis ist ihr Wert. Stimmt der Bestand, ist das Ergebnis `Decimal("0.00")`, und es wird keine Nummer vergeben.
- `bestand(lager, artikel) -> int`: Stücke in diesem Lager, 0 wenn unbekannt.
- `wert(lager=None) -> Decimal`: Wert aller Schichten des Lagers, ohne Angabe aller Lager.
- `schichten(lager, artikel) -> list[tuple[int, int, Decimal]]`: (Nummer, Menge, Preis) in der Reihenfolge der Nummern; Schichten mit Menge 0 gibt es nicht.
- `meldungen(mindest) -> list[tuple[str, int]]`: `mindest` ordnet Artikeln einen Mindestbestand zu. Ergebnis: (Artikel, Bestand über alle Lager) für jeden Artikel aus `mindest`, dessen Bestand den Mindestbestand erreicht oder unterschreitet, nach Artikel sortiert. Ein Artikel, den das Lagerbuch nicht kennt, hat Bestand 0.

Prüfungen der Argumente kommen vor jeder Änderung: Ein Aufruf, der eine Ausnahme auslöst, ändert nichts, auch keine Nummer. Ein fehlerhaftes Argument (`ValueError`) geht `Fehlbestand` vor.
