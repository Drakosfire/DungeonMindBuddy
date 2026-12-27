"""Mounted manual candidate review, publication and operation recovery."""

from copy import deepcopy

import pytest
from dungeonmind.infrastructure.postgres.record_add import RecordAddCommand

from apps.live_control_server.integrations.dungeonmind import native_registry_source as native
from tests import test_native_recap_preparation as review
from tests.test_native_recap_preparation import lane as lane
from tests.test_native_recap_preparation import world_lane as world_lane
from tests.test_record_manual_review import graph as graph
from tests.test_native_recap_source_admission import native_core_dsn as native_core_dsn
from tests.test_record_statement_write import convert_lane


@pytest.mark.parametrize("mode", ["world", "edited", "recap"])
def test_review_confirmation(graph, request, monkeypatch, mode, application_state_dsn):
    case = request.getfixturevalue("lane" if mode == "recap" else "world_lane")
    space = review.SPACE_ID
    binding = native.binding
    monkeypatch.setattr(native, "binding", lambda world: dict(binding(world), managed_world_id=world))
    parent = graph.get_head(space)
    calls = []
    dispatch = RecordAddCommand.dispatch

    def count(self, db, intent):
        from dungeonmind.domain.errors import PersistenceUnavailableError
        calls.append(intent.publication_id)
        dispatch(self, db, intent)
        if mode == "recap":
            raise PersistenceUnavailableError("Lost durable reply")

    def forbidden(*args, **kwargs):
        pytest.fail("opened a graph snapshot for manual review")

    def convert():
        convert_lane(graph.record_database, space, graph.get_head(space).head_revision_id)

    convert()
    monkeypatch.setattr(native, "access_context", forbidden)
    monkeypatch.setattr(type(graph), "get_revision", forbidden)
    monkeypatch.setattr(RecordAddCommand, "dispatch", count)
    response = case.post()
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "prepared"
    packet = {k: response.json()[k] for k in ("prepared", "envelope", "token")}
    assert graph.get_head(space) == parent and not calls
    wrong = deepcopy(packet)
    wrong["envelope"]["parent_context"]["source_epoch"] += 1
    assert review.confirm(case, wrong).status_code == 409
    if mode == "edited":
        from tests.page_fixtures import save_page

        save_page(case.tmp_path, case.record.document_id, "# Changed before saving\\n")
        assert review.confirm(case, packet).status_code == 409
        assert graph.get_head(space) == parent and not calls
        return
    from worldkeeper.integrations.dungeonmind.record_commit import (
        DungeonMindRecordCommitAuthority, RecordLookupUnavailable,
    )

    def unavailable(*args, **kwargs):
        raise RecordLookupUnavailable("lookup interrupted")

    with monkeypatch.context() as transient:
        transient.setattr(DungeonMindRecordCommitAuthority, "read_prepared_change", unavailable)
        retry = review.confirm(case, packet)
        assert retry.status_code == 503 and retry.json()["detail"]["retry_original_packet"]
        assert graph.get_head(space) == parent and not calls
    first = review.confirm(case, packet)
    assert first.status_code == 200, first.text
    child = graph.get_head(space)
    assert child != parent and child.head_revision_id == first.json()["result"]["child_revision_id"]
    monkeypatch.setattr(review.service, "_world_source", forbidden)
    replay = review.confirm(case, packet)
    assert replay.status_code == 200, replay.text
    assert replay.json()["recovered"] and replay.json()["result"] == first.json()["result"]
    assert graph.get_head(space) == child
    assert len(calls) == 1


def seed_archived_review(case, *, committed):
    from datetime import UTC, datetime
    from functools import partial

    from apps.live_control_server.models.native_recap_preparation import (
        NativeRecapPrepareRequest, NativeRecapReviewEnvelope, NativeWorldbuildingPrepareRequest,
    )

    graph, service = case.repo, review.service
    space = review.SPACE_ID
    model = NativeRecapPrepareRequest if case.run.source_domain == "recap" else NativeWorldbuildingPrepareRequest
    request = model.model_validate(case.body)
    bound = native.binding(request.managed_world_id)
    source, admitted = service._resolve_source(request, case.tmp_path, bound, case.data)
    context, access = native.access_context(graph, space)
    projector = partial(
        service.candidate_evidence_projector, source_prose=source.markdown,
        source_artifact_id=case.data.source_artifact.source_artifact_id, span_index=case.data.span_index,
    )
    domain = case.run.source_domain
    producer, operation = f"dungeonbuddy:reviewed-{domain}", f"{domain}-review:archived-fixture"
    desired, _ = service._intent(
        service._reviewable_preview(case.data), request.selections, space, getattr(request, "campaign_id", None), admitted, case.data, access,
        projector=projector, candidate_sha256=request.candidate_sha256, operation_id=operation, producer=producer,
    )
    runtime = review.transport.runtime(graph, case.domain, case.profile, now=datetime.now(UTC), operation_id=operation)
    prepared = runtime.prepare_change(desired)
    packet = review.transport.encode_prepared(prepared)
    envelope = NativeRecapReviewEnvelope(
        purpose=f"dmb_native_{domain}_confirm_v1", producer=producer, principal="local_operator",
        binding=bound, parent_context=context, review=request, prepared_change_id=operation,
        prepared_digest=review.transport.digest(packet), expires_at=prepared.prepared_at + service.PREPARE_TTL,
    ).model_dump(mode="json")
    archived = {"prepared": packet, "envelope": envelope, "token": service.sign_publication_intent(envelope)}
    saved = runtime.commit_prepared_change(prepared, confirmed_by="local_operator") if committed else None
    return archived, saved


@pytest.mark.parametrize("committed", [False, True])
def test_archived_worldbuilding_confirmation(graph, world_lane, monkeypatch, committed):
    case = world_lane
    space = review.SPACE_ID
    binding = native.binding
    monkeypatch.setattr(native, "binding", lambda world: dict(binding(world), managed_world_id=world))
    monkeypatch.setattr(native, "read_repository", lambda: graph)
    before = graph.get_head(space)
    refused = case.post()
    assert refused.status_code == 409, refused.text
    assert graph.get_head(space) == before
    archived, saved = seed_archived_review(case, committed=committed)
    parent = graph.get_head(space).head_revision_id
    assert review.confirm(case, archived).status_code == 409
    assert graph.get_head(space).head_revision_id == parent
    convert_lane(graph.record_database, space, parent)
    replay = review.confirm(case, archived)
    assert graph.get_head(space).head_revision_id == parent
    if saved is not None:
        assert replay.status_code == 200, replay.text
        assert replay.json()["recovered"]
        assert replay.json()["result"]["child_revision_id"] == saved.child_revision_id
        with monkeypatch.context() as interrupted:
            interrupted.setattr(graph, "get_prospective_publication", lambda *_: None)
            incomplete = review.confirm(case, archived)
            assert incomplete.status_code == 503, incomplete.text
            assert incomplete.json()["detail"]["retry_original_packet"]
        from dungeonmind.domain.errors import PersistenceIntegrityError

        def result_without_receipt(*_):
            raise PersistenceIntegrityError("prospective result exists without receipt")

        with monkeypatch.context() as interrupted:
            interrupted.setattr(graph, "get_prospective_publication", result_without_receipt)
            incomplete = review.confirm(case, archived)
            assert incomplete.status_code == 503, incomplete.text
            assert incomplete.json()["detail"]["retry_original_packet"]
        assert graph.get_head(space).head_revision_id == parent
    else:
        assert replay.status_code == 409, replay.text
        fresh = review.confirm(case, review.confirmation(case))
        assert fresh.status_code == 200, fresh.text


@pytest.mark.parametrize("lane", ["source_order"], indirect=True)
def test_manual_timeline(graph, lane, application_state_dsn, monkeypatch):  # noqa: F811
    from tests.test_native_recap_event_placement import _declare_campaign, _select

    _declare_campaign(lane, 1)
    _select(lane)
    binding = native.binding
    monkeypatch.setattr(native, "binding", lambda world: dict(binding(world), managed_world_id=world))
    space = review.SPACE_ID
    convert_lane(graph.record_database, space, graph.get_head(space).head_revision_id)

    def forbidden(*args, **kwargs):
        pytest.fail("timeline preparation loaded an entire graph")

    monkeypatch.setattr(type(graph), "get_revision", forbidden)
    packet = review.confirmation(lane)
    result = review.confirm(lane, packet)
    assert result.status_code == 200, result.text
    assert any(row["client_op_id"].startswith("placement:") for row in result.json()["result"]["assertion_results"])
    assert review.confirm(lane, packet).json()["result"] == result.json()["result"]


@pytest.mark.parametrize("change", ["head", "epoch"])
def test_stale_confirmation_allows_fresh_review(graph, lane, application_state_dsn, monkeypatch, change):  # noqa: F811
    from dungeonmind.infrastructure.postgres.record_source import RecordSourceCommand

    binding = native.binding
    monkeypatch.setattr(native, "binding", lambda world: dict(binding(world), managed_world_id=world))
    space = review.SPACE_ID
    db = graph.record_database
    parent = graph.get_head(space).head_revision_id
    convert_lane(db, space, parent)
    original = review.confirmation(lane)
    if change == "head":
        other = review.confirmation(lane)
        saved = review.confirm(lane, other)
        assert saved.status_code == 200, saved.text
    else:
        request = review.NativeTextSourceAdmissionV1(
            space_id=space, admission_id="different-source", expected_parent_revision_id=parent,
            created_at=lane.now, body_text=lane.text, expected_body_sha256=lane.digest,
            source_classification="dungeonbuddy.source:session_recap", authority="primary",
            visibility=review.META["visibility"],
            origin=dict(namespace="test.recap", object_id="another-session", revision_id="1"),
            spans=[lane.span("foreign", "support", 0, lane.first_end)],
        )
        command = RecordSourceCommand(request, lane.domain, lane.profile, lambda *_: True)
        command.dispatch(db, command.prepare(db))
    latest = graph.get_head(space)
    assert latest.head_revision_id != parent
    assert (review.service.document.current(graph, native.binding("managed")).source_epoch
            > lane.body["expected_source_authority_epoch"]) == (change == "epoch")
    rejected = review.confirm(lane, original)
    assert rejected.status_code == 409, rejected.text
    assert rejected.json()["detail"]["code"] == "native_recap_commit_stale"
    assert graph.get_head(space) == latest
    assert graph.get_publication_receipt(space, original["envelope"]["prepared_change_id"]) is None
