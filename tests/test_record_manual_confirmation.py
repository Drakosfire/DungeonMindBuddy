"""Mounted manual candidate review, publication and operation recovery."""

from copy import deepcopy

import pytest
from dungeonmind.infrastructure.postgres.record_add import RecordAddCommand

from apps.live_control_server.integrations.dungeonmind import native_registry_source as native
from tests import test_native_recap_preparation as review
from tests.test_native_recap_preparation import lane, world_lane  # noqa: F401
from tests.test_record_manual_review import graph as graph
from tests.test_native_recap_source_admission import native_core_dsn as native_core_dsn
from tests.test_record_statement_write import convert_lane


@pytest.mark.parametrize("mode", ["world", "edited", "recap", "converted"])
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

    if mode != "converted":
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
    if mode != "converted":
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
    if mode == "converted":
        convert()
    monkeypatch.setattr(review.service, "_world_source", forbidden)
    replay = review.confirm(case, packet)
    assert replay.status_code == 200, replay.text
    assert replay.json()["recovered"] and replay.json()["result"] == first.json()["result"]
    assert graph.get_head(space) == child
    assert len(calls) == (0 if mode == "converted" else 1)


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
