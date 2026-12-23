"""Guard disposable database lease cleanup without touching Docker."""

import json
from pathlib import Path

import pytest

from scripts import dev_app_database


@pytest.fixture
def lease_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    state = tmp_path / "state"
    state.mkdir(mode=0o700)
    (state / "owner.json").write_text("fixture", encoding="utf-8")
    monkeypatch.setattr(dev_app_database, "STATE", state)
    monkeypatch.setattr(dev_app_database, "inspect_owned", lambda *_: None)
    return state


def test_symlinked_dotenv_cannot_remove_external_file(
    lease_directory: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    other = tmp_path / "outside"
    other.mkdir()
    protected = other / ".env"
    protected.write_text("owned by another workspace\n", encoding="utf-8")
    (lease_directory / "environment").symlink_to(other, target_is_directory=True)
    monkeypatch.setattr(dev_app_database, "read_owner", lambda *_: {"allocation": "confirmed"})

    with pytest.raises(ValueError, match="environment directory cannot be a symlink"):
        dev_app_database.operate("down", Path("/fixture/docker.sock"))

    assert protected.read_text(encoding="utf-8") == "owned by another workspace\n"
    assert (lease_directory / "owner.json").is_file()


def test_unconfirmed_allocation_retains_the_lease(
    lease_directory: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(dev_app_database, "read_owner", lambda *_: {"allocation": "unconfirmed"})

    with pytest.raises(RuntimeError, match="allocation is unconfirmed"):
        dev_app_database.operate("down", Path("/fixture/docker.sock"))

    assert (lease_directory / "owner.json").is_file()


def test_start_does_not_race_a_pending_teardown(
    lease_directory: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(dev_app_database, "checkout_revision", lambda: "fixture-revision")
    monkeypatch.setattr(dev_app_database, "read_owner", lambda *_: {"removal_requested": True})

    with pytest.raises(RuntimeError, match="lease is being removed"):
        dev_app_database.operate("start", Path("/fixture/docker.sock"))

    assert (lease_directory / "owner.json").is_file()


def test_down_recovers_after_late_discovery_and_interrupted_removal(
    lease_directory: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    receipt = lease_directory / "owner.json"
    receipt.write_text(json.dumps({"allocation": "unconfirmed"}), encoding="utf-8")
    container_id = "a" * 64
    observations = iter(({"Id": container_id}, None))
    monkeypatch.setattr(dev_app_database, "inspect_owned", lambda *_: next(observations))
    monkeypatch.setattr(dev_app_database, "read_owner", lambda path, _: json.loads(path.read_text()))

    def lost_removal_reply(socket: Path, *args: str, lock_fd: int) -> None:
        assert args == ("rm", "-f", container_id)
        assert lock_fd > 0
        raise RuntimeError("removal response lost")

    monkeypatch.setattr(dev_app_database, "docker", lost_removal_reply)
    with pytest.raises(RuntimeError, match="removal response lost"):
        dev_app_database.operate("down", Path("/fixture/docker.sock"))

    assert json.loads(receipt.read_text()) == {
        "allocation": "confirmed", "container": container_id, "removal_requested": True,
    }
    assert dev_app_database.operate("down", Path("/fixture/docker.sock"))["status"] == "removed"
    assert not receipt.exists()


def test_focused_tests_require_an_owned_lease(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    state = tmp_path / "absent"
    monkeypatch.setattr(dev_app_database, "STATE", state)
    selectors = ["tests/application_state/test_application_state_authority.py::test_isolation_rejects_world_authority_dsn"]

    with pytest.raises(ValueError, match="Start this checkout's disposable App database"):
        dev_app_database.operate("test", Path("/fixture/docker.sock"), selectors)

    assert not state.exists()


def test_container_client_rejects_a_port_outside_the_lease(monkeypatch: pytest.MonkeyPatch) -> None:
    owner = {"port": 55432}
    monkeypatch.setattr(dev_app_database, "read_owner", lambda *_: owner)
    monkeypatch.setattr(dev_app_database, "running_container", lambda *_: {"Id": "a" * 64})

    def forbidden_exec(*args, **kwargs):
        pytest.fail("Port mismatch reached Docker exec")

    monkeypatch.setattr(dev_app_database.subprocess, "run", forbidden_exec)
    with pytest.raises(ValueError, match="Test database port differs"):
        dev_app_database.run_container_postgres_client(
            Path("/fixture/docker.sock"), 5432, ["pg_dump"], {}, 1,
        )
