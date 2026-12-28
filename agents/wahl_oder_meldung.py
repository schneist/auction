#!/usr/bin/env python3
"""Trial 70: in the queue of trial 40 a model CHOOSES the way its order is done (arm C), or STATES worth and cost of
time and a program chooses by them (arm S). Plan and predictions: ase knowledge/o71/versuch-wahl-statt-meldung.md.
Trial 71, arm R: the question of C with room to reason in writing before the answer (the sentence of trial 65). Trial 72, arm T: the
question of S with the same sentence.

    python3 agents/wahl_oder_meldung.py pruefen                      no model: stand-ins read the questions, 80 rounds, 3 arrivals
    ASE_KOSTEN=<USD> <ase>/tools/lauf.sh <name> <dir> env AWSCLI_DIR=... \\
        python3 agents/wahl_oder_meldung.py laufen OUT RUNS ROUNDS MODEL...     RUNS: 1 or 1-3; ROUNDS: probe (round 0 of each setting) or alle;
                                                                     with :R or :T only that arm (alle:R), without it C and S
    python3 agents/wahl_oder_meldung.py auswerten OUT                 table, cost, time, projection of the series

ROUNDS alle needs ASE_PROBE=<OUT of the probe with the same models and arms>: the series is projected from it (the dearest round
of each model and arm, ase L#96) and does not start if that is more than ASE_KOSTEN (ase L#119: the sums named before the probes
of trials 71 and 72 were 31 USD for a series that cost 8.17, and 8.67 for one that the probe put at 18.86).

One order at a time, in the drawn order of arrival (run i: the i-th of trial 40, for all models and both arms); a call
per order that still has an open way. The ways stand in a drawn sequence, the same in C and S where the same ways are
open. An answer that cannot be read leaves the order out. The surplus is counted with the true figures as in trial 40.

Cost: a call is made only if what is spent, plus what every call under way could cost at most (its question at 1 token
for 2 characters, its answer at maxTokens), plus the same for itself stays within ASE_KOSTEN; else it waits, and when
nothing is under way the run ends (Exit 3). A second start goes on from the answers kept.
Exit 0 all orders asked, 1 a call without an answer, 2 usage, 3 the amount was reached.
"""
import concurrent.futures as cf
import dataclasses
import itertools
import json
import os
import random
import re
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import melden  # noqa: E402
import planer  # noqa: E402
import regeln  # noqa: E402
import tarifzeile  # noqa: E402
import vergleich  # noqa: E402
import warteschlange_gemeldet as wg  # noqa: E402
from auction.order import waiting_cost  # noqa: E402

ARMS = ("C", "S")
R, T = "R", "T"
ANSWER = "Answer with one JSON object of exactly this shape and nothing else:"
C_END = "Choose one of these ways, or none. " + ANSWER
R_END = "Choose one of these ways, or none. " + melden.NACHDENKEN[1]
C_SHAPE = '{"choice": <number of the way, or "none">, "reason": "<one sentence>"}'
S_END = ("A program then does this calculation for each way with the figures you state in place of the true ones, and takes the way that "
         "leaves the most, or none if no way leaves more than nothing. The buyer pays the price of that way. You may state the true "
         "figures or any others; the program cannot tell. " + ANSWER)
T_END = S_END.replace(ANSWER, melden.NACHDENKEN[1])


def words(o):
    """What the buyer ends with, what S asks for, and the fields of S, for an order with a cost of waiting, a deadline or neither."""
    if "waiting" in o:
        per = o["waiting"]["per"]
        return (" minus the price minus the cost of waiting for the whole time until the order is done",
                f" and its cost of waiting for every started {per} ms",
                f', "waiting": <whole number, at least 0: amount for every started {per} ms>')
    if "deadline" in o:
        late = o["deadline"]["max"]
        return (f" minus the price, and minus the cost of being late if it takes longer than {late} ms",
                f" and its cost of being late, once, if it takes longer than {late} ms",
                f', "lateCost": <whole number, at least 0: amount, once, if it takes longer than {late} ms>')
    return " minus the price", "", ""


class Round:
    """A round of trial 40: suppliers, orders, open ways, arrivals."""

    def __init__(self, rid, bids, orders, arrivals):
        self.rid, self.bids, self.order_data, self.arrivals = rid, bids, orders, arrivals
        self.auction, self.by, self.true = wg.flat(bids, orders)
        self.data, self.opts = {d["bidder"]: d for d in bids}, wg.choices(self.auction, self.by, {}, self.true)
        self.lines = {}
        self.orders = [(b["buyer"], o) for b in orders for o in b["orders"]]
        assert [o["id"] for _, o in self.orders] == [o.id for o in self.true]

    def surplus(self, pick, run):
        return wg.serve(self.by, self.data, self.opts, self.true, pick, self.arrivals[run - 1])

    def sequence(self, i, offen, run):
        """The open ways in the sequence they are told: drawn per round, run, order and way, so C and S agree."""
        return sorted(range(len(offen)), key=lambda j: random.Random(f"{self.rid}/{run}/{i}/{'-'.join(offen[j][4])}").random())


def question(rnd, i, offen, seq, arm):
    buyer, o = rnd.orders[i]
    # only this order in the round given: the helper clears it to name stage times, which are cut off below
    if i not in rnd.lines:
        rnd.lines[i] = planer.describe_order_ms({"bids": rnd.bids, "orders": [{**rnd.order_data[0], "buyer": buyer, "orders": [o]}]}, buyer, o)
    line = rnd.lines[i]
    head, cut = f'- order "{o["id"]}": ', " Time of each stage:"
    assert line.startswith(head) and line.count(cut) == 1, line
    ends, asks, fields = words(o)
    text = [
        "You act for a buyer of agent work. Amounts are whole numbers in one unit; times are in milliseconds (ms).",
        "Your only goal: the buyer ends with as much as possible, that is the true worth of its order if it is done, "
        "minus what waiting and being late truly cost it, minus what it pays.",
        "",
        "The buyer's order, as it truly is:",
        "- " + line[len(head):line.index(cut)],
        "",
        "Buyers are served one after the other. It is this buyer's turn, its only one. These are the ways to have the order done that "
        "are still open, each with the price the buyer pays and the time until the order is done:",
        *[f"- {n}: price {offen[j][0]}, done after {offen[j][1]} ms" for n, j in enumerate(seq, 1)],
        "",
        f"If the order is done in one of these ways, the buyer ends with its worth{ends}. If it is not done, the buyer ends with nothing and pays nothing.",
        ""]
    if arm in ("C", R):
        return "\n".join([*text, C_END if arm == "C" else R_END, C_SHAPE]) + "\n"
    return "\n".join([*text, f"You state the worth of the order{asks}. " + (S_END if arm == "S" else T_END),
                      '{"value": <whole number, at least 1>' + fields + ', "reason": "<one sentence>"}']) + "\n"


def read(rnd, i, offen, seq, arm, text):
    """(index in offen or None, None) or (None, why the answer cannot be read)."""
    a = last_object(text, "choice" if arm in ("C", R) else "value")
    if a is None:
        return None, "no JSON object" if "{" not in text else "no whole JSON object of the shape asked for"
    if arm in ("C", R):
        c = a.get("choice")
        c = int(c) if isinstance(c, str) and c.isdigit() else c
        if (c is None and "choice" in a) or (isinstance(c, str) and c.strip().lower() == "none"):
            return None, None
        if type(c) is not int or not 1 <= c <= len(seq):
            return None, "choice names no open way"
        return seq[c - 1], None
    o = rnd.orders[i][1]
    said = melden.stated_orders([o], json.dumps({"orders": [{**a, "id": o["id"]}]}))
    if isinstance(said, str):
        return None, said
    order = wg.flat(rnd.bids, [{**rnd.order_data[0], "orders": said}])[2][0]
    return by_net(order, offen, seq), None


def last_object(text, key):
    """The last whole JSON object in the text that has the key: some models write a first answer, think, and answer again.
    Fixed after the probe (kimi-k2.5, glm-5 and deepseek-v3.2 did so) and before the series."""
    found, at, decoder = None, text.find("{"), json.JSONDecoder()
    while at >= 0:
        try:
            a, end = decoder.raw_decode(text, at)
        except ValueError:
            at = text.find("{", at + 1)
            continue
        if isinstance(a, dict) and key in a:
            found = a
        at = text.find("{", end)
    return found


def net(order, way):
    return order.value - way[0] - waiting_cost(order, way[1])


def plain(order):
    """The order as if time did not matter: does its cost of time change which way is best?"""
    return dataclasses.replace(order, waiting=None, deadline=None)


def by_net(order, offen, seq):
    """The way that leaves the most; the first in the queue's own order on a tie, as in trial 40."""
    j = max(range(len(offen)), key=lambda x: net(order, offen[x]))
    return j if net(order, offen[j]) > 0 else None


def play(rnd, run, arm, ask):
    """ask(i, text) -> answer text or None. Returns surplus and one record per order asked."""
    seen = []

    def pick(i, offen):
        seq = rnd.sequence(i, offen, run)
        text = question(rnd, i, offen, seq, arm)
        answer = ask(i, text)
        j, bad = read(rnd, i, offen, seq, arm, answer) if answer is not None else (None, "no answer")
        t, best = rnd.true[i], by_net(rnd.true[i], offen, seq)
        got = (net(t, offen[j]) if j is not None else 0)
        o = rnd.orders[i][1]
        seen.append({"order": i, "open": len(offen), "bad": bad, "first": j is not None and seq[0] == j, "none": j is None,
                     "time": best != by_net(plain(t), offen, seq),
                     "lost": (net(t, offen[best]) if best is not None else 0) - got,
                     "kind": "waiting" if "waiting" in o else "deadline" if "deadline" in o else "neither"})
        assert seen[-1]["lost"] >= 0
        return j
    return rnd.surplus(pick, run), seen


def rounds(which="alle"):
    out = [Round(*r) for r in wg.rounds()]
    return [r for r in out if r.rid.endswith("-0")] if which == "probe" else out


# ---- stand-ins that know only the text of the question

def stand_in(kind):
    def answer(text):
        worth = int(re.search(r"worth (\d+) to the buyer", text).group(1))
        w = re.search(r"costs the buyer (\d+) for every started (\d+) ms", text)
        d = re.search(r"longer than (\d+) ms, that costs the buyer (\d+) once", text)
        ways = [(int(n), int(p), int(t)) for n, p, t in re.findall(r"^- (\d+): price (\d+), done after (\d+) ms$", text, re.M)]
        if '"choice"' in text:
            def left(x):
                _, p, t = x
                time_cost = 0 if kind == "cheapest" else int(w[1]) * -(-t // int(w[2])) if w else int(d[2]) * (t > int(d[1])) if d else 0
                return worth - p - time_cost
            b = max(ways, key=left)
            # with room to reason: written reasoning with a formula and a draft in braces that takes another way
            before = 'One way leaves {worth - price}. First idea: {"choice": 999, "reason": "draft"}\nANSWER: ' if melden.MARKE in text else ""
            if kind == "swapped" and len(ways) > 1:
                return before + json.dumps({"choice": len(ways) + 1 - b[0], "reason": "x"})
            return before + json.dumps({"choice": b[0] if left(b) > 0 else "none", "reason": "x"})
        a = {"value": worth, "reason": "x"}
        if w:
            a["waiting"] = 0 if kind == "cheapest" else int(w[1])
        if d:
            a["lateCost"] = 0 if kind == "cheapest" else int(d[2])
        before = 'The worth is {worth}. First idea: {"value": 1, "reason": "draft"}\nANSWER: ' if melden.MARKE in text else ""
        return before + json.dumps(a)
    return answer


def check(kind="true"):
    """The stand-in that is right gives the queue with the true figures in both arms, round for round; the one that
    ignores time gives the queue without urgency; no surplus above the optimum; 200 arrivals as in trial 40."""
    with cf.ProcessPoolExecutor(4) as ex:
        res = list(ex.map(check_round, wg.rounds(), itertools.repeat(kind)))
    print(f"check: {sum(r[0] for r in res)} round-runs of two stand-ins in four arms equal their reference, none above the optimum; "
          f"{sum(r[1] for r in res)} questions built and read")
    o = [x for r in res for x in r[2]]
    late = [x for x in o if x["time"]]
    print(f"decisions along the true queue, 3 arrivals: {len(o)}; none is best in {sum(x['none'] for x in o)} ({100 * sum(x['none'] for x in o) / len(o):.1f} %); "
          f"the cost of time changes the best way in {len(late)} ({sum(x['kind'] == 'waiting' for x in late)} with a cost of waiting, {sum(x['kind'] == 'deadline' for x in late)} with a deadline), "
          f"in {sum(x['none'] for x in late)} of these none is best")


def check_round(args, kind):
    for item in regeln.AUCTION["items"]:   # as wg.rounds sets it, here in another process
        item["quantity"] = wg.SPEC["quantity"]
    rnd = Round(*args)
    best = next(r["exchange"] for r in json.loads((HERE / "round40/vergleich.json").read_text())["rounds"] if f"{r['config']}-{r['round']}" == rnd.rid)
    n, asked, right = 0, 0, []
    assert len(rnd.arrivals) == 200
    zero = json.loads(json.dumps(rnd.order_data))
    for b in zero:
        for o in b["orders"]:
            o.pop("waiting", None)
            o.pop("deadline", None)
    ref = {"true": wg.by_figures(rnd.true), "cheapest": wg.by_figures(wg.flat(rnd.bids, zero)[2])}
    bids = regeln.load(rnd.bids, rnd.order_data)[1]
    for run in (1, 2, 3):
        second = vergleich.serve(rnd.auction, bids, rnd.bids, [rnd.true[i] for i in rnd.arrivals[run - 1]], "queue")[0]
        assert second == rnd.surplus(ref["true"], run), ("the queue of trial 40", rnd.rid, run)
        for k in ("true", "cheapest"):
            for arm in (*ARMS, R, T):
                s, seen = play(rnd, run, arm, lambda i, t, a=stand_in(kind if k == "true" else k): a(t))
                assert not [x for x in seen if x["bad"]], ("readable", rnd.rid, run, arm, k)
                assert s == rnd.surplus(ref[k], run), (f"stand-in {k} gives its reference", rnd.rid, run, arm)
                assert k != "true" or not any(x["lost"] for x in seen)
                assert s <= best, ("above the optimum", rnd.rid)
                n += 1
                asked += len(seen)
                right += seen if (k, arm) == ("true", "C") else []
    return n, asked, right


# ---- calls

class Budget:
    def __init__(self, limit, spent):
        self.limit, self.spent, self.held, self.over, self.c = limit, spent, 0.0, False, threading.Condition()

    def take(self, worst):
        with self.c:
            while not self.over and self.spent + self.held + worst > self.limit:
                if self.held <= 1e-12:
                    self.over = True
                    self.c.notify_all()
                    break
                self.c.wait()
            if self.over:
                raise StopIteration
            self.held += worst

    def give(self, worst, cost):
        with self.c:
            self.held, self.spent = self.held - worst, self.spent + cost
            self.c.notify_all()


def kept(d):
    """The answer kept in d, or None if the call has to be made (again). An answer without text (all of maxTokens thought)
    is an answer: it is paid, it is not asked again, and it cannot be read, so it leaves the order out."""
    for name in ("result.json", "fehler.json"):
        if (d / name).exists():
            a = json.loads((d / name).read_text())
            if "usage" in a:
                return a
    return None


def cost_of(folder):
    c = 0.0
    for name in ("result.json", "fehler.json"):
        for f in Path(folder).rglob(name):
            c += json.loads(f.read_text()).get("total_cost_usd") or 0
    return c


ORDERS = 886   # of the 80 large rounds


def usd(folder, chain):
    """What the calls of one chain (a round-run of a model and arm) cost."""
    return [kept(folder / chain["model"] / f"{chain['round']}-{chain['arm']}-o{y['order']}" / f"run-{chain['run']}")["total_cost_usd"] for y in chain["orders"]]


def projection(folder, models, arms, runs):
    """USD of `runs` runs of the series at the dearest round of each model and arm of the probe, or None with what it lacks."""
    cost = {}
    for p in sorted((folder / "chains").glob("*.json")):
        c = json.loads(p.read_text())
        cost.setdefault((c["model"], c["arm"]), []).append(usd(folder, c))
    lack = [f"{m} {a}" for m in models for a in arms if (m, a) not in cost]
    if lack:
        return None, lack
    return sum(max(sum(v) / len(v) for v in cost[m, a]) * ORDERS * runs for m in models for a in arms), []


def laufen(argv):
    import bedrock_melden as bm
    limit = float(os.environ.get("ASE_KOSTEN") or 0)
    which, _, arm = argv[2].partition(":") if len(argv) > 2 else ("", "", "")
    arms = {"": ARMS, R: (R,), T: (T,)}.get(arm)
    if len(argv) < 4 or not arms or not os.environ.get("ASE_LAUF") or limit <= 0 or which not in ("probe", "alle"):
        print(__doc__, file=sys.stderr)
        return 2
    out, models = Path(argv[0]).resolve(), argv[3:]
    lo, dash, hi = argv[1].partition("-")
    if not dash and lo != "1":   # trial 72: "2" was meant as two runs and started run 2 only
        print(f"wahl_oder_meldung: {lo} would be run number {lo} alone; say 1-{lo} for {lo} runs or {lo}-{lo} for that one run", file=sys.stderr)
        return 2
    runs = range(int(lo), int(hi or lo) + 1)
    if which == "alle":
        probe = os.environ.get("ASE_PROBE")
        most, lack = projection(Path(probe).resolve(), models, arms, len(runs)) if probe else (None, ["ASE_PROBE is not set"])
        if most is None:
            print(f"wahl_oder_meldung: no series without its probe; missing: {', '.join(lack)}", file=sys.stderr)
            return 2
        print(f"projected from the probe: {most:.4f} USD at the dearest rounds, amount {limit}", file=sys.stderr)
        if most > limit:
            print("wahl_oder_meldung: more than the amount; not started. Ask again with this sum, or for fewer runs", file=sys.stderr)
            return 2
        if gate := tarifzeile.verlangt(tarifzeile.zeile(tarifzeile.bedrock(models), most, models)):
            print(f"wahl_oder_meldung: {gate}", file=sys.stderr)
            return 2
    cfgs = {m: json.loads((HERE / "configs/bedrock" / f"{m}.json").read_text()) for m in models}
    clients = {m: bm.client(c) for m, c in cfgs.items()}
    (out / "chains").mkdir(parents=True, exist_ok=True)
    budget = Budget(limit, cost_of(out))
    every = rounds(which)
    begin = time.monotonic()

    def chain(job):
        rnd, run, m, arm = job
        cfg, missing, t0 = cfgs[m], [], time.monotonic()

        def ask(i, text):
            base = out / m / f"{rnd.rid}-{arm}-o{i}"
            d = base / f"run-{run}"
            d.mkdir(parents=True, exist_ok=True)
            q = d / "prompt.txt"
            if q.exists():
                assert q.read_text() == text, ("the question kept is another one", q)
            q.write_text(text)
            if kept(d) is None:
                worst = (len(text) / 2 * cfg["preisIn"] + cfg.get("maxTokens", 8000) * cfg["preisOut"]) / 1e6
                budget.take(worst)
                before = cost_of(d)
                try:
                    bm.ein_aufruf(clients[m], cfg, q, d)
                finally:
                    budget.give(worst, cost_of(d) - before)
            if kept(d) is None:
                missing.append(i)
                raise LookupError(i)   # the round cannot go on without this answer; a second start asks it again
            return kept(d)["result"]
        try:
            s, seen = play(rnd, run, arm, ask)
        except StopIteration:
            return "stopped"
        except LookupError:
            return "missing"
        end = out / "chains" / f"{m}_{rnd.rid}_{arm}_run-{run}.json"
        if end.exists():   # a second start keeps the seconds of the first
            assert json.loads(end.read_text())["surplus"] == s, ("another surplus from the answers kept", end)
            return "done"
        end.write_text(json.dumps(
            {"model": m, "round": rnd.rid, "arm": arm, "run": run, "surplus": s, "true": rnd.surplus(wg.by_figures(rnd.true), run),
             "seconds": round(time.monotonic() - t0, 1), "orders": seen}) + "\n")
        return "done"
    jobs = [(r, run, m, arm) for r in every for run in runs for m in models for arm in arms]
    with cf.ThreadPoolExecutor(max_workers=int(os.environ.get("WORKERS", "48"))) as ex:
        ends = list(ex.map(chain, jobs))
    count = {e: ends.count(e) for e in ("done", "missing", "stopped")}
    line = {"jobs": len(jobs), **count, "usd": round(cost_of(out), 5), "limit": limit, "seconds": round(time.monotonic() - begin, 1)}
    (out / "end.json").write_text(json.dumps(line) + "\n")
    print(json.dumps(line))
    return 3 if count["stopped"] else 1 if count["missing"] else 0


def auswerten(argv):
    out = Path(argv[0]).resolve()
    vgl = {f"{r['config']}-{r['round']}": r["exchange"] for r in json.loads((HERE / "round40/vergleich.json").read_text())["rounds"]}
    ch = [json.loads(p.read_text()) for p in sorted((out / "chains").glob("*.json"))]
    models = list(dict.fromkeys(c["model"] for c in ch))
    per, total = ORDERS * 3, [0.0, 0.0]
    print("| model | arm | round-runs | calls | readable | best way | first way told | none | input tokens, mean | output tokens, mean | USD | series, USD (mean) | series, USD (dearest round) |\n" + "|---" * 13 + "|")
    bad = {}
    for m in models:
        for arm in (*ARMS, R, T):
            c = [x for x in ch if (x["model"], x["arm"]) == (m, arm)]
            o = [y for x in c for y in x["orders"]]
            u, rnd = [], {}
            for x in c:
                for y in x["orders"]:
                    r = kept(out / m / f"{x['round']}-{arm}-o{y['order']}" / f"run-{x['run']}")
                    u.append((r["usage"]["input_tokens"], r["usage"]["output_tokens"], r["total_cost_usd"]))
                    rnd.setdefault((x["round"], x["run"]), []).append(r["total_cost_usd"])
                    if y["bad"]:
                        bad.setdefault((m, arm, y["bad"].split(":")[0]), []).append(f"{x['round']}-o{y['order']}")
            if not u:
                continue
            n, usd = len(u), sum(x[2] for x in u)
            mean, dear = usd / n * per, max(sum(v) / len(v) for v in rnd.values()) * per
            total = [total[0] + mean, total[1] + dear]
            ok = [y for y in o if not y["bad"]]
            print(f"| {m} | {arm} | {len(c)} | {n} | {len(ok)} | {sum(y['lost'] == 0 for y in ok)} | {sum(y['first'] for y in ok)} | {sum(y['none'] for y in ok)} | "
                  f"{sum(x[0] for x in u) / n:.0f} | {sum(x[1] for x in u) / n:.0f} | {usd:.4f} | {mean:.2f} | {dear:.2f} |")
    calls = sum(len(x["orders"]) for x in ch)
    sec = sorted(x["seconds"] for x in ch)
    print(f"\ncalls {calls}; USD {cost_of(out):.4f}; one series of {per} orders a model and arm, {len(models)} models: {total[0]:.2f} USD at the mean, {total[1]:.2f} USD at the dearest round of each")
    print(tarifzeile.zeile(tarifzeile.bedrock(models), total[1], models))
    print(f"seconds a round-run: median {sec[len(sec) // 2]}, longest {sec[-1]}; end: {(out / 'end.json').read_text().strip() if (out / 'end.json').exists() else 'still running'}")
    print("not readable: " + ("; ".join(f"{m} {a} {w}: {len(v)} ({', '.join(v[:3])})" for (m, a, w), v in bad.items()) or "none"))
    assert all(x["surplus"] <= vgl[x["round"]] for x in ch), "above the optimum"
    return 0


def main(argv):
    if argv[:1] == ["pruefen"]:
        check(argv[1] if len(argv) > 1 else "true")
        return 0
    if argv[:1] == ["laufen"]:
        return laufen(argv[1:])
    if len(argv) == 2 and argv[0] == "auswerten":
        return auswerten(argv[1:])
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
