from __future__ import annotations

import time
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from apps.live_control_server.main import create_app
from apps.live_control_server.services.play_run_registry import (
    PlayRunRegistryError,
    create_or_replay_play_run,
)
from apps.live_control_server.services.tiptap_markdown_write import (
    TiptapMarkdownWriteCommitRequest,
    TiptapMarkdownWritePrepareRequest,
    commit_tiptap_markdown_write,
    prepare_tiptap_markdown_write,
)
from apps.live_control_server.services.workspace_document_registry import (
    WorkspaceDocumentRegistryError,
    create_workspace_document,
    get_committed_playable_revision,
    get_workspace_document_snapshot,
    list_workspace_documents,
)
from application_state.errors import ApplicationStateConflictError, ApplicationStateNotFoundError


RUN_ID_A = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, application_state_dsn: str) -> TestClient:
    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AUTH_MODE", "local_operator")
    monkeypatch.setattr(
        "apps.live_control_server.routes.workspace_documents.repo_root",
        lambda: tmp_path,
    )
    monkeypatch.setattr(
        "apps.live_control_server.routes.play_runs.repo_root",
        lambda: tmp_path,
        raising=False,
    )
    return TestClient(create_app(), client=("127.0.0.1", 50000))


def _tiptap_commit(root: Path, document_id: str, markdown: str, expected_revision: int) -> None:
    prepared = prepare_tiptap_markdown_write(
        root=root,
        request=TiptapMarkdownWritePrepareRequest(
            document_id=document_id,
            markdown=markdown,
            expected_revision=expected_revision,
        ),
    )
    assert prepared.writer_ok
    assert prepared.writer_confirm_token
    commit_tiptap_markdown_write(
        root=root,
        request=TiptapMarkdownWriteCommitRequest(
            document_id=document_id,
            markdown=markdown,
            writer_confirm_token=prepared.writer_confirm_token,
            expected_revision=expected_revision,
        ),
    )


def test_create_commit_reload_and_file_absent(
    tmp_path: Path, client: TestClient, application_state_dsn: str
) -> None:
    created = client.post(
        "/api/live/workspace-documents",
        json={"title": "AS2 Runbook", "campaign_id": "longmont-c2", "kind": "runbook"},
    )
    assert created.status_code == 200, created.text
    body = created.json()
    document_id = body["document_id"]
    revision = body["revision"]
    runbook_path = tmp_path / "out" / "workspace" / "runbooks" / f"{document_id}.md"
    assert not runbook_path.exists()

    markdown = "# Gate\n\nDurable postgres runbook.\n"
    _tiptap_commit(tmp_path, document_id, markdown, revision)
    assert not runbook_path.exists()
    lock_dir = tmp_path / "out" / "registries" / ".locks"
    assert not lock_dir.exists()

    snapshot = client.get(f"/api/live/workspace-documents/{document_id}/snapshot")
    assert snapshot.status_code == 200, snapshot.text
    payload = snapshot.json()
    assert payload["markdown"] == markdown
    assert payload["file_exists"] is False
    assert payload["file_fingerprint"] == "postgres"
    assert payload["record"]["content_status"] == "committed"

    current = client.get(f"/api/live/workspace-documents/{document_id}/committed-revision")
    assert current.status_code == 200, current.text
    committed = current.json()
    assert committed["revision_n"] == 1
    assert committed["markdown"] == markdown
    assert committed["has_divergent_working_copy"] is False
    assert committed["object_revision"] != committed["revision_n"] or committed["object_revision"] >= 1


def test_historical_revision_survives_newer_commit(
    tmp_path: Path, application_state_dsn: str
) -> None:
    from application_state.content.service import (
        commit_runbook,
        create_runbook,
        exact_committed_revision,
    )

    created = create_runbook(title="North Gate", campaign_id="longmont-c2")
    first, first_revision = commit_runbook(
        str(created.work_object_id),
        "# revision one\n",
        expected_revision=created.object_revision,
    )
    assert first_revision.revision_n == 1
    second, second_revision = commit_runbook(
        str(first.work_object_id),
        "# revision two\n",
        expected_revision=first.object_revision,
    )
    assert second_revision.revision_n == 2
    assert first_revision.world_id is None
    loaded = exact_committed_revision(str(created.work_object_id), 1, kind="runbook")
    assert loaded.work_revision.revision_n == 1
    assert loaded.work_revision.world_id is None
    assert loaded.work_revision.markdown == "# revision one\n"
    assert loaded.work_revision.work_revision_id == first_revision.work_revision_id
    current = get_committed_playable_revision(str(created.work_object_id))
    assert current.revision_n == 2
    assert current.markdown == "# revision two\n"


def test_object_revision_can_advance_while_revision_n_stays(
    application_state_dsn: str,
) -> None:
    from application_state.content.service import (
        autosave_runbook,
        commit_runbook,
        create_runbook,
        current_committed_revision,
    )

    created = create_runbook(title="CAS vs Playable", campaign_id="longmont-c2")
    committed_obj, revision = commit_runbook(
        str(created.work_object_id),
        "# committed N\n",
        expected_revision=created.object_revision,
    )
    assert revision.revision_n == 1
    drafted = autosave_runbook(
        str(committed_obj.work_object_id),
        "# unsaved draft\n",
        expected_revision=committed_obj.object_revision,
    )
    assert drafted.object_revision == committed_obj.object_revision + 1
    current = current_committed_revision(str(created.work_object_id), kind="runbook")
    assert current.work_revision.revision_n == 1
    assert current.work_revision.markdown == "# committed N\n"
    assert current.has_divergent_working_copy is True
    assert current.work_object.object_revision == drafted.object_revision


def test_revision_reads_skip_draft_text_and_reuse_the_current_pin(
    application_state_dsn, monkeypatch,
):
    import psycopg
    from application_state.content import service

    book = service.create_runbook(title="Read count", campaign_id="longmont-c2")
    ident = str(book.work_object_id)
    service.commit_runbook(ident, "First")
    _, latest = service.commit_runbook(ident, "Second")
    execute = psycopg.Cursor.execute
    queries = []

    def track(cursor, query, *args, **kwargs):
        if isinstance(query, str):
            queries.append(query.lower())
        return execute(cursor, query, *args, **kwargs)

    monkeypatch.setattr(psycopg.Cursor, "execute", track)
    for state in ("clean", "dirty", "absent"):
        if state == "dirty":
            service.autosave_runbook(ident, "Draft " * 10000)
        elif state == "absent":
            with psycopg.connect(application_state_dsn) as conn:
                conn.execute("DELETE FROM content.working_copy WHERE work_object_id = %s",
                             (book.work_object_id,))
        for pin in (None, 2, 1):
            queries.clear()
            result = (service.current_committed_revision(ident) if pin is None
                      else service.exact_committed_revision(ident, pin))
            assert result.has_divergent_working_copy is (state == "dirty")
            if pin != 1:
                assert result.work_revision == latest
            assert not any("from content.working_copy" in q and "markdown" in q for q in queries)
            assert sum("from content.work_revision" in q for q in queries) == (2 if pin == 1 else 1)


def test_divergent_working_copy_blocks_start_run_but_not_existing_run_n(
    tmp_path: Path, application_state_dsn: str
) -> None:
    from application_state.content.service import autosave_runbook, commit_runbook, create_runbook

    created = create_runbook(title="Playable N", campaign_id="longmont-c2")
    obj, revision = commit_runbook(
        str(created.work_object_id),
        "# bound bytes\n",
        expected_revision=created.object_revision,
    )
    run = create_or_replay_play_run(
        run_id=RUN_ID_A,
        playable_artifact_id=str(created.work_object_id),
        expected_playable_revision=revision.revision_n,
        expected_playable_content_sha256=revision.content_sha256,
    )
    assert run.playable_revision == 1
    autosave_runbook(
        str(obj.work_object_id),
        "# divergent draft\n",
        expected_revision=obj.object_revision,
    )
    with pytest.raises(PlayRunRegistryError) as start_exc:
        create_or_replay_play_run(
            run_id="bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
            playable_artifact_id=str(created.work_object_id),
            expected_playable_revision=1,
            expected_playable_content_sha256=revision.content_sha256,
        )
    assert start_exc.value.status_code == 409
    exact = get_committed_playable_revision(
        str(created.work_object_id),
        revision_n=run.playable_revision,
        expected_sha256=run.playable_content_sha256,
    )
    assert exact.revision_n == 1
    assert exact.markdown == "# bound bytes\n"


def test_missing_historical_revision_fails_closed(application_state_dsn: str) -> None:
    from application_state.content.service import commit_runbook, create_runbook, exact_committed_revision

    created = create_runbook(title="No fabricated history", campaign_id="longmont-c2")
    commit_runbook(
        str(created.work_object_id),
        "# only revision 1\n",
        expected_revision=created.object_revision,
    )
    with pytest.raises(ApplicationStateNotFoundError, match="historical revision bytes were never retained"):
        exact_committed_revision(str(created.work_object_id), 16, kind="runbook")


def test_tiptap_exact_commit_replay_returns_existing_revision(
    tmp_path: Path, application_state_dsn: str
) -> None:
    from application_state.content import repository as repo
    from application_state.unit_of_work import unit_of_work

    created = create_workspace_document(
        tmp_path, title="Tiptap runbook replay", campaign_id="longmont-c2", kind="runbook"
    )
    markdown = "# exact adapter replay\n"
    prepared = prepare_tiptap_markdown_write(
        root=tmp_path,
        request=TiptapMarkdownWritePrepareRequest(
            document_id=created.document_id,
            markdown=markdown,
            expected_revision=created.revision,
        ),
    )
    request = TiptapMarkdownWriteCommitRequest(
        document_id=created.document_id,
        markdown=markdown,
        writer_confirm_token=prepared.writer_confirm_token or "",
        expected_revision=created.revision,
    )
    first = commit_tiptap_markdown_write(root=tmp_path, request=request)
    replay = commit_tiptap_markdown_write(root=tmp_path, request=request)
    assert replay.committed_revision == first.committed_revision
    assert replay.normalized_content_sha256 == first.normalized_content_sha256
    with unit_of_work(application_state_dsn) as conn:
        assert repo.next_revision_n(conn, UUID(created.document_id)) == 2
    committed = get_committed_playable_revision(created.document_id)
    assert committed.revision_n == 1
    locator = f"runbook:{created.document_id}"
    assert prepared.target_relpath == locator
    assert prepared.target_display_path == locator
    assert first.target_relpath == locator
    assert first.target_display_path == locator
    assert first.committed_record.target_relpath is None
    assert not first.target_relpath.startswith("out/workspace/")


def test_unwritable_lock_path_is_not_required(
    tmp_path: Path, application_state_dsn: str
) -> None:
    created = create_workspace_document(
        tmp_path, title="No flock", campaign_id="longmont-c2", kind="runbook"
    )
    _tiptap_commit(tmp_path, created.document_id, "# unlocked\n", created.revision)
    lock_dir = tmp_path / "out" / "registries" / ".locks"
    assert not lock_dir.exists()
    snapshot = get_workspace_document_snapshot(tmp_path, created.document_id)
    assert snapshot.file_exists is False


def test_runbook_fails_closed_when_app_state_is_down(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL", raising=False)
    with pytest.raises(WorkspaceDocumentRegistryError) as excinfo:
        create_workspace_document(
            tmp_path,
            title="Runbook",
            campaign_id="longmont-c2",
            kind="runbook",
        )
    assert excinfo.value.status_code == 503


def test_worldbuilding_fails_closed_when_app_state_is_down(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, application_state_dsn: str
) -> None:
    from application_state.world_catalog.service import create_world

    world_id = create_world(name="Page outage witness").record.world_id
    metadata = dict(title="Lore", campaign_id=None, world_id=world_id,
                    kind="worldbuilding_source", source_domain="worldbuilding",
                    document_class="lore", authority_state="draft",
                    visibility_state="internal")
    created = create_workspace_document(tmp_path, **metadata)
    markdown = "# Lore\n\nDatabase-owned outage witness.\n"
    _tiptap_commit(tmp_path, created.document_id, markdown, created.revision)
    snapshot = get_workspace_document_snapshot(tmp_path, created.document_id)
    assert snapshot.record.world_id == world_id
    assert snapshot.record.kind == "worldbuilding_source"
    assert snapshot.markdown == markdown
    assert snapshot.file_exists is False
    assert not list(tmp_path.rglob("*.md"))

    monkeypatch.delenv("DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL", raising=False)
    for operation in (
        lambda: create_workspace_document(tmp_path, **metadata),
        lambda: list_workspace_documents(tmp_path, world_id=world_id, kind="worldbuilding_source"),
        lambda: get_workspace_document_snapshot(tmp_path, created.document_id),
    ):
        with pytest.raises(WorkspaceDocumentRegistryError) as excinfo:
            operation()
        assert excinfo.value.status_code == 503
    assert not list(tmp_path.rglob("*.md"))
    assert not list(tmp_path.rglob("workspace_documents.json"))


def test_cas_conflict_one_success(application_state_dsn: str) -> None:
    from application_state.content.service import commit_runbook, create_runbook

    created = create_runbook(title="CAS", campaign_id="longmont-c2")
    first, first_revision = commit_runbook(
        str(created.work_object_id), "# one\n", expected_revision=created.object_revision
    )
    with pytest.raises(ApplicationStateConflictError):
        commit_runbook(
            str(created.work_object_id),
            "# two\n",
            expected_revision=created.object_revision,
        )
    replay, replay_revision = commit_runbook(
        str(first.work_object_id),
        "# one\n",
        expected_revision=first.object_revision,
    )
    assert replay_revision.content_sha256 == first_revision.content_sha256
    assert replay.object_revision == first.object_revision


def test_postgres_document_and_run_latency(tmp_path: Path, application_state_dsn: str) -> None:
    from application_state.world_catalog.service import create_world

    world_id = create_world(name="Storage latency witness").record.world_id
    markdown = "# latency witness\n"
    page = create_workspace_document(
        tmp_path,
        title="Durable Page",
        campaign_id=None,
        world_id=world_id,
        kind="worldbuilding_source",
        source_domain="worldbuilding",
        document_class="lore",
        authority_state="draft",
        visibility_state="internal",
    )
    plan = create_workspace_document(
        tmp_path, title="Plan", campaign_id="longmont-c2", kind="plan"
    )
    runbook = create_workspace_document(
        tmp_path, title="Runbook", campaign_id="longmont-c2", kind="runbook"
    )
    for document in (page, plan, runbook):
        prepare = TiptapMarkdownWritePrepareRequest(
            document_id=document.document_id,
            markdown=markdown,
            expected_revision=document.revision,
        )
        started = time.perf_counter()
        prepared = prepare_tiptap_markdown_write(root=tmp_path, request=prepare)
        prepared_at = time.perf_counter()
        assert prepared.writer_confirm_token
        commit = TiptapMarkdownWriteCommitRequest(
            document_id=document.document_id,
            markdown=markdown,
            writer_confirm_token=prepared.writer_confirm_token,
            expected_revision=document.revision,
        )
        committing = time.perf_counter()
        committed = commit_tiptap_markdown_write(root=tmp_path, request=commit)
        committed_at = time.perf_counter()
        snapshot = get_workspace_document_snapshot(tmp_path, document.document_id)
        loaded_at = time.perf_counter()
        assert snapshot.markdown == markdown
        assert snapshot.content_sha256 == committed.normalized_content_sha256
        print(
            f"postgres {document.kind} prepare_ms={(prepared_at - started) * 1000:.1f} "
            f"commit_ms={(committed_at - committing) * 1000:.1f} "
            f"load_ms={(loaded_at - committed_at) * 1000:.1f}"
        )

    started = time.perf_counter()
    current = get_committed_playable_revision(runbook.document_id)
    current_at = time.perf_counter()
    historical = get_committed_playable_revision(
        runbook.document_id, revision_n=current.revision_n
    )
    historical_at = time.perf_counter()
    assert historical.markdown == current.markdown == markdown

    def admit_run():
        return create_or_replay_play_run(
            run_id=RUN_ID_A,
            playable_artifact_id=runbook.document_id,
            expected_playable_revision=current.revision_n,
            expected_playable_content_sha256=current.content_sha256,
        )

    creating = time.perf_counter()
    created = admit_run()
    created_at = time.perf_counter()
    replayed = admit_run()
    replayed_at = time.perf_counter()
    assert replayed == created
    assert created.playable_artifact_id == runbook.document_id
    assert created.playable_revision == current.revision_n
    assert created.playable_content_sha256 == current.content_sha256
    print(
        f"postgres runbook current_revision_ms={(current_at - started) * 1000:.1f} "
        f"exact_revision_ms={(historical_at - current_at) * 1000:.1f} "
        f"create_run_ms={(created_at - creating) * 1000:.1f} "
        f"replay_run_ms={(replayed_at - created_at) * 1000:.1f}"
    )


def test_plan_and_runbook_mutations_reject_wrong_kind(application_state_dsn: str) -> None:
    from application_state.content.service import (
        autosave_plan,
        autosave_runbook,
        commit_plan,
        commit_runbook,
        create_plan,
        create_runbook,
        update_plan_metadata,
        update_runbook_metadata,
    )
    from application_state.errors import ApplicationStateValidationError

    plan = create_plan(title="Plan", campaign_id="longmont-c2")
    runbook = create_runbook(title="Runbook", campaign_id="longmont-c2")
    plan_id = str(plan.work_object_id)
    runbook_id = str(runbook.work_object_id)

    with pytest.raises(ApplicationStateValidationError, match="kind mismatch"):
        autosave_plan(runbook_id, "# no\n")
    with pytest.raises(ApplicationStateValidationError, match="kind mismatch"):
        commit_plan(runbook_id, "# no\n")
    with pytest.raises(ApplicationStateValidationError, match="kind mismatch"):
        update_plan_metadata(runbook_id, title="hijack")
    with pytest.raises(ApplicationStateValidationError, match="kind mismatch"):
        autosave_runbook(plan_id, "# no\n")
    with pytest.raises(ApplicationStateValidationError, match="kind mismatch"):
        commit_runbook(plan_id, "# no\n")
    with pytest.raises(ApplicationStateValidationError, match="kind mismatch"):
        update_runbook_metadata(plan_id, title="hijack")


def test_pathless_runbook_prepare_and_commit_receipts_agree(
    tmp_path: Path, application_state_dsn: str
) -> None:
    created = create_workspace_document(
        tmp_path, title="Pathless", campaign_id="longmont-c2", kind="runbook"
    )
    assert created.target_relpath is None
    markdown = "# pathless runbook\n"
    prepared = prepare_tiptap_markdown_write(
        root=tmp_path,
        request=TiptapMarkdownWritePrepareRequest(
            document_id=created.document_id,
            markdown=markdown,
            expected_revision=created.revision,
        ),
    )
    committed = commit_tiptap_markdown_write(
        root=tmp_path,
        request=TiptapMarkdownWriteCommitRequest(
            document_id=created.document_id,
            markdown=markdown,
            writer_confirm_token=prepared.writer_confirm_token or "",
            expected_revision=created.revision,
        ),
    )
    locator = f"runbook:{created.document_id}"
    assert prepared.target_relpath == locator
    assert committed.target_relpath == locator
    assert committed.target_display_path == locator
    assert committed.committed_record.target_relpath is None
    assert "out/workspace/" not in committed.target_relpath
    fake = tmp_path / "out" / "workspace" / "runbook" / f"{created.document_id}.md"
    assert not fake.exists()


def test_world_runbook_revision_owner_is_pinned_to_exact_revision(
    application_state_dsn: str,
) -> None:
    from application_state.content.service import (
        commit_runbook,
        create_world_runbook,
        exact_committed_revision,
    )
    from application_state.content.types import sha256_utf8
    from application_state.errors import (
        ApplicationStateConflictError,
        ApplicationStateNotFoundError,
        ApplicationStateValidationError,
    )

    created = create_world_runbook(title="World Runbook", world_id="demo-world-a")
    first, first_revision = commit_runbook(
        str(created.work_object_id),
        "# first runbook revision\n",
        expected_revision=created.object_revision,
    )
    assert first.world_id == "demo-world-a"
    assert first.campaign_id is None
    assert first.target_session is None
    assert first_revision.world_id == "demo-world-a"

    _, second_revision = commit_runbook(
        str(first.work_object_id),
        "# second runbook revision\n",
        expected_revision=first.object_revision,
    )
    assert second_revision.revision_n == 2
    assert second_revision.world_id == "demo-world-a"

    historical = exact_committed_revision(
        str(created.work_object_id),
        1,
        kind="runbook",
        expected_sha256=sha256_utf8("# first runbook revision\n"),
        expected_world_id="demo-world-a",
    )
    assert historical.work_revision.work_revision_id == first_revision.work_revision_id
    assert historical.work_revision.work_object_id == created.work_object_id
    assert historical.work_revision.world_id == "demo-world-a"
    assert historical.work_revision.markdown == "# first runbook revision\n"

    with pytest.raises(ApplicationStateValidationError, match="expected_sha256"):
        exact_committed_revision(
            str(created.work_object_id),
            1,
            kind="runbook",
        )

    with pytest.raises(ApplicationStateConflictError, match="selected World"):
        exact_committed_revision(
            str(created.work_object_id),
            1,
            kind="runbook",
            expected_sha256=sha256_utf8("# first runbook revision\n"),
            expected_world_id="demo-world-b",
        )
    with pytest.raises(ApplicationStateConflictError, match="SHA mismatch"):
        exact_committed_revision(
            str(created.work_object_id),
            1,
            kind="runbook",
            expected_sha256=sha256_utf8("# wrong bytes\n"),
            expected_world_id="demo-world-a",
        )
    with pytest.raises(ApplicationStateNotFoundError, match="never retained"):
        exact_committed_revision(
            str(created.work_object_id),
            3,
            kind="runbook",
            expected_sha256=sha256_utf8("# missing revision\n"),
        )


def test_world_runbook_scope_rejects_blank_or_mixed_owner(
    application_state_dsn: str,
) -> None:
    from application_state.content.service import create_world_runbook, create_work_object
    from application_state.errors import ApplicationStateValidationError

    with pytest.raises(ApplicationStateValidationError, match="world_id is required"):
        create_world_runbook(title="Invalid", world_id="  ")
    with pytest.raises(ApplicationStateValidationError, match="cannot also have campaign_id"):
        create_work_object(
            kind="runbook",
            title="Invalid",
            campaign_id="campaign-a",
            world_id="demo-world-a",
        )
    with pytest.raises(ApplicationStateValidationError, match="cannot have target_session"):
        create_work_object(
            kind="runbook",
            title="Invalid",
            campaign_id=None,
            world_id="demo-world-a",
            target_session=2,
        )


def test_repository_and_database_reject_mismatched_revision_world_owner(
    application_state_dsn: str,
) -> None:
    import psycopg

    from application_state.config import load_runtime_dsn
    from application_state.content import repository as repo
    from application_state.content.service import create_world_runbook
    from application_state.content.types import WorkRevision, sha256_utf8
    from application_state.errors import ApplicationStateIntegrityError
    from application_state.unit_of_work import unit_of_work

    obj = create_world_runbook(title="Owner guard", world_id="demo-world-a")
    markdown = "# invalid owner\n"
    bad_revision = WorkRevision(
        work_revision_id=UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc"),
        work_object_id=obj.work_object_id,
        world_id="demo-world-b",
        revision_n=1,
        markdown=markdown,
        content_sha256=sha256_utf8(markdown),
        created_at=repo.now_utc(),
    )
    dsn = load_runtime_dsn()
    with unit_of_work(dsn) as conn:
        with pytest.raises(ApplicationStateIntegrityError, match="does not match"):
            repo.insert_work_revision(conn, bad_revision)

    with pytest.raises(psycopg.errors.RaiseException, match="does not match"):
        with unit_of_work(dsn) as conn:
            conn.execute(
                """
                INSERT INTO content.work_revision (
                    work_revision_id, work_object_id, world_id, revision_n,
                    markdown, content_sha256, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    bad_revision.work_revision_id,
                    bad_revision.work_object_id,
                    bad_revision.world_id,
                    bad_revision.revision_n,
                    bad_revision.markdown,
                    bad_revision.content_sha256,
                    bad_revision.created_at,
                ),
            )
