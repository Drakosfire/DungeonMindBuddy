from dataclasses import replace

from evals.think_with_me.campaign_comparison import CASES
from evals.think_with_me.recap_transfer import CASES as PRIOR


def test_scope_changes_only_campaign():
    assert [case.key for case in CASES] == [f"D{i:02}" for i in range(1, 13)]
    assert {case.message for case in CASES}.isdisjoint(case.message for case in PRIOR)
    first, second = CASES[1:3]
    a, b = first.documents
    assert a.campaign != b.campaign and a.session == b.session
    assert replace(first, key=second.key, documents=(a, replace(b, campaign=a.campaign))) == second


def test_reverse_chronology_and_missing_evidence():
    assert [doc.session for doc in CASES[5].documents] == [19, 18]
    assert CASES[3].documents[0].session is None
    assert CASES[4].documents[-1].text.startswith("# ")
    comparison, explicit, played, unknown = CASES[-4:]
    assert comparison.scene_note == explicit.scene_note
    assert len({case.scene_note for case in CASES[-4:]}) == 3
    assert all(case.roster == comparison.roster and case.original_plan == comparison.original_plan
               for case in (explicit, played, unknown))
    assert "Sap Moth" in comparison.original_plan and "Sap Moth" not in comparison.roster


def test_preparation_read_is_exact_even_when_empty():
    import pytest
    from evals.think_with_me import recap_lab

    pin = dict(revision=2)
    record = dict(session=dict(template=pin))
    roster = dict(scene_id="scene:gate", title="Orchard", names=["Copper Fox", "Thorn Drake"], template=pin)

    def verify(case, rows):
        read = dict(kind="world_session_read_v1", record=dict(source=dict(kind="preparation", rosters=rows)))
        recap_lab.verify_preparation(case, record, [read])

    verify(CASES[6], [])
    for rows in (None, [roster]):
        with pytest.raises(ValueError, match="Different preparation"):
            verify(CASES[6], rows)
    for case in CASES[-4:]:
        verify(case, [roster])
        for rows in (None, [], [roster, roster], [dict(roster, title="Other")],
                     [dict(roster, scene_id="scene:elsewhere")], [dict(roster, names=[])],
                     [dict(roster, template=dict(revision=3))]):
            with pytest.raises(ValueError, match="Different preparation"):
                verify(case, rows)


def test_reopening_is_separate_from_attribution():
    from evals.think_with_me.recap_replay import account_reopened

    for case in (CASES[0], CASES[3]):
        title = case.documents[0].title
        pages = dict(forwarded=[title], cited=[], display_failures=[])
        assert not account_reopened(case, pages)
        assert not account_reopened(case, dict(pages, cited=["Other"]))
        pages["cited"] = [title]
        assert account_reopened(case, pages)
        for phase in ("before", "after"):
            assert not account_reopened(case, dict(pages, display_failures=[(phase, 0)]))
