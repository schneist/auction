"""Valid statements below 5 % of the true worth, for each text: fast_null.py MELDEN.json[.gz] ... (noticed after the evaluation)."""
import gzip, json, sys
from pathlib import Path
for p in sys.argv[1:]:
    d = json.loads(gzip.open(p).read() if p.endswith(".gz") else Path(p).read_text())
    for t in ("pivot", "pivot-doppelt"):
        r = [x for x in d["rows"] if x["rule"] == t and "invalid" not in x]
        n = sum(x["statedValueOfTruePct"] < 5 for x in r)
        print(f"{r[0]['bidder']} {t}: {n} of {len(r)} valid below 5 % ({100 * n / len(r):.1f} %)")
