"""Check that setup retains checkout ownership while an installer is still writing."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import time

import pytest


ROOT = Path(__file__).resolve().parents[1]


def test_setup_lock_survives_the_launcher_shell(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    work = tmp_path / "buddy"
    work.mkdir()
    shutil.copy2(ROOT / "run", work / "run")
    tools = tmp_path / "tools"
    tools.mkdir()
    for name, body in {
        "node": "printf 'v22.23.0\\n'",
        "npm": "exit 99",
        "uv": "touch install-ready; for ((i=0; i<400; i++)); do [[ -f install-release ]] && exit; sleep 0.02; done",
    }.items():
        binary = tools / name
        binary.write_text(f"#!/usr/bin/env bash\n{body}\n", encoding="utf-8")
        binary.chmod(0o700)

    monkeypatch.setenv("PATH", f"{tools}{os.pathsep}{os.environ['PATH']}")
    launcher = subprocess.Popen(
        ["bash", "run", "setup", "--offline"], cwd=work,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    lock_check = ["flock", "-n", str(work / ".run/launcher.lock"), "true"]
    try:
        deadline = time.monotonic() + 5
        while not (work / "install-ready").exists():
            assert launcher.poll() is None and time.monotonic() < deadline
            time.sleep(0.02)
        launcher.terminate()
        launcher.wait(timeout=5)
        assert subprocess.run(lock_check, check=False, timeout=5).returncode == 1
    finally:
        (work / "install-release").touch()
        if launcher.poll() is None:
            launcher.terminate()
            launcher.wait(timeout=5)
        subprocess.run(["flock", "-w", "5", lock_check[2], "true"], check=True, timeout=6)
