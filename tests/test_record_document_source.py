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


def _seed_snapshot(monkeypatch, root, document_id):
    from tests.historical_saved_page import install_historical_page_writer

    with monkeypatch.context() as historical:
        install_historical_page_writer(historical)
        historical.setattr(native, "_genesis_repository", lambda repo: repo)
        return _admit(root, document_id)


def test_unconverted_graph_declines_new_saved_page_without_loading_its_snapshot(
    application_state_dsn, native_core_dsn, tmp_path, monkeypatch,
):
    monkeypatch.setattr(native.config, "world_graph_authority_database_url", lambda: native_core_dsn)
    world, original = _committed_source(tmp_path)
    first = _seed_snapshot(monkeypatch, tmp_path, original.document_id)
    assert _admit(tmp_path, original.document_id) == first
    _, page = _committed_source(tmp_path, world=world, provisioned=True, markdown="Another page.\n")
    repo = native._repository()
    parent = repo.get_head(first.space_id)

    def forbidden(*args, **kwargs):
        pytest.fail("New saved-page admission tried to load or write a snapshot")

    monkeypatch.setattr(type(repo), "get_revision", forbidden)
    monkeypatch.setattr(native, "publish_native_text_source_evidence", forbidden)
    with pytest.raises(native.NativeWorldSourceAdmissionError) as failure:
        _admit(tmp_path, page.document_id)
    assert failure.value.code == "native_revision_missing"
    assert repo.get_head(first.space_id) == parent


@pytest.mark.parametrize("lost", [False, True])
def test_saved_page_reopens_original_and_recovers_new_source(
    application_state_dsn, native_core_dsn, tmp_path, monkeypatch, lost,
):
    monkeypatch.setattr(native.config, "world_graph_authority_database_url", lambda: native_core_dsn)
    world, original = _committed_source(tmp_path)
    space = world.world_id
    first = _seed_snapshot(monkeypatch, tmp_path, original.document_id)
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


def test_competing_record_publication_retries_the_same_campaign_page(
    application_state_dsn, native_core_dsn, tmp_path, monkeypatch,
):
    from dataclasses import replace

    from dungeonmind.domain.errors import PersistenceUnavailableError

    monkeypatch.setattr(native.config, "world_graph_authority_database_url", lambda: native_core_dsn)
    world, original = _committed_source(tmp_path)
    space = world.world_id
    first = _seed_snapshot(monkeypatch, tmp_path, original.document_id)
    repo = native._repository()
    convert_lane(native.records._database(repo), space, first.published_revision_id)
    _, page = _committed_source(
        tmp_path, world=world, provisioned=True, markdown="A campaign page.\n", campaign_id="a-campaign",
    )
    snapshot = native.get_committed_page_snapshot(tmp_path, page.document_id)
    attempts = []
    dispatch = RecordSourceCommand.dispatch

    def compete(self, database, intent):
        if not attempts:
            other = replace(self, request=self.request.model_copy(update={
                "admission_id": "source:competing",
                "origin": self.request.origin.model_copy(update={"object_id": "other"}),
            }), authorize=lambda *_: True)
            dispatch(other, database, other.prepare(database))
        attempts.append(self.request)
        dispatch(self, database, intent)

    monkeypatch.setattr(RecordSourceCommand, "dispatch", compete)
    saved = native.admit_native_world_source(
        tmp_path, page.document_id, expected_revision=snapshot.loaded_revision,
        expected_body_sha256=snapshot.content_sha256, expected_campaign_id="a-campaign",
    )
    assert saved.state == "admitted"
    before, after = attempts
    assert before.expected_parent_revision_id != after.expected_parent_revision_id
    assert before.model_copy(update={"expected_parent_revision_id": after.expected_parent_revision_id}) == after
    assert repo.get_head(space).head_revision_id == saved.published_revision_id

    with pytest.raises(native.NativeWorldSourceAdmissionError) as missing:
        native._descriptors(repo, space, "revision:missing")
    assert missing.value.status_code == 409 and missing.value.code == "native_revision_missing"

    def unavailable(*_):
        raise PersistenceUnavailableError("offline")

    monkeypatch.setattr(native.records, "metadata", unavailable)
    with pytest.raises(native.NativeWorldSourceAdmissionError) as offline:
        native._descriptors(repo, space, saved.published_revision_id)
    assert offline.value.status_code == 503 and offline.value.code == "authority_unavailable"


def test_reserved_world_continues_after_an_ordinary_record_admission(
    application_state_dsn, native_core_dsn, tmp_path, monkeypatch,
):
    from dungeonmind.infrastructure.postgres.record_first_publication import PostgresFirstPublicationRepository

    monkeypatch.setattr(native.config, "world_graph_authority_database_url", lambda: native_core_dsn)
    world, original = _committed_source(tmp_path, provisioned=True)
    first = _seed_snapshot(monkeypatch, tmp_path, original.document_id)
    repo = native._repository()
    convert_lane(native.records._database(repo), first.space_id, first.published_revision_id)
    _, previous = _committed_source(tmp_path, world=world, provisioned=True, markdown="Before upgrade.\n")
    # Reproduce the prior application, which always used the ordinary record writer.
    with monkeypatch.context() as old:
        old.setattr(PostgresFirstPublicationRepository, "accepts_source", lambda *_: False)
        saved = _admit(tmp_path, previous.document_id)
    assert native.get_world_container(world.world_id).native_graph_binding.status == "provisioning"
    _, page = _committed_source(tmp_path, world=world, provisioned=True, markdown="After upgrade.\n")

    def forbidden(*args, **kwargs):
        pytest.fail("reserved record admission reopened a full graph")

    monkeypatch.setattr(type(repo), "get_revision", forbidden)
    monkeypatch.setattr(native, "publish_native_text_source_evidence", forbidden)
    result = _admit(tmp_path, page.document_id)
    assert result.state == "admitted" and result.published_revision_id != saved.published_revision_id
    assert _admit(tmp_path, page.document_id) == result
    assert _admit(tmp_path, previous.document_id) == saved
    assert native.get_world_container(world.world_id).native_graph_binding.status == "provisioning"
