# auction

**Combinatorial auctions where bidders write their bids in plain language, a language model translates them into a strict bid language, a program checks them and the bidder confirms the hash. Winner determination runs on an open-source solver.**

The auction loops (bid collection, winner determination) run as checked, human-approved flows of [agentic-step-engine](https://github.com/schneist/agentic-step-engine) (`ase`) in a container. This repository holds only the code they need: the bid language, its checker, the solver model, flows and configuration.

Background: the auction design builds on the author's doctoral thesis at TUM ([mediaTUM 1070477](https://mediatum.ub.tum.de/1070477)).

Status: **step 1 of 5**, the bid language with `validate` and `explain`. No solver yet.

## Try it

Python 3.11 or newer, no dependencies.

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

Language reference: [docs/bid-language.md](docs/bid-language.md). Tests: `python3 -m unittest discover -s tests`.

## How a bid gets in

1. The bidder writes `inbox/<bidder>/request.md` in plain language.
2. An ase agent step translates it into `bids/<bidder>/bid.json`. It may only write under that folder and only sees that bidder's files. `validate` must pass, otherwise it gets up to three tries. If the request is ambiguous, it writes `questions.md` instead of guessing.
3. `explain` writes `explain.md` with the hash. The bidder reads it and confirms by committing the hash.
4. A sealing flow checks the confirmed hash against the bid. A changed bid is not sealed.

## Plan

1. **Bid language**, `validate`, `explain` (done).
2. **Bid flow** in ase: translation agent step with `validate` as check, `explain`, confirmation, sealing; container with ase, Python, HiGHS.
3. **Winner determination**: MIP on HiGHS (SCIP as alternative), independent solution check, prices; round flow with `--approve <hash> --no-ask`.
4. **Translation measurement**: 20–30 requests with known correct bids, n = 10 runs each; count exact, asked back, and wrong-but-valid.
5. **Pilot** on synthetic auctions and the thesis instances.

Open: the thesis's own bid language and model extensions; whether translation runs at the auctioneer or on the bidder's side (confidential prices).

## License

Apache License 2.0.
