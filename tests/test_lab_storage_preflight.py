"""Exercise the lab launcher's capacity check without allocating on Projects."""

import os
from pathlib import Path
import subprocess


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run_local_lab.sh"


def launch(tmp_path, available, *, df_exit=0, slug="preflight-test", command=None):
    home = tmp_path / "home"
    (home / "Projects" / ".codex").mkdir(parents=True, exist_ok=True)
    tools = tmp_path / "bin"
    tools.mkdir(exist_ok=True)
    for name, body in {
        "findmnt": "printf '%s\\n' 48fa5d10-fe99-4557-9fc9-d8a2a4b41ac8",
        "df": f"printf 'Avail\\n%s\\n' '{available}'; exit {df_exit}",
    }.items():
        path = tools / name
        path.write_text(f"#!/bin/sh\n{body}\n")
        path.chmod(0o755)
    env = {**os.environ, "HOME": str(home), "PATH": f"{tools}:{os.environ['PATH']}"}
    result = subprocess.run(
        ["bash", str(SCRIPT), slug, "sh", "-c", command or 'touch "$TMPDIR"/started'],
        env=env, text=True, capture_output=True, check=False,
    )
    return result, home / "Projects" / ".codex" / slug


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


def test_tasks_share_cache_and_reuse_their_own_paths(tmp_path):
    command = 'printf "%s\\n%s\\n%s\\n" "$UV_CACHE_DIR" "$UV_PROJECT_ENVIRONMENT" "$TMPDIR"'
    first, one = launch(tmp_path, 10 * 1024**3, slug="first-task", command=command)
    second, two = launch(tmp_path, 10 * 1024**3, slug="second-task", command=command)
    resumed, _ = launch(tmp_path, 10 * 1024**3, slug="first-task", command=command)
    assert first.returncode == second.returncode == resumed.returncode == 0
    first_paths = first.stdout.splitlines()
    second_paths = second.stdout.splitlines()
    assert first_paths == resumed.stdout.splitlines()
    assert first_paths == [str(tmp_path / "home/Projects/.cache/uv"),
                           str(one / "cache/venv"), str(one / "scratch")]
    assert second_paths == [first_paths[0], str(two / "cache/venv"), str(two / "scratch")]


def test_shared_cache_rejects_symlink_redirect(tmp_path):
    projects = tmp_path / "home/Projects"
    projects.mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    (projects / ".cache").symlink_to(outside, target_is_directory=True)
    result, task = launch(tmp_path, 10 * 1024**3)
    assert result.returncode != 0
    assert "without symlink redirects" in result.stderr
    assert not task.exists()
    assert not (outside / "uv").exists()
