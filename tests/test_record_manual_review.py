"""A manual review lists evidence for the exact saved page or recap only."""

import pytest
from dungeonmind.infrastructure.postgres import PostgresDatabase

from apps.live_control_server.integrations.dungeonmind import native_registry_source as native
from tests import test_native_recap_preparation as review
from tests.test_native_recap_preparation import lane, recap_context_lane, world_lane  # noqa: F401
from tests.test_native_recap_source_admission import native_core_dsn as native_core_dsn
from tests.test_record_statement_write import convert_lane


@pytest.fixture
def graph(native_core_dsn, monkeypatch):
    repo = native._GraphRepository(PostgresDatabase(native_core_dsn))
    monkeypatch.setattr(review, "InMemoryNativeSourceEvidenceRepository", lambda: repo)
    return repo


@pytest.mark.parametrize("recap", [False, True])
def test_context_survives_conversion(graph, request, monkeypatch, recap):
    if recap:
        case = request.getfixturevalue("recap_context_lane")
        admitted = case.admit()
        assert admitted.state == "admitted"
        post = case.post
    else:
        case = request.getfixturevalue("world_lane")

        def post():
            return case.client.post(
                "/api/live/extract-promote/native-worldbuilding-context",
                json={"managed_world_id": case.world.world_id, "run_id": case.body["run_id"],
                      "source_artifact_id": case.source.source_artifact_id, "source_sha256": case.source.content_sha256},
                headers={"Authorization": "Bearer " + review.TOKEN},
            )

    binding = native.binding
    monkeypatch.setattr(native, "binding", lambda world: dict(binding(world), managed_world_id=world))
    expected = post()
    assert expected.status_code == 200, expected.text
    assert bool(expected.json()["source_support"]) != recap
    space = review.SPACE_ID
    head = graph.get_head(space)
    convert_lane(graph.record_database, space, head.head_revision_id)

    def forbidden(*args, **kwargs):
        pytest.fail("manual review loaded the graph or World evidence catalog")

    monkeypatch.setattr(native, "access_context", forbidden)
    monkeypatch.setattr(type(graph), "get_revision", forbidden)
    actual = post()
    assert actual.status_code == 200, actual.text
    assert actual.json() == expected.json()
    assert graph.get_head(space) == head

    if recap:
        from types import SimpleNamespace
        from hashlib import sha256
        from dungeonmind.contracts.vnext.native_source import NativeTextEvidenceSpanRequestV1
        from apps.live_control_server.services import automatic_record_document as document

        raw = case.source.markdown.encode()
        end = raw.index(b"\r\n") + 2
        span = NativeTextEvidenceSpanRequestV1(
            client_ref="prefix", evidence_role="support", start_byte=0, end_byte=end,
            expected_slice_sha256=sha256(raw[:end]).hexdigest(),
        )
        bound = native.binding("managed")
        root = SimpleNamespace(
            space_id=space, state=admitted.state, admission_id=admitted.admission_id,
            source_artifact_id=admitted.source_artifact_id, source_revision_id=admitted.source_revision_id,
            evidence_ref_id=admitted.evidence_ref_id, body_sha256=admitted.app_body_sha256,
        )
        _, ids = document.register(graph, root, (span,), bound, document.current(graph, bound))
        changed = graph.get_head(space)
        refreshed = post()
        assert refreshed.status_code == 200, refreshed.text
        assert refreshed.json()["source_support"] == [{
            "evidence_ref_id": next(iter(ids)), "start_byte": 0, "end_byte": end, "text": raw[:end].decode(),
        }]
        assert graph.get_head(space) == changed

    else:
        from tests.page_fixtures import save_page

        preview = review.service._reviewable_preview

        def edit_after_lookup(data):
            save_page(case.tmp_path, case.record.document_id, "# Later writing before review returns\n")
            return preview(data)

        monkeypatch.setattr(review.service, "_reviewable_preview", edit_after_lookup)
        refused = post()
        assert refused.status_code == 409, refused.text
        assert "source_support" not in refused.text and case.evidence_id not in refused.text
        assert graph.get_head(space) == head
