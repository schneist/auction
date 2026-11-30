# auction

**Combinatorial auctions where bidders write their bids in plain language, a language model translates them into a strict bid language, a program checks them and the bidder confirms the hash. Winner determination runs on an open-source solver.**

The auction loops (bid collection, winner determination) run as checked, human-approved flows of [agentic-step-engine](https://github.com/schneist/agentic-step-engine) (`ase`) in a container. This repository holds only the code they need: the bid language, its checker, the solver model, flows and configuration.

Background: the auction design builds on the author's doctoral thesis at TUM ([mediaTUM 1070477](https://mediatum.ub.tum.de/1070477)).

Status: **step 4 of 5**. Bid language and checker (1), the bidder side in ase: translation, plain-language check, confirmation (2), winner determination on HiGHS at the auctioneer (3), translation measured: 259 of 260 runs correct, 0 dangerous ([M1](measure/results/m1-2026-11-30.md)) (4).

## Try it

Python 3.11 or newer; for winner determination `pip install -r requirements.txt` (HiGHS).

```
$ python3 bin/auction.py validate examples/lanes/auction.json examples/lanes/bids/acme/bid.json
ok sha256:05eb0bf8ed26797681690a05ac75b54e27b06d363806a158b145a461efe7fdc5

$ python3 bin/auction.py explain examples/lanes/auction.json examples/lanes/bids/acme/bid.json
```

The example: [the request in plain language](examples/lanes/inbox/acme/request.md) → [the bid](examples/lanes/bids/acme/bid.json) → [what the bidder confirms](examples/lanes/bids/acme/explain.md).

Commands take only positional paths, no flags and no shell, so ase can allow them under its argument policy:

| command | does | exit |
|---|---|---|
| `validate AUCTION` | checks an auction announcement | 0 ok, 1 invalid, 2 usage |
| `validate AUCTION BID` | checks a bid, prints its hash | same |
| `explain AUCTION BID [OUT]` | plain-language rendering of a valid bid | same |
| `check-draft AUCTION DIR` | a translation result is acceptable: `questions.md` alone, or a valid `bid.json` | same |
| `confirm AUCTION BID OUT` | writes the confirmation (auction, bidder, hash) | same |
| `check-confirm AUCTION BID CONFIRM` | the confirmation matches this bid (auctioneer side) | same |
| `close AUCTION BIDS OUT` | collects confirmed bids into a round file | same |
| `solve AUCTION ROUND OUT` | winner determination on HiGHS, checked before it is written | same |
| `check-award AUCTION ROUND AWARD` | checks an award without the solver | same |
| `report AUCTION ROUND AWARD [OUT]` | the result in plain language | same |

Language reference: [docs/bid-language.md](docs/bid-language.md). Tests: `python3 -m unittest discover -s tests`.

## How a bid gets in

The translation runs **at the bidder**, in the bidder's own container with the bidder's own model key. Only the checked, confirmed bid leaves the bidder's machine. Details: [docs/bidding.md](docs/bidding.md).

1. The bidder puts the announcement into `auctions/<auction>/auction.json` and writes `auctions/<auction>/bid/request.md` in plain language.
2. `bin/bid <auction> <bidder>` runs the ase flow [ase/bid.flow.json](ase/bid.flow.json). The bidder approves the flow's hash once.
3. One agent step translates the request into `bid.json`. It may only write in `auctions/<auction>/bid/` and has no shell. `check-draft` must pass, otherwise it gets up to three tries. If the request is ambiguous, it writes `questions.md` instead and the run ends there.
4. `explain` shows the bid in plain sentences with its hash. Only if the bidder types `CONFIRM`, `confirm` writes `confirm.txt`.
5. The bidder submits `bid.json` and `confirm.txt`. The auctioneer checks them with `check-confirm`; a bid changed after confirmation is not accepted.

## How the winners are found

At the auctioneer, the ase flow [ase/round.flow.json](ase/round.flow.json) closes the round, solves it and checks the award, with no agent step: no model sees any bid. Example with three bidders: [the bids](examples/lanes/round/bids) → [the result](examples/lanes/round/report.md). Details: [docs/winner-determination.md](docs/winner-determination.md).

## Plan

1. **Bid language**, `validate`, `explain` (done).
2. **Bid flow** in ase at the bidder: translation agent step with `check-draft` as check, `explain`, confirmation; bidder container (done, see status in docs/bidding.md).
3. **Winner determination**: MIP on HiGHS, independent check of the award, pay-as-bid; round flow with `--approve <hash> --no-ask` (done).
4. **Translation measurement**: 26 requests with known answers, n = 10: 179/180 exact, 80/80 asked back, 0 wrong-but-valid ([M1](measure/results/m1-2026-11-30.md)) (done).
5. **Pilot** on synthetic auctions and the thesis instances.

Open: the thesis's full bid language (constraints, volume discounts, per-unit prices); sealed submission to the auctioneer (commit-reveal).

## License

Apache License 2.0.
