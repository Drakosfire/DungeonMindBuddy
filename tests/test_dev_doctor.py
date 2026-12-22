"""Exercise the normal doctor entry point with disposable filesystem and tool fixtures."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def doctor_checkout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    work = tmp_path / "buddy"
    for name in ("run", "scripts/dev_doctor.py", "apps/pi-worker/package.json"):
        target = work / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)
    worker = work / "apps/pi-worker/dist/worker.mjs"
    worker.parent.mkdir()
    worker.write_text("// inert fixture\n", encoding="utf-8")
    server = tmp_path / "server"
    server.mkdir()
    (server / "app.py").write_text("raise AssertionError('doctor started the server')\n", encoding="utf-8")

    tools = tmp_path / "bin"
    tools.mkdir()
    node = json.loads((work / "apps/pi-worker/package.json").read_text())["engines"]["node"]
    scripts = {
        "node": f"printf '%s\\n' v{node}",
        "uv": "printf '%s\\n' /synthetic/python3.13",
        "ss": "printf '%s\\n' 'LISTEN 0 4096 127.0.0.1:5173 0.0.0.0:*'",
    }
    for executable in ("uv", "node", "npm", "curl", "flock", "setsid", "lsof", "ps", "ss"):
        path = tools / executable
        path.write_text(f"#!/bin/sh\n{scripts.get(executable, 'exit 99')}\n", encoding="utf-8")
        path.chmod(0o700)

    monkeypatch.setenv("PATH", f"{tools}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("DUNGEONMIND_SERVER_ROOT", str(server))
    monkeypatch.setenv("DUNGEONMIND_SERVER_PORT", "7860")
    monkeypatch.setenv("BUDDY_API_PORT", "8000")
    monkeypatch.setenv("BUDDY_UI_PORT", "5173")
    return work


def invoke_doctor(work: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", "run", "doctor", "--json"], cwd=work, text=True,
        capture_output=True, timeout=10, check=False,
    )


def test_doctor_reports_unverified_listener_without_starting_services(
    doctor_checkout: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL",
        "postgresql://synthetic:doctor-test-sentinel@127.0.0.1:1/doctor",
    )
    result = invoke_doctor(doctor_checkout)
    assert result.returncode == 0, result.stderr
    assert "doctor-test-sentinel" not in result.stdout + result.stderr
    report = json.loads(result.stdout)
    checks = {item["name"]: item for item in report["checks"]}
    assert report["status"] == "attention"
    assert checks["BUDDY_UI_PORT"]["status"] == "attention"
    assert "unverified ownership" in checks["BUDDY_UI_PORT"]["detail"]
    assert checks["BUDDY_API_PORT"]["status"] == "ok"
    assert not (doctor_checkout / ".run").exists()


def test_doctor_explains_conflicting_ports_and_missing_pi_bundle(
    doctor_checkout: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    (doctor_checkout / "apps/pi-worker/dist/worker.mjs").unlink()
    monkeypatch.setenv("BUDDY_API_PORT", "5173")
    result = invoke_doctor(doctor_checkout)
    assert result.returncode == 1, result.stderr
    report = json.loads(result.stdout)
    checks = {item["name"]: item for item in report["checks"]}
    assert report["status"] == "blocked"
    assert checks["ports"]["status"] == "blocked"
    assert "build" in checks["pi_worker"]["remedy"]
    assert not (doctor_checkout / ".run").exists()
