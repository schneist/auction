# oeffnung

Termine aus Regeln berechnen. Quelle `src/oeffnung.py`, Tests unter `test/`, Build und Tests: `./run-tests.sh`.

## Spezifikation

`naechste(regeln: str, ab: datetime, n: int) -> list[datetime]` liefert die ersten `n` Termine, die echt nach `ab` liegen, aufsteigend und ohne Doppelte. Alle Zeiten sind naive `datetime` ohne Zeitzone, auf die Minute genau.

`regeln` besteht aus Klauseln, getrennt durch `;`. Leerzeichen um eine Klausel herum zählen nicht. Es gibt zwei Arten:

**Tagesklausel** `<tage> <zeiten>`: genau zwei Teile, durch Leerzeichen getrennt, in den Teilen selbst keine Leerzeichen.

- `<tage>`: Liste mit `,` aus einem Wochentag (`Mo Di Mi Do Fr Sa So`) oder einem Bereich `Mo-Fr`. Ein Bereich läuft vorwärts durch die Woche und darf über das Wochenende gehen: `Sa-Mo` ist Sa, So, Mo. `Mi-Mi` ist nur Mi.
- `<zeiten>`: Liste mit `,` aus einer Uhrzeit `HH:MM` (immer zwei Ziffern je Teil, `00:00` bis `23:59`) oder einer Folge `HH:MM-HH:MM/M`: vom Anfang alle `M` Minuten, solange das Ende nicht überschritten ist (das Ende selbst zählt, wenn es getroffen wird). `M` ist eine ganze Zahl von 1 bis 1440, nur Ziffern. Die Angabe `/M` ist Pflicht.
- Liegt das Ende einer Folge vor ihrem Anfang, läuft sie über Mitternacht. Die Termine nach Mitternacht liegen am folgenden Kalendertag, gehören aber zum Wochentag des Anfangs: `Fr 22:00-01:00/60` liefert Fr 22:00, Fr 23:00, Sa 00:00, Sa 01:00. Sind Anfang und Ende gleich, ist es nur dieser eine Termin.

**Ausnahme** `aus <datum>` oder `aus <datum>..<datum>`: Datum als `JJJJ-MM-TT`. An diesen Kalendertagen (beide Grenzen eingeschlossen) gibt es keinen Termin. Maßgeblich ist der Kalendertag, an dem der Termin selbst liegt, nicht der Wochentag seiner Klausel.

Weitere Regeln:

- Gibt es keine Tagesklausel, ist das Ergebnis `[]`. `n == 0` ergibt `[]`.
- `ValueError` bei: leerer Regel oder leerer Klausel (auch `;` am Ende), unbekanntem Wochentag, leerem Listenelement, falscher Uhrzeit (`24:00`, `8:00`, `08:60`), Folge ohne `/M`, `M` außerhalb 1 bis 1440, Datum, das es nicht gibt (`2026-02-30`), zweitem Datum vor dem ersten, Klausel mit anderer Zahl von Teilen, `n < 0`. Die ganze Regel wird geprüft, bevor ein Termin berechnet wird.
- Nur die Standardbibliothek.
