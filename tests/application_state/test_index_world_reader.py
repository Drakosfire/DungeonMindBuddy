"""The Index reader accepts World records without expanding draft authority."""
from importlib import import_module
from uuid import uuid4

import psycopg
from pydantic import TypeAdapter, ValidationError
import pytest

from application_state.agent_conversation import types as t
from application_state.agent_conversation.native_context import WorldDiscussionContextV1


def test_index_world_reader_identity_and_draft_scope():
    intent = t.WorldQuestionIntentV1(
        world_id="quarry", surface_id="index", surface_instance_id="index-home",
        client_work_state="none", client_thread_id="conversation", message="Who waits?",
        graph_request=dict(mode="world", world_id="quarry", focus=dict(kind="none")),
    )
    assert t.WorldQuestionIntentV1.model_validate_json(intent.model_dump_json()) == intent
    context = WorldDiscussionContextV1(origin_surface_id=intent.surface_id, world_id=intent.world_id)
    assert context.origin_surface_id == "index"
    assert context.surface_id == "world"
    with pytest.raises(ValidationError):
        TypeAdapter(t.WorldDiscussionOrigin).validate_python("index")
    with pytest.raises(ValidationError, match="cannot carry a draft"):
        t.WorldQuestionIntentV1.model_validate(dict(intent.model_dump(by_alias=True), client_work_state="new_unsaved"))
    with pytest.raises(ValidationError, match="another surface"):
        t.WorldQuestionIntentV1.model_validate(dict(intent.model_dump(by_alias=True), origin_work=dict(
            work=dict(kind="build", object_id="page", expected_revision=1, expected_content_sha256="a"*64))))


def test_index_world_reader_installed_guards(application_state_dsn):
    owner = import_module("application_state.migrations.versions.20261109_0142_native_storage_json_owner")
    with psycopg.connect(application_state_dsn) as conn:
        definition, = conn.execute("SELECT pg_get_functiondef(%s::regprocedure)", (owner._SIGNATURE,)).fetchone()
    assert """surface_id IN ('play','workspace','index')
       AND graph_context_execution#>>'{policy,action,intent,client_work_state}'='none'
       AND graph_context_execution#>'{policy,action,intent,working_text}' IS NULL""" in definition
    assert "surface_id IN ('workspace','index') AND graph_context_receipt#>>'{work_context,surface_id}'='world'" in definition


def test_index_world_reader_reference_history():
    from apps.live_control_server.models.agent_turn import AgentConversationHistoryTurn
    from tests.application_state.test_world_reference_identity import choices

    history = AgentConversationHistoryTurn(
        turn_id=uuid4(), sequence=1, lifecycle_status="completed",
        user_text="Who waits?", assistant_text="At the pier.",
        provenance=t.TurnProvenance(
            world_id="quarry", surface_resolution="resolved", surface_id="index",
            primary_work=t.HistoricalReference(resolution="absent"),
            selected_object=t.HistoricalReference(resolution="absent"),
        ),
        authored_references=choices(),
    )
    assert AgentConversationHistoryTurn.model_validate_json(history.model_dump_json(by_alias=True)) == history
    changed = history.model_dump(by_alias=True)
    changed["provenance"]["world_id"] = "elsewhere"
    with pytest.raises(ValidationError, match="different managed World"):
        AgentConversationHistoryTurn.model_validate(changed)


def test_index_world_reader_reconcile_existing(application_state_dsn):
    from application_state.agent_conversation.service import AgentConversationService
    from application_state.errors import ApplicationStateConflictError
    from tests.application_state.test_agent_conversation_postgres import _new
    from tests.application_state.test_world_reference_identity import choices

    service = AgentConversationService()
    world = "index-" + uuid4().hex
    conversation = _new(service, world)
    key = uuid4()
    common = dict(world_id=world, client_thread_id="original", message="Who waits?",
                  surface_id="index", surface_instance_id="old-index", client_work_state="none",
                  primary_work=None, graph_selection=None,
                  graph_request=dict(mode="world", world_id=world, focus=dict(kind="none")))
    old = t.SubmittedTurnIntentV1(**common)
    saved = service.accept_turn(t.TurnSubmission(
        world_id=world, conversation_id=conversation.conversation_id,
        expected_conversation_revision=service.get_conversation(world, conversation.conversation_id).revision,
        idempotency_key=key, user_text=old.message, submitted_intent_v1=old,
        provenance=t.TurnProvenance(world_id=world, surface_resolution="resolved", surface_id="index",
            surface_instance_id="old-index",
            supporting_work=[t.HistoricalReference(resolution="resolved", kind="world_graph_revision",
                                                  object_id=world, revision="frozen-9")],
            primary_work=t.HistoricalReference(resolution="absent"),
            selected_object=t.HistoricalReference(resolution="absent"))))
    running = service.begin_turn(world, conversation.conversation_id, saved.turn_id,
                                 expected_revision=saved.revision)
    service.complete_turn(t.TurnResult(world_id=world, conversation_id=conversation.conversation_id,
        turn_id=saved.turn_id, expected_revision=running.revision, assistant_text="Saved reply"))
    assert service.reconcile_turn(world, key, old).turn_id == saved.turn_id
    current = t.WorldQuestionIntentV1(**common)
    assert service.reconcile_turn(world, key, current).turn_id == saved.turn_id
    section = choices().references[1].model_dump(mode="json", by_alias=True)
    section["managed_world_id"] = world
    attached = t.WorldQuestionIntentV1(**common, authored_references={"references": [section]})
    with pytest.raises(ApplicationStateConflictError):
        service.reconcile_turn(world, key, attached)
    assert service.reconcile_turn(world, key, current).turn_id == saved.turn_id
    for changed in (dict(message="Different"), dict(surface_instance_id="new-index")):
        with pytest.raises(ApplicationStateConflictError):
            service.reconcile_turn(world, key, current.model_copy(update=changed))
    from apps.live_control_server.services.agent_turn_service import _completed_turn_replay
    from tests.test_agent_turn_service import _request

    request = _request(surface={"surface_id": "index", "instance_id": "old-index"},
                       owner_scope={"kind": "world", "world_id": world},
                       message=old.message, client_thread_id=old.client_thread_id,
                       graph_request={"mode": "world", "world_id": world, "campaign_id": None,
                                      "revision_pin": None, "focus": {"kind": "none",
                                      "session_id": None, "campaign_id": None}})
    result = _completed_turn_replay(request, owner={"id": world, "kind": "world"},
                                   turn=service.reconcile_turn(world, key, current))
    assert result.answer.text == "Saved reply"
    assert result.graph.revision_id == "frozen-9"


def test_index_world_reader_rejects_unsaved_before_command_discovery():
    from tests.test_agent_turn_service import _request

    with pytest.raises(ValidationError, match="draft-free World question"):
        _request(surface={"surface_id": "index", "instance_id": "home"},
                 owner_scope={"kind": "world", "world_id": "quarry"},
                 client_work_state="new_unsaved", message="Create Corvin Vale without any connections",
                 graph_request={"mode": "world", "world_id": "quarry", "campaign_id": None,
                                "revision_pin": None, "focus": {"kind": "none",
                                "session_id": None, "campaign_id": None}})
