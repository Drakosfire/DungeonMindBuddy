"""A saved page stays at its own admission across storage and head changes."""

from uuid import UUID

import pytest
from dungeonmind.infrastructure.postgres.record_source import RecordSourceCommand
from psycopg import Connection

from application_state.ingest.document_support_work import DocumentSupportWork
from apps.live_control_server.services.document_support_reconciliation import plan_document_support_changes
from tests.test_demo_j1_native_world_source_admission import _admit, _committed_source, native
from tests.test_native_recap_source_admission import native_core_dsn as native_core_dsn
from tests.test_record_statement_write import convert_lane


@pytest.mark.parametrize("lost", [False, True])
def test_saved_page_reopens_original_and_recovers_new_source(
    application_state_dsn, native_core_dsn, tmp_path, monkeypatch, lost,
):
    monkeypatch.setattr(native.config, "world_graph_authority_database_url", lambda: native_core_dsn)
    world, original = _committed_source(tmp_path)
    space = world.world_id
    first = _admit(tmp_path, original.document_id)
    repo = native._repository()
    convert_lane(native.records._database(repo), space, first.published_revision_id)
    _, page = _committed_source(tmp_path, world=world, provisioned=True, markdown="A new café.\n")
    calls = []
    dispatch = RecordSourceCommand.dispatch
    execute = Connection.execute

    def interrupted(self, database, intent):
        import psycopg
        from tests.application_state.test_purge_journal import _insert

        calls.append(intent)
        with psycopg.connect(application_state_dsn, autocommit=True) as conn:
            with pytest.raises(psycopg.errors.LockNotAvailable):
                _insert(conn, world.world_id, space, target_kind="world")
        dispatch(self, database, intent)
        if lost:
            raise ConnectionError("lost after commit")

    def bounded(conn, statement, *args, **kwargs):
        sql = " ".join(str(statement).lower().split())
        assert "jsonb_agg" not in sql and "select kind, record_id, body" not in sql
        return execute(conn, statement, *args, **kwargs)

    def forbidden(*args, **kwargs):
        pytest.fail("page admission reopened an entire graph")

    monkeypatch.setattr(Connection, "execute", bounded)
    monkeypatch.setattr(RecordSourceCommand, "dispatch", interrupted)
    monkeypatch.setattr(type(repo), "get_revision", forbidden)
    monkeypatch.setattr(native, "open_native_text_source_access_context", forbidden)
    monkeypatch.setattr(native, "publish_native_text_source_evidence", forbidden)
    assert _admit(tmp_path, original.document_id) == first
    saved = _admit(tmp_path, page.document_id)
    assert saved.state == "admitted" and saved.published_revision_id != first.published_revision_id
    body = native.get_committed_page_snapshot(tmp_path, page.document_id).markdown.encode()
    assert (saved.span_start_byte, saved.span_end_byte) == (0, len(body))
    assert native.get_native_world_source_status(tmp_path, page.document_id) == saved
    assert _admit(tmp_path, original.document_id) == first
    assert _admit(tmp_path, page.document_id) == saved
    assert len(calls) == 1
    work = DocumentSupportWork(space, UUID(page.document_id), 1, None, "deleted", None)
    change, = plan_document_support_changes(
        repo, native_world_id=space, work=work, saved_content_sha256=None,
    )
    assert change.reason == "deleted"
    assert change.admission.publication_receipt.publication_id == saved.admission_id
    repo.withdraw_native_source(
        space_id=space, source_artifact_id=saved.source_artifact_id,
        source_revision_id=saved.source_revision_id,
    )
    with pytest.raises(native.NativeWorldSourceAdmissionError):
        _admit(tmp_path, page.document_id)
    assert len(calls) == 1
    assert repo.get_head(space).head_revision_id == saved.published_revision_id
