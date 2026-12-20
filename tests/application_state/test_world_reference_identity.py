"""World selection identity survives a lost response before any source read."""
from types import SimpleNamespace
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb
from pydantic import ValidationError
import pytest

from application_state.agent_conversation import (
    authored_reference_preview as preview, discussion_retry, repository, retry, types as t,
)
from application_state.agent_conversation.authored_graph_references import (
    AuthoredReferencesV2, AuthoredSourceReferenceV1, reference_input,
)
from application_state.agent_conversation.native_execution import NativeWorldActionV1
from tests.test_authored_graph_references import ref
from tests.application_state.test_conversation_passage import WORLD, chat as chat


def choices():
    section = AuthoredSourceReferenceV1(
        managed_world_id="quarry", native_world_id="native-quarry", binding_version=1,
        knowledge_revision="index", source_artifact_id="notes", source_revision_id="page",
        evidence_ref_id="note", content_sha256="a"*64, selection_kind="section",
        section_id="b"*64, label="At the pier",
    )
    return AuthoredReferencesV2(references=(ref(), section))


def question(surface="workspace", **extra):
    return t.WorldQuestionIntentV1(
        world_id="quarry", surface_id=surface, surface_instance_id="origin",
        client_work_state="none", client_thread_id="conversation", message="Who waits?",
        graph_request=dict(mode="world", world_id="quarry", focus=dict(kind="none")), **extra,
    )


def execution(intent):
    return SimpleNamespace(policy=SimpleNamespace(action=NativeWorldActionV1(intent=intent)), events=())


@pytest.mark.parametrize("surface", ["workspace", "build", "plan", "play"])
def test_world_input_precedes_acquisition_and_preserves_absent_payload(surface):
    plain = question(surface)
    old = plain.model_dump(mode="json", by_alias=True)
    assert "authored_references" not in old
    old.pop("client_thread_id")
    fingerprint = t.submitted_turn_intent_fingerprint_v2
    assert fingerprint(plain) == t._fingerprint(old)
    selected = question(surface, authored_references=choices())
    action = execution(selected).policy.action
    restored = NativeWorldActionV1.model_validate_json(action.model_dump_json(by_alias=True))
    assert restored.intent == selected
    assert fingerprint(plain) != fingerprint(restored.intent)
    assert fingerprint(selected) == fingerprint(selected.model_copy(update={"client_thread_id": "next"}))
    assert reference_input(SimpleNamespace(graph_context_execution=execution(plain))) is None
    assert reference_input(SimpleNamespace(graph_context_execution=execution(selected))) == choices()


def test_changed_selection_cannot_reuse_the_request_or_retry_lineage(monkeypatch):
    original = question(authored_references=choices())
    cid = uuid4()
    parent = t.Turn.model_construct(conversation_id=cid, revision=3, user_text=original.message,
                                    graph_context_execution=execution(original))
    link = SimpleNamespace(turn_id=uuid4(), revision=3)
    monkeypatch.setattr(repository, "lock_turn", lambda *_: parent)
    monkeypatch.setattr(retry, "_edges", lambda *_: (None, None))
    monkeypatch.setattr(retry, "_settled", lambda *_, **kw: "ready")

    def validate(intent):
        submission = SimpleNamespace(world_id="quarry", conversation_id=cid, user_text=original.message,
                                     graph_context_execution=execution(intent), submitted_intent_v2=intent)
        return discussion_retry.validate(None, submission, link)

    assert validate(original.model_copy(update={"client_thread_id": "next"})) == (parent, None)
    obj, source = choices().references
    for selection in [
        (), (source, obj), (obj,), (obj.model_copy(update={"graph_revision": "other"}), source),
        (obj.model_copy(update={"node_id": "other"}), source),
        (obj.model_copy(update={"label": "other"}), source),
        (obj, source.model_copy(update={"section_id": "d"*64})),
        (obj, source.model_copy(update={"content_sha256": "d"*64})),
    ]:
        changed = question(authored_references=AuthoredReferencesV2(references=selection) if selection else None)
        fingerprint = t.submitted_turn_intent_fingerprint_v2
        assert fingerprint(changed) != fingerprint(original)
        with pytest.raises(retry.RetryUnavailableError, match="original question and context"):
            validate(changed)


def test_only_distinct_world_scoped_input_is_allowed():
    graph, source = choices().model_dump(mode="json", by_alias=True)["references"]
    for selections in [
        [], [graph, graph], [graph, source | {"managed_world_id": "other"}],
        [graph | {"managed_world_id": "other"}, source], [source | {"body": "invented"}],
        [graph | {"reader_authority": "forged"}],
    ]:
        with pytest.raises(ValidationError):
            question(authored_references={"references": selections})


def test_lightweight_projection_keeps_world_input_separate_from_legacy_capture(application_state_dsn):
    action = NativeWorldActionV1(intent=question(authored_references=choices()))
    selected = choices().model_dump(mode="json", by_alias=True)
    legacy = AuthoredReferencesV2(references=(ref("old"),)).model_dump(mode="json", by_alias=True)
    captured = [dict(kind="build_authored_references_captured_v1", references=legacy)]
    with psycopg.connect(application_state_dsn) as conn:
        def project(owner, events):
            execution = dict(policy=dict(action=owner.model_dump(mode="json", by_alias=True)), events=events)
            row = conn.execute(f"SELECT {preview.SELECT} FROM (VALUES (%s)) t(graph_context_execution)",
                               (Jsonb(execution),)).fetchone()
            return preview.project(row[0], "quarry")

        assert project(action, []) == selected
        assert project(action, captured) == selected
        assert project(NativeWorldActionV1(intent=question()), []) is None
        assert project(action.model_copy(update={"surface_id": "build"}), captured) == legacy


def attach_selection(patch):
    from apps.live_control_server.services import agent_turn_service

    # Exercise the shared opening before HTTP admission of new references.
    original = agent_turn_service._submitted_turn_intent
    selected = AuthoredReferencesV2(references=tuple(
        item.model_copy(update={"managed_world_id": WORLD}) for item in choices().references))
    expected = selected.model_dump(mode="json", by_alias=True)

    def with_selection(*args, **kwargs):
        return original(*args, **kwargs).model_copy(update={"authored_references": selected})

    patch.setattr(agent_turn_service, "_submitted_turn_intent", with_selection)
    return expected


@pytest.mark.parametrize("tamper", [False, True])
def test_attached_question_can_stay_in_chat_without_acquisition(chat, monkeypatch, tamper):
    import json
    from apps.live_control_server.services.plan_jev_dispatch import PlanJevDispatch
    from tests.test_plan_jev_harness import Finish

    observed = []
    send = Finish.handle_async_request

    async def record(self, request):
        observed.append(json.loads(request.content)["state"])
        return await send(self, request)

    monkeypatch.setattr(Finish, "handle_async_request", record)
    with monkeypatch.context() as patch:
        attach_selection(patch)
        if tamper:
            init = PlanJevDispatch.__init__

            def drop_selection(self, *args, **kwargs):
                init(self, *args, **kwargs)
                self.parent = self.parent.model_copy(update={"reference_kinds": ()})

            patch.setattr(PlanJevDispatch, "__init__", drop_selection)
            with pytest.raises(AssertionError, match="503"):
                chat.discuss(None)
            assert not observed
            from application_state.agent_conversation import library
            active = library.read_active_messages(WORLD)
            failed, = active["messages"]
            assert failed["status"] == "interrupted"
            first = dict(conversation_id=active["conversation_id"], turn_id=None)
        else:
            first = chat.discuss(None)
            assert observed == [dict(surface="world", user_utterance="Give me a strange detail for the river.",
                                     attached_references=["object", "section"])]
    chat.discuss(first)
    assert len(observed) == (1 if tamper else 2)
    assert "attached_references" not in observed[-1]


def test_passage_transfer_preserves_only_the_original_selection(chat, monkeypatch):
    from uuid import UUID
    from application_state.agent_conversation import library

    with monkeypatch.context() as patch:
        expected = attach_selection(patch)
        first = chat.post()
        assert chat.post(repeat=True)["turn_id"] == first["turn_id"]
        assert [a["value"] for a in first["attachments"] if a["kind"] == "authored_references"] == [expected]
    chat.discuss(first)
    active = library.read_active_messages(WORLD)["messages"]
    full = library.read_turns(WORLD, UUID(first["conversation_id"]))["turns"]
    for rows in (active, full):
        assert [row.get("authored_references") for row in rows] == [expected, None]
