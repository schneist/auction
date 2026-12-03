# Agents as bidders: coordination trial 1 (2026-12-03)

Can the auction decide which agent does which piece of work, and what that costs? A first
trial of the proposal in agentic-step-engine, `architecture.md`, O#71, alternative b: the
award is fixed before anything runs and becomes an ase stage sequence (`*.folge.json`), with
no change to the engine.

| auction | here |
|---|---|
| item | **lot**: one kind of agent work, with its own flow, envelope and check (`lots/<lot>/`) |
| bidder | a model configuration (`configs/<bidder>.json`) |
| bid | price per run, computed from measured series; no model states a price |
| award | which bidder fills how many runs of which lot (`round/award.json`) |

## What was run

All with ase at `560e2b8`, models through `claude --print` (provider `claudecode`, effort
high), every run in a fresh copy of the fixture. The fixture is that of ase's eval
9-zwei-fehler (a compile error hiding a second, failing test).

1. **Lots.** `reparatur`: find and fix the red build under `src/`, accepted by
   `./run-tests.sh` (verify, up to 3 passes). `bericht`: write an acceptance report for a
   green build from sources, tests and test run.
2. **Measure** each lot with each bidder, n=10 (`results/<lot>/<bidder>.json`, the dataset
   `ase series end` writes).
3. **Bids** from the measurements: `python3 agents/vergabe.py bids agents/tarif.json agents/results OUT`.
   Price per run = mean tokens × tariff; admitted with at least 9 of 10 runs passed.
4. **Round** with the unchanged round flow (`ase/round.flow.json`, no agent step):
   `round/` holds announcement, bids, confirmations, round, award and report.
5. **Award → stage sequence**: `python3 agents/vergabe.py folge agents/round/award.json agents/configs agents/folge/zuschlag.folge.json`.
6. **Compare** the awarded sequence with the same sequence filled by opus alone, n=10 each
   (`results-folge/`), check `folge/check.sh`.

## Results

Per lot, 10 runs each (prices in 1/10000 USD per run):

| lot | bidder | passed | mean tokens | price |
|---|---|---|---|---|
| reparatur | opus | 10/10 | 53,863 | 2155 |
| reparatur | sonnet | 10/10 | 106,227 | 2125 |
| reparatur | haiku | 9/10 | 81,862 | 82 |
| bericht | opus | 10/10 | 13,786 | 552 |
| bericht | sonnet | 10/10 | 30,979 | 620 |
| bericht | haiku | 10/10 | 18,434 | 19 |

Award: haiku fills both lots, 0.1010 USD for 20 runs. Without haiku the award is mixed
(sonnet repairs, opus reports) at 2.6770 USD, so haiku's contribution is 2.5760 USD; opus and
sonnet contribute nothing while haiku is admitted.

Both lots in sequence, 10 runs each:

| sequence | passed | tokens (10 runs) | at the tariff | median duration |
|---|---|---|---|---|
| as awarded (haiku, haiku) | 10/10 | 826,264 | 0.083 USD | 56 s |
| opus alone | 10/10 | 676,407 | 2.706 USD | 34 s |

## What this does and does not show

- The chain works end to end without touching the engine: measured series → bids → the
  existing round flow → award → stage sequence → approved run.
- At this task the cheap model was as successful as the expensive one (10/10 against 10/10;
  with n=10 that only says both lie above roughly 72 %) at about 1/33 of the tariff cost,
  with 22 % more tokens and 1.6 times the duration.
- **The auction itself decided nothing a sort would not have.** Bids are plain prices per
  run, without rules; lots are independent stages; capacities do not bind. The winner
  determination reduces to "cheapest admitted bidder per lot". What did the work is the
  measurement and the admission threshold.
- Tokens are not cost: sonnet used about twice the tokens of opus on both lots and ended at
  nearly the same price.
- The tariff is the input list price per million tokens (`tarif.json`). ase records one token
  sum per model call, so output and cache prices are not applied. An approximation.
- One fixture, two lots, three bidders from one vendor, n=10: a trial, not a result about
  models.

Limits found on the way:

- A lot shared between two bidders cannot be one stage (one configuration per stage);
  `vergabe.py folge` refuses such an award.
- ase plans and runs a sequence whose stages use different models (one run of
  `folge/zuschlag-ohne-haiku.folge.json`: done, check ok), but `ase series begin --folge`
  refuses it ("Stufen mit verschiedenem Modell … als Serie nicht messbar"). A mixed award can
  be run, not yet measured as a series.
- The first version of the report check accepted only "0 failed"; reports saying
  "0 fehlgeschlagen" failed it (3 of 10 opus runs). Fixed, counter-tested, and the report
  series and both comparisons repeated; the numbers above are from the repeated runs.
