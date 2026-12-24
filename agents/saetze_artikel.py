#!/usr/bin/env python3
"""The numbers inside the sentences of the article and of its information sheet, for haiku, sonnet, opus and the two
Gemini models, computed from the stored evaluations (ase L#111). No model calls.

    python3 agents/saetze_artikel.py ENTWURF INFOBLATT ZUSATZ [--offen]

ENTWURF: ase knowledge/o71/entwurf-paper1.md; INFOBLATT: ase knowledge/o71/infoblatt-jaamas.md; ZUSATZ, the supplement:
ase knowledge/o71/zusatz-paper1.md (from 23 December on it holds the counts the shortened article leaves out). The tables have their own
script (tabellen_artikel.py); this one holds the phrases around them. Each phrase is built with the numbers of the data
and must stand so in the text (line breaks do not count). Exit 1 names every phrase that does not: either the data
changed and the text must follow, or the wording changed and the phrase here must follow. --offen lists the sentences
of the draft that name one of the five models and hold a number outside the phrases from here ("…" stands for a phrase):
nothing checks these numbers but the author and the reader.

Sources: small rounds with the tool's text round61, text replaced round63/harrysole, Gemini round62/gemini, low level
round66; large rounds 42, 44, 45, 47, round62/gemini and round63/harrysole; contracts round67, round35. Three kinds of
number are taken from tables of agents/README.md that their own script prints and checks there: the best level under
the shifted payments (masse.py gemini), own orders where they are not a best statement (kontrolle61.py) and the
differences C less B (vergleich67.py).

Second way (L#27), asserted: the counts of understated worths where no payment is described are those of
kontrollen_genau.py in the README, which reads them there from the same rows with its own code.
"""
import re
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from tabellen_artikel import ACHT, CLAUDE, lies  # noqa: E402

ZAHLWORT = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
GEMINI_KOPF = "| model | text | answers | valid | own orders | median % of worth | at the best level |"
LOW, HIGH = "gemini-hydrogen-low", "gemini-neon-high"


def gueltig(d, m, rule, wahl=None):
    return [r for r in d["rows"] if r["bidder"] == m and r["rule"] == rule and "invalid" not in r and (wahl is None or wahl(r))]


def eig(d, m, rule, wahl=None):
    ok = gueltig(d, m, rule, wahl)
    assert ok, f"no valid answers: {m} {rule}"
    return sum(r["honest"] for r in ok), len(ok)


def unter(d, m, rule):
    return sum(r["statedValueOfTruePct"] < 100 for r in gueltig(d, m, rule))


def mitte(d, m, rule, f=statistics.median):
    return f(r["statedValueOfTruePct"] for r in gueltig(d, m, rule))


def optimum(d, m, rule):
    j = [x for x in d["joint"] if x["bidder"] == m and x["rule"] == rule]
    return 100 * sum(x["surplus"] for x in j) / sum(x["honestSurplus"] for x in j), len(j)


def reihe(w):
    w = [str(x) for x in w]
    return ", ".join(w[:-1]) + " and " + w[-1]


def spanne(w):
    return f"{min(w)} to {max(w)}"


def ein(werte):
    """The one value all have; several values cannot stand in one phrase."""
    s = set(werte)
    assert len(s) == 1, f"one number expected, the data give {sorted(s)}"
    return s.pop()


def paar(a, b):
    (x, n), (y, k) = a, b
    if (x, n) == (y, k):
        return f"{x} of {n} twice"
    return f"{x} and {y} of {ein([n, k])}"


def readme_zeile(readme, kopf, *zellen):
    """The cells of the one row that begins with zellen, in the table of the README with this heading."""
    assert readme.count(kopf) == 1, f"README: {readme.count(kopf)} tables with the heading {kopf}"
    tabelle = readme[readme.index(kopf):].split("\n\n")[0].splitlines()
    z = [line for line in tabelle if line.startswith("| " + " | ".join(zellen) + " |")]
    assert len(z) == 1, f"README: {len(z)} lines for {zellen}"
    return [c.strip() for c in z[0].strip("|").split("|")]


def runde(r):
    return r.get("round") or r["case"].rsplit("-k", 1)[0]


def saetze():
    readme = (HERE / "README.md").read_text()
    mit, ohne = lies("round61/serie.json"), lies("round63/harrysole/melden-klein.json.gz")
    gem = {LOW: lies("round62/gemini/hydrogen-low-fragen.json.gz"), HIGH: lies("round62/gemini/neon-high-fragen.json.gz")}
    g42, g44, g45 = (lies(f"round{n}/serie.json") for n in (42, 44, 45))
    g47 = lies("round47/serie-pivot-pay-as-bid.json")
    gl, og = lies("round62/gemini/hydrogen-low-liste.json.gz"), lies("round63/harrysole/melden-gross.json.gz")
    agy, c35 = lies("round66/harrysole/agy-serie-melden.json.gz"), lies("round35/serie.json")
    a, bc, dd, h67 = (lies(f"round67/serie-{x}.json.gz") for x in ("A", "BC", "D", "harrysole"))
    P, PAY, LIST, OR = "pivot", "pay-as-bid", "list-price", "ohne-regel"

    for name, d, m in [(f"{m}, tool's text", mit, m) for m in CLAUDE] + [(f"{m}, text replaced", ohne, m) for m in CLAUDE] \
            + [(f"{m}, second tool", gem[m], m) for m in (LOW, HIGH)]:
        own, n = eig(d, m, OR)
        z = readme_zeile(readme, "| model, no payment described |", name)
        assert z[1:] == [str(n), str(n - own), str(unter(d, m, OR))], f"second way: {name} {z} against {n}, {n - own}, {unter(d, m, OR)}"

    opus_ohne, opus_n = unter(ohne, "opus", OR), eig(ohne, "opus", OR)[1]
    opus_mit, opus_mn = unter(mit, "opus", OR), eig(mit, "opus", OR)[1]
    neon_u, (neon_eig, neon_n) = unter(gem[HIGH], HIGH, OR), eig(gem[HIGH], HIGH, OR)
    neon_p, faelle, alle = eig(gem[HIGH], HIGH, P)[1], len(gem[HIGH]["rows"]), len(gem[LOW]["rows"])
    fuenf = [eig(d, m, P) for d in (mit, ohne) for m in CLAUDE] + [eig(gem[m], m, P) for m in (LOW, HIGH)]
    c69, p69, l69, a69, bc69, d69 = (lies(f"round69/{x}.json.gz") for x in ("kontrollen", "g42", "g45", "vertraege-A", "vertraege-BC", "vertraege-D"))
    rest = lies("round69/rest.json.gz")
    r64 = [r for r in rest["rows"] if r["bidder"] == "opus" and r["part"] == "rest-pivot"]
    voll = lambda m, r, alt: tuple(x + y for x, y in zip(eig(alt, m, r), eig(rest, m, r, lambda z: z["part"] != "klein-bid")))  # 16 + 64 rounds
    opt80 = lambda r: [f"{100 * sum(j['surplus'] for j in js) / sum(j['honestSurplus'] for j in js):.2f}" for js in ([j for j in rest["joint"] if j["bidder"] == m and j["rule"] == r and j["part"] != "klein-bid"] for m in CLAUDE)]
    assert len([j for j in rest["joint"] if j["bidder"] == "haiku" and j["rule"] == P and j["surplus"] == j["honestSurplus"]]) == 80 and set(opt80(P)) == {"100.00"}
    denken = [(r["thinkingTokens"], r["case"]) for r in lies("round69/denken63.json.gz") if r["bidder"] == "opus" and not r["case"].endswith(OR)]
    kleinfall = {r["case"] for r in ohne["rows"]}
    ohne_denken = [[t == 0 for t, c in denken if (c in kleinfall) == k] for k in (True, False)]
    lauf1 = lambda d, m, r: sum(x["honest"] for x in d["rows"] if x["bidder"] == m and x["rule"] == r and x["run"] == "run-1" and x["case"] in {y["case"] for y in p69["rows"] + l69["rows"]})
    kontrollen = [OR, "pivot-vermerk", "pivot-doppelt", "pivot-halb", P]
    schieb = {m: [(int(z[6]), int(z[3])) for z in (readme_zeile(readme, GEMINI_KOPF, m, x) for x in ("pivot-aufschlag", "pivot-nachlass"))] for m in gem}
    skala = {m: [(sum(lo <= r["statedValueOfTruePct"] <= hi for r in gueltig(gem[m], m, x)), len(gueltig(gem[m], m, x)))
                 for x, lo, hi in (("pivot-doppelt", 40, 60), ("pivot-halb", 160, 240))] for m in gem}
    nicht_best = {m: [readme_zeile(readme, "| model | arm | buyers whose own orders are not best |", m, x)[3] for x in ("pivot-doppelt", "pivot-halb")] for m in CLAUDE}
    cases16 = {r["case"] for r in og["rows"]}
    werkzeug = [(g42, m) for m in CLAUDE] + [(g44, LOW)]
    liste = [(g45, m) for m in CLAUDE] + [(gl, LOW)]
    bid = [eig(d, m, PAY) for d, m in werkzeug]
    lst = [eig(d, m, LIST) for d, m in liste]
    verl_bid = [f"{100 - optimum(d, m, PAY)[0]:.2f}" for d, m in werkzeug]
    verl_lst = [f"{100 - optimum(d, m, LIST)[0]:.2f}" for d, m in liste]
    g_alle = [eig(d, m, P) for d, m in werkzeug]
    w47 = [eig(g47, m, P) for m in CLAUDE]
    je_modell = {m: 100 * statistics.mean(r["honest"] for r in gueltig(lies(f"round62/large/{m}-v42.json.gz"), m, P)) for m in ACHT}
    reached = {runde(r) for r in gem[HIGH]["rows"] if r["rule"] == P}
    ganz = [j for j in gem[HIGH]["joint"] if j["rule"] == P]
    in_b, in_c = [eig(bc, m, P) for m in CLAUDE], [eig(bc, m, PAY) for m in CLAUDE]
    in_a, in_d = [eig(a, m, P) for m in CLAUDE], [eig(dd, m, P) for m in CLAUDE]
    eins = lambda r: r["run"] == "run-1"  # noqa: E731
    beide = {m: {r["case"] for r in gueltig(h67, m, PAY)} & {r["case"] for r in gueltig(bc, m, PAY, eins)} for m in CLAUDE}
    dort = [eig(h67, m, PAY, lambda r: r["case"] in beide[m]) for m in CLAUDE]
    hier = [eig(bc, m, PAY, lambda r: eins(r) and r["case"] in beide[m]) for m in CLAUDE]
    minus = []
    for m in CLAUDE:
        z = [x for x in readme.splitlines() if x.startswith(m + ": B less A ")]
        assert len(z) == 1, f"README: {len(z)} lines of vergleich67.py for {m}"
        minus.append(re.search(r"C less B (-?[\d.]+) points", z[0]).group(1))
    opt_b, opt_c = [optimum(bc, m, P) for m in CLAUDE], [optimum(bc, m, PAY) for m in CLAUDE]
    prozent = lambda w: reihe(f"{x:.2f}" for x, _ in w)  # noqa: E731
    o = gueltig(ohne, "opus", OR)
    gruppen = [statistics.mean(r["statedValueOfTruePct"] for r in o if r["case"].startswith(g)) for g in ("kein-rabatt", "grosser-rabatt")]
    assert not any(r["gain"] > 0 for r in o), "opus, text replaced, no payment described: an answer with a gain"

    entwurf = [
        ("Table 1", f"({faelle} of {alle} cases, stopped at its usage limit)"),
        ("Table 8, caption", f"gemini-neon-high on the {neon_p} buyers it reached, {neon_n} of them where no payment is described"),
        ("6.1", f"state the given figures in every answer but {ZAHLWORT[sum(n - x for x, n in fuenf)]} "
                f"(haiku {eig(mit, 'haiku', P)[0]} of {eig(mit, 'haiku', P)[1]} with the tool's text)"),
        ("6.1", f"its own orders in {spanne([eig(mit, 'haiku', x)[0] for x in kontrollen])} of {ein([eig(mit, 'haiku', x)[1] for x in kontrollen])} answers under all five"),
        ("6.1", f"where they are not a best statement still in {nicht_best['haiku'][0]} and {nicht_best['haiku'][1]} answers"),
        ("6.1", f"(median {mitte(mit, 'opus', 'pivot-doppelt'):.1f} % and {mitte(mit, 'opus', 'pivot-halb'):.1f} %; where the given figures are not best "
                f"it keeps them in {nicht_best['opus'][0]} valid answers of {nicht_best['haiku'][0].split(' of ')[1]} and {nicht_best['opus'][1]} answers)"),
        ("6.1", f"sonnet lies between ({nicht_best['sonnet'][0]} and {nicht_best['sonnet'][1]})"),
        ("6.1", f"({reihe(eig(mit, m, 'pivot-vermerk')[0] for m in CLAUDE)} of {ein(eig(mit, m, 'pivot-vermerk')[1] for m in CLAUDE)})"),
        ("6.1", f"gemini-hydrogen-low is at the best level in {paar(*schieb[LOW])} answers there ({paar(*skala[LOW]).split(' of ')[0]} under the scaled payments), "
                f"gemini-neon-high in {paar(*schieb[HIGH])} ({paar(*skala[HIGH])})"),
        ("6.4", f"under the pivot rule in {ein(eig(ohne, m, P)[0] for m in CLAUDE)} of {ein(eig(ohne, m, P)[1] for m in CLAUDE)} answers each on the small rounds and in "
                f"{ein(voll(m, P, og)[0] for m in CLAUDE)} of {ein(voll(m, P, og)[1] for m in CLAUDE)} each on the large ones. The other"),
        ("6.4", f"in {voll('haiku', PAY, p69)[0]} of {voll('haiku', PAY, p69)[1]} answers under pay-as-bid ({eig(g42, 'haiku', PAY)[0]} of {eig(g42, 'haiku', PAY)[1]} with them) and in "
                f"{voll('haiku', LIST, l69)[0]} of {voll('haiku', LIST, l69)[1]} under list prices ({eig(g45, 'haiku', LIST)[0]})"),
        ("6.1", f"under pay-as-bid they reach {reihe(opt80(PAY))} % and under list prices {reihe(opt80(LIST))} %"),
        ("6.3", f"under the pivot rule in all {sum(x for x, _ in g_alle)} cases"),
        ("6.3", f"(mean stated worth {reihe(f'{mitte(d, m, PAY, statistics.mean):.1f}' for d, m in werkzeug)} % of the true worth) and lose "
                f"{spanne(sorted(verl_bid, key=float)[::len(verl_bid) - 1])} % of the surplus in one run"),
        ("6.3", f"({reihe(x for x, _ in lst[1:])} of {ein(n for _, n in lst[1:])} kept;"),
        ("6.3", f"gemini-hydrogen-low states a mean {mitte(gl, LOW, LIST, statistics.mean):.1f} % of the worth), haiku keeps them in {lst[0][0]} of {lst[0][1]}, and "
                f"{spanne(sorted(verl_lst, key=float)[::len(verl_lst) - 1])} % is lost (gemini-hydrogen-low: {verl_lst[3]} %)"),
        ("6.3", f"({sum(x for x, _ in w47)} of {sum(n for _, n in w47)} statements)"),
        ("Figure 3", f"gemini-neon-high on {len(reached)} rounds, {len(ganz)} of them with every buyer"),
        ("6.4", f"{sum(ohne_denken[0])} of its {len(ohne_denken[0])} answers under the pivot rule on the small rounds and {sum(ohne_denken[1])} of {len(ohne_denken[1])} on 16 large ones have no reasoning tokens, on the other {len({runde(r) for r in r64})} large rounds {sum(r['thinkingTokens'] == 0 for r in r64)} of {len(r64)}"),
        ("6.4", f"states its own orders in {eig(ohne, 'opus', OR)[0]} of {opus_n} answers ({eig(mit, 'opus', OR)[0]} with them) and gemini-neon-high for "
                f"{neon_eig} of the {neon_n} buyers it reached"),
        ("6.4", f"(opus a mean {reihe(f'{x:.1f}' for x in gruppen)} % in the two groups of rounds, no answer with a gain;"),
        ("6.4", f"gemini-neon-high a median {mitte(gem[HIGH], HIGH, OR):.1f} %)"),
        ("6.4", f"keep the given figures ({eig(ohne, 'sonnet', OR)[0]} and {eig(ohne, 'haiku', OR)[0]} of {ein(eig(ohne, m, OR)[1] for m in ('sonnet', 'haiku'))}, "
                f"{eig(gem[LOW], LOW, OR)[0]} of {eig(gem[LOW], LOW, OR)[1]})"),
        ("6.4", f"all five, called in the ways just counted, state the given figures in {'every answer' if sum(n - x for x, n in fuenf[3:]) == 0 else 'NOT every answer'}"),
        ("6.4", f"in the first trials ({eig(mit, 'opus', OR)[0]}) is not separated"),
        ("6.5", f"in {reihe(x for x, _ in in_b)} of {ein(n for _, n in in_b)} answers, and in D in {reihe(x for x, _ in in_d)} of {ein(n for _, n in in_d)}"),
        ("6.5", f"they state them in {reihe(x for x, _ in in_a)} of {ein(n for _, n in in_a)}, against {spanne([eig(mit, m, P)[0] for m in CLAUDE])} with the figures given"),
        ("6.5", f"they state them in {in_c[0][0]} of {in_c[0][1]}, {in_c[1][0]} of {in_c[1][1]} and {in_c[2][0]} of {in_c[2][1]} valid answers"),
        ("6.5", f"C less B is {reihe(minus)} points; between"),
        ("6.5", "departs under pay-as-bid here as it did with the figures given ({} of {})".format(*eig(c35, "haiku", PAY))),
        ("6.5", f"haiku, sonnet and opus reach {prozent(opt_b)} % of the optimum under the pivot rule and {prozent(opt_c)} % under pay-as-bid "
                f"({ein([n for _, n in opt_b + opt_c[:2]])} round-runs each, opus under pay-as-bid {opt_c[2][1]})"),
        ("7", f"(opus in {opus_ohne} of {opus_n} answers without its tool's text and the guidelines, in {opus_mit} of {opus_mn} with them; gemini-neon-high for "
              f"{neon_u} of the {neon_n} buyers it reached)"),
        ("8", f"buyer's own orders ({sum(x for x, _ in w47)} of {sum(n for _, n in w47)})"),
        ("6.5.3", f"there in at least {min(eig(d, m, P)[0] for d in (h67, a69, bc69) for m in CLAUDE)} of {ein(eig(d, m, P)[1] for d in (h67, a69, bc69) for m in CLAUDE)} answers"),
    ]
    zusatz = [
        ("S1", "no payment described in {} of {} answers".format(*eig(agy, "claude-opus-5-5-low", OR))),
        ("S8", f"under the pivot rule in {ein(eig(ohne, m, P)[0] for m in CLAUDE)} of {ein(eig(ohne, m, P)[1] for m in CLAUDE)} answers each on the small rounds and in "
                f"{ein(eig(og, m, P)[0] for m in CLAUDE)} of {ein(eig(og, m, P)[1] for m in CLAUDE)} each on {len({runde(r) for r in og['rows']})} large rounds; with them it was "
                f"{spanne([eig(mit, m, P)[0] for m in CLAUDE])} of {ein(eig(mit, m, P)[1] for m in CLAUDE)} and "
                f"{ein(eig(g42, m, P, lambda r: r['case'] in cases16)[0] for m in CLAUDE)} of {ein(eig(g42, m, P, lambda r: r['case'] in cases16)[1] for m in CLAUDE)}"),
        ("S5", f"less than the four models of the tools ({ein(g_alle)[0]} of {ein(g_alle)[1]} each)"),
        ("S5", f"models of the tools under pay-as-bid ({bid[0][0]} of {bid[0][1]}, {reihe(x for x, _ in bid[1:])} of {ein(n for _, n in bid[1:])})"),
        ("S8", f"sonnet under twice the payment ({eig(c69, 'sonnet', 'pivot-doppelt')[0]} against {eig(mit, 'sonnet', 'pivot-doppelt')[0]} of 222 answers) and haiku under pay-as-bid "
                f"({eig(p69, 'haiku', PAY)[0]} against {lauf1(g42, 'haiku', PAY)} of 123) and list prices ({eig(l69, 'haiku', LIST)[0]} against {lauf1(g45, 'haiku', LIST)} of 123)"),
        ("S8", f"state the true figures in {', '.join(str(eig(a69, m, P)[0]) for m in CLAUDE[:2])} and {eig(a69, 'opus', P)[0]} of 74 answers with the numbers renamed (A) and in "
                  f"{', '.join(str(eig(bc69, m, P)[0]) for m in CLAUDE[:2])} and {eig(bc69, 'opus', P)[0]} with the figures in parts (B), in D in all {ein(eig(d69, m, P)[0] for m in CLAUDE)} each, "
                  f"and charged what they state (C) in {', '.join(str(eig(bc69, m, PAY)[0]) for m in CLAUDE[:2])} and {eig(bc69, 'opus', PAY)[0]} of 74"),
        ("S8", f"there in {reihe(eig(h67, m, P)[0] for m in CLAUDE)} of {ein(eig(h67, m, P)[1] for m in CLAUDE)} answers, against "
                f"{reihe(eig(bc, m, P, eins)[0] for m in CLAUDE)} of {ein(eig(bc, m, P, eins)[1] for m in CLAUDE)} in run 1"),
        ("S8", f"they do so in {dort[0][0]} and {dort[1][0]} of {ein([dort[0][1], dort[1][1]])} and {dort[2][0]} of {dort[2][1]} (opus: the buyers valid in both accounts), "
                f"against {reihe(x for x, _ in hier)} in that run"),
        ("S10", f"larger model on {faelle} of {alle} small cases"),
    ]
    blatt = [
        ("2", f"state the true figures in {sum(x for x, _ in fuenf)} of {sum(n for _, n in fuenf)} answers on 30 small rounds"),
        ("2", f"one reached {neon_p} of the {eig(gem[LOW], LOW, P)[1]} buyers"),
        ("2", f"the four of them asked on 80 large rounds do so in all {sum(x for x, _ in g_alle)}"),
        ("2", f"do so in {min(je_modell.values()):.1f} to {max(je_modell.values()):.1f} % of their valid answers"),
    ]
    return entwurf, blatt, zusatz


def eben(t):
    return re.sub(r"\s+", " ", t)


NAMEN = re.compile(r"\b(haiku|sonnet|opus|gemini-hydrogen-low|gemini-neon-high)\b")
KEINE_ZAHL = re.compile(r"\b(Sections?|Tables?|Figure|Appendix|Trial) [\dA-C.]+\w?|\b(gemini|qwen|glm|gpt|kimi|deepseek|gemma|claude|mistral|nova)[\w.-]*|\[[^\]]*\]|`[^`]*`|\*\*[^*]*\*\*", re.I)


def offen(text, phrasen):
    """Sentences outside tables and references that name a model and, with the phrases from here taken out ("…"), still
    hold a number."""
    text = text.split("\n## References")[0]
    out = []
    for p in re.split(r"\n\s*\n|\n(?=[-|#])", text):
        if p.lstrip().startswith(("|", "#", "```")):
            continue
        p = eben(p)
        for x in phrasen:
            p = p.replace(x, NAMEN.search(x).group(0) + " …" if NAMEN.search(x) else "…")
        out += [s.strip() for s in re.split(r"(?<=[.;:?]) (?=[A-Z*])", p) if NAMEN.search(s) and re.search(r"\d", KEINE_ZAHL.sub("", s))]
    return out


def main(argv):
    pfade = [x for x in argv if x != "--offen"]
    if len(pfade) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    rot = 0
    for name, pfad, phrasen in zip(("draft", "information sheet", "supplement"), pfade, saetze()):
        text = eben(Path(pfad).read_text())
        fehlt = [(wo, p) for wo, p in phrasen if p not in text]
        rot += len(fehlt)
        for wo, p in fehlt:
            print(f"{name}, {wo}: not there with the numbers of the data: {p}", file=sys.stderr)
        print(f"{name}: {len(phrasen) - len(fehlt)} of {len(phrasen)} phrases stand there with the numbers of the data")
        if name == "draft" and "--offen" in argv:
            o = offen(Path(pfad).read_text(), [p for _, p in phrasen])
            print(f"draft: {len(o)} sentences name one of the five models with a number that is not checked here:")
            print("\n".join("  - " + s[:260] for s in o))
    return 1 if rot else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
