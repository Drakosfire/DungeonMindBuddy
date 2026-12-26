"""Publish one automatic object with several exact excerpts of a saved page."""

from hashlib import sha256
from dataclasses import replace
from types import SimpleNamespace

import psycopg
import pytest
from dungeonmind.application.vnext.builder import NATIVE_AUDIENCE_GRAPH_SCHEMA
from dungeonmind.contracts.vnext.native_source import NativeTextEvidenceSpanRequestV1
from dungeonmind.infrastructure.postgres.record_add import RecordAddCommand
from dungeonmind.infrastructure.postgres.record_extension import RecordExtensionCommand

from application_state.ingest.document_publication import PublicationCandidate, read_publication_candidates
from apps.live_control_server.services import automatic_markdown_publication as worker
from apps.live_control_server.services import automatic_record_document as document
from tests.test_demo_j1_native_world_source_admission import _admit, _committed_source, native
from tests.test_native_recap_source_admission import native_core_dsn as native_core_dsn
from tests.test_record_statement_write import convert_lane


def _span(body, text):
    start = body.index(text)
    return NativeTextEvidenceSpanRequestV1(
        client_ref=f"support:{start}:{start+len(text)}", start_byte=start, end_byte=start+len(text),
        evidence_role="support", expected_slice_sha256=sha256(text).hexdigest(),
    )


@pytest.mark.parametrize("converted", [True, False])
def test_automatic_document_retry(application_state_dsn, native_core_dsn, tmp_path, monkeypatch, converted):
    monkeypatch.setattr(native.config, "world_graph_authority_database_url", lambda: native_core_dsn)
    text = "Nera walks to the harbor.\n"
    world, page = _committed_source(tmp_path, markdown=text)
    space = world.world_id
    original = _admit(tmp_path, page.document_id)
    repo = worker.native.repository()
    convert_lane(repo.record_database, space, original.published_revision_id)
    if not converted:
        _, page = _committed_source(tmp_path, world=world, provisioned=True, markdown=text+"A new page.\n")
    admission = _admit(tmp_path, page.document_id)
    binding = worker.native.binding(space)
    fence = native.bind_native_source_write(
        tmp_path, page.document_id, expected_revision=admission.loaded_revision,
        expected_body_sha256=admission.body_sha256, expected_campaign_id=space,
        authorize_world=lambda *_: None,
    )
    with psycopg.connect(application_state_dsn) as conn:
        work_id, = conn.execute(
            "SELECT max(work_id) FROM ingest.document_revision_work WHERE source_id=%s", (page.document_id,)
        ).fetchone()
    assert work_id
    body = native.get_committed_page_snapshot(tmp_path, page.document_id).markdown.encode()
    spans = (_span(body, b"Nera"), _span(body,b"harbor"))
    def forbidden(*args, **kwargs):
        pytest.fail("document publication requested the full graph")
    monkeypatch.setattr(type(repo), "get_revision", forbidden)
    monkeypatch.setattr(worker.native, "access_context", forbidden)
    counts = []
    for command in (RecordAddCommand, RecordExtensionCommand):
        def dispatch(self, db, intent, original=command.dispatch):
            counts.append(intent.publication_id)
            return original(self, db, intent)
        monkeypatch.setattr(command, "dispatch", dispatch)
    worker.register_candidate_support(repo, admission, spans[:1], source_fence=fence)
    context, refs = worker.register_candidate_support(repo, admission, spans, source_fence=fence)
    assert len(refs) == 2
    assert (context,refs) == worker.register_candidate_support(repo, admission, spans, source_fence=fence)
    assert len(counts) == 2
    head = document.current(repo,binding)
    metadata = worker._metadata(refs,None, head.graph_schema == NATIVE_AUDIENCE_GRAPH_SCHEMA)
    person = SimpleNamespace(node_id="nera", node_type="character", label="Nera")
    operations = worker._node_operations(person,None,metadata,identity_scope=(), supported_summary=None)
    row = PublicationCandidate(work_id, "node","nera","test","Nera","deferred",0,{},binding["binding_version"])
    prepared = worker.prepare_automatic_candidate(repo, context,row,operations,refs,binding=binding,assessment={})
    with pytest.raises(ValueError, match="operation identity"):
        worker.commit_automatic_candidate(repo,replace(prepared, candidate_id="other"), binding=binding,source_fence=forbidden)
    from apps.live_control_server.services import automatic_markdown_commit as commit
    if not converted:
        _, other = _committed_source(tmp_path, world=world, provisioned=True, markdown="Unrelated page.\n")
        _admit(tmp_path, other.document_id)
        with pytest.raises(worker.AutomaticPublicationPinChanged):
            worker.commit_automatic_candidate(repo,prepared,binding=binding,source_fence=forbidden)
        assert len(counts) == 2
        deferred = worker._mark(prepared, "deferred", "native_pin_changed")
        context, same = worker.register_candidate_support(repo, admission, spans, source_fence=fence)
        assert same == refs
        prepared = worker.prepare_automatic_candidate(
            repo, context, deferred, operations, refs, binding=binding, assessment={},
        )
    with monkeypatch.context() as patch:
        def lost(row):
            raise ConnectionError("lost journal response")
        patch.setattr(commit,"save_publication_candidate",lost)
        with pytest.raises(ConnectionError, match="lost journal"):
            worker.commit_automatic_candidate(repo,prepared,binding=binding,source_fence=fence)
    assert len(counts) == 3
    packet = read_publication_candidates(work_id)["node","nera"]
    if converted:
        repo.withdraw_native_source(space_id=space, source_artifact_id=admission.source_artifact_id,
                                    source_revision_id=admission.source_revision_id)
    saved = worker.commit_automatic_candidate(repo,packet,binding=binding,source_fence=forbidden)
    assert saved.state == "published"
    assert worker._committed_endpoint(saved,person)[0]
    assert saved.payload["result"]["child_revision_id"] == repo.get_head(space).head_revision_id
    assert len(counts) == 3
