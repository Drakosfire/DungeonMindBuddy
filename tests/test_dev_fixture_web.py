"""Verify fixture web cleanup stays inside the recorded workspace lease."""

import json
from pathlib import Path

import pytest

from scripts import dev_fixture_web as web


@pytest.fixture
def lease(tmp_path, monkeypatch):
    state = tmp_path / ".run" / "dev-fixture-web"
    state.mkdir(mode=0o700, parents=True)
    receipt = state / "owner.json"
    monkeypatch.setattr(web, "ROOT", tmp_path)
    monkeypatch.setattr(web, "STATE", state)
    monkeypatch.setattr(web, "RECEIPT", receipt)
    owner = {
        "schema": web.SCHEMA, "checkout": str(tmp_path),
        "work": "web-abcdefgh", "revision": "fixture-revision", "token": "fixture-token",
    }
    web.private_write(receipt, json.dumps(owner))
    return owner


def test_down_recovers_only_recorded_scratch(lease):
    owned = web.STATE / lease["work"]
    neighbor = web.STATE / "web-ijklmnop"
    owned.mkdir(mode=0o700)
    neighbor.mkdir(mode=0o700)
    (owned / "index.html").write_text("owned")

    assert web.inspect_runtime("down") == {"status": "stopped"}
    assert not owned.exists()
    assert neighbor.is_dir()
    assert not web.RECEIPT.exists()


def test_down_rejects_symlinked_scratch(lease, tmp_path: Path):
    outside = tmp_path / "outside-fixture"
    outside.mkdir(mode=0o700)
    (outside / "witness").write_text("outside")
    (web.STATE / lease["work"]).symlink_to(outside, target_is_directory=True)

    with pytest.raises(ValueError, match="directory cannot be a symlink"):
        web.inspect_runtime("down")

    assert (outside / "witness").read_text() == "outside"
    assert web.RECEIPT.exists()


def test_old_stop_request_does_not_affect_replacement_lease(lease):
    own = web.STATE / lease["work"]
    own.mkdir(mode=0o700)
    replacement = {**lease, "token": "new-token"}
    web.private_write(web.RECEIPT, json.dumps(replacement))
    (own / "stop").write_text(lease["token"])

    assert web.down(lease) == {"status": "stopped"}
    assert own.is_dir()
    assert not web.stop_requested(own, replacement)
