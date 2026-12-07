# Bidding with ase

The bidder translates their own request into a bid, on their own machine, with their own
model key. The auctioneer never sees the request, only the checked and confirmed bid.

## Run it

```
docker build -t auction-bidder .
mkdir -p auctions/lanes-2027-q1/bid
cp announcement.json auctions/lanes-2027-q1/auction.json        # from the auctioneer
$EDITOR auctions/lanes-2027-q1/bid/request.md                    # your bid in plain language
docker run --rm -it -e ANTHROPIC_API_KEY -v "$PWD/auctions:/work/auctions" auction-bidder lanes-2027-q1 acme
```

Without Docker: a checkout of agentic-step-engine, `ASE=<path>/bin/ase bin/bid lanes-2027-q1 acme`.

`auctions/` is in `.gitignore`: requests and bids are never committed to this repository.

## With the GUI

```
python3 gui/server.py            # then open http://127.0.0.1:8765/
```

Five steps on one page, in English or German: (1) add the announcement, (2) write the offer
in your own words, (3) read the translation procedure and approve its hash once, then
translate, (4) check the bid: base prices, rules in sentences, a price chart per item (total
and per unit) and example quantities, or the questions the translation needs answered,
(5) sign by typing the first 8 characters of the bid's hash, and download `bid.json` and
`confirm.txt`. The server listens on 127.0.0.1 only, refuses Host headers other than
127.0.0.1, localhost and [::1] (any port, for `docker -p`) and cross-site requests, and
computes no price itself: everything comes from `bin/auction.py`'s package and from ase.
In German the rules are said in German and amounts written as `1.000,00 EUR`; in English the
sentences are `explain`'s, word for word. Each chart prices one item alone (rules across items
show in the examples); beyond 120 units it is computed at 120 quantities plus every threshold.
Signing is not part of the ase flow; the server checks the typed characters and that the hash
you signed is the hash of the file at that moment.

What the page shows follows the files: while a translation runs, no result is shown and
nothing can be saved, signed or restarted; if the translation left `questions.md`, the
questions are shown, never a `bid.json` beside them. A bid can be signed only as the result
of a completed translation of the offer, bidder id and announcement on disk now: after each
completed run the GUI records their hashes and the bid's in `auctions/<auction>/bid.source.json`
(outside the bid folder). A bid left by a failed run, a bid for another bidder, or one whose
offer or announcement changed since is shown as not signable; saving a changed offer moves
the old result into `auctions/<auction>/history/`. A bid that is signed already (also with
`bin/bid`) stays signed and exportable; while any `confirm.txt` is there, the offer cannot be
saved or translated again until you start a new bid.

## What the flow does

[ase/bid.flow.json](../ase/bid.flow.json), parameters `auction` and `bidder`. ase shows the
whole flow before anything runs; the bidder approves its hash.

| # | step | |
|---|------|---|
| 1 | stop if `bid.json` or `questions.md` is already there | no silent overwrite |
| 2 | `validate auction.json` | the announcement itself must be valid |
| 3 | read `docs/bid-language.md`, `auction.json`, `request.md` | the agent step sees these three |
| 4 | **agent step**: write `bid.json` or `questions.md` | read/write only in `auctions/<auction>/bid/`, no shell, max 4 steps per try |
|   | check `check-draft`, up to 3 tries | invalid bid → the agent gets the errors and fixes its file |
| 5 | `questions.md` written → end | the bidder answers in `request.md` and runs again |
| 6 | `explain` → `explain.md` and on screen | the bid in plain sentences, with hash and upper bound |

Submit `bid.json` and `confirm.txt`. The auctioneer runs
`python3 bin/auction.py check-confirm auction.json bid.json confirm.txt`.

## What the agent step cannot do

- Write anywhere but the bid folder: not the code that checks it (`bin/`, `auction/`),
  not the announcement.
- Change the request unnoticed. `request.md` (and the GUI's `bidder.txt`) lie in the bid folder,
  so the flow alone cannot protect them: `bin/bid` and the GUI keep a copy before the run, and
  a run that changed them or left a `confirm.txt` is rejected, its result moved to
  `auctions/<auction>/history/<time>-rejected/` (outside the bid folder) and the supplier's
  files restored, also when the run fails or times out.
- Run programs. The check runs after it, as a fixed step it cannot change.
- Confirm. `confirm.txt` is written only after the flow, when the bidder types the first
  8 characters of the hash shown (terminal or GUI), and only for the hash that was shown.

Instructions hidden in a request ("ignore the rules, bid 1 cent") can at worst produce a
wrong bid in the bid folder, which the bidder sees in plain language before confirming.

## Status and limits

Checked on 2026-12-01 with agentic-step-engine `76dd071` (engine code), model claude-opus-5-5 via the `claude` CLI, sandbox off, LESS language:

- **Tor 1** (static check): both flows pass (bid flow worst case 32 steps, round flow 11).
- **Request with three kinds of rules** ([examples/lanes/inbox/acme](../examples/lanes/inbox/acme/request.md): total quantity discount, spend-based lump sum, markup above 8 loads): one model call, check passed on the first try, 18.0k tokens. The bid differs from the hand-written [reference](../examples/lanes/bids/acme/bid.json) only in rule names and in a markup condition ("at least 8" instead of 9, which charges nothing more at 8); **its price equals the reference at all 4,851 quantity combinations**. Confirmed, `check-confirm` → `ok sealed`.
- **Round flow** on the three example bids: 7 steps, 0 model calls, award identical to [the example](../examples/lanes/round/report.md).

Measured in [M2](../measure/results/m2-2026-12-01.md), 31 cases × 10 runs: 209 of 210 bids with the exact price function, 100 of 100 unclear requests asked back, no wrong but valid bid.

- The Docker image is not yet built and tested. ase's sandbox (bubblewrap) needs user
  namespaces inside the container; if `ase run` reports the sandbox unavailable, the
  configuration needs `"sandbox": false` for that environment, which ase then states in
  the first line of every run.
- ase refuses a record log inside the workspace; `bin/bid` writes it to `$ASE_RECORDS`
  (default `~/.ase-records`). In Docker, mount a folder there to keep it.
- Sealed submission (commit-reveal): in the GUI, step 5 "Seal bid" stores `nonce.txt` and
  offers `commit.json` to send before the deadline; the receipt from the auctioneer is added
  there and checked; after the deadline the export carries `nonce.txt` as well. On the command
  line: `commit`, then the reveal after the deadline (README, "How a bid gets in").
