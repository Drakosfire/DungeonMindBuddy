"""Host transition controls, independent of conversational benchmark scores."""
from uuid import uuid4

import pytest

from application_state.agent_conversation.connect_objective import Participant, PendingIdentity


def pending(missing="source"):
    return PendingIdentity(
        native_world_id="world", binding_version=1, revision_id="rev",
        origin_turn=uuid4(), question_turn=uuid4(), missing=missing,
        fixed=Participant(object_id="weaver", name="Weaver"), predicate="patron_of",
        alternatives=(Participant(object_id="vale", name="Mira Vale"),
                      Participant(object_id="quill", name="Mira Quill")),
    )


@pytest.mark.parametrize(("missing", "expected"), [
    ("source", ("vale", "patron_of", "weaver")),
    ("target", ("weaver", "patron_of", "vale")),
])
def test_identity_answer_preserves_directed_fact_after_round_trip(missing, expected):
    question = pending(missing)
    restored = PendingIdentity.model_validate_json(question.model_dump_json())
    assert restored.resolve(question_turn=question.question_turn, object_id="vale") == expected


def test_answer_cannot_resolve_another_revision_or_invent_a_candidate():
    question = pending()
    with pytest.raises(ValueError, match="Stale"):
        question.resolve(question_turn=uuid4(), object_id="vale")
    for invalid in ("weaver", "someone-else"):
        with pytest.raises(ValueError, match="not offered"):
            question.resolve(question_turn=question.question_turn, object_id=invalid)


def test_alternatives_are_distinct_from_each_other_and_fixed_participant():
    question = pending()
    for item in (question.fixed, question.alternatives[0]):
        with pytest.raises(ValueError, match="distinct"):
            PendingIdentity(**{**question.model_dump(), "alternatives": (question.alternatives[0], item)})
