# Abnahmebericht

Artikel.scala: `Artikel.name(id)` liefert den Namen zu einer Nummer. Geprüft von test/ArtikelTest.scala (ArtikelTest): erwartet "Artikel 7" bei 7.

Bestand.scala: `Bestand.frei(gesamt, reserviert)` liefert den freien Bestand. Geprüft von test/BestandTest.scala (BestandTest): erwartet 6 bei 10 und 4.

Etikett.scala: `Etikett.text(name, preis)` liefert den Text des Etiketts. Geprüft von test/EtikettTest.scala (EtikettTest): erwartet "Schraube: 3 EUR".

Lieferung.scala: `Lieferung.tage(express)` liefert die Tage bis zur Lieferung. Geprüft von test/LieferungTest.scala (LieferungTest): erwartet 1 bei Express.

Preis.scala: `Preis.brutto(netto)` liefert den Bruttopreis. Geprüft von test/PreisTest.scala (PreisTest): erwartet 120 bei 100.

Tests: 5 tests, 0 failed
