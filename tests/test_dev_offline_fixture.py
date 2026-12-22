"""Verify that reseeding preserves an existing synthetic Plan's working copy."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from apps.live_control_server.services.workspace_document_registry import (
    WorldOwnedPlanRecordV2,
    WorldOwnedPlanSnapshotV2,
)
from scripts import dev_offline_fixture as fixture


def test_reseed_preserves_even_an_empty_persisted_working_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    world_id = "lantern-harbor"
    snapshot = WorldOwnedPlanSnapshotV2(
        record=WorldOwnedPlanRecordV2(
            document_id=fixture.PLAN_ID, world_id=world_id, title=fixture.PLAN_TITLE,
            content_status="draft", revision=3, created_at="", updated_at="",
        ),
        markdown="", content_sha256="", file_fingerprint="postgres",
        file_exists=False, loaded_revision=3,
    )
    monkeypatch.setattr(fixture, "create_world_container", lambda **_: SimpleNamespace(world_id=world_id))
    monkeypatch.setattr(fixture, "get_workspace_document_snapshot", lambda *_: snapshot)

    def unexpected_prepare(**_) -> None:
        pytest.fail("Reseeding must preserve the persisted working copy")

    monkeypatch.setattr(fixture, "prepare_tiptap_markdown_write", unexpected_prepare)

    assert fixture.seed_fixture(tmp_path) == {
        "world_id": world_id, "plan_id": fixture.PLAN_ID, "plan_revision": 3,
    }
