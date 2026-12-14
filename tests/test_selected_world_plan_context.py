from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from fastapi import HTTPException
import pytest

from apps.live_control_server.routes import live
from apps.live_control_server.services.world_container_registry import create_world_container


def test_managed_plan_view_is_grounded_and_contains_no_c2_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = create_world_container(name="Of Conks")
    monkeypatch.setattr("apps.live_control_server.routes.live.repo_root", lambda: tmp_path)
    body = live.get_live_plan_view(world_id=world.world_id)
    assert body["schema_version"] == "dmb_managed_world_plan_context_v1"
    assert body["campaign_id"] == world.world_id
    assert body["world_id"] == world.world_id
    assert body["session"] == 0
    assert body["timeline"] == []
    assert body["derived_from"] == ["managed_world_container"]


def test_unknown_managed_plan_world_fails_before_legacy_packet(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("apps.live_control_server.routes.live.repo_root", lambda: tmp_path)
    monkeypatch.setattr(
        "apps.live_control_server.routes.live.load_session",
        lambda _base: pytest.fail("legacy C2 packet was loaded"),
    )
    with pytest.raises(HTTPException) as error:
        live.get_live_plan_view(world_id="unknown-world")
    assert error.value.status_code == 404


def test_managed_world_cannot_fall_through_to_live_session(monkeypatch):
    monkeypatch.setattr(live, "get_world_container", lambda world: SimpleNamespace(world_id=world))
    monkeypatch.setattr(live, "session_dir", lambda: pytest.fail("resolved a legacy session"))
    body = live.LiveQueryRequest(campaign_id="of-conks-cons-demo", session=1, text="Weather 7.")
    with pytest.raises(HTTPException) as error:
        live.post_live_query(body, request=None)
    assert error.value.status_code == 422


pytestmark = pytest.mark.usefixtures("application_state_dsn")
