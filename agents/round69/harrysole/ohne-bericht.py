"""Bericht und Ablage der Serie ohne Systemtext (CLAUDE_O71_20261222.md, Schritte 6 und 7).
    python3 ohne-bericht.py OUT AUCTION            Bericht: je Art, Teil und Modell Soll, Ergebnisse, Fehler, Kosten; vollstaendig.py
    python3 ohne-bericht.py OUT AUCTION --archiv Z  zusätzlich Prüfung auf Schlüssel/Adressen/Namen und Archiv Z (tar.gz)
Exit 0: Bericht (und Archiv) geschrieben; 1: Fund bei der Prüfung oder Archiv gescheitert; 2: falscher Aufruf."""
import json, re, statistics, subprocess, sys, tarfile
from pathlib import Path
if len(sys.argv) not in (3, 5) or (len(sys.argv) == 5 and sys.argv[3] != "--archiv"):
    sys.exit(__doc__)
O, A = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve() / "agents"
TEILE = ["kontrollen", "gross", "vertraege-A", "vertraege-BC", "vertraege-D"]
MODELLE = ["haiku", "sonnet", "opus"]
summe = {}
for art in ("probe", "serie"):
    if not (O / art).is_dir():
        continue
    print(f"== {art}")
    print("teil modell soll ergebnisse unlesbar is_error fehler.json usd median_s")
    for teil in TEILE:
        s = O / art / teil
        if not s.is_dir():
            print(f"{teil} nicht begonnen"); continue
        cases = json.loads((O / "fragen" / teil / "cases.json").read_text())["cases"]
        regeln = {c["rule"] for c in cases}
        n = 3 if (art == "serie" and teil == "kontrollen") else 1
        soll = len(regeln) if art == "probe" else len(cases) * n
        for m in MODELLE:
            rs = list((s / m).glob("*/run-*/result.json")) if (s / m).is_dir() else []
            fe = list((s / m).glob("*/run-*/fehler.json")) if (s / m).is_dir() else []
            usd, err, dur, leer = 0.0, 0, [], 0
            for r in rs:
                try: d = json.loads(r.read_text())
                except json.JSONDecodeError: leer += 1; continue
                usd += d.get("total_cost_usd") or 0
                err += bool(d.get("is_error"))
                if d.get("duration_ms"): dur.append(d["duration_ms"] / 1000)
            med = f"{statistics.median(dur):.1f}" if dur else "-"
            print(f"{teil} {m} {soll} {len(rs)} {leer} {err} {len(fe)} {usd:.4f} {med}")
            summe[(art, teil)] = summe.get((art, teil), 0) + usd
            for f in fe:
                neben = "neben result.json (neu gefragt)" if (f.parent / "result.json").exists() else "ohne result.json"
                print(f"   fehler.json {neben}: {f.relative_to(O)}")
        print(f"{teil} alle usd {summe[(art, teil)]:.4f}")
        if art == "serie":
            p = subprocess.run([sys.executable, str(A / "vollstaendig.py"), str(O / "fragen" / teil), str(s), str(n), *MODELLE],
                               capture_output=True, text=True)
            letzte = (p.stdout + p.stderr).strip().splitlines()
            print(f"{teil} vollstaendig.py Exit {p.returncode}: {letzte[-1] if letzte else ''}")
    print(f"{art} zusammen usd {sum(v for (a, _), v in summe.items() if a == art):.4f}")
print("== Läufe (.dauer / .schlaf / .fertig)")
for d in sorted(O.glob("*.dauer")):
    name = d.stem
    lese = lambda e: (O / f"{name}.{e}").read_text().strip() if (O / f"{name}.{e}").exists() else "-"
    print(f"{name} dauer {lese('dauer')} s, schlaf {lese('schlaf')}, exit {lese('fertig')}")
print("== Verbrauch")
for v in sorted(O.glob("verbrauch-*.txt")):
    print(f"{v.name}:"); print(v.read_text().rstrip())
if len(sys.argv) == 5:
    import getpass
    muster = re.compile(r"sk-ant-[A-Za-z0-9]|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]{2,}|/home/[a-z]|" + re.escape(getpass.getuser()), re.I)
    dateien = [p for art in ("probe", "serie") for p in (O / art).rglob("*") if p.is_file()] + sorted(O.glob("verbrauch-*.txt")) + sorted(p for e in ("dauer", "schlaf", "fertig") for p in O.glob(f"o71-ohne-*.{e}"))
    funde = [p for p in dateien if muster.search(p.read_text(errors="replace"))]
    if funde:
        print("Prüfung: Fund in", *[str(p.relative_to(O)) for p in funde[:10]], sep="\n  "); sys.exit(1)
    ziel = Path(sys.argv[4])
    with tarfile.open(ziel, "w:gz") as t:
        for p in dateien:
            ti = t.gettarinfo(str(p), arcname=str(p.relative_to(O)))
            ti.uid = ti.gid = 0; ti.uname = ti.gname = ""
            with open(p, "rb") as fh: t.addfile(ti, fh)
    print(f"Prüfung: {len(dateien)} Dateien ohne Fund; Archiv {ziel} mit {len(dateien)} Dateien, "
          f"{sum(1 for p in dateien if p.name == 'result.json')} result.json")
