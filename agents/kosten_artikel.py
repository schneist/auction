#!/usr/bin/env python3
"""Calls and cost of every series of the article "The Price of Asking" (supplementary material S4; ase L#53).

  kosten_artikel.py [--check SUPPLEMENT.md] [--raw DIR]

Sums `costUsd` over the stored evaluations (each row is one call; UNANSWERED calls ended without an answer). --check: every printed line stands so in the
supplement. --raw: second way, sums `total_cost_usd` of every result.json in the archives of the branch `rohdaten`
(DIR = agents/rohdaten there) for the series asked in the cloud. Exit 0 ok; 1 a check failed; 2 usage.
Not counted: probes before a series, evaluations, and the session that wrote the programs.
"""
import glob, gzip, json, sys, tarfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

A = Path(__file__).resolve().parent
CLAUDE, EIGHT = "haiku, sonnet, opus", "the eight"
# part of the article, models, files, run to leave out (copied from another series), how the cost is known, archives
SERIES = [
    ("Large rounds: pivot, pay-as-bid (Table 2)", CLAUDE, ["round42/serie.json"], None, "list", [("v42.tgz", "v42/serie/")]),
    ("Large rounds: list prices (Table 2)", CLAUDE, ["round45/serie.json"], None, "list", [("v45.tgz", "v45/serie/")]),
    ("16 large rounds, runs 2 and 3, three rules", CLAUDE, ["round47/serie-pivot-pay-as-bid.json", "round47/serie-list-price.json"], "run-1", "list",
     [("v47.tgz", "v47/a/serie/"), ("v47.tgz", "v47/b/serie/")]),
    ("Small rounds: five texts (Table S40)", CLAUDE, ["round61/serie*.json*"], None, "list", [("v61.tgz", "serie/")]),
    ("Tool's text and guidelines replaced, in the other account (S19)", CLAUDE, ["round63/harrysole/melden-klein.json.gz", "round63/harrysole/melden-gross.json.gz"], None, "list", []),
    ("Without the tool's text and guidelines: controls, two rules on 16 large rounds, contracts (S8)", CLAUDE,
     [f"round69/{x}.json.gz" for x in ("kontrollen", "g42", "g45", "vertraege-A", "vertraege-BC", "vertraege-D")], None, "list", []),
    ("Without the tool's text and guidelines: the other 64 large rounds, three rules, and pay-as-bid on the small rounds (S13)", CLAUDE, ["round69/rest.json.gz"], None, "list", []),
    ("Small rounds: pay-as-bid (Table S41)", CLAUDE, ["round35/serie.json"], None, "list", [("v35.tgz", "v35/serie/")], "pay-as-bid"),
    ("Contracts (S9): arms A to D", CLAUDE, ["round67/serie-A.json.gz", "round67/serie-BC.json.gz", "round67/serie-D.json.gz"], None, "list",
     [("v67.tgz", "serie/A/"), ("v67.tgz", "serie/BC/"), ("v67.tgz", "serie/D/")]),
    ("Contracts (S9): arms B and C in the other account", CLAUDE, ["round67/serie-harrysole.json.gz"], None, "list", []),
    ("Without the tool, through its provider's API (S19)", CLAUDE, ["round74/serie-an.json.gz", "round74/serie-aus.json.gz"], None, "api", [("v74.tgz", "serie/")]),
    ("Small rounds: seven texts", EIGHT, ["round62/serie-small.json.gz"], None, "bill", [("v62.tgz", "serie/", False)]),
    ("Large rounds: three rules (Table 2)", EIGHT, ["round62/large/*.json.gz"], None, "bill", [("v62.tgz", "serie/", True)]),
    ("Costs of time taken out", EIGHT, ["round63/serie-ohne-zeit.json.gz"], None, "bill", [("v63.tgz", "serie-a/")]),
    ("Costs of time explained", EIGHT, ["round64/serie.json.gz"], None, "bill", [("v64.tgz", "serie/")]),
    ("Room to reason", EIGHT, ["round65/serie.json.gz"], None, "bill", [("v65.tgz", "serie/")]),
    ("Three wordings of the question, large rounds (Table 5)", EIGHT, ["round76/serie-*.json.gz"], None, "bill", [("v76.tgz", "v76/serie/")]),
    ("Four wordings of the question, small rounds (Table S44)", EIGHT, ["round75/serie-*.json.gz"], None, "bill", [("v75.tgz", "v75/serie/"), ("v75-ohne.tgz", "v75-ohne/serie/")]),
    ("Contracts (S9): arms A to E", EIGHT, ["round67/serie-A.json.gz", "round67/serie-BC.json.gz", "round67/serie-D.json.gz", "round67/serie-E.json.gz"], None, "bill",
     [("v67.tgz", "serie/A/"), ("v67.tgz", "serie/BC/"), ("v67.tgz", "serie/D/"), ("v67.tgz", "serie/E/")]),
    ("Contracts (S9): arms B, D and D' on the large rounds", EIGHT, ["round73/serie-*.json.gz"], None, "bill", [("v73.tgz", "v73/serie/")]),
    ("System text and room to reason crossed", EIGHT, ["round68/serie-a?.json.gz"], None, "bill", [("v68.tgz", "serie/a")]),
    ("Agent queue (S18): choose or state, large rounds", EIGHT, ["round70/serie.json.gz"], None, "bill", [("v70.tgz", "")]),
    ("Agent queue (S18): choose with room to reason", EIGHT, ["round71/serie.json.gz"], None, "bill", [("v71.tgz", "")]),
    ("Agent queue (S18): state with room to reason", EIGHT, ["round72/serie.json.gz"], None, "bill", [("v72.tgz", "")]),
    ("Small and large rounds", "gemini-hydrogen-low", ["round62/gemini/hydrogen-low-fragen.json.gz", "round62/gemini/hydrogen-low-liste.json.gz", "round44/serie.json"], None, "none", []),
    ("Small rounds", "gemini-neon-high", ["round62/gemini/neon-high-*.json.gz"], None, "none", []),
    ("Small rounds, a second tool", "opus and sonnet at their low level", ["round66/harrysole/agy-serie-melden.json.gz"], None, "none", []),
    ("Small rounds, author's computer", "Qwen4-35B-A3B", ["round62/llama/qwen4-35b-melden.json.gz"], None, "own", []),
    ("Costs of time taken out, author's computer", "Qwen4-35B-A3B", ["round63/llama/qwen4-35b-ohne-zeit-melden.json.gz"], None, "own", []),
    ("Built-in reasoning, author's computer", "Qwen4-35B-A3B", ["round62/llama/qwen4-denken/qwen4-35b-denken2048-melden.json.gz"], None, "own", []),
    ("Large rounds, author's computer: pivot", "Qwen4-35B-A3B", ["round62/llama/qwen4-gross/qwen4-35b-melden.json.gz"], None, "own", []),
    ("Small rounds, author's computer: pivot", "gemma3-27b", ["round62/llama/gemma3-27b-melden.json.gz"], None, "own", []),
    ("Large rounds, rented machines: three rules", "Qwen4-35B-A3B", ["round62/llama/qwen4-gross/qwen4-35b-ec2-v4?.json.gz"], None, "ec2a", []),
    ("System text and room to reason crossed, rented machines", "Qwen4-35B-A3B", ["round68/qwen4-a?.json.gz"], None, "ec2b", []),
]
HOURS = {"ec2a": 2 * (13 + 16 / 60 - 8 - 28 / 60), "ec2b": 13.9}  # agents/README.md: two machines 08:28 to 13:16; "about 13.9 machine hours"
PRICE = 0.1566  # USD an hour, m7a.4xlarge spot, eu-north-1 (agents/README.md, trial 68)
UNANSWERED = {"System text and room to reason crossed": 2}  # gpt-oss-120b, stopped at the output limit (agents/README.md, trial 68)
C3 = {"haiku", "sonnet", "opus"}


def rows(files, skip, models, rule):
    out = []
    for pattern in files:
        found = sorted(glob.glob(str(A / pattern)))
        if not found:
            sys.exit(f"kosten_artikel: no file {pattern}")
        for f in found:
            data = json.load(gzip.open(f) if f.endswith(".gz") else open(f))
            if isinstance(data, list):  # trials 70 to 72: a line is a round-run, its cost that of all its calls
                out += [{"costUsd": c["usd"] / len(c["orders"])} for c in data for _ in c["orders"]]
            elif data.get("rows"):
                out += [r for r in data["rows"] if r["run"] != skip and rule in (None, r["rule"]) and (r["bidder"] in C3 if models == CLAUDE else r["bidder"] not in C3)]
    return out


def raw(job):
    folder, archive, prefix, skip, large, rule = job  # large: only the large (True) or the small rounds (False)
    n, cost = {}, {}
    with tarfile.open(Path(folder) / archive) as t:
        for m in t:
            name = m.name.removeprefix("./")
            if name.startswith(prefix) and name.endswith("/result.json") and f"/{skip}/" not in name and "/qwen4" not in name\
                    and large in (None, "/gross-" in name or "/klein-" in name) and (rule is None or f"-{rule}/" in name):
                claude = any(f"/{b}/" in name for b in C3)
                n[claude] = n.get(claude, 0) + 1
                cost[claude] = cost.get(claude, 0) + json.load(t.extractfile(m))["total_cost_usd"]
    return n, cost


def main(argv):
    opts = dict(zip(argv[::2], argv[1::2]))
    if len(argv) % 2 or set(opts) - {"--check", "--raw"}:
        print(__doc__, file=sys.stderr)
        return 2
    lines, total, bad = ["| series | models | calls | cost, USD |", "|---|---|---|---|"], {}, 0
    jobs = []
    for part, models, files, skip, kind, archives, *rest in SERIES:
        rule = rest[0] if rest else None  # only one rule of a series is used in the article
        rs = rows(files, skip, models, rule)
        usd = HOURS[kind] * PRICE if kind in HOURS else sum(r.get("costUsd") or 0 for r in rs)
        group = "ec2" if kind in HOURS else kind
        n0, u0 = total.get(group, (0, 0))
        total[group] = (n0 + len(rs), u0 + usd)
        shown = {"none": "not reported (subscription)", "own": "own computer"}.get(kind) or (f"about {usd:.1f}" if kind in HOURS else f"{usd:.2f}")
        if kind in ("none", "own") and usd:
            sys.exit(f"kosten_artikel: {part}: a cost where none is expected")
        lines.append(f"| {part} | {models} | {len(rs)} | {shown} |")
        jobs.append((part, models == CLAUDE, len(rs), usd, [(opts.get("--raw"), a[0], a[1], skip, a[2] if len(a) > 2 else None, rule) for a in archives]))
    names = {"list": "sum, list price", "bill": "sum, the platform's price per token", "api": "sum, the provider's price per token", "ec2": "sum, rented machines"}
    for g in ("list", "bill", "api", "ec2"):
        n, u = total[g]
        lines.append(f"| **{names[g]}** | | {n} | {'about ' if g == 'ec2' else ''}{u:.1f} |")
    print("\n".join(lines))
    if "--check" in opts:
        text = Path(opts["--check"]).read_text(encoding="utf-8")
        missing = [l for l in lines if l not in text]
        bad += len(missing)
        print(f"check: {len(lines) - len(missing)} of {len(lines)} lines stand in the supplement", *missing, sep="\n  ", file=sys.stderr)
    if "--raw" in opts:
        with ProcessPoolExecutor(4) as pool:
            got = [list(pool.map(raw, js)) for *_, js in jobs]
        for (part, claude, n, usd, js), res in zip(jobs, got):
            if js:
                rn, ru = sum(r[0].get(claude, 0) for r in res), sum(r[1].get(claude, 0) for r in res)
                same = rn == n - UNANSWERED.get(part, 0) and abs(ru - usd) < 0.005
                bad += not same
                print(f"raw: {'ok' if same else 'DIFFERENT'} {part}: {rn} answers, {ru:.4f} USD against {n} calls, {usd:.4f}", file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
