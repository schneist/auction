#!/usr/bin/env python3
"""Dieselben Fragen auf einer EC2-Maschine und auf Harrysole: gleiches Programm (Build), gleiche Einstellungen, gleicher
Seed. Je Fall: Build beider Seiten, ob der Antworttext gleich ist, ob die genannten Aufträge gleich sind, Ausgabe-Tokens
und Sekunden je Aufruf auf beiden Seiten.

    python3 agents/ec2/vergleich_harrysole.py EC2_SERIE HARRYSOLE_SERIE BIDDER

EC2_SERIE, HARRYSOLE_SERIE: Ordner <BIDDER>/<fall>/run-<i>/result.json (llama_melden.py). Verglichen werden die Fälle
der EC2-Seite; jeder muss auf Harrysole da sein. Exit 0.
"""
import json
import re
import statistics
import sys
from pathlib import Path


def lies(p):
    return json.loads(p.read_text())


def auftraege(text):
    for m in reversed(list(re.finditer(r"\{", text))):
        try:
            d = json.JSONDecoder().raw_decode(text[m.start():])[0]
        except ValueError:
            continue
        if isinstance(d, dict) and isinstance(d.get("orders"), list):
            return d["orders"]
    return None


def main(argv):
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    ec2, har, b = Path(argv[0]), Path(argv[1]), argv[2]
    zeilen, gleich_text, gleich_auftr, se, sh = [], 0, 0, [], []
    for f in sorted((ec2 / b).glob("*/run-*/result.json")):
        rel = f.relative_to(ec2)
        h = har / rel
        assert h.exists(), f"auf Harrysole fehlt {rel}"
        a, c = lies(f), lies(h)
        t = a["result"] == c["result"]
        o = auftraege(a["result"]) == auftraege(c["result"]) and auftraege(a["result"]) is not None
        gleich_text += t
        gleich_auftr += o
        se.append(a["llama"]["seconds"])
        sh.append(c["llama"]["seconds"])
        zeilen.append(f"| {rel.parent.parent.name} | {a['llama']['build']} | {c['llama']['build']} | {'ja' if t else 'nein'} | "
                      f"{'ja' if o else 'nein'} | {a['usage']['output_tokens']} | {c['usage']['output_tokens']} | "
                      f"{a['llama']['seconds']:.1f} | {c['llama']['seconds']:.1f} |")
    n = len(zeilen)
    print("| Fall | Build EC2 | Build Harrysole | Text gleich | Aufträge gleich | Ausgabe-Tokens EC2 | Harrysole | Sekunden EC2 | Harrysole |")
    print("|---|---|---|---|---|---|---|---|---|")
    print("\n".join(zeilen))
    print(f"\n{n} Fälle: Text gleich {gleich_text} von {n}, Aufträge gleich {gleich_auftr} von {n}; Sekunden je Aufruf, "
          f"Median EC2 {statistics.median(se):.1f}, Harrysole {statistics.median(sh):.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
