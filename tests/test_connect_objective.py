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


def test_surname_in_a_longer_fixed_name_does_not_reopen_that_endpoint(monkeypatch):
    import asyncio
    from types import SimpleNamespace
    from apps.live_control_server.services import pi_graph_connect as connect

    command = connect.ConnectRequest("Connect Vale to Nolan Vale as sibling.", turn_id=uuid4())
    view = dict(revision_id="rev", nodes=[dict(id=name, presentation=dict(recorded_names=[name]))
                       for name in ("Rowan Vale", "Nolan Vale", "Elira Vale")],
                completeness={}, capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    action = SimpleNamespace(envelope=dict(graph=view, native_world_id="world", binding_version=1))

    async def decide(action, state, options, instruction):
        return next(k for k, value in options.items() if value == "vale → sibling → Nolan Vale")

    monkeypatch.setattr(connect, "identity_decision", decide)
    result = asyncio.run(connect.begin_identity(command, action, connect.binding_or_question(command.message, view)))
    assert result.pending.fixed.name == "Nolan Vale"
    assert {p.name for p in result.pending.alternatives} == {"Rowan Vale", "Elira Vale"}


@pytest.mark.parametrize("choice", ["new", "cancel", "select_0"])
def test_new_instruction_and_selected_pair_ignore_removed_alternative(monkeypatch, choice):
    import asyncio
    from types import SimpleNamespace
    from apps.live_control_server.services import pi_graph_connect as connect

    old = pending()
    command = connect.ConnectRequest("A follow up", turn_id=uuid4(), pending=old, answer_to=old.question_turn)
    view = dict(revision_id="rev", nodes=[dict(id=p.object_id, presentation=dict(recorded_names=[p.name]))
                       for p in (old.fixed, old.alternatives[0])],
                completeness={}, capabilities=dict(connect=True, allowed_predicates=[], allows_custom_predicates=True))
    action = SimpleNamespace(envelope=dict(graph=view, native_world_id="world", binding_version=1))

    async def decide(*args):
        return choice

    monkeypatch.setattr(connect, "identity_decision", decide)
    result = asyncio.run(connect.answer_identity(command, action))
    if choice == "new":
        assert result is None
    elif choice == "cancel":
        assert result.pending is None
    else:
        assert result.ids == ("vale", "weaver")
