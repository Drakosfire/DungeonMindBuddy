from types import SimpleNamespace as Row

import pytest

from application_state.agent_conversation.recap_memory import RecapMemory


def test_same_number_other_campaign_and_missing_provenance():
    lens = RecapMemory(campaign_id="north", boundary="before", session=4)
    rows = [Row(source_artifact=Row(source_artifact_id=i),
                source_revision=Row(source_revision_id="v1", content_sha256="current"))
            for i in range(7)]
    presentation = {
        (0, "v1", "current"): ("Unrelated title", 3, "north"),
        (1, "v1", "current"): ("Session 1", 4, "north"),
        (2, "v1", "current"): ("Session 2", 2, "south"),
        (3, "v1", "old"): ("Session 2", 2, "north"),
        (4, "v1", "current"): ("Session 2", "unestablished", "north"),
        (5, "v1", "current"): ("Session 2", 5, "north"),
        (7, "v1", "current"): ("Revoked", 1, "north"),
    }
    allowed, unplaced = lens.source_pairs(rows, presentation)
    assert allowed == {(0, "v1")}
    assert unplaced == {(3, "v1"), (4, "v1"), (6, "v1")}
    inclusive = RecapMemory(campaign_id="north", boundary="through", session=4)
    assert inclusive.source_pairs(rows, presentation)[0] == {(0, "v1"), (1, "v1")}


@pytest.mark.parametrize("change", [
    dict(session=True), dict(session="4"), dict(session=0), dict(campaign_id=" "),
    dict(boundary="after"), dict(world="foreign"), dict(branch="test"),
])
def test_reject_invalid_lens(change):
    with pytest.raises(ValueError):
        RecapMemory.model_validate(dict(campaign_id="north", boundary="before", session=4) | change)


@pytest.mark.parametrize("handle", ["completed-session:1", "sheet:1", "native-corpus-search:wrong"])
def test_otherwise_available_offers_cannot_cross_the_lens(handle):
    lens = RecapMemory(campaign_id="north", boundary="before", session=4)
    with pytest.raises(ValueError, match="historical recap"):
        lens.require_offer((), "Who?", [Row(handle=handle)])
