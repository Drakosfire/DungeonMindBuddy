"""Saved support uses the exact authorized records even after a newer publication."""

import pytest

from apps.live_control_server.services import native_graph_reads as graph
from apps.live_control_server.services import record_plan_history as history
from tests.test_native_plan_assertions import grant
from tests.test_native_plan_statements import GM, selected
from tests.test_record_statement_read import (
    _prepared_plan_statement,
    converted as converted,
    native_core_dsn as native_core_dsn,
)


def prepared(converted, monkeypatch, scope="campaign"):
    _, ctx = _prepared_plan_statement(converted, monkeypatch, scope=scope)
    monkeypatch.setattr(graph, "resolve_managed_world_binding", lambda _: ctx.binding)
    return ctx


@pytest.mark.parametrize("converted", ["saved", "extension-saved", "native", "record-v1", "record-v2"], indirect=True)
def test_historical_support_keeps_the_exact_pin(converted, monkeypatch):
    lane, _, _, advance = converted
    ctx = prepared(converted, monkeypatch)
    statements = selected(lane, ctx)
    assert statements[0] and not statements[1]
    assert ctx.query.assertion_matches
    allowed = grant(ctx)
    assertions = graph.read_selected(ctx, allowed, GM, historical_view=True)
    assert assertions[0] and not assertions[1]
    assert advance("later") != ctx.query.authority.revision_id
    seen = []
    original = history.open_record_assertion_if_active

    def traced(db, **options):
        seen.append((options["revision_id"], options["assertion_id"]))
        return original(db, **options)

    monkeypatch.setattr(history, "open_record_assertion_if_active", traced)
    reopened = graph.reopen_context(ctx.query, GM, support_only=True)
    assert selected(lane, reopened) == statements
    assert graph.read_selected(reopened, allowed, GM, historical_view=True) == assertions
    assert seen == [(ctx.query.authority.revision_id, key) for key in allowed.assertion_ids]


def test_trace_opens_only_saved_assertion_and_refuses_withdrawn_support(converted, monkeypatch):
    from application_state.agent_conversation import native_replay
    from application_state.agent_conversation.native_plan_assertions import compact_assertion_read
    from apps.live_control_server.services.agent_replay_assertion import open_native_replay_assertion
    from apps.live_control_server.services.native_graph_inspection import InspectionUnavailable

    lane, _, _, advance = converted
    ctx = prepared(converted, monkeypatch, "world")
    allowed = grant(ctx)
    reads, _ = graph.read_selected(ctx, allowed, GM, historical_view=True)
    saved = reads[0]
    source = saved.spans[0]
    key = saved.assertion.assertion_id
    advance("later")
    monkeypatch.setattr(native_replay, "load_native_replay_read",
                        lambda **_: (ctx.query, allowed, compact_assertion_read(saved)))
    seen = []
    original = history.open_record_assertion_if_active

    def traced(db, **options):
        seen.append(options["assertion_id"])
        return original(db, **options)

    monkeypatch.setattr(history, "open_record_assertion_if_active", traced)

    def replay():
        return open_native_replay_assertion(
            service=None, principal=GM, world_id=lane.world.world_id, turn_id="turn",
            trace_id="trace", sequence=1, assertion_id=key,
        )

    opened = replay()
    assert seen == [key]
    assert opened["revision_id"] == ctx.query.authority.revision_id
    assert opened["excerpts"] == [span.model_dump(mode="json") for span in saved.spans]
    lane.repo.withdraw_native_source(space_id=lane.world.world_id, source_artifact_id=source.source_artifact_id,
                                     source_revision_id=source.source_revision_id)
    with pytest.raises(InspectionUnavailable):
        replay()


def test_failed_historical_authority_never_falls_back_to_snapshot(converted, monkeypatch):
    ctx = prepared(converted, monkeypatch)
    authority = ctx.query.authority
    for change in (
        {"profile_ref": authority.profile_ref.model_copy(update={"descriptor_sha256": "a" * 64})},
        {"revision_id": "missing"},
        {"acquisition_epoch": authority.acquisition_epoch + 100},
        {"binding_version": authority.binding_version + 1},
    ):
        query = ctx.query.model_copy(update={"authority": authority.model_copy(update=change)})
        with pytest.raises(ValueError):
            graph.reopen_context(query, GM, support_only=True)


@pytest.mark.parametrize("change", ["storage", "identity", "release"])
def test_assertion_rejects_changed_support(converted, monkeypatch, change):
    from contextlib import contextmanager
    from dataclasses import replace

    ctx = prepared(converted, monkeypatch)
    reopened = graph.reopen_context(ctx.query, GM, support_only=True)
    original = history.open_record_assertion_if_active

    @contextmanager
    def interrupted(db, **options):
        with original(db, **options) as row:
            if change == "identity":
                row = replace(row, result=replace(row.result, requested_assertion_id="other"))
            yield None if change == "storage" else row
        if change == "release":
            converted[3]("after-support")

    monkeypatch.setattr(history, "open_record_assertion_if_active", interrupted)
    key = ctx.query.assertion_matches[0].assertion_id
    with pytest.raises(ValueError):
        graph.read_selected(reopened, grant(ctx, (key,)), GM, historical_view=True)
