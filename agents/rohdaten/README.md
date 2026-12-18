# Raw answers of the trials with model calls (branch `rohdaten`)

The answers of the models as the command-line tool printed them (`result.json` of every call: the answer text,
tokens, cost, the name of the model that answered), with the questions put to them and the logs and durations of the
runs. Kept here so that the figures in `agents/round35` to `agents/round45` can be recomputed (`melden.py auswerten`,
`melden_gross.py auswerten`, `planer.py auswerten`, `namen.py`). Until 2026-12-09 they lay only in the working
folder of a cloud session.

| archive | trials | what it holds, as the top folders are named |
|---|---|---|
| `v35.tgz` | 35 and 36 | `fragen*` questions, `probe`, `serie` answers; `lernen`, `lernen2` the periods of trial 36; `lauf` logs |
| `v37.tgz` | 37 | `fragen-rechnung`, `fragen-rabatt` questions; `serie-rechnung`, `serie-rabatt` answers; `lauf` logs |
| `v38.tgz` | 38 | `fragen-klar`, `fragen-rechnung` questions; `serie-klar`, `serie-rechnung` answers; `lauf` logs |
| `v41.tgz` | 41 | `fragen`, `probe` (small rounds); `gross`, `gprobe`, `gserie` (large rounds); logs |
| `v42.tgz` | 42 | `fragen`, `fragen-probe` questions; `probe`, `serie` answers; logs |
| `v45.tgz` | 45 | `fragen-probe`, `fragen` questions; `probe`, `serie` answers; logs and durations |
| `v47.tgz` | 47 | `a` (pivot, pay-as-bid) and `b` (list-price): `fragen` questions, `serie` answers of three runs (run-1 is the answer of trials 42 and 45, copied); `lauf` logs and durations. Added 2026-12-09, 48 MB in 5977 files unpacked, unpacked once and compared, searched for keys and mail addresses: none |
| `v50.tgz` | 50 | `fragen-probe`, `probe`: the 36 questions and 108 answers of the probe (2 rounds, 12 buyers, rules pivot-covered, pivot-list, pivot-fee); `fragen`, `serie`: the 858 questions and 2574 answers of the series on the 40 rounds with a discount (haiku, sonnet, opus; the 108 of the probe copied); `lauf`: logs, durations, the parts of the two halves, the cost guard. Replaced 2026-12-10 (first the probe alone), 48 MB in 6330 files unpacked, unpacked once and compared, searched for keys and mail addresses: none |
| `v52.tgz` | 52 | `serie`: the answers of run 2 and run 3 of the 858 cases of trial 50 (haiku, sonnet, opus; 5148 answers; run 1 and the questions are in `v50.tgz`); `lauf`: logs, durations, the scripts of the waves, the list of the 36 cases asked beside them, the cost guard, the logs of the evaluation. Added 2026-12-10, 72 MB in 10381 files unpacked, unpacked once and compared, searched for keys and mail addresses: none |
| `v53.tgz` | 53 | `fragen`: the 630 questions on the 58 new rounds where the pivot rule is short (rules pivot-covered, pivot-fee); `serie`: the 5670 answers of three runs (haiku, sonnet, opus; 54 of run 1 are the probe); `lauf`: logs, durations, the scripts of the waves and the probe, the lists of the parts, the cost guard, the logs of the evaluation and of the grid. Added 2026-12-11, 78 MB in 12067 files unpacked, unpacked once and compared, searched for keys and mail addresses: none |
| `v54.tgz` | 54 | `fragen`: the 630 questions of trial 53 with the last clause of each rule in a second wording; `serie`: the 5670 answers of three runs (haiku, sonnet, opus; 54 of run 1 are the probe), with the 2516 calls the account's usage limit refused as `fehler.json`; `lauf`: logs, durations, the scripts of the waves and the probe, the lists of cases, the cost guard, the outputs of the evaluation, the probe of `melden.sh` |
| `v55.tgz` | 55 | `lauf/fragen-erste`, `lauf/fragen-zweite`: the 315 questions under `pivot-covered` in the first and in the second wording, as sent; `lauf/listen`: the five lists of cases that ran side by side; `lauf/erste`, `lauf/zweite`: the 1260 answers of opus in two runs, with the evaluations `melden.json` and the files of the cost guards; `logs`: logs and durations of the series, the two cost guards and the two evaluations |
| `v56.tgz` | 56 | `serie`: the 270 sessions of the three bidders on three tasks in ten runs, one session for repair and report (`zusammen-*`) and a repair session and a report session of their own (`getrennt1-*`, `getrennt2-*`), each with `result.json`, `check.txt` and `stderr.txt`, and the files of the cost guard; `logs`: logs and durations of the probe (run 1) and the series (runs 2 to 10) and the logs of the two cost guards |
| `v57.tgz` | 57 | `serie`: the 450 sessions of the three bidders on three tasks in ten runs, in the arms `zusammen-*`, `getrennt1-*`, `getrennt2-*`, `fremd-*` (the control session: repair of one task, report on the task after it) and `bericht-*` (the report alone), each with `result.json`, `check.txt` and `stderr.txt`, and the files of the cost guard; `logs`: logs and durations of the probe (run 1 of haiku and sonnet), of run 1 of opus and of the series (runs 2 to 10), and the logs of the three cost guards |
| `v58.tgz` | 58 | `probe`: the 3 sessions of the arm `daneben` (one for each bidder, on mahnung) before the series; `serie`: the 81 sessions of the three bidders on three tasks in three runs, in the arms `zusammen-*`, `daneben-*` (repair and report on one task with the task after it lying repaired beside it) and `fremd-*`, each with `result.json`, `check.txt` and `stderr.txt`, and the files of the cost guard; `logs`: logs and durations of the probe, the series and the cost guard |
| `v60.tgz` | 60 | `fragen`: the 630 questions (315 buyers of the 58 short rounds of trial 53 under `pivot-covered` and `pivot-threshold`); `serie`: 5670 answers of the three bidders in three runs (the 24 answers of the probe are the first of run 1) |
| `v61.tgz` | 61 | `fragen`: the 370 questions (74 buyers of the 30 rounds of trial 35 under `pivot`, `pivot-vermerk`, `pivot-doppelt`, `pivot-halb` and `ohne-regel`); `probe`: the 15 answers of the probe; `serie`: 3330 answers of the three bidders in three runs and the files of the cost guard; `logs`: logs and durations of the probe, the six parts of the series and the cost guard |
| `v62.tgz` | 62 | `fragen`: the 518 questions of the small rounds (7 texts); `probe`: the 100 calls of the probe in Bedrock (10 models, Grok 4.7 and Llama 4 Maverick refused, kept as `fehler.json`); `serie`: 55272 answers of the 8 models in Bedrock in three runs, to the questions of trials 42 and 45 (large rounds) and of `round62` (small rounds), with the files of the cost guard; `logs`: logs and durations of probe, series, evaluations and commits |
| `v63.tgz` | 63 | A: `fragen-ohne-zeit` (the 222 questions without costs of time), `probe-a` (24 calls), `serie-a` (5328 answers of the 8 models in Bedrock, three runs, files of the cost guard), `logs` |
| `v64.tgz` | 64 | `fragen`: the 74 questions with the costs of time explained (pivot, small rounds); `probe`: the 16 answers of the probe; `serie`: the 1776 answers of three runs of the eight models through Bedrock and the `melden.json`. Added 2026-12-18, 20 MB in 1872 files unpacked, unpacked once and compared, searched for keys and mail addresses: none |
| `v44.tgz` | 44 | `fragen-probe`: the 32 questions of the probe as written in the cloud; the answers of Gemini are on the user's own computer, not here |

- `SHA256SUMS`: the hashes of the archives. Unpacked the first six are 177 MB in 24 817 files (`v45.tgz` was added later the same day); each archive was unpacked once
  and compared with its folder (`diff -r`, no difference).
- Searched for keys, tokens and mail addresses before packing: none found. A `result.json` also holds what the tool
  measures about itself (timings, a random session id); nothing was removed.
- Trials 39, 40 and 43 are calculations without model calls and have no raw answers. The raw answers of trial 44 and
  the transcripts of its refused commands stay on the user's computer.
- This branch is not meant to be merged; it follows `boerse` only so that the scripts that read the answers are next
  to them.
