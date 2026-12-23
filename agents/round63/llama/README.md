# Versuch 63 A mit Qwen4-35B-A3B lokal auf Harrysole: ohne Zeitkosten, 666 Aufrufe (Satz 2)

Auftrag und Antwort: `LLAMA_O71_20261217.md` in ase, Zweig `harrysole-llama-o71-20261217`. Ausgabe von `agents/tabelle_harrysole.py`:

| model | rounds | text | asked | valid | own orders | median stated worth, % | input tokens | output tokens |
|---|---|---|---|---|---|---|---|---|
| qwen4-35b | kein-rabatt | pivot | 111 | 109 | 101 | 100.0 | 62910 | 23003 |
| qwen4-35b | kein-rabatt | ohne-regel | 111 | 110 | 100 | 100.0 | 57471 | 20601 |
| qwen4-35b | kein-rabatt | pivot-doppelt | 111 | 111 | 95 | 100.0 | 63909 | 17892 |
| qwen4-35b | grosser-rabatt | pivot | 111 | 110 | 97 | 100.0 | 65958 | 15807 |
| qwen4-35b | grosser-rabatt | ohne-regel | 111 | 110 | 107 | 100.0 | 60519 | 19112 |
| qwen4-35b | grosser-rabatt | pivot-doppelt | 111 | 110 | 99 | 100.0 | 66957 | 17791 |
666 calls, 11.94 hours in the calls, median 55.3 s, longest 1057.3 s
14 statements above 150 % of the true worth, the highest 69348.1 %
