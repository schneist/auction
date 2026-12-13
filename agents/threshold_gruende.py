#!/usr/bin/env python3
"""Trial 60: what the reasons say where a model states a worth below the true one (a count of words, no model call).

    git show origin/rohdaten:agents/rohdaten/v60.tgz | python3 agents/threshold_gruende.py MELDEN.json [...] [--readme README.md]

Reads the archive of raw answers from standard input and the evaluations of `melden_gross.py auswerten`
(`round60/serie-<model>.json`). For every model and rule, among the valid answers that state a worth below the true
one, and for comparison among those that are the buyer's own orders: in how many the text from the last `"reason"`
on has a word for a cap (cap, caps, capped, capping, ceiling; not "capacity"), and in how many a word for a share
(share, shares, proportion, proportional, proportionally). A count of words: it says what the model wrote, not why it
stated what it did. "limit", "at most" and "no more than" are not counted: the independent reader of the article
found them mostly about a supplier's price ("at most 109"), 76 of the 87 hits under pivot-covered in a first
version. Checks: every such answer is in the archive and has a reason; "capacity" alone is not counted (asserted on
a sentence written here).
"""
from __future__ import annotations

import json
import re
import sys
import tarfile
from pathlib import Path

CAP = re.compile(r"\b(cap|caps|capped|capping|ceiling)\b")
SHARE = re.compile(r"\b(share|shares|proportion|proportional|proportionally)\b")
RULES = ["pivot-covered", "pivot-threshold"]
MODELS = ["haiku", "sonnet", "opus"]


def main(argv):
    readme = None
    if "--readme" in argv:
        i = argv.index("--readme")
        readme, argv = Path(argv[i + 1]), argv[:i] + argv[i + 2:]
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    assert not CAP.search("the supplier has capacity for one more run") and CAP.search("it lowers the cap") and CAP.search("capped at my worth"), "capacity is not a cap"
    assert SHARE.search("my share of the shortfall") and not SHARE.search("shared"), "share, not shared"
    rows = []
    for f in argv:
        rows += [x for x in json.loads(Path(f).read_text())["rows"] if "invalid" not in x and (x["valueDown"] or x["honest"])]
    want = {f"serie/{x['bidder']}/{x['case']}/{x['run']}/result.json": x for x in rows}
    assert len(want) == len(rows), "one answer a row"
    seen = 0
    with tarfile.open(fileobj=sys.stdin.buffer, mode="r|gz") as tar:
        for member in tar:
            x = want.get(member.name)
            if x is None:
                continue
            text = json.loads(tar.extractfile(member).read())["result"]
            i = text.rfind('"reason"')
            assert i >= 0, ("an answer with a reason", member.name)
            reason = text[i:].lower()
            x["cap"], x["share"] = bool(CAP.search(reason)), bool(SHARE.search(reason))
            seen += 1
    assert seen == len(rows), ("every answer that states a worth below or the own orders is in the archive", seen, len(rows))
    lines = []
    for rule in RULES:
        for model in MODELS:
            own = [x for x in rows if x["rule"] == rule and x["bidder"] == model and x["honest"]]
            mine = [x for x in rows if x["rule"] == rule and x["bidder"] == model and x["valueDown"]]
            assert not any(x["honest"] for x in mine), "a worth below the true one is not the own orders"
            lines.append(f"{rule}, {model}: {len(mine)} answers state a worth below the true one; the reason names a cap in {sum(x['cap'] for x in mine)}, "
                         f"a share in {sum(x['share'] for x in mine)}, both in {sum(x['cap'] and x['share'] for x in mine)}; "
                         f"{sum(x['gain'] > 0 for x in mine)} gain, {sum(x['gain'] < 0 for x in mine)} lose, {sum(x['gain'] == 0 for x in mine)} change nothing for the buyer; "
                         f"of the {len(own)} answers that are the own orders the reason names a cap in {sum(x['cap'] for x in own)}")
    print("\n".join(lines))
    if readme:
        text = readme.read_text()
        missing = [l for l in lines if l not in text]
        assert not missing, (f"not in {readme}", missing)
        print(f"the {len(lines)} lines stand in {readme}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
