from datetime import datetime, timezone

import pytest
from apps.live_control_server.services.character_evidence import (
    VisualReview,
    ReviewedRegion,
    Region,
    extract_evidence,
)
from apps.live_control_server.services.character_review import History, Original, accept
from apps.live_control_server.services.character_structure import interpret
from apps.live_control_server.services.character_weapons import occurrences, project
from tests.test_character_evidence import sheet, widget


def test_occurrences():
    line = "Senses   Practice blade   +5   1d8+2 Fire    Example"
    rows = occurrences(line + "\n" + line)
    assert [r["line"] for r in rows] == [1, 2]
    assert rows[1]["label"] == "Practice blade"
    with pytest.raises(ValueError):
        occurrences("Practice blade   +5   1d8+2")


def test_bound():
    pdf, source = sheet([widget("field", "value")])
    page = """Hero 5   Player
STRENGTH
  14  Other
DEXTERITY
  12  Other
  +3  PROFICIENCY BONUS
=== WEAPONS ===
Simple Weapons, Other
=== TOOLS ===
Practice blade   +5   1d8+2 Fire    Example
| Practice blade (Trait) •"""
    review = VisualReview(
        source=source,
        regions=(
            ReviewedRegion(
                page=1,
                path=("Layout",),
                text=page,
                locator=Region(rectangle=(0.0, 0.0, 1.0, 1.0)),
            ),
        ),
    )
    original = Original.from_draft(
        interpret(extract_evidence(pdf, source, review=review))
    )
    h = History(original=original)
    with pytest.raises(ValueError):
        project(h, source, "draft")
    h, r = accept(
        h,
        author="owner",
        when=datetime.now(timezone.utc),
        base=original.base,
        expected=None,
        changes=(),
    )
    p = project(h, source, r.interpretation.version)
    assert p["training"][0]["property"] == "Trait" and p["scores"]["Strength"] == 14
    with pytest.raises(ValueError):
        project(h, source, "stale")
