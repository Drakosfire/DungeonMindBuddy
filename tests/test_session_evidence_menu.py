"""A saved ballot keeps its original source semantics across menu changes."""

from types import SimpleNamespace
from uuid import uuid4

import pytest

from application_state.agent_conversation import world_session_selection as selection
from application_state.agent_conversation.jev_retrieval_contract import retrieval_exclusions_for_replay
from application_state.agent_conversation.native_play_source_settlement import (
    NativePlaySourceSettledV1, WorldSessionCatalog, WorldSessionPointer,
)


def test_completed_session_ballots_preserve_identity_and_authority():
    pointer = WorldSessionPointer(
        run_id=uuid4(), review_revision=1, title="River crossing",
        ended_at="2026-12-01T00:00:00Z", source_count=1,
    )
    catalog = WorldSessionCatalog(world_id="test", sessions=(pointer,))
    events = (NativePlaySourceSettledV1.model_construct(world_sessions=catalog),)
    current = selection.candidates(events)
    review, roster, plan = current
    assert "actual outcomes" in review.kind
    assert "Combat Tracker" in roster.kind and "counts" in roster.kind
    assert "review for actual participation" in roster.kind
    assert "intended" in plan.kind
    excluded = retrieval_exclusions_for_replay(
        SimpleNamespace(candidates=current),
        SimpleNamespace(answers={f"candidate_{i}": SimpleNamespace(selected="exclude") for i in range(3)}),
    )
    assert [row.kind for row in excluded.candidates] == [row.kind for row in current]
    assert selection.choices(catalog)[roster.handle] == (pointer, "preparation")
    selection.require_offer(events, SimpleNamespace(candidates=current))
    for descriptions in (selection.LEGACY_DESCRIPTIONS, selection.COMPARISON_DESCRIPTIONS):
        old = selection._candidates(events, descriptions)
        assert [(c.handle, c.label) for c in old] == [(c.handle, c.label) for c in current]
        selection.require_offer(events, SimpleNamespace(candidates=old))
        with pytest.raises(ValueError, match="inventory"):
            selection.require_offer(events, SimpleNamespace(candidates=(review, old[1])))
    read = selection.WorldSessionRead.model_construct(handle=roster.handle, record=None)
    assert selection.candidates((*events, read)) == (review, plan)
