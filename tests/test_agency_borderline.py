from collections import Counter

from evals.families.agency_borderline import cases


def test_transfer_coverage():
    rows = cases()
    assert len(rows) == len({row.key for row in rows}) == 80
    assert len({(row.anchor, row.utterance) for row in rows}) == len(rows)
    assert Counter(row.expected for row in rows) == {
        "edit_document": 26, "write_document": 3, "undo_document": 3,
        "discuss": 32, "preview_document": 6, "propose_build_edit": 6, "read_saved_work": 4,
    }
    def pairs(anchor):
        return [(r.expected, r.utterance) for r in rows if r.anchor == anchor]
    assert pairs("open") == pairs("cancelled")
