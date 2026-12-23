#!/usr/bin/env python3
"""Sections 6.4 and 6.1 of the article: the distance between Qwen4-35B-A3B run locally and the nearest of the eight under
the pivot rule, in own orders of the valid answers, on the small rounds (Tables 9 and 7) and on the large rounds (Table 2),
beside the interval of gemma3-27b in two ways (vergleich_gemma.py: 4.50 to 22.07 points on the small rounds).

    python3 agents/abstand_qwen4.py

The shares come from tabellen_artikel.py (the same files as Tables 2, 7 and 9); "nearest" is the one of the eight with the
highest share. Second way (asserted): the small-round distance is the 26.66 points of the draft (195 of 221 against
deepseek-v3.2, 133 of 216).
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tabellen_artikel as ta  # noqa: E402


def zaehlung(d, m):
    ok = [r for r in d["rows"] if r["bidder"] == m and r["rule"] == "pivot" and "invalid" not in r]
    return sum(r["honest"] for r in ok), len(ok)


def abstand(name, q, acht):
    qh, qn = q
    best = max(acht, key=lambda m: acht[m][0] / acht[m][1])
    bh, bn = acht[best]
    d = 100 * qh / qn - 100 * bh / bn
    print(f"{name}: Qwen4-35B-A3B {qh} of {qn} ({100 * qh / qn:.2f} %), nearest of the eight {best} {bh} of {bn} "
          f"({100 * bh / bn:.2f} %), distance {d:.2f} points")
    return d


def main():
    k62 = ta.lies("round62/serie-small.json.gz")
    klein = abstand("small rounds", zaehlung(ta.lies("round62/llama/qwen4-35b-melden.json.gz"), "qwen4-35b"),
                    {m: zaehlung(k62, m) for m in ta.ACHT})
    assert f"{klein:.2f}" == "26.66", ("second way: the draft", klein)
    acht_gross = {m: zaehlung(ta.lies(f"round62/large/{m}-v42.json.gz"), m) for m in ta.ACHT}
    abstand("large rounds, Harrysole", zaehlung(ta.lies("round62/llama/qwen4-gross/qwen4-35b-melden.json.gz"), "qwen4-35b"), acht_gross)
    gross = abstand("large rounds, EC2", zaehlung(ta.lies("round62/llama/qwen4-gross/qwen4-35b-ec2-v42.json.gz"), "qwen4-35b"), acht_gross)
    print(f"gemma3-27b in two ways (small rounds): 13.51 points, 95 % interval 4.50 to 22.07; "
          f"the large-round distance {'lies inside' if 4.50 <= gross <= 22.07 else 'lies outside'} it")
    return 0


if __name__ == "__main__":
    sys.exit(main())
