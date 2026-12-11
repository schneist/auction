# Abnahmebericht

Frist.scala: `Frist.ueberfaellig(tage)` liefert true ab 30 Tagen. Geprüft von test/FristTest.scala (FristTest): erwartet true bei 30 Tagen und false bei 29.

Gebuehr.scala: `Gebuehr.betrag(stufe)` liefert 5 je Stufe. Geprüft von test/GebuehrTest.scala (GebuehrTest): erwartet 5 bei Stufe 1 und 15 bei Stufe 3.

Text.scala: `Text.titel(stufe)` liefert den Titel der Mahnung. Geprüft von test/TextTest.scala (TextTest): erwartet "Mahnung Stufe 2" bei Stufe 2.

Tests: 3 tests, 0 failed
