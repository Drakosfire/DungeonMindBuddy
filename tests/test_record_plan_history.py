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
    original = history.open_record_assertions_if_active

    def traced(db, **options):
        seen.append((options["revision_id"], options["assertion_ids"]))
        return original(db, **options)

    monkeypatch.setattr(history, "open_record_assertions_if_active", traced)
    reopened = graph.reopen_context(ctx.query, GM, support_only=True)
    assert selected(lane, reopened) == statements
    assert graph.read_selected(reopened, allowed, GM, historical_view=True) == assertions
    assert seen == [(ctx.query.authority.revision_id, allowed.assertion_ids)]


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
    original = history.open_record_assertions_if_active

    def traced(db, **options):
        seen.append(options["assertion_ids"])
        return original(db, **options)

    monkeypatch.setattr(history, "open_record_assertions_if_active", traced)

    def replay():
        return open_native_replay_assertion(
            service=None, principal=GM, world_id=lane.world.world_id, turn_id="turn",
            trace_id="trace", sequence=1, assertion_id=key,
        )

    opened = replay()
    assert seen == [(key,)]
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
    original = history.open_record_assertions_if_active

    @contextmanager
    def interrupted(db, **options):
        with original(db, **options) as row:
            if change == "identity":
                row = replace(row, results=(replace(row.results[0], requested_assertion_id="other"),))
            yield None if change == "storage" else row
        if change == "release":
            converted[3]("after-support")

    monkeypatch.setattr(history, "open_record_assertions_if_active", interrupted)
    key = ctx.query.assertion_matches[0].assertion_id
    with pytest.raises(ValueError):
        graph.read_selected(reopened, grant(ctx, (key,)), GM, historical_view=True)


@pytest.mark.parametrize("shared", [False, True])
def test_grant_keeps_one_source_budget_and_partial_siblings(
    native_core_dsn, application_state_dsn, tmp_path, monkeypatch, shared,
):
    from dataclasses import replace

    from tests.test_native_plan_assertions import NOW, query, transport, wk
    from tests.test_record_statement_write import (
        convert_lane, dungeonbuddy_dnd5e_custom_predicate_profile, dungeonbuddy_world_domain_contract,
    )
    from tests.test_source_statements import make_lane

    monkeypatch.setattr(history.native.config, "world_graph_authority_database_url", lambda: native_core_dsn)
    repo = history.native.repository()
    lane = make_lane(tmp_path, monkeypatch, repo=repo, multiple=True)
    space = lane.world.world_id
    receipt = repo.get_native_source_admission_receipt(space, lane.selection.source_admission_id)
    first, second = sorted(row.evidence_ref_id for row in receipt.bindings)
    runtime = transport.runtime(repo, dungeonbuddy_world_domain_contract(),
        dungeonbuddy_dnd5e_custom_predicate_profile(), now=NOW, operation_id="grant-budget")
    operations = (wk.UseExisting(lane.ids["B"], (
        wk.CreateFact("claim", "dnd5e:summary", wk.LiteralFactValue("B fled."),
                      replace(lane.meta, evidence_ref_ids=(first, second) if shared else (first,))),
        wk.CreateFact("name", "dnd5e:name", wk.LiteralFactValue("B the Scout"),
                      replace(lane.meta, evidence_ref_ids=(second,))),
    )),)
    saved = runtime.commit_prepared_change(
        runtime.prepare_change(wk.WorldChangeIntent(space, "fixture", operations)), confirmed_by=GM.subject,
    )
    ids = {row.client_op_id: row.durable_assertion_id for row in saved.assertion_results}
    ctx, _ = query(lane)
    allowed = grant(ctx, (ids["claim"], ids["name"]))

    def reserve(artifact, revision, proof, size):
        return not shared or proof.evidence_ref_id != first

    expected = graph.read_selected(ctx, allowed, GM, reserve_transfer=reserve)
    # Together the two spans would read the entire source. If the first
    # is declined, the later shared span still supports the second claim.
    assert expected[1] == (ids["claim" if shared else "name"],)
    assert len(expected[0]) == 1
    convert_lane(repo.record_database, space, saved.child_revision_id)
    monkeypatch.setattr(graph, "resolve_managed_world_binding", lambda _: ctx.binding)
    monkeypatch.setattr(repo, "_read_record_graph", lambda *_: pytest.fail("whole graph"))
    reopened = graph.reopen_context(ctx.query, GM, support_only=True)
    assert graph.read_selected(reopened, allowed, GM, reserve_transfer=reserve) == expected


def test_saved_answer_keeps_editable_destination_after_conversion(
    native_core_dsn, application_state_dsn, tmp_path, monkeypatch,
):
    from tests.test_source_statements import make_lane
    from tests.test_surface_native_authored_references import _check_exact_reopenable_citation

    monkeypatch.setattr(history.native.config, "world_graph_authority_database_url", lambda: native_core_dsn)
    # Seed the raw admission before Buddy intersects its GM-only source with
    # the current internal page policy. Reads use the host's projection.
    repo = history.native._GraphRepository(history.native.repository().record_database)
    lane = make_lane(tmp_path, monkeypatch, repo=repo, narrow=True, workspace_origin=True)
    _check_exact_reopenable_citation(lane, monkeypatch, workspace=True, after_conversion=True)


def test_destination_requires_one_exact_current_source(converted, monkeypatch):
    lane, source, _, advance = converted
    ctx = prepared(converted, monkeypatch)
    reopened = graph.reopen_context(ctx.query, GM, support_only=True)
    keys = tuple(sorted(row.evidence_ref_id for row in source.bindings))
    assert len(keys) == 2
    seen = []
    original = history.open_record_passage_if_active

    def traced(db, **options):
        seen.append(options["evidence_ref_id"])
        return original(db, **options)

    monkeypatch.setattr(history, "open_record_passage_if_active", traced)
    with history.cited_source(reopened, keys) as entry:
        assert entry.evidence_ref_ids == keys
        assert entry.source_artifact.source_artifact_id == source.source_artifact_id
        assert entry.source_revision.source_revision_id == source.source_revision_id
    assert tuple(seen) == keys
    with pytest.raises(ValueError, match="different sources"), history.cited_source(
        reopened, (keys[0], lane.meta.evidence_ref_ids[0]),
    ):
        pytest.fail("mixed destination")
    with pytest.raises(ValueError, match="unavailable"), history.cited_source(reopened, keys):
        advance("during-destination-check")


def _saved_query(converted, monkeypatch):
    from tests.test_record_statement_read import _prepared_plan_pair

    _, ctx, source = _prepared_plan_pair(converted, monkeypatch)
    monkeypatch.setattr(graph, "resolve_managed_world_binding", lambda _: ctx.binding)
    monkeypatch.setattr(graph, "prepare_query", lambda *_a, **_k: pytest.fail("repeated discovery"))
    return ctx, source


def _plan_recovery(ctx, source, *, deferred):
    from types import SimpleNamespace as NS
    from uuid import uuid4

    from application_state.agent_conversation.native_plan_graph_need import NativePlanGraphQuerySettledV1
    from apps.live_control_server.services.plan_graph_need_dispatch import settle_graph_need

    event = NativePlanGraphQuerySettledV1(
        event_id=uuid4(), sequence=3, started_event_id=uuid4(), query=ctx.query,
        source_authority=source.authority if deferred else None,
    )
    adapter = NS(
        fence=NS(turn=NS(graph_context_execution=NS(events=(event,)))), native_principal=GM,
        native_corpus_context=None if deferred else source,
        native_source_authority=None if deferred else source.authority,
        native_query_context=None, native_query=None,
    )

    def prepare(authority):
        assert deferred and authority == source.authority
        return source

    def resume():
        settle_graph_need(adapter, NS(choice="require_graph"), prepare_graph=prepare)

    return adapter, resume


@pytest.mark.parametrize("deferred", [False, True])
def test_settled_plan_reuses_the_corpus_without_search_or_a_second_catalog(converted, monkeypatch, deferred):
    from apps.live_control_server.services.agent_turn_service import _PolicyExecutionAdapter

    ctx, source = _saved_query(converted, monkeypatch)
    adapter, resume = _plan_recovery(ctx, source, deferred=deferred)
    if not deferred:
        from apps.live_control_server.services.plan_source_turn import prepare_turn_sources

        original = source
        world = source.authority.managed_world_id
        source, authority = prepare_turn_sources(
            world, GM, revision_id=original.authority.revision_id, repository=original.repository,
            resolve_identity=original.resolve_identity, resumed_plan=adapter.fence.turn.graph_context_execution,
        )
        assert authority == original.authority
        assert graph.pending_plan_query(world, ctx.query.question, source).authority == ctx.query.authority
        adapter.native_corpus_context = source
    resume()
    assert adapter.native_query == ctx.query
    assert adapter.native_corpus_context is source and adapter.native_source_authority == source.authority
    reopened = adapter.native_query_context
    assert graph.read_selected(reopened, grant(ctx), GM) == graph.read_selected(ctx, grant(ctx), GM)
    assert selected(converted[0], reopened) == selected(converted[0], ctx)
    adapter.fence.turn.attempt = 1
    budget = _PolicyExecutionAdapter.recap_transfer_budget.__get__(adapter)
    assert budget._access_for_recaps() is source.access


def test_unsettled_plan_keeps_discovery_catalog(monkeypatch):
    from types import SimpleNamespace as NS
    from apps.live_control_server.services import plan_source_turn

    marker = object()
    monkeypatch.setattr(plan_source_turn, "prepare", lambda *_a, **_k: marker)
    monkeypatch.setattr(plan_source_turn, "prepare_retained_sources",
                        lambda *_a, **_k: pytest.fail("lost pending discovery"))
    assert plan_source_turn.prepare_turn_sources("world", GM, revision_id="pin", resumed_plan=NS(events=())) is marker


@pytest.mark.parametrize("converted", ["saved-recap"], indirect=True)
def test_reclaimed_plan_restores_original_recap_span_without_graph_or_text(converted, monkeypatch):
    from types import SimpleNamespace as NS
    from uuid import uuid4

    from application_state.agent_conversation.native_plan_statements import NativePlanStatementReadObservedV1
    from application_state.agent_conversation.native_source_catalog import recap_coverage_limit
    from apps.live_control_server.services.agent_turn_service import _PolicyExecutionAdapter
    from tests.test_source_statements import BODY

    from apps.live_control_server.services.plan_source_turn import prepare_retained_sources

    ctx, original = _saved_query(converted, monkeypatch)
    source, authority = prepare_retained_sources(
        original.authority.managed_world_id, GM, revision_id=original.authority.revision_id,
        repository=original.repository, resolve_identity=original.resolve_identity,
    )
    assert authority == original.authority
    assert source.access.parsed.evidence_by_id == original.access.parsed.evidence_by_id
    (read,), unavailable = selected(converted[0], ctx)
    assert not unavailable
    support = read.support
    end = len(BODY.splitlines(keepends=True)[0].encode())
    assert support.clause_end_byte < end
    adapter, resume = _plan_recovery(ctx, source, deferred=True)
    turn = adapter.fence.turn
    turn.attempt = 2
    turn.graph_context_execution.events += (NativePlanStatementReadObservedV1(
        event_id=uuid4(), sequence=5, authorization_event_id=uuid4(), reads=(read,),
        unavailable_statement_ids=(), status="complete",
    ),)

    def forbidden(*args, **kwargs):
        pytest.fail("reclaim opened source text")

    view = type(source.access.source_view)
    for name in ("get_native_text_source", "get_native_text_sources", "read_native_evidence_spans"):
        monkeypatch.setattr(view, name, forbidden)
    resume()
    budget = _PolicyExecutionAdapter.recap_transfer_budget.__get__(adapter)
    pin = NS(source_classification="dungeonbuddy.source:session_recap",
             source_artifact_id=support.source_artifact_id, source_revision_id=support.source_revision_id,
             content_sha256=support.source_body_sha256, start_byte=0, end_byte=end)
    assert budget.covers_pin(pin)
    limit = recap_coverage_limit(read.source_body_bytes)
    suffix = NS(start_byte=end, end_byte=limit + 1)
    assert not budget.reserve(pin, pin, suffix, read.source_body_bytes)
    suffix.end_byte = limit
    assert budget.reserve(pin, pin, suffix, read.source_body_bytes)


def test_settled_plan_failure_publishes_neither_context(converted, monkeypatch):
    ctx, source = _saved_query(converted, monkeypatch)
    adapter, resume = _plan_recovery(ctx, source, deferred=True)
    converted[3]("new-source-after-reopening")
    with pytest.raises(ValueError, match="Reopened sources"):
        resume()
    assert adapter.native_corpus_context is adapter.native_source_authority is None
    assert adapter.native_query_context is adapter.native_query is None


def test_settled_build_preserves_saved_query_and_refreshes_only_the_corpus(converted, monkeypatch):
    from types import SimpleNamespace as NS
    from apps.live_control_server.services import build_pending_source as pending
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import _refresh_native_context

    ctx, source = _saved_query(converted, monkeypatch)
    authority = source.authority
    expected = selected(converted[0], ctx)
    assert converted[3]("unrelated-before-build-recovery") != authority.revision_id
    fresh = _refresh_native_context(source, authority=authority, principal=GM)
    assert fresh.authority.acquisition_epoch > authority.acquisition_epoch
    world = authority.managed_world_id
    observed = NS(managed_world_id=world, binding=source.binding, requested_or_observed_revision=authority.revision_id)
    turn = NS(world_id=world, graph_context_receipt=object(), graph_context_execution=object())
    saved = authority, ctx.query
    monkeypatch.setattr(pending, "uses_build_source_observation", lambda execution: execution is turn.graph_context_execution)
    monkeypatch.setattr(pending, "build_observations", lambda receipt: (observed, None))
    monkeypatch.setattr(pending, "observed_build_source", lambda *_: saved)
    calls = []

    def reopen(world_id, principal, *, revision_id, resolve_identity):
        from apps.live_control_server.services.plan_source_turn import prepare_retained_sources

        assert resolve_identity(world_id) == source.binding
        calls.append((world_id, principal, revision_id))
        return prepare_retained_sources(world_id, principal, revision_id=revision_id,
                                        repository=source.repository, resolve_identity=resolve_identity)

    def commit(action, *, reopen_source, authorize_current_access):
        assert action == "reopen_pending_build_source"
        assert authorize_current_access(None, turn, None)
        assert reopen_source(turn, saved) == saved
        assert authorize_current_access(None, turn, saved)
        return turn, False

    owner = pending.PendingBuildSourcePreparation(
        world_id=world, principal=GM, app_access=lambda *_: True, reopen_source=reopen,
        prepare_source=lambda *_a, **_k: pytest.fail("used discovery catalog"),
        resolve_identity=source.resolve_identity, resolve_query=lambda *_: pytest.fail("repeated discovery"),
    )
    adapter = NS(fence=NS(commit=commit), _broker_receipt=lambda: turn.graph_context_receipt,
                 _broker_execution=lambda: turn.graph_context_execution)
    assert owner.prepare(adapter)
    assert calls == [(world, GM, authority.revision_id)]
    reopened = adapter.native_corpus_context
    assert reopened.authority == fresh.authority and adapter.native_source_authority == authority
    assert reopened.access.parsed.evidence_by_id == source.access.parsed.evidence_by_id
    assert _refresh_native_context(reopened, authority=authority, principal=GM).authority == fresh.authority
    assert adapter.native_query == ctx.query
    assert selected(converted[0], adapter.native_query_context) == expected


def test_retained_catalog_rechecks_current_caller_before_refresh(converted, monkeypatch):
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import _refresh_native_context
    from apps.live_control_server.services import hosted_native_graph_access, plan_source_turn

    _, original = _saved_query(converted, monkeypatch)
    world = original.authority.managed_world_id
    revoked = False

    def check_access(principal, world_id):
        assert principal == GM and world_id == world
        if revoked:
            raise PermissionError("revoked")

    monkeypatch.setattr(hosted_native_graph_access, "require_explorer_access", check_access)
    current, authority = plan_source_turn.prepare_retained_sources(
        world, GM, revision_id=original.authority.revision_id,
        repository=original.repository, resolve_identity=original.resolve_identity,
    )
    assert authority == original.authority
    revoked = True
    with pytest.raises(PermissionError, match="revoked"):
        _refresh_native_context(current, authority=authority, principal=GM)


def test_graph_recovery_rejects_substituted_corpus(converted, monkeypatch):
    from dataclasses import replace

    ctx, source = _saved_query(converted, monkeypatch)
    for other in (
        None,
        replace(source, principal=object()),
        replace(source, authority=source.authority.model_copy(update={"revision_id": "other"})),
        replace(source, access=replace(source.access, revision_id="other")),
        replace(source, resolve_identity=lambda _: None),
    ):
        with pytest.raises(ValueError, match="source"):
            graph.reopen_settled_context(ctx.query, GM, other)
