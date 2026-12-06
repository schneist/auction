"""Sammelt aus OUT/<name>/run-<i> je Lauf check.txt, seconds.txt, exit.txt und usage.json (Tokens, Zuege,
Konversation, verweigerte Aktionen aus der JSON-Ausgabe von agy, ohne Antworttext) nach ZIEL/<name>/run-<i>,
und schreibt ZIEL/<datei>.json mit der Zusammenfassung je Name. Aufruf: sammle.py OUT ZIEL DATEI"""
import json, shutil, statistics, sys
from pathlib import Path

out, ziel, datei = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
summary = {}
for name_dir in sorted(p for p in out.iterdir() if p.is_dir()):
    runs = []
    for run in sorted(name_dir.glob("run-*"), key=lambda p: int(p.name.split("-")[1])):
        dst = ziel / name_dir.name / run.name
        dst.mkdir(parents=True, exist_ok=True)
        for f in ("check.txt", "seconds.txt", "exit.txt"):
            shutil.copyfile(run / f, dst / f)
        try:
            d = json.loads((run / "stdout.txt").read_text(encoding="utf-8"))
            u = {k: d.get(k) for k in ("conversation_id", "status", "duration_seconds", "num_turns", "usage", "denied_actions")}
        except (ValueError, OSError):
            u = {"error": "stdout.txt is not the JSON of agy"}
        (dst / "usage.json").write_text(json.dumps(u, indent=1) + "\n", encoding="utf-8")
        ok = (run / "check.txt").read_text(encoding="utf-8").strip() == "OK"
        runs.append({"run": run.name, "accepted": ok, "seconds": float((run / "seconds.txt").read_text().strip()),
                     "exit": int((run / "exit.txt").read_text().strip()),
                     "totalTokens": (u.get("usage") or {}).get("total_tokens")})
    secs = [r["seconds"] for r in runs]
    toks = [r["totalTokens"] for r in runs if r["totalTokens"] is not None]
    summary[name_dir.name] = {"runs": len(runs), "accepted": sum(r["accepted"] for r in runs),
                              "seconds": {"mean": round(statistics.mean(secs), 1), "min": min(secs), "max": max(secs)},
                              "totalTokens": {"mean": round(statistics.mean(toks)), "min": min(toks), "max": max(toks)} if toks else None,
                              "each": runs}
(ziel / f"{datei}.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
for k, v in summary.items():
    print(k, f"{v['accepted']}/{v['runs']}", v["seconds"], v["totalTokens"])
