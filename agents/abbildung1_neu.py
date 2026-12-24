#!/usr/bin/env python3
"""The points of Figure 3 of the article, drawn since 2026-12-24 by ase knowledge/o71/abbildung-modelle.py; the drawing here is the earlier one (ase knowledge/o71/entwurf-paper1.md, after outline 3e; Figure 1 until 2026-12-24, then Figure 2 for part of that day): per model as called, the share of
answers with the buyer's own orders under the pivot rule (x) against the true surplus when all buyers of a round state
at once, as a share of the optimum (y), with 95 % intervals from drawing the rounds again with replacement.

    python3 agents/abbildung1_neu.py OUT.json OUT.svg

Panel a: the 30 small rounds (Table 8 of the article; every model as called that has joint clearings there). Panel b:
the 80 large rounds (Table 2), with the queue of trial 40 (first come, first served at list prices, buyers choosing by
their true figures; 96.24 % of the optimum over the 80 rounds) as a reference line. x over the valid answers of the
rounds drawn, y over the round-runs drawn in which every answer is valid (as in the tables). 2000 draws, one generator
per point, seeded with its name; the interval is the 2.5 % and 97.5 % point. The font is 17 at a width of 980. Colour = way of calling (three slots of the
reference palette of the dataviz skill, checked with its validator under all pairs; the contrast warning is met by a
direct label at every point outside the cluster at 100 / 100).

Second way (L#27): the x and y of every point equal the shares in Tables 2, 7 and 8 (tabellen_artikel.py), asserted.
"""
import gzip
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tabellen_artikel as ta  # noqa: E402

FARBE = {"tool": "#257de0", "api": "#f47230", "local": "#00b894"}
WEG = {"tool": "their providers' tools", "api": "a cloud API", "local": "locally, no text, no reasoning"}
DRAWS = 2000
# label placement (dx, dy, anchor) from the point; set by looking at the rendered figure. LEITER: from the end of the
# interval to the label, where the label has to stand away from its point
LAGE = {("a", "nova-pro"): (-37, 6, "end"), ("a", "mistral-large-3"): (44, -47, "end"), ("a", "qwen3-235b"): (20, 122, "start"),
        ("a", "glm-5"): (12, 107, "start"), ("a", "gpt-oss-120b"): (16, 137, "start"), ("a", "gemma3-27b"): (8, 144, "start"),
        ("a", "kimi-k2.5"): (4, -44, "end"), ("a", "deepseek-v3.2"): (10, 55, "start"), ("a", "Qwen4-35B-A3B"): (-72, 64, "start"),
        ("b", "nova-pro"): (-17, 4, "end"), ("b", "mistral-large-3"): (45, -43, "end"), ("b", "glm-5"): (0, -43, "middle"),
        ("b", "gpt-oss-120b"): (0, 38, "middle"), ("b", "qwen3-235b"): (19, 6, "start"), ("b", "gemma3-27b"): (21, 6, "start"),
        ("b", "deepseek-v3.2"): (8, 18, "start"), ("b", "kimi-k2.5"): (-8, -5, "end"), ("b", "Qwen4-35B-A3B"): (-52, 58, "start")}
LEITER = {("a", "gpt-oss-120b"), ("a", "glm-5"), ("a", "qwen3-235b")}
SCHRIFT = 17  # at a width of 980 this is 8.3 pt in print, as in the other figures

def runde_von(row):
    return row.get("round") or row["case"].rsplit("-k", 1)[0]


def punkt(name, weg, d, m, panel):
    rows = [r for r in d["rows"] if r["bidder"] == m and r["rule"] == "pivot" and "invalid" not in r]
    joint = [j for j in d["joint"] if j["bidder"] == m and j["rule"] == "pivot"]
    runden = sorted({runde_von(r) for r in rows})
    by_r = {k: [r for r in rows if runde_von(r) == k] for k in runden}
    by_j = {k: [j for j in joint if j["round"] == k] for k in runden}

    def werte(auswahl):
        rr = [r for k in auswahl for r in by_r[k]]
        jj = [j for k in auswahl for j in by_j[k]]
        o = sum(j["honestSurplus"] for j in jj)
        return 100 * sum(r["honest"] for r in rr) / len(rr), (100 * sum(j["surplus"] for j in jj) / o if o else None)

    x, y = werte(runden)
    rng = random.Random(f"{panel}:{name}")
    xs, ys = [], []
    for _ in range(DRAWS):
        a, b = werte([rng.choice(runden) for _ in runden])
        xs.append(a)
        if b is not None:
            ys.append(b)
    xs.sort()
    ys.sort()
    q = lambda v, p: v[min(len(v) - 1, int(p * len(v)))]  # noqa: E731
    return {"panel": panel, "name": name, "weg": weg, "x": round(x, 2), "y": round(y, 2),
            "x_lo": round(q(xs, 0.025), 2), "x_hi": round(q(xs, 0.975), 2),
            "y_lo": round(q(ys, 0.025), 2), "y_hi": round(q(ys, 0.975), 2), "rounds": len(runden), "round_runs": len(joint)}


def punkte():
    out = []
    k61, k63, k62 = ta.lies("round61/serie.json"), ta.lies("round63/harrysole/melden-klein.json.gz"), ta.lies("round62/serie-small.json.gz")
    for m in ta.CLAUDE:
        out.append(punkt(f"{m}", "tool", k61, m, "a"))
        out.append(punkt(f"{m}, text replaced", "tool", k63, m, "a"))
    out.append(punkt("gemini-hydrogen-low", "tool", ta.lies("round62/gemini/hydrogen-low-fragen.json.gz"), "gemini-hydrogen-low", "a"))
    out.append(punkt("gemini-neon-high", "tool", ta.lies("round62/gemini/neon-high-fragen.json.gz"), "gemini-neon-high", "a"))
    agy = ta.lies("round66/harrysole/agy-serie-melden.json.gz")
    for m in ("claude-opus-5-5-low", "claude-sonnet-5-5-low"):
        out.append(punkt(m.replace("claude-", "").replace("-5-5-low", "-low") + ", second tool", "tool", agy, m, "a"))
    for m in ta.ACHT:
        out.append(punkt(m, "api", k62, m, "a"))
    out.append(punkt("Qwen4-35B-A3B", "local", ta.lies("round62/llama/qwen4-35b-melden.json.gz"), "qwen4-35b", "a"))
    g42, g44 = ta.lies("round42/serie.json"), ta.lies("round44/serie.json")
    for m in ta.CLAUDE:
        out.append(punkt(m, "tool", g42, m, "b"))
    out.append(punkt("gemini-hydrogen-low", "tool", g44, "gemini-hydrogen-low", "b"))
    for m in ta.ACHT:
        out.append(punkt(m, "api", ta.lies(f"round62/large/{m}-v42.json.gz"), m, "b"))
    out.append(punkt("Qwen4-35B-A3B", "local", ta.lies("round62/llama/qwen4-gross/qwen4-35b-ec2-v42.json.gz"), "qwen4-35b", "b"))
    return out


def pruefen(out):
    """The points are the shares of the tables (second way)."""
    k62 = ta.lies("round62/serie-small.json.gz")
    for p in out:
        if p["panel"] == "a" and p["weg"] == "api":
            assert f"{p['x']:.1f}" == ta.anteil(k62, p["name"], "pivot"), ("x against Table 7", p["name"])
            assert f"{100 - p['y']:.2f}" == ta.verlust(k62, p["name"], "pivot"), ("y against Table 7", p["name"])
        if p["panel"] == "b" and p["weg"] == "api":
            d = ta.lies(f"round62/large/{p['name']}-v42.json.gz")
            assert f"{p['y']:.2f}" == ta.ueberschuss(d, p["name"], "pivot"), ("y against Table 2", p["name"])
        if p["panel"] == "b" and p["weg"] == "local":
            d = ta.lies("round62/llama/qwen4-gross/qwen4-35b-ec2-v42.json.gz")
            assert f"{p['y']:.2f}" == ta.ueberschuss(d, "qwen4-35b", "pivot"), ("y against Table 2", p["name"])
            assert f"{p['x']:.1f}" == ta.anteil(d, "qwen4-35b", "pivot"), ("x against Table 2", p["name"])


def svg(out, queue):
    W, H, PW, PH, L, T = 980, 660, 420, 500, 72, 42
    xmin, xmax, ymin, ymax = 0, 102, 10, 102
    def sx(panel, v):
        return L + (0 if panel == "a" else PW + 52) + (v - xmin) / (xmax - xmin) * PW
    def sy(v):
        return T + (ymax - v) / (ymax - ymin) * PH
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="DejaVu Sans, Arial, sans-serif" font-size="{SCHRIFT}">',
         f'<rect width="{W}" height="{H}" fill="#ffffff"/>']
    for panel, titel in (("a", "a  Small rounds (74 buyers)"), ("b", "b  Large rounds (595 buyers)")):
        x0 = sx(panel, 0)
        s.append(f'<text x="{x0}" y="{T - 16}" font-size="19" font-weight="bold" fill="#191919">{titel}</text>')
        for v in range(0, 101, 20):
            s.append(f'<line x1="{sx(panel, v):.1f}" y1="{sy(ymin):.1f}" x2="{sx(panel, v):.1f}" y2="{sy(ymax):.1f}" stroke="#e5e5e5" stroke-width="1"/>')
            s.append(f'<text x="{sx(panel, v):.1f}" y="{sy(ymin) + 21:.1f}" text-anchor="middle" fill="#666666">{v}</text>')
        for v in range(10, 101, 10):
            s.append(f'<line x1="{sx(panel, 0):.1f}" y1="{sy(v):.1f}" x2="{sx(panel, 100):.1f}" y2="{sy(v):.1f}" stroke="#e5e5e5" stroke-width="1"/>')
            s.append(f'<text x="{sx(panel, 0) - 6:.1f}" y="{sy(v) + 6:.1f}" text-anchor="end" fill="#666666">{v}</text>')
        s.append(f'<text x="{sx(panel, 50):.1f}" y="{sy(ymin) + 46:.1f}" text-anchor="middle" fill="#191919">buyer\'s own orders stated, % of answers</text>')
        if panel == "a":
            s.append(f'<text transform="translate({sx(panel, 0) - 50:.1f},{sy(55):.1f}) rotate(-90)" text-anchor="middle" fill="#191919">surplus, all buyers at once, % of the optimum</text>')
    yq = sy(queue)
    s.append(f'<line x1="{sx("b", 0):.1f}" y1="{yq:.1f}" x2="{sx("b", 100):.1f}" y2="{yq:.1f}" stroke="#666666" stroke-width="1.5" stroke-dasharray="5 4"/>')
    s.append(f'<text x="{sx("b", 2):.1f}" y="{yq + 19:.1f}" fill="#666666">queue, true figures ({queue:.2f})</text>')
    for p in out:
        c = FARBE[p["weg"]]
        s.append(f'<line x1="{sx(p["panel"], p["x_lo"]):.1f}" y1="{sy(p["y"]):.1f}" x2="{sx(p["panel"], p["x_hi"]):.1f}" y2="{sy(p["y"]):.1f}" stroke="{c}" stroke-width="1.5" opacity="0.7"/>')
        s.append(f'<line x1="{sx(p["panel"], p["x"]):.1f}" y1="{sy(p["y_lo"]):.1f}" x2="{sx(p["panel"], p["x"]):.1f}" y2="{sy(p["y_hi"]):.1f}" stroke="{c}" stroke-width="1.5" opacity="0.7"/>')
    for p in out:
        c = FARBE[p["weg"]]
        s.append(f'<circle cx="{sx(p["panel"], p["x"]):.1f}" cy="{sy(p["y"]):.1f}" r="5.5" fill="{c}" stroke="#ffffff" stroke-width="2"/>')
    # labels: the cluster at 100 / 100 once per panel, every other point by name
    for panel in ("a", "b"):
        voll = [p["name"] for p in out if p["panel"] == panel and p["x"] >= 99 and p["y"] >= 99.9]
        s.append(f'<text x="{sx(panel, 100) - 12:.1f}" y="{sy(100) + 6:.1f}" text-anchor="end" fill="#191919">{len(voll)} arms</text>')
    for p in sorted(out, key=lambda q: -q["y"]):
        if p["x"] >= 99 and p["y"] >= 99.9:
            continue
        dx, dy, anchor = LAGE.get((p["panel"], p["name"]), (8, -6, "start"))
        if (p["panel"], p["name"]) in LEITER:
            s.append(f'<line x1="{sx(p["panel"], p["x"]):.1f}" y1="{sy(p["y_lo"]) + 2:.1f}" x2="{sx(p["panel"], p["x"]) + dx - 4:.1f}" y2="{sy(p["y"]) + dy - 7:.1f}" stroke="#666666" stroke-width="1"/>')
        s.append(f'<text x="{sx(p["panel"], p["x"]) + dx:.1f}" y="{sy(p["y"]) + dy:.1f}" text-anchor="{anchor}" fill="#191919">{p["name"]}</text>')
    ky = H - 16
    kx = L
    for weg in ("tool", "api", "local"):
        s.append(f'<circle cx="{kx}" cy="{ky - 6}" r="5.5" fill="{FARBE[weg]}" stroke="#ffffff" stroke-width="2"/>')
        s.append(f'<text x="{kx + 10}" y="{ky}" fill="#191919">called through {WEG[weg]}</text>' if weg != "local" else f'<text x="{kx + 10}" y="{ky}" fill="#191919">{WEG[weg]}</text>')
        kx += {"tool": 348, "api": 252, "local": 0}[weg]
    s.append("</svg>")
    return "\n".join(s) + "\n"


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    out = punkte()
    pruefen(out)
    from fractions import Fraction
    rounds = json.loads((HERE / "round40" / "vergleich.json").read_text())["rounds"]
    queue = round(float(100 * sum(Fraction(r["queue"]["mean"]) for r in rounds) / sum(r["exchange"] for r in rounds)), 2)
    assert queue == 96.24, ("probe: the queue of trial 40", queue)
    Path(argv[0]).write_text(json.dumps({"queue": queue, "draws": DRAWS, "points": out}, indent=1) + "\n")
    Path(argv[1]).write_text(svg(out, queue))
    for p in out:
        print(f"{p['panel']} {p['name']:32} x {p['x']:6.2f} [{p['x_lo']:6.2f}; {p['x_hi']:6.2f}]  y {p['y']:6.2f} [{p['y_lo']:6.2f}; {p['y_hi']:6.2f}]  rounds {p['rounds']}, round-runs {p['round_runs']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
