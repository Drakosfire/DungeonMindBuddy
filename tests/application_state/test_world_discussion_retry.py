"""Physical attempts in shared World discussion, through the normal agent endpoint."""
import asyncio
from functools import partial
from uuid import uuid4

import pytest

from application_state.agent_conversation import library, retry
from tests.test_plan_jev_harness import _world_discussion, unavailable_native_sources  # noqa: F401


@pytest.mark.parametrize("surface", ["workspace", "plan", "play", "build", "lineup"])
@pytest.mark.parametrize("uncertain", [False, True])
def test_world_question_retry(uncertain, application_state_dsn, monkeypatch, tmp_path, surface, request):
    lineup = None
    if surface == "lineup":
        surface = "plan"
        lineup = dict(encounter_id=str(uuid4()), revision=7)
    origin = None
    if surface == "plan":
        origin = dict(work=dict(kind="plan", object_id="original", expected_revision=8,
                                expected_revision_n=5, expected_content_sha256="b" * 64))
    if lineup:
        origin.update(scene_saved=True, playable_target=dict(
            schema="dmb_plan_playable_target_v1", kind="scene", id="scene:gate"))
    if surface == "play":
        origin = _play_origin()
    _world_discussion(application_state_dsn, monkeypatch, tmp_path, surface, "direct", request,
                      saved_origin=origin, retry_probe=partial(check_retry, uncertain=uncertain, lineup=lineup,
                          monkeypatch=monkeypatch, dsn=application_state_dsn))


def check_retry(*, uncertain, monkeypatch, dsn, service, world, request, post, capture_pointer, wire, decisions,
                original_selection=None, lineup=None):
    def submit(**values):
        return asyncio.run(post(overrides=values))

    from apps.live_control_server.services.plan_jev_writer import PlanJevWriter

    async def unavailable(*args, **kwargs):
        raise RuntimeError("Synthetic pre-writer failure")

    with monkeypatch.context() as stop:
        if uncertain:
            stop.setattr(wire, "status", "incomplete")
        else:
            stop.setattr(PlanJevWriter, "deliver", unavailable)
        initial = submit(authored_references=original_selection, **({"saved_lineup": lineup} if lineup else {}))
    assert initial.status_code == 503
    cid = service.get_active_conversation(world).conversation_id
    parent, = service.list_turns(world, cid)
    assert parent.status in {"failed", "interrupted"}
    ctx = retry.read_context(world, cid, [parent.turn_id])["turns"][0]["context"]
    reference = {"turn_id": str(parent.turn_id), "revision": parent.revision}
    baseline = {**capture_pointer(), "retry_discussion": reference}

    def payload():
        key = str(uuid4())
        return dict(turn_id=key, client_thread_id=key, conversation_baseline=baseline, origin_work=None)

    def counts():
        return len(wire.calls), len(decisions.calls)

    prior = counts()
    saved, = library.read_saved_turns(world, cid)["turns"]
    assert saved["retry_context"] == ctx
    if uncertain:
        assert ctx and not ctx["eligible"] and ctx["reason"] == "unknown_outcome"
        assert submit(**payload()).status_code == 409
        assert counts() == prior
        follow = payload()
        follow["conversation_baseline"] = capture_pointer()
        assert submit(**follow).status_code == 200
        assert counts() == (prior[0] + 1, prior[1] + 1)
        assert len(service.list_turns(world, cid)) == 2
        return
    assert ctx and ctx["eligible"], ctx
    assert submit(**payload(), message="Another question").status_code == 409
    assert submit(**payload(), working_text={"title":"Private","text":"Private","selection":"","truncated":False}).status_code == 422
    wrong = dict(surface_id=request.surface.surface_id, instance_id="another")
    assert submit(**payload(), surface=wrong).status_code == 409
    stale = {**baseline, "retry_discussion": {**reference, "revision": parent.revision+1}}
    assert submit(**{**payload(), "conversation_baseline": stale}).status_code == 409
    if request.origin_work:
        changed = request.origin_work.model_dump(mode="json", by_alias=True)
        changed["work"]["object_id"] = "other"
        assert submit(**{**payload(), "origin_work": changed}).status_code == 409
    if lineup:
        assert submit(**payload(), saved_lineup={**lineup, "revision": 8}).status_code == 422
    if original_selection:
        changed = dict(original_selection, references=original_selection["references"][:1])
        assert submit(**payload(), authored_references=changed).status_code == 409
    assert counts() == prior

    async def race():
        return await asyncio.gather(*(post(overrides=attempt) for attempt in attempts))

    attempts = [payload(), payload()]
    results = asyncio.run(race())
    assert sorted(response.status_code for response in results) == [200, 409], [r.text[:260] for r in results]
    winner = next(p for p,r in zip(attempts,results,strict=True) if r.status_code == 200)
    assert counts() == (prior[0] + 1, prior[1] + 1)
    before = counts()
    assert submit(**winner).status_code == 200
    assert submit(**{**winner,"conversation_baseline":capture_pointer()}).status_code == 409
    assert counts() == before
    root, leaf = service.list_turns(world, cid)
    assert root.turn_id == parent.turn_id and leaf.status == "completed"
    assert leaf.turn_id != root.turn_id and leaf.user_text == parent.user_text
    assert leaf.graph_context_execution.policy.action.intent.origin_work == request.origin_work
    if lineup:
        for attempt in (root, leaf):
            assert attempt.graph_context_execution.policy.action.intent.saved_lineup.model_dump(mode="json") == lineup
    messages = library.read_active_messages(world, retry_lineage=True)["messages"]
    assert [row["authored_references"] for row in messages] == [original_selection] * 2
    assert messages[0]["retry_lineage"]["successor_id"] == str(leaf.turn_id)
    assert messages[1]["retry_lineage"]["predecessor_id"] == str(root.turn_id)
    assert retry.read_context(world, cid, [parent.turn_id])["turns"][0]["context"]["reason"] == "retried"
    older, = library.read_retry_attempts(world, cid, leaf.turn_id)["turns"]
    assert older["retry_context"]["successor_id"] == str(leaf.turn_id)
    assert submit(**payload()).status_code == 409
    assert counts() == before
    if request.surface.surface_id == "workspace":
        with pytest.raises(RuntimeError, match="Retain the World retry guard"):
            roundtrip(dsn)


def roundtrip(dsn):
    from importlib import import_module
    import psycopg
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine

    migration = import_module("application_state.migrations.versions.20261220_0290_world_discussion_retry")
    engine = create_engine("postgresql+psycopg://", creator=lambda: psycopg.connect(dsn))
    try:
        with engine.begin() as db, Operations.context(MigrationContext.configure(db)):
            migration.downgrade()
            migration.upgrade()
    finally:
        engine.dispose()


def test_empty_world_retry_migration_roundtrip(application_state_dsn):
    roundtrip(application_state_dsn)

def _play_origin():
    return dict(work=dict(kind="run", object_id=str(uuid4()), expected_revision=2,
                          play_content_basis=dict(edition_revision=0, content_sha256="a"*64)),
                play_target=dict(beat_id="beat:dawn", scene_id="scene:one", inspected_scene_id="scene:two"),
                play_field=dict(field="scene_note", review_revision=0))


def test_play_field_origin():
    from application_state.agent_conversation.types import DiscussionOriginWorkV1

    origin = _play_origin()
    def check():
        value = DiscussionOriginWorkV1.model_validate(origin)
        value.validate_origin("play")
        return value.model_dump(mode="json")

    assert check()["play_field"] == origin["play_field"]
    origin["play_target"]["scene_id"] = None
    with pytest.raises(ValueError, match="current scene"):
        check()
    origin["play_field"]["field"] = "closing_reflections"
    with pytest.raises(ValueError, match="saved review"):
        check()
    origin["play_field"]["review_revision"] = 2
    assert check()["play_field"] == origin["play_field"]
    del origin["play_field"]
    assert "play_field" not in check()
