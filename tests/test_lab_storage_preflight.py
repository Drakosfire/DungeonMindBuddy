"""Exercise the lab launcher's capacity check without allocating on Projects."""

import os
from pathlib import Path
import subprocess


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run_local_lab.sh"


def launch(tmp_path, available, *, df_exit=0):
    home = tmp_path / "home"
    (home / "Projects" / ".codex").mkdir(parents=True)
    tools = tmp_path / "bin"
    tools.mkdir()
    for name, body in {
        "findmnt": "printf '%s\\n' 48fa5d10-fe99-4557-9fc9-d8a2a4b41ac8",
        "df": f"printf 'Avail\\n%s\\n' '{available}'; exit {df_exit}",
    }.items():
        path = tools / name
        path.write_text(f"#!/bin/sh\n{body}\n")
        path.chmod(0o755)
    env = {**os.environ, "HOME": str(home), "PATH": f"{tools}:{os.environ['PATH']}"}
    result = subprocess.run(
        ["bash", str(SCRIPT), "preflight-test", "sh", "-c", 'touch "$TMPDIR"/started'],
        env=env, text=True, capture_output=True, check=False,
    )
    return result, home / "Projects" / ".codex" / "preflight-test"


def test_lab_refuses_to_allocate_below_reserve(tmp_path):
    result, task = launch(tmp_path, 10 * 1024**3 - 1)
    assert result.returncode != 0
    assert "requires at least" in result.stderr
    assert not task.exists()


def test_lab_starts_at_reserve(tmp_path):
    result, task = launch(tmp_path, 10 * 1024**3)
    assert result.returncode == 0, result.stderr
    assert (task / "scratch" / "started").exists()


def test_lab_refuses_when_capacity_is_unknown(tmp_path):
    result, task = launch(tmp_path, "unknown")
    assert result.returncode != 0
    assert not task.exists()


def test_lab_refuses_when_df_fails(tmp_path):
    result, task = launch(tmp_path, 10 * 1024**3, df_exit=1)
    assert result.returncode != 0
    assert not task.exists()
