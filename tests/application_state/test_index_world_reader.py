"""The Index reader accepts World records without expanding draft authority."""
from importlib import import_module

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
