from __future__ import annotations

from pathlib import Path

import pytest

from apps.live_control_server.services.play_run_rebase import (
    PlayRunRebaseError,
    rebase_or_replay_play_run,
)
from apps.live_control_server.services.play_run_registry import get_play_run
from apps.live_control_server.services.play_run_reference_manifest import (
    PlayRunReferenceManifestError,
    get_play_run_reference_manifest,
)
from apps.live_control_server.services.workspace_document_registry import (
    get_workspace_document_snapshot,
)
from tests.application_state.play_runtime_helpers import (
    RUN_ID_A,
    SOURCE_MARKDOWN,
    SURVIVING_TARGET_MARKDOWN,
    V2_SOURCE_MARKDOWN,
    V2_SURVIVING_TARGET_MARKDOWN,
    commit_runbook_markdown,
    corrupt_play_run_manifest_document,
    create_committed_runbook,
    create_run,
    fetch_play_runtime_state,
    leftover_rebase_intent_path,
    playable_of,
    unknown_schema_manifest,
)


def _advance_to_surviving_target(root: Path, snapshot):
    commit_runbook_markdown(
        root,
        snapshot.record.document_id,
        SURVIVING_TARGET_MARKDOWN,
        snapshot.loaded_revision,
    )
    advanced = get_workspace_document_snapshot(root, snapshot.record.document_id)
    return playable_of(advanced)


def test_successful_rebase_moves_binding_and_manifest_once(
    tmp_path: Path, application_state_dsn: str
) -> None:
    snapshot = create_committed_runbook(tmp_path, markdown=SOURCE_MARKDOWN)
    created = create_run(tmp_path, snapshot)
    target_revision, target_sha = _advance_to_surviving_target(tmp_path, snapshot)
    rebased = rebase_or_replay_play_run(
        run_id=RUN_ID_A,
        expected_run_revision=created.run_revision,
        target_playable_revision=target_revision,
        target_playable_content_sha256=target_sha,
    )
    assert rebased.run_revision == created.run_revision + 1
    assert rebased.playable_revision == target_revision
    assert rebased.playable_content_sha256 == target_sha
    assert rebased.rebased_from_run_revision == created.run_revision
    manifest = get_play_run_reference_manifest(RUN_ID_A)
    assert manifest.playable_revision == target_revision
    assert manifest.playable_content_sha256 == target_sha
    assert not leftover_rebase_intent_path(tmp_path, RUN_ID_A).exists()


def test_rebase_exact_replay_does_not_mutate_again(
    tmp_path: Path, application_state_dsn: str
) -> None:
    snapshot = create_committed_runbook(tmp_path, markdown=SOURCE_MARKDOWN)
    created = create_run(tmp_path, snapshot)
    target_revision, target_sha = _advance_to_surviving_target(tmp_path, snapshot)
    first = rebase_or_replay_play_run(
        run_id=RUN_ID_A,
        expected_run_revision=created.run_revision,
        target_playable_revision=target_revision,
        target_playable_content_sha256=target_sha,
    )
    replayed = rebase_or_replay_play_run(
        run_id=RUN_ID_A,
        expected_run_revision=created.run_revision,
        target_playable_revision=target_revision,
        target_playable_content_sha256=target_sha,
    )
    assert replayed == first
    same_head = rebase_or_replay_play_run(
        run_id=RUN_ID_A,
        expected_run_revision=first.run_revision,
        target_playable_revision=target_revision,
        target_playable_content_sha256=target_sha,
    )
    assert same_head == first


@pytest.mark.parametrize("missing_manifest", [False, True])
def test_rebase_failure_before_commit_leaves_source_and_writes_no_intent(
    missing_manifest: bool,
    tmp_path: Path,
    application_state_dsn: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    snapshot = create_committed_runbook(tmp_path, markdown=SOURCE_MARKDOWN)
    created = create_run(tmp_path, snapshot)
    source_manifest = get_play_run_reference_manifest(RUN_ID_A)
    target_revision, target_sha = _advance_to_surviving_target(tmp_path, snapshot)

    from application_state.play import repository

    replace = repository.replace_manifest

    def explode(conn, manifest):
        if missing_manifest:
            conn.execute("DELETE FROM play.run_manifest WHERE run_id = %s", (manifest.run_id,))
            return replace(conn, manifest)
        raise RuntimeError("forced rebase manifest replace failure")

    monkeypatch.setattr("application_state.play.repository.replace_manifest", explode)
    error = PlayRunRebaseError if missing_manifest else RuntimeError
    message = "replace did not persist" if missing_manifest else "forced rebase manifest replace failure"
    with pytest.raises(error, match=message):
        rebase_or_replay_play_run(
            run_id=RUN_ID_A,
            expected_run_revision=created.run_revision,
            target_playable_revision=target_revision,
            target_playable_content_sha256=target_sha,
        )
    leftover = get_play_run(RUN_ID_A)
    assert leftover.playable_revision == created.playable_revision
    assert leftover.run_revision == created.run_revision
    assert leftover.rebased_from_run_revision is None
    assert get_play_run_reference_manifest(RUN_ID_A) == source_manifest
    assert not leftover_rebase_intent_path(tmp_path, RUN_ID_A).exists()


def test_stale_rebase_expected_revision_is_409(
    tmp_path: Path, application_state_dsn: str
) -> None:
    snapshot = create_committed_runbook(tmp_path, markdown=SOURCE_MARKDOWN)
    created = create_run(tmp_path, snapshot)
    target_revision, target_sha = _advance_to_surviving_target(tmp_path, snapshot)
    with pytest.raises(PlayRunRebaseError) as exc_info:
        rebase_or_replay_play_run(
            run_id=RUN_ID_A,
            expected_run_revision=created.run_revision + 3,
            target_playable_revision=target_revision,
            target_playable_content_sha256=target_sha,
        )
    assert exc_info.value.status_code == 409
    assert get_play_run(RUN_ID_A).run_revision == created.run_revision
    assert not leftover_rebase_intent_path(tmp_path, RUN_ID_A).exists()


def _assert_cross_grammar_rebase_is_terminal(
    tmp_path: Path,
    *,
    source_markdown: str,
    target_markdown: str,
) -> None:
    snapshot = create_committed_runbook(tmp_path, markdown=source_markdown)
    created = create_run(tmp_path, snapshot)
    source_manifest = get_play_run_reference_manifest(RUN_ID_A)
    commit_runbook_markdown(
        tmp_path,
        snapshot.record.document_id,
        target_markdown,
        snapshot.loaded_revision,
    )
    advanced = get_workspace_document_snapshot(tmp_path, snapshot.record.document_id)
    target_revision, target_sha = playable_of(advanced)
    with pytest.raises(PlayRunRebaseError) as exc_info:
        rebase_or_replay_play_run(
            run_id=RUN_ID_A,
            expected_run_revision=created.run_revision,
            target_playable_revision=target_revision,
            target_playable_content_sha256=target_sha,
        )
    assert exc_info.value.status_code == 409
    leftover = get_play_run(RUN_ID_A)
    assert leftover.playable_revision == created.playable_revision
    assert leftover.playable_content_sha256 == created.playable_content_sha256
    assert leftover.run_revision == created.run_revision
    assert leftover.rebased_from_run_revision is None
    assert get_play_run_reference_manifest(RUN_ID_A) == source_manifest
    assert not leftover_rebase_intent_path(tmp_path, RUN_ID_A).exists()


def test_v1_to_v2_rebase_is_fail_closed(tmp_path: Path, application_state_dsn: str) -> None:
    _assert_cross_grammar_rebase_is_terminal(
        tmp_path, source_markdown=SOURCE_MARKDOWN, target_markdown=V2_SOURCE_MARKDOWN
    )


def test_v2_to_v1_rebase_is_fail_closed(tmp_path: Path, application_state_dsn: str) -> None:
    _assert_cross_grammar_rebase_is_terminal(
        tmp_path, source_markdown=V2_SOURCE_MARKDOWN, target_markdown=SOURCE_MARKDOWN
    )


def test_same_grammar_v2_rebase_is_preserve_only(
    tmp_path: Path, application_state_dsn: str
) -> None:
    snapshot = create_committed_runbook(tmp_path, markdown=V2_SOURCE_MARKDOWN)
    created = create_run(tmp_path, snapshot)
    commit_runbook_markdown(
        tmp_path,
        snapshot.record.document_id,
        V2_SURVIVING_TARGET_MARKDOWN,
        snapshot.loaded_revision,
    )
    advanced = get_workspace_document_snapshot(tmp_path, snapshot.record.document_id)
    target_revision, target_sha = playable_of(advanced)
    rebased = rebase_or_replay_play_run(
        run_id=RUN_ID_A,
        expected_run_revision=created.run_revision,
        target_playable_revision=target_revision,
        target_playable_content_sha256=target_sha,
    )
    assert rebased.run_revision == created.run_revision + 1
    assert rebased.playable_revision == target_revision
    assert get_play_run_reference_manifest(RUN_ID_A).schema_version == (
        "dmb_play_run_reference_manifest_v2"
    )
    assert not leftover_rebase_intent_path(tmp_path, RUN_ID_A).exists()


def test_exact_rebase_replay_rejects_corrupt_stored_manifest(
    tmp_path: Path, application_state_dsn: str
) -> None:
    snapshot = create_committed_runbook(tmp_path, markdown=SOURCE_MARKDOWN)
    created = create_run(tmp_path, snapshot)
    target_revision, target_sha = _advance_to_surviving_target(tmp_path, snapshot)
    first = rebase_or_replay_play_run(
        run_id=RUN_ID_A,
        expected_run_revision=created.run_revision,
        target_playable_revision=target_revision,
        target_playable_content_sha256=target_sha,
    )
    manifest = get_play_run_reference_manifest(RUN_ID_A)
    cases = [
        {},
        unknown_schema_manifest(manifest.model_dump(mode="json", exclude_none=True)),
    ]
    for document in cases:
        corrupt_play_run_manifest_document(application_state_dsn, RUN_ID_A, document)
        before = fetch_play_runtime_state(application_state_dsn, RUN_ID_A)
        with pytest.raises(PlayRunRebaseError) as completed_exc:
            rebase_or_replay_play_run(
                run_id=RUN_ID_A,
                expected_run_revision=created.run_revision,
                target_playable_revision=target_revision,
                target_playable_content_sha256=target_sha,
            )
        assert completed_exc.value.status_code == 500
        with pytest.raises(PlayRunRebaseError) as same_head_exc:
            rebase_or_replay_play_run(
                run_id=RUN_ID_A,
                expected_run_revision=first.run_revision,
                target_playable_revision=target_revision,
                target_playable_content_sha256=target_sha,
            )
        assert same_head_exc.value.status_code == 500
        with pytest.raises(PlayRunReferenceManifestError) as manifest_exc:
            get_play_run_reference_manifest(RUN_ID_A)
        assert manifest_exc.value.status_code == 500
        leftover = fetch_play_runtime_state(application_state_dsn, RUN_ID_A)
        assert leftover == before
        assert leftover["run"]["run_revision"] == first.run_revision
        assert leftover["run"]["playable_revision_n"] == first.playable_revision
        assert leftover["run"]["playable_content_sha256"] == first.playable_content_sha256
        assert leftover["run"]["rebased_from_run_revision"] == created.run_revision
        assert leftover["manifest"]["manifest"] == document
        assert leftover["manifest"]["playable_revision_n"] == first.playable_revision
        assert not leftover_rebase_intent_path(tmp_path, RUN_ID_A).exists()
