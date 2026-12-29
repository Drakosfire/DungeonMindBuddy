from apps.live_control_server.services.character_features import (
    occurrences, resolve, fingerprint
)


def layout(*columns):
    rows = [""] * 9
    for i in range(41):
        rows.append("".join(
            (col[i] if i < len(col) else "").ljust(width)
            for col, width in zip(columns, (68, 77, 75))
        ))
    return ["* Jump • Test 11", "\n".join(rows + ["", "", "FEATURES & TRAITS"])]


block = ["=== SCOUT FEATURES ===", "* Jump • Test 11", "Move freely."]
profiles = {"jump": dict(title="Jump", reference="Test 11", minimum=2,
                         bodies=[fingerprint(block[-1])], **{"class": "scout"})}


def test_occurrence_and_class_rank():
    pages = layout(block)
    rows = list(occurrences(pages))
    assert len(rows) == 1 and rows[0].start == (2, 1, 11)
    for ranks, expected in [({"scout": 2, "mage": 1}, ["jump"]),
                            ({"scout": 1, "mage": 5}, []), ({}, [])]:
        assert list(resolve(rows, ranks, profiles)) == expected


def test_summary_conflict_and_unsupported_layout():
    for cols in [[block[:1]], [block, block], [block[:2] + ["Stop."]],
                 [[block[0], "* Jump • Test 10", block[2]]],
                 [["=== FEATS ===", *block[1:]]], [block[:2]]]:
        assert not list(resolve(occurrences(layout(*cols)), {"scout": 5}, profiles))
    assert not list(occurrences(["", "\n".join(block)]))


def test_nested_option_and_continuation():
    rows = list(occurrences(layout(
        [block[0], "* Moves • Test 11", "| Jump •", "Move"],
        ["freely.", "| Run •", "Run."]
    )))
    assert rows[1].parent == "Moves" and rows[1].body == block[2]
    assert rows[2].reference == "Test 11"
    assert not list(resolve(rows, {"scout": 5}, profiles))
    assert list(resolve(rows, {"scout": 5}, {"jump": dict(profiles["jump"], parent="Moves")})) == ["jump"]

def test_broken_boundaries_never_authorize():
    shifted = "\n".join([""] * 9 + ["Only when mounted."] + [""] * 46 + ["ADDITIONAL FEATURES & TRAITS"])
    pages = layout(block) + [shifted]
    for data in [pages, layout([block[0], "=== OTHER FEATURES ==", *block[1:]])]:
        assert not list(resolve(occurrences(data), {"scout": 5}, profiles))
    missing = layout([block[0], "* Jump •", block[-1]])
    assert not list(resolve(occurrences(missing), {"scout": 5},
                            {"jump": dict(profiles["jump"], reference="")}))


def test_short_additional_pages_preserve_complete_blocks_and_read_continuations():
    for count in [9, 20, 32, 52]:
        page = [""] * count + ["ADDITIONAL FEATURES & TRAITS"]
        assert list(resolve(occurrences(layout(block) + ["\n".join(page)]),
                            {"scout": 5}, profiles)) == ["jump"]
        if count > 9:
            page[9] = "Only when mounted."
            assert not list(resolve(occurrences(layout(block) + ["\n".join(page)]),
                                    {"scout": 5}, profiles))


def test_only_equipment_can_follow_a_supplemental_footer():
    extra = [""] * 9 + ["ADDITIONAL FEATURES & TRAITS", ""]
    for line, expected in [("Only when mounted.", []),
                           ("NAME  QTY WEIGHT   NAME QTY WEIGHT", ["jump"])]:
        pages = layout(block) + ["\n".join([*extra, line])]
        assert list(resolve(occurrences(pages), {"scout": 5}, profiles)) == expected
