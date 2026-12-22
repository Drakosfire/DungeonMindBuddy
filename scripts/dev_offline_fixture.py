"""Seed one source-controlled World and Plan through Buddy's App services."""

from __future__ import annotations

from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from apps.live_control_server.services.tiptap_markdown_write import (
    TiptapMarkdownWriteCommitRequest,
    TiptapMarkdownWritePrepareRequest,
    commit_tiptap_markdown_write,
    prepare_tiptap_markdown_write,
)
from apps.live_control_server.services.workspace_document_registry import (
    WorkspaceDocumentRegistryError,
    WorldOwnedPlanSnapshotV2,
    create_world_owned_plan_v2,
    get_workspace_document_snapshot,
)
from apps.live_control_server.services.world_container_registry import create_world_container


WORLD_NAME = "Lantern Harbor"
PLAN_TITLE = "At the Quay"
PLAN_ID = str(uuid5(NAMESPACE_URL, "dungeonmindbuddy.dev/lantern-harbor/plan-v1"))
MARKDOWN = "# At the Quay\n\nA lantern keeper waits with a sealed ledger.\n"


def seed_fixture(root: Path) -> dict:
    world = create_world_container(name=WORLD_NAME)
    try:
        snapshot = get_workspace_document_snapshot(root, PLAN_ID)
    except WorkspaceDocumentRegistryError as exc:
        if exc.status_code != 404:
            raise
        create_world_owned_plan_v2(
            root, world_id=world.world_id, title=PLAN_TITLE, first_save_document=PLAN_ID,
        )
        snapshot = get_workspace_document_snapshot(root, PLAN_ID)

    if not isinstance(snapshot, WorldOwnedPlanSnapshotV2) or snapshot.record.world_id != world.world_id:
        raise ValueError("The fixture identity does not belong to a Plan owned by this World")
    # A persisted autosave is also projected as a draft and increments the
    # object revision. Only initialize an untouched allocation, including
    # one left by an interrupted first seed.
    if (
        snapshot.record.status == "active"
        and snapshot.record.content_status == "draft"
        and snapshot.loaded_revision == 1
        and not snapshot.markdown
    ):
        scope = {
            "scope_mode": "world", "document_id": PLAN_ID, "world_id": world.world_id,
            "title": snapshot.record.title, "markdown": MARKDOWN,
        }
        prepared = prepare_tiptap_markdown_write(
            root=root, request=TiptapMarkdownWritePrepareRequest(
                schema_version="dmb_tiptap_markdown_write_prepare_v2",
                expected_revision=snapshot.loaded_revision, read_only_prepare=True, **scope,
            ),
        )
        if not prepared.writer_ok or not prepared.writer_confirm_token:
            raise RuntimeError("The fixture Plan could not be prepared")
        committed = commit_tiptap_markdown_write(
            root=root, request=TiptapMarkdownWriteCommitRequest(
                schema_version="dmb_tiptap_markdown_write_commit_v2",
                expected_revision=prepared.registry_revision,
                writer_confirm_token=prepared.writer_confirm_token, **scope,
            ),
        )
        if not committed.writer_ok:
            raise RuntimeError("The fixture Plan could not be committed")
        snapshot = get_workspace_document_snapshot(root, PLAN_ID)
    return {
        "world_id": world.world_id,
        "plan_id": PLAN_ID,
        "plan_revision": snapshot.loaded_revision,
    }
