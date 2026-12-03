#!/usr/bin/env python3
"""Put the public results page together:  python3 site/build.py OUT

OUT gets site/index.html and results.js, common.js and style.css from the GUI (one copy of the
helpers for all pages) and results/ with everything under public/: index.json and
<auction>/public.json, written by the auctioneer GUI's "Publish". Every public.json is checked
for its format and must name the auction it lies under; nothing else is copied.
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main(out: Path) -> int:
    if out.exists():
        shutil.rmtree(out)
    (out / "results").mkdir(parents=True)
    for f in ("index.html", "results.js"):
        shutil.copy(ROOT / "site" / f, out / f)
    for f in ("common.js", "style.css"):
        shutil.copy(ROOT / "gui" / "static" / f, out / f)
    entries = []
    pub = ROOT / "public"
    for d in sorted(pub.iterdir()) if pub.is_dir() else []:
        f = d / "public.json"
        if not f.is_file():
            continue
        doc = json.loads(f.read_text(encoding="utf-8"))
        if doc.get("format") != 1 or doc.get("announcement", {}).get("id") != d.name:
            print(f"build: {f} is not a public.json of auction {d.name!r}", file=sys.stderr)
            return 1
        (out / "results" / d.name).mkdir()
        shutil.copy(f, out / "results" / d.name / "public.json")
        entries.append({"id": d.name, "title": doc["announcement"]["title"], "round": doc["round"]})
    (out / "results" / "index.json").write_text(json.dumps(entries, indent=1), encoding="utf-8")
    print(f"build: {len(entries)} results -> {out}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: python3 site/build.py OUT", file=sys.stderr)
        sys.exit(2)
    sys.exit(main(Path(sys.argv[1]).resolve()))
