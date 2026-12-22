# auction

**Procurement auctions where suppliers write their offers in plain language, a language model translates them into the LESS bidding language, a program checks them and the supplier confirms the hash. Supplier and quantity selection runs on an open-source solver.**

The auction loops (bid collection, winner determination) run as checked, human-approved flows of [agentic-step-engine](https://github.com/schneist/agentic-step-engine) (`ase`) in a container. This repository holds only the code they need: the bid language, its checker, the solver model, flows and configuration.

Background: bidding language (LESS) and selection model (SQS) are those of the author's doctoral thesis, S. Schneider, *Compact Bidding Languages and Supplier Selection for Markets with Economies of Scale and Scope*, TUM 2011 ([mediaTUM 1070477](https://mediatum.ub.tum.de/1070477)).

Status: **LESS in place of the first XOR/OR language.** LESS bids with `validate` and `explain` (prices at example quantities), SQS on HiGHS with an independent check, both ase flows. Translation into LESS measured: 309 of 310 runs correct, 0 dangerous ([M2](measure/results/m2-2026-12-01.md)).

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
| `commit AUCTION BID DIR` | sealed submission: `commit.json` to send, `nonce.txt` to keep until the reveal | same |
| `receive AUCTION LOG COMMIT RECEIPT` | appends a commitment to the receipt log (a hash chain), writes the bidder's receipt | same |
| `seal-log AUCTION LOG` | the deadline: no commitment is received after | same |
| `verify-receipt PUBLIC RECEIPT` | as a supplier: your commitment's position in the published log, chain intact | same |
| `close AUCTION BIDS OUT [LOG]` | collects confirmed bids into a round file; with the sealed log only bids whose commitment is in it, and the order of submission | same |
| `solve AUCTION ROUND OUT` | winner determination on HiGHS (Benders where the round allows it, else the MIP) within 10 minutes; if optimality is not proven by then, the best award found with a proven bound on the optimum; checked before it is written | same |
| `check-award AUCTION ROUND AWARD` | checks an award without the solver | same |
| `report AUCTION ROUND AWARD [OUT]` | the result in plain language | same |
| `publish AUCTION ROUND AWARD OUT [LOG]` | what of the round may be public (`public.json`), with the commitments of a sealed round | same |
| `verify-own AUCTION PUBLIC BID` | as a supplier: your bid was considered, and if it won, the payment is right | same |
| `scenario AUCTION ROUND SCENARIO OUT` | what-if award under side constraints (thesis §4.2) | same |
| `ask-price AUCTION ROUND BIDDER WANT` | price feedback: the lump-sum discount needed to win WANT (§4.2.1) | same |
| `validate-order AUCTION ORDER` | checks the order of a buyer (exchange; see the language reference), prints its hash | same |
| `explain-order AUCTION ORDER [OUT]` | plain-language rendering of a valid order | same |
| `confirm-order AUCTION ORDER OUT`, `check-confirm-order AUCTION ORDER CONFIRM` | confirmation of an order and its check | same |
| `derive-order AUCTION CONTRACTS OUT` | works the order of a buyer out from its contracts, sums only, no model; OUT is `<buyer>/order.json` | same |
| `check-answer AUCTION CONTRACTS ANSWER` | the figures an agent states for these contracts (`{"orders": [{"id", "value", "waiting", "lateCost"}]}`) have the right form; what the contracts add up to is not named | same |
| `state-order AUCTION CONTRACTS ANSWER OUT` | the order with these figures; everything else from the contracts | same |
| `close-orders AUCTION ORDERS OUT` | collects confirmed orders into a file | same |
| `clear AUCTION ROUND ORDERSROUND OUT` | clears the exchange: which orders are done, which supplier does which stage; checked before it is written | same |
| `check-clearing AUCTION ROUND ORDERSROUND AWARD` | checks a clearing without the solver | same |
| `settle AUCTION ROUND ORDERSROUND AWARD OUT` | what each buyer pays for a clearing (what its presence costs the others) and what is left to the exchange | same |
| `check-settlement AUCTION ROUND ORDERSROUND AWARD SETTLEMENT` | checks a settlement against the clearing | same |

Language reference: [docs/bid-language.md](docs/bid-language.md). Tests: `python3 -m unittest discover -s tests`.

## How a bid gets in

The translation runs **at the bidder**, in the bidder's own container with the bidder's own model key. Only the checked, confirmed bid leaves the bidder's machine. Details: [docs/bidding.md](docs/bidding.md).

1. The bidder puts the announcement into `auctions/<auction>/auction.json` and writes `auctions/<auction>/bid/request.md` in plain language.
2. `bin/bid <auction> <bidder>` runs the ase flow [ase/bid.flow.json](ase/bid.flow.json). The bidder approves the flow's hash once.
3. One agent step translates the request into `bid.json`. It may only write in `auctions/<auction>/bid/` and has no shell. `check-draft` must pass, otherwise it gets up to three tries. If the request is ambiguous, it writes `questions.md` instead and the run ends there.
4. `explain` shows the bid in plain sentences with its hash. The flow ends there; the supplier signs by typing the first 8 characters of that hash (GUI or `bin/bid`), and only then `confirm` writes `confirm.txt`.
5. The bidder submits `bid.json` and `confirm.txt`. The auctioneer checks them with `check-confirm`; a bid changed after confirmation is not accepted.

Sealed (commit-reveal, [auction/sealed.py](auction/sealed.py)): before the deadline the bidder sends only `commit.json` from `commit` (a hash of bid and a random nonce) and gets a receipt with its position in the auctioneer's log; after `seal-log` they reveal `bid.json`, `confirm.txt` and `nonce.txt`. Between equally cheap awards the earliest commitment wins (details in [docs/winner-determination.md](docs/winner-determination.md)). Both GUIs do the same: the supplier GUI seals the bid, downloads `commit.json`, stores the receipt and exports the reveal with `nonce.txt`; the auctioneer GUI takes commitments, hands out receipts, closes the deadline and then accepts only bids whose commitment is in the log.

## GUI

Local only, German and English, no dependencies beyond the standard library.

- **Suppliers:** `python3 gui/server.py`, then http://127.0.0.1:8765/: offer in your own words → translation → check with price chart → sign → export. Details in [docs/bidding.md](docs/bidding.md).
- **Auctioneer:** `python3 gui/server.py --role auctioneer`: announcement → bid inbox → run the round → award with spend and coverage → scenarios and price feedback. Details in [docs/winner-determination.md](docs/winner-determination.md).
- **Public results:** a static page built from `public/` (`python3 site/build.py _site`), deployed to GitHub Pages; suppliers check their own bid with `verify-own`. Details in [docs/winner-determination.md](docs/winner-determination.md#publishing).

## How the winners are found

At the auctioneer, the ase flow [ase/round.flow.json](ase/round.flow.json) closes the round, solves it and checks the award, with no agent step: no model sees any bid. Example with three bidders: [the bids](examples/lanes/round/bids) → [the result](examples/lanes/round/report.md). Details: [docs/winner-determination.md](docs/winner-determination.md).

## Plan

1. **Bid language**, `validate`, `explain` (done).
2. **Bid flow** in ase at the bidder: translation agent step with `check-draft` as check, `explain`, confirmation; bidder container (done, see status in docs/bidding.md).
3. **Winner determination**: SQS (thesis ch. 4) on HiGHS, independent check of the award, pay-as-bid; round flow with `--approve <hash> --no-ask` (done).
4. **Translation measurement**: M1 (XOR/OR language, [archived](measure/archive-xor-or/results/m1-2026-11-30.md)): 179/180 exact, 80/80 asked back. M2 for LESS: 31 cases × 10: 209/210 exact, 100/100 asked back, 0 wrong-but-valid ([M2](measure/results/m2-2026-12-01.md)).
5. **Pilot** with bids generated from the thesis' cost model (ch. 5), compared with its results (ch. 6): single item, 960 instances each, all optimal within about 20 s, independently checked ([P1](pilot/results/p1-2026-12-04.md); [P2](pilot/results/p2-2026-12-04.md) with the fixed overhead of thesis Figure 5.6). Multi-item ([P5](pilot/results/p5-2026-12-04.md)): 120 instances per variant, small ones optimal in 60 s, larger ones limited by the solver's proof; HiGHS clearly ahead of SCIP, a start from the split award does not help; the tighter formulation of the rule indicators ([P6](pilot/results/p6-2026-12-05.md)) finds the best solution in 99 of 120 variant B instances and cuts the gap to 5–13 % in most sizes; at the thesis settings (500 s, 0.01 % gap, [P7](pilot/results/p7-2026-12-06.md)) it is best in 103 of 120, gap 3–10 %, while the big-M model stays at up to 42 %. A greedy start ([P8](pilot/results/p8-2026-12-06.md)) finds better variant B solutions in 60 s than either model in 500 s; the bound is what remains. A Benders decomposition over the supplier choice ([P9](pilot/results/p9-2026-12-07.md)) proves optimality in 194 of 240 instances within 60 s and reaches 0.7 % at 30×50; with 500 s ([P10](pilot/results/p10-2026-12-07.md)) all variant A instances are optimal and variant B is within 0.2 % (median) at 30×50, the remaining gap is the bound. Approximation-error bidding open.

Open: solving large multi-item rounds to optimality (after 10 minutes the best award with its bound, [P11](pilot/results/p11-2026-12-12.md)); a time budget for the tie rule; adopting a scenario as the official award.

## License

Apache License 2.0.
