"""The clearings of the evaluation, each once: a market depends only on the round and on what is stated in it.

`viele(jobs, cache)`: {key: [true surplus, [own true part of each buyer], [own stated part]]} for jobs (set, round, profile); a profile is a tuple
with, for each buyer, None (stays away), "t" (the truth) or the figures of zeilen.kurz. Cached in a file, so that a second start goes on
where the first ended. Bounds from a second way (L#33): no market above its optimum; the clearing is worth, in stated figures, at least
the plan for the truth."""
import json
import os
import time
from concurrent.futures import ProcessPoolExecutor

from gemeinsam import regeln, runden
from zeilen import lang

RUNDEN = {}


def runde(satz, rid):
    if not RUNDEN:
        RUNDEN.update({(s, r["id"]): r for s, rr in runden().items() for r in rr})
    return RUNDEN[satz, rid]


def schluessel(job):
    return json.dumps(job, separators=(",", ":"))


def raeumen(job):
    satz, rid, profil = job
    rnd = runde(satz, rid)
    da = [n for n, p in enumerate(profil) if p is not None]
    if not da:
        return [0, [0] * len(profil), [0] * len(profil)]
    wahr = [rnd["orders"][n] for n in da]
    gemeldet = [d if profil[n] == "t" else dict(d, orders=lang(d["orders"], profil[n])) for n, d in zip(da, wahr)]
    _, _, o1, best = regeln.cleared(rnd["bids"], wahr)
    _, _, o2, award = regeln.cleared(rnd["bids"], gemeldet) if gemeldet != wahr else (None, None, o1, best)
    own, stated = [0] * len(profil), [0] * len(profil)
    for n, (e, t), (_, s) in zip(da, o1, o2):
        own[n], stated[n] = regeln.own_gain(e.buyer, t, award, 0), regeln.own_gain(e.buyer, s, award, 0)
    ueberschuss = sum(own) - award["total"]
    assert ueberschuss <= best["surplus"], ("a market above its optimum", rid)
    assert award["surplus"] >= sum(regeln.own_gain(e.buyer, s, best, 0) for e, s in o2) - best["total"], ("the solver below a plan it could have taken", rid)
    return [ueberschuss, own, stated]


def viele(jobs, cache):
    da = {}
    if cache.exists():
        for zeile in cache.read_text().splitlines():
            try:
                k, v = json.loads(zeile)
            except ValueError:
                continue                    # the last line of a run that was ended
            da[k] = v
    offen = sorted({schluessel(j) for j in jobs} - set(da))
    offen.sort(key=lambda k: -len(json.loads(k)[2]))
    if offen:
        print(f"clearings: {len(offen)} to do, {len(da)} there", flush=True)
        start = time.time()
        cache.parent.mkdir(parents=True, exist_ok=True)
        with ProcessPoolExecutor(os.cpu_count()) as ex, cache.open("a") as f:
            for i, (k, v) in enumerate(zip(offen, ex.map(raeumen, [json.loads(k) for k in offen], chunksize=4)), 1):
                da[k] = v
                f.write(json.dumps([k, v]) + "\n")
                if i % 500 == 0:
                    f.flush()
                    print(f"  {i} of {len(offen)}, {time.time() - start:.0f} s", flush=True)
    return da
