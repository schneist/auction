# Qwen4-35B-A3B lokal mit eigenem Denken, begrenzt auf 2048 Tokens (148 Aufrufe)

Auftrag, Vorhersagen und Antwort: `LLAMA_O71_20261217.md`, Nachtrag 4, in ase, Zweig `harrysole-llama-o71-20261217`.
`roh.tgz` enthält die Serie und beide Proben (die erste ohne Grenze brach ohne Antwort ab). Vergleich mit Satz 1 in
`lauf.txt` (`vergleich_denken.py`). Ausgabe von `agents/tabelle_harrysole.py`:

| model | rounds | text | asked | valid | own orders | median stated worth, % | input tokens | output tokens |
|---|---|---|---|---|---|---|---|---|
| qwen4-35b-denken2048 | kein-rabatt | pivot | 37 | 36 | 31 | 100.0 | 21846 | 79358 |
| qwen4-35b-denken2048 | kein-rabatt | pivot-doppelt | 37 | 37 | 27 | 100.0 | 22179 | 79354 |
| qwen4-35b-denken2048 | grosser-rabatt | pivot | 37 | 36 | 28 | 100.0 | 22985 | 79610 |
| qwen4-35b-denken2048 | grosser-rabatt | pivot-doppelt | 37 | 37 | 29 | 100.0 | 23318 | 79595 |
148 calls, 14.42 hours in the calls, median 350.7 s, longest 403.9 s
0 statements above 150 % of the true worth
