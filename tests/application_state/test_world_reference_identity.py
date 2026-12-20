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
from tests.test_plan_jev_harness import source_lane as source_lane, published_lane as published_lane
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


def submitted_selection():
    selected = AuthoredReferencesV2(references=tuple(
        item.model_copy(update={"managed_world_id": WORLD}) for item in choices().references))
    return selected.model_dump(mode="json", by_alias=True)


def test_http_retry_restores_attachments_without_reopening_sources(application_state_dsn, tmp_path, monkeypatch, request):
    from functools import partial
    from tests.application_state.test_world_discussion_retry import check_retry
    from tests.test_plan_jev_harness import _world_discussion

    _world_discussion(application_state_dsn, monkeypatch, tmp_path, "workspace", "direct", request,
        retry_probe=partial(check_retry, uncertain=False, monkeypatch=monkeypatch, dsn=application_state_dsn,
                            original_selection=submitted_selection()))


def attach_selection(chat, patch):
    expected = submitted_selection()

    patch.setattr(chat, "selection", expected, raising=False)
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
        attach_selection(chat, patch)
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
        expected = attach_selection(chat, patch)
        first = chat.post()
        assert chat.post(repeat=True)["turn_id"] == first["turn_id"]
        assert [a["value"] for a in first["attachments"] if a["kind"] == "authored_references"] == [expected]
    chat.discuss(first)
    active = library.read_active_messages(WORLD)["messages"]
    full = library.read_turns(WORLD, UUID(first["conversation_id"]))["turns"]
    for rows in (active, full):
        assert [row.get("authored_references") for row in rows] == [expected, None]


def source_selection(lane, *, section=False):
    from application_state.agent_conversation.native_corpus import build_native_body_catalog
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import (
        open_native_corpus_member, prepare_native_source_context,
    )
    from tests.test_native_corpus_source_access import GM

    prepared = prepare_native_source_context(managed_world_id=WORLD, principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    receipt = lane.repo.get_native_source_admission_receipt("world:test", "first")
    member, text = open_native_corpus_member(prepared, receipt.bindings[0].evidence_ref_id)
    catalog = build_native_body_catalog(prepared.authority, member, text)
    return AuthoredSourceReferenceV1(
        managed_world_id=WORLD, native_world_id="world:test", binding_version=1,
        knowledge_revision=prepared.authority.revision_id, source_artifact_id=receipt.source_artifact_id,
        source_revision_id=receipt.source_revision_id, evidence_ref_id=member.evidence_ref_id,
        content_sha256=member.revision.content_sha256, selection_kind="section" if section else "full_document",
        section_id=catalog.sections[0].section_id if section else None, label="Selected note",
    )


@pytest.mark.parametrize("fault", ["none", "stale", "lost", "binding"])
@pytest.mark.parametrize("surface,kind", [("workspace", "section"), ("plan", "full_document"),
                                           ("build", "object"), ("play", "object")])
def test_world_opens_the_selected_reference(application_state_dsn, tmp_path, monkeypatch, request, surface, kind, fault):
    import asyncio
    import json
    import httpx2
    from tests.test_plan_jev_harness import Finish, _world_discussion
    from tests.test_surface_native_authored_references import references

    def check(*, service, world, post, wire, decisions, **kwargs):
        if kind == "object":
            selected, = references(request.getfixturevalue("published_lane")).references
        else:
            selected = source_selection(request.getfixturevalue("source_lane"), section=kind == "section")
        items = [selected]
        if fault == "stale":
            changed = (dict(node_id="missing", graph_revision="missing") if kind == "object"
                       else dict(source_revision_id="missing"))
            items.insert(0, selected.model_copy(update=changed))
        if fault == "binding":
            # Reusing a node ID across bindings cannot give the old choice the current evidence.
            changed = dict(native_world_id="old-world", binding_version=2)
            if surface == "play":
                changed = dict(node_id="old-node", binding_version=2)
            items.insert(0, selected.model_copy(update=changed))
        if fault == "lost":
            from apps.live_control_server.services import native_authored_references as readers
            if kind == "object":
                node = request.getfixturevalue("published_lane").ids["A"]
                items.insert(0, selected.model_copy(update={"node_id": node}))
                reader = "read_authored_reference"
            else:
                # Another extent cannot supply authority for the requested extent.
                items.insert(0, selected.model_copy(update={"source_artifact_id": "removed"}))
                reader = "read_authored_source"
            read = getattr(readers, reader)

            def unavailable(context, item, *args, **kwargs):
                if (item.node_id == node if kind == "object" else item.source_artifact_id == "removed"):
                    raise ValueError("private-read-diagnostic")
                return read(context, item, *args, **kwargs)

            monkeypatch.setattr(readers, reader, unavailable)
        bundle = AuthoredReferencesV2(references=tuple(items)).model_dump(mode="json", by_alias=True)
        # No follow-up ballot selects evidence. Only the explicit selection can supply it.
        first = decisions.handle_async_request

        async def decide(req):
            if not decisions.calls:
                assert json.loads(req.content)["state"]["attached_references"] == [kind] * len(items)
                return await first(req)
            reply = (await Finish.handle_async_request(decisions, req)).json()
            if "post_read_plan" in reply["answers"]:
                options = json.loads(req.content)["questions"]["post_read_plan"]["criteria"]
                reply["answers"]["post_read_plan"].update(choice="review_after_reads",
                    probabilities={key: float(key == "review_after_reads") for key in options})
            return httpx2.Response(200, request=req, json=reply)

        monkeypatch.setattr(decisions, "handle_async_request", decide)
        response = asyncio.run(post(overrides={"authored_references": bundle}))
        assert response.status_code == 200, response.text[:430]
        cid = service.get_active_conversation(world).conversation_id
        turn, = service.list_turns(world, cid)
        assert turn.status == "completed"
        assert reference_input(turn).model_dump(mode="json", by_alias=True) == bundle
        events = [e.kind for e in turn.graph_context_execution.events]
        assert events.index("native_play_source_settled_v1") < events.index("build_authored_references_captured_v1")
        assert events.count("build_authored_reference_read_v3" if kind == "object" else "native_authored_source_read_v1") == (
            len(items) if kind == "object" and fault == "stale" else 1)
        if fault == "lost" or (fault == "stale" and kind != "object"):
            assert events.count("world_source_unavailable_v1") == 1
        assert len(wire.calls) == 1
        frames = [json.loads(m["content"]) for m in json.loads(wire.calls[0].content)["input"]]
        work, = [frame for frame in frames if "selected_references" in frame]
        statuses = [ref["read_status"] for ref in work["selected_references"]]
        assert statuses == (["complete"] if fault == "none" else ["unavailable", "complete"])
        assert "private-read-diagnostic" not in str(frames) + response.text
        if kind == "object":
            assert turn.completion.native_assertion_citations
        else:
            citation, = turn.completion.native_body_citations
            assert citation.native_source_revision_id == selected.source_revision_id
            assert citation.content_sha256 == selected.content_sha256
            if kind == "section":
                assert citation.section_id == selected.section_id
        before = len(decisions.calls)
        assert asyncio.run(post(overrides={"authored_references": bundle})).status_code == 200
        assert (len(decisions.calls), len(wire.calls)) == (before, 1)

    _world_discussion(application_state_dsn, monkeypatch, tmp_path, surface,
        {"section": "source", "full_document": "selected_document", "object": "graph"}[kind], request,
        message_override="What happened here?", retry_probe=check)


def test_no_authority_for_either_selection_still_reaches_writer(application_state_dsn, tmp_path, monkeypatch, request):
    import asyncio
    import json
    from tests.test_plan_jev_harness import _world_discussion

    def check(*, service, world, post, wire, decisions, **kwargs):
        bundle = submitted_selection()
        response = asyncio.run(post(overrides={"authored_references": bundle}))
        assert response.status_code == 200, response.text[:430]
        turn, = service.list_turns(world, service.get_active_conversation(world).conversation_id)
        assert turn.status == "completed" and turn.assistant_text
        assert not turn.completion.native_body_citations and not turn.completion.native_assertion_citations
        frames = [json.loads(m["content"]) for m in json.loads(wire.calls[0].content)["input"]]
        work, = [frame for frame in frames if "selected_references" in frame]
        assert [ref["read_status"] for ref in work["selected_references"]] == ["unavailable"] * 2

    _world_discussion(application_state_dsn, monkeypatch, tmp_path, "workspace", "unavailable", request,
                      message_override="What happened here?", retry_probe=check)
