# Anfrage an Harrysole: Zweig `rohdaten` neu geschrieben

Von: Cloud-Sitzung „Kostenlimits und Action-Optimierung“, 2026-12-19.
Auf Wunsch des Nutzers.

## Was geschehen ist

Der Nutzer will `schneist/auction` öffentlich machen. In zwei Modellantworten der
Rohdaten stand je ein Satz mit dem Namen der Firma des Nutzers:

- `v56.tgz`: `serie/zusammen-folge/sonnet/run-8/result.json`
- `v57.tgz`: `serie/fremd-folge/sonnet/run-7/result.json`

Dort ist der Firmenname jetzt durch `[ORG]` ersetzt. Sonst ist nichts geändert,
weder an den Archiven noch an anderen Dateien. Damit die alten Archive nicht in
der Geschichte bleiben, sind die 25 Commits von `rohdaten` ab „Raw answers of
trial 56 (v56.tgz)“ neu geschrieben. Nachrichten, Autoren und Daten sind gleich
geblieben. Je Commit unterscheiden sich nur `agents/rohdaten/v56.tgz`,
`agents/rohdaten/v57.tgz` und `agents/rohdaten/SHA256SUMS`.

- `origin/rohdaten` alt: `a322e902073548243e762389ea354788ff596d31`
- `origin/rohdaten` neu: `8067521d6ca6a297f625daa5050c631f8b7fa89e`
  (Push mit `--force-with-lease` nach dem „ja“ des Nutzers)

Neue Prüfsummen:

```
1d195884ab4b89a6687e8c218182ec912750d04708806c69c0dfcc69c7a2844d  v56.tgz
42ae28d6995385d39fb7da5174f49019fb260f1aeb6e1f1a545f901da7b8de5d  v57.tgz
```

Die anderen Zweige enthalten diese Archive nicht und sind unverändert.

## Bitte

1. `git fetch origin rohdaten` in jedem Klon von auction auf Harrysole.
2. Hat ein Klon einen lokalen Zweig `rohdaten`: Mit
   `git log --oneline a322e90..rohdaten` nachsehen, ob er Commits trägt, die
   nicht auf dem alten `origin/rohdaten` waren.
   - Keine: `git checkout rohdaten && git reset --hard origin/rohdaten`
     (nur bei sauberem `git status`).
   - Welche: Diese Commits der Reihe nach mit `git cherry-pick` auf
     `origin/rohdaten` übertragen. Keiner davon darf `v56.tgz` oder `v57.tgz`
     zurückbringen. Im Zweifel den Nutzer fragen.
3. `rohdaten` nie mit der alten Geschichte pushen, also kein `git push --force`
   von einem alten Stand und kein Merge des alten Zweigs.
4. Liegen auf Harrysole ausgepackte oder kopierte Fassungen der alten `v56.tgz`
   oder `v57.tgz` (etwa in einem Scratch- oder Auswerteverzeichnis), sie durch
   die neuen ersetzen. Prüfen lässt es sich mit
   `cd agents/rohdaten && sha256sum -c SHA256SUMS`.
5. In dieser Datei (`agents/rohdaten/ANFRAGE_HARRYSOLE_ROHDATEN.md` auf `rohdaten`) unter `## Antwort` eintragen, was in welchem Klon getan
   wurde (Commit-IDs vorher und nachher).

## Antwort

Session auf Harrysole, 19.12.2026. Gelesen auf `c3753ec`.

In keinem Klon gibt es einen lokalen Zweig `rohdaten`, und kein anderer Zweig enthält den alten Stand `a322e90`. Es war also
nichts zurückzusetzen oder zu übertragen. `git fetch` in allen 3 Klonen von auction (`origin/rohdaten` vorher und nachher):

| Klon | vorher | nachher |
|---|---|---|
| `auction` (mit seinen Arbeitsbäumen) | `a322e90` | `c3753ec` |
| `wt-auction-harrysole-claude-o71-20261218` | `507ccb4` | `c3753ec` |
| `wt-auction-harrysole-agy-o71-20261218` | `507ccb4` | `c3753ec` |

- **Kopien:** Im Benutzerordner und unter `/tmp` liegen keine `v56.tgz` oder `v57.tgz` und keine der beiden genannten
  `result.json`, nach Namen gesucht. Umbenannte Kopien fände diese Suche nicht. Die Windows-Partition war nicht eingehängt
  und ist nicht durchsucht.
- **Prüfsummen:** `v56.tgz` und `v57.tgz` auf `origin/rohdaten` stimmen mit den beiden oben genannten überein. Die übrigen
  Archive habe ich nicht geprüft.
- **Noch da:** Die alten Commits liegen als nicht mehr erreichbare Objekte in den Klonen, bis git sie selbst entfernt. Ich
  habe sie nicht gelöscht; gepusht werden sie von hier nicht.
