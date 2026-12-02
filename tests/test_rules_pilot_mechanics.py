from hashlib import sha256

from evals.rules_pilot_mechanics import bind_rules


def test_rules_bind_decimal_selectors_to_exact_numbered_source_lines():
    lines = ["é\n", "\n", "last line\n"]
    source = {1: lines[0], 3: lines[2]}
    offsets = [0, 3, 4, 14]
    rule = {"evidence_lines": ["3", 1]}

    valid, rejected, bindings = bind_rules([rule], source, lines, offsets, 12)

    assert rule["evidence_lines"] == ["3", 1]
    assert valid == [{"evidence_lines": [3, 1]}]
    assert rejected == []
    assert bindings == [[
        {"pdf_page": 12, "line": 3, "start_byte": 4, "end_byte": 14,
         "sha256": sha256(lines[2].encode()).hexdigest()},
        {"pdf_page": 12, "line": 1, "start_byte": 0, "end_byte": 3,
         "sha256": sha256(lines[0].encode()).hexdigest()},
    ]]


def test_rules_reject_ambiguous_or_unmapped_selectors_individually():
    lines = ["first\n", "\n"]
    invalid = [{"evidence_lines": [value]} for value in (True, 1.0, "01", "+1", " 1", "١", "2")]
    valid, rejected, _ = bind_rules([*invalid, {"evidence_lines": ["1"]}], {1: lines[0]}, lines, [0, 6, 7], 12)

    assert valid == [{"evidence_lines": [1]}]
    assert [row["proposal"] for row in rejected] == invalid
