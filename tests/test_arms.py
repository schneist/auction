"""ase L#143: an arm of a trial names what it is compared with and what changes; two changes at once need an arm that separates
them, or the reason why nothing does. ase L#145: a script that starts a series asks for the line on the tariff."""
import json
import sys
from pathlib import Path

import pytest

AGENTS = Path(__file__).resolve().parent.parent / "agents"
sys.path[:0] = [str(AGENTS.parent), str(AGENTS)]
import melden  # noqa: E402
import tarifzeile  # noqa: E402


def mangel(name, arme):
    """What is wrong with the entry of an arm, or None."""
    a = arme[name]
    if a["gegen"] and a["gegen"] not in arme or not a["aendert"]:
        return "no such comparison, or no change"
    if len(a["aendert"]) == 1 or a.get("nicht_getrennt", "").strip():
        return None
    t = arme.get(a.get("getrennt_durch"))
    if not t:
        return "two changes, and neither an arm that separates them nor a reason"
    if t["gegen"] != a["gegen"] or not set(t["aendert"]) < set(a["aendert"]):
        return "the arm named does not separate the changes"
    return None


def test_every_arm_says_what_it_changes():
    assert {k: m for k in melden.ARME if (m := mangel(k, melden.ARME))} == {}


def test_two_changes_without_a_separating_arm_are_found():
    without = {k: v for k, v in melden.ARME.items() if k != "hinweis=ohne"}          # trial 75 before its fourth arm
    assert mangel("hinweis=angewiesen", without) == "two changes, and neither an arm that separates them nor a reason"


def test_a_sentence_replaced_by_another_counts_as_two_changes():
    for name, (old, new) in melden.HINWEISE.items():
        replaced = bool(new.strip()) and old.strip() not in new
        assert len(melden.ARME[f"hinweis={name}"]["aendert"]) >= 1 + replaced, name


def test_every_spec_asks_arms_with_an_entry():
    seen = 0
    for f in sorted(AGENTS.glob("round*/*.json")):
        spec = json.loads(f.read_text())
        if isinstance(spec, dict) and "rules" in spec and "valueTenths" in spec and "rows" not in spec:
            melden.arme(spec)
            seen += 1
    assert seen >= 38


def test_an_arm_without_an_entry_is_refused():
    with pytest.raises(AssertionError, match="without its comparison"):
        melden.arme({"rules": ["pivot"], "hinweis": "neu"})


def test_a_series_asks_for_the_line_on_the_tariff():
    scripts = [p for p in [*AGENTS.glob("round*/*.py"), *AGENTS.glob("*.py")] if "ASE_PROBE" in (t := p.read_text()) and "import lauf73" not in t]
    assert len(scripts) >= 4
    assert [p.name for p in scripts if "tarifzeile.verlangt(" not in p.read_text()] == []


def test_the_line_names_the_cheaper_way_or_why_there_is_none(monkeypatch):
    assert tarifzeile.zeile("anbieter", 5.7).endswith("2.85 USD instead of 5.70")
    line = tarifzeile.zeile(tarifzeile.bedrock(["glm-5", "nova-pro"]), 9.5)
    assert "cheaper: no, because the batch interface costs the same" in line
    assert "llama4-maverick through the batch interface at 0.5" in tarifzeile.zeile("bedrock:default", 1, ["llama4-maverick"])
    assert all(("cheaper" in t) != ("because" in t) and t["source"] for t in tarifzeile.TARIFE.values())
    monkeypatch.delenv("ASE_TARIF", raising=False)
    assert line in tarifzeile.verlangt(line)
    monkeypatch.setenv("ASE_TARIF", line)
    assert tarifzeile.verlangt(line) is None
    assert tarifzeile.verlangt(tarifzeile.zeile("anbieter", 5.7))
