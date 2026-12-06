# zuordnung

Aufträge werden Bearbeitern zugeordnet. Quelle `src/zuordnung.py`, Tests unter `test/`, Build und Tests: `./run-tests.sh`.

## Spezifikation

`zuordne(kosten, kapazitaet) -> list[int]`

- `kosten[i][j]` ist der Preis (ganze Zahl, 0 oder größer), wenn Bearbeiter `j` den Auftrag `i` übernimmt, oder `None`, wenn er ihn nicht übernehmen kann.
- `kapazitaet[j]` ist die Zahl der Aufträge, die Bearbeiter `j` höchstens übernimmt (ganze Zahl, 0 oder größer).
- Ergebnis: für jeden Auftrag `i` der Index seines Bearbeiters. Jeder Auftrag hat genau einen Bearbeiter, kein Bearbeiter mehr Aufträge als seine Kapazität, kein Paar mit `None`.
- Die Summe der Preise ist die kleinste, die eine solche Zuordnung haben kann. Gibt es mehrere mit dieser Summe, ist jede davon richtig.
- Gibt es keine vollständige Zuordnung, wird `ValueError` ausgelöst. Ohne Aufträge ist das Ergebnis `[]`.
- Größe: bis 60 Aufträge und 8 Bearbeiter; eine Zuordnung dieser Größe muss in weniger als einer Sekunde fertig sein.
- Nur die Standardbibliothek.
