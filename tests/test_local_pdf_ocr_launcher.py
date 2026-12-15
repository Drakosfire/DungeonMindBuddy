from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest


HELPER = Path(__file__).resolve().parents[1] / "scripts" / "local_pdf_ocr_env.sh"


def _layout(tmp_path: Path, *, nested: bool = False) -> tuple[Path, Path, Path, Path]:
    projects = tmp_path / "Projects"
    workspace = projects / "DungeonOverMind" if nested else tmp_path / "workspace"
    buddy = projects / ".codex" / "pdf-gold-baseline" / "DungeonMindBuddy" if nested else workspace / "DungeonMindBuddy"
    python = workspace / "RulesIngestion" / ".venv-deepseek-ocr2" / "bin" / "python"
    command = workspace / "GenerationEngine" / "GenerationEngine" / "scripts" / "run_local_ocr.py"
    revision = "a" * 40
    checkpoint = projects / ".cache" / "huggingface" / "hub" / "models--deepseek-ai--DeepSeek-OCR-2" / "snapshots" / revision
    buddy.mkdir(parents=True)
    python.parent.mkdir(parents=True)
    python.write_text("#!/bin/sh\n")
    python.chmod(0o755)
    command.parent.mkdir(parents=True)
    command.write_text("# local OCR worker\n")
    (checkpoint.parent.parent / "refs").mkdir(parents=True)
    (checkpoint.parent.parent / "refs" / "main").write_text(f"{revision}\n")
    checkpoint.mkdir(parents=True)
    return buddy, python, command, checkpoint


def _configure(buddy: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    script = f'source "{HELPER}"; configure_local_pdf_ocr "{buddy}"; printf "%s\n" "${{BUDDY_OCR_PYTHON-}}" "${{BUDDY_OCR_COMMAND-}}" "${{BUDDY_OCR_CHECKPOINT-}}"'
    return subprocess.run(["bash", "-e", "-u", "-o", "pipefail", "-c", script], check=True, timeout=10, capture_output=True, text=True, env=env)


def test_launcher_discovers_existing_local_ocr_2_assets(tmp_path: Path) -> None:
    buddy, python, command, checkpoint = _layout(tmp_path)
    env = {"PATH": os.environ["PATH"]}
    env["DUNGEONMIND_WORKSPACE_ROOT"] = str(buddy.parent)
    env["DUNGEONMIND_PROJECTS_ROOT"] = str(tmp_path / "Projects")

    result = _configure(buddy, env)

    assert result.stdout.splitlines() == [str(python), str(command), str(checkpoint)]
    assert "cached DeepSeek OCR 2 model" in result.stderr


def test_launcher_finds_project_assets_from_nested_codex_checkout(tmp_path: Path) -> None:
    buddy, python, command, checkpoint = _layout(tmp_path, nested=True)
    env = {"PATH": os.environ["PATH"]}

    result = _configure(buddy, env)

    assert result.stdout.splitlines() == [str(python), str(command), str(checkpoint)]
    assert "cached DeepSeek OCR 2 model" in result.stderr


def test_launcher_accepts_cached_revision_without_final_newline(tmp_path: Path) -> None:
    buddy, python, command, checkpoint = _layout(tmp_path)
    ref = checkpoint.parent.parent / "refs" / "main"
    ref.write_text("a" * 40)
    env = {"PATH": os.environ["PATH"]}
    env["DUNGEONMIND_WORKSPACE_ROOT"] = str(buddy.parent)
    env["DUNGEONMIND_PROJECTS_ROOT"] = str(tmp_path / "Projects")

    result = _configure(buddy, env)

    assert result.stdout.splitlines() == [str(python), str(command), str(checkpoint)]
    assert "cached DeepSeek OCR 2 model" in result.stderr


def test_launcher_keeps_explicit_local_ocr_overrides(tmp_path: Path) -> None:
    buddy, _, _, _ = _layout(tmp_path)
    override_root = tmp_path / "override"
    python = override_root / "python"
    command = override_root / "worker.py"
    checkpoint = override_root / "checkpoint"
    python.parent.mkdir(parents=True)
    python.write_text("#!/bin/sh\n")
    python.chmod(0o755)
    command.write_text("# custom worker\n")
    checkpoint.mkdir()
    env = {"PATH": os.environ["PATH"]}
    env.update({
        "BUDDY_OCR_PYTHON": str(python),
        "BUDDY_OCR_COMMAND": str(command),
        "BUDDY_OCR_CHECKPOINT": str(checkpoint),
    })

    result = _configure(buddy, env)

    assert result.stdout.splitlines() == [str(python), str(command), str(checkpoint)]
    assert "cached DeepSeek OCR 2 model" in result.stderr


def test_launcher_disables_incomplete_or_unpinned_local_cache(tmp_path: Path) -> None:
    buddy, _, _, _ = _layout(tmp_path)
    env = {"PATH": os.environ["PATH"]}
    env["DUNGEONMIND_WORKSPACE_ROOT"] = str(buddy.parent)
    env["DUNGEONMIND_PROJECTS_ROOT"] = str(tmp_path / "Projects")
    ref = tmp_path / "Projects" / ".cache" / "huggingface" / "hub" / "models--deepseek-ai--DeepSeek-OCR-2" / "refs" / "main"
    ref.write_text("../untrusted-path\n")

    result = _configure(buddy, env)

    assert result.stdout.splitlines() == ["", "", ""]
    assert "Local PDF OCR unavailable" in result.stderr


def test_launcher_preserves_explicit_assets_with_stale_workspace(tmp_path: Path) -> None:
    buddy, python, command, checkpoint = _layout(tmp_path)
    env = {
        "PATH": os.environ["PATH"],
        "DUNGEONMIND_WORKSPACE_ROOT": str(tmp_path / "missing" / "workspace"),
        "BUDDY_OCR_PYTHON": str(python),
        "BUDDY_OCR_COMMAND": str(command),
        "BUDDY_OCR_CHECKPOINT": str(checkpoint),
    }
    result = _configure(buddy, env)
    assert result.stdout.splitlines() == [str(python), str(command), str(checkpoint)]


def test_launcher_continues_with_stale_workspace_and_no_assets(tmp_path: Path) -> None:
    buddy, *_ = _layout(tmp_path)
    result = _configure(
        buddy,
        {
            "PATH": os.environ["PATH"],
            "DUNGEONMIND_WORKSPACE_ROOT": str(tmp_path / "missing" / "workspace"),
        },
    )
    assert result.stdout.splitlines() == ["", "", ""]
    assert "Local PDF OCR unavailable" in result.stderr


@pytest.mark.parametrize("remote", [
    {"BUDDY_OCR_REMOTE_URL": "https://ocr.invalid", "BUDDY_OCR_REMOTE_TOKEN": "fixture-secret"},
    {"BUDDY_OCR_REMOTE_URL": ""},
    {"BUDDY_OCR_REMOTE_TOKEN": "fixture-secret"},
])
def test_launcher_skips_local_discovery_when_remote_settings_are_present(tmp_path: Path, remote: dict[str, str]) -> None:
    buddy, *_ = _layout(tmp_path, nested=True)
    result = _configure(buddy, {"PATH": os.environ["PATH"], **remote})
    assert result.stdout.splitlines() == ["", "", ""]
    assert "fixture-secret" not in result.stderr
    assert "Local PDF OCR configured" not in result.stderr


def test_launcher_stops_at_root_without_a_workspace(tmp_path: Path) -> None:
    result = _configure(tmp_path, {"PATH": os.environ["PATH"], "HF_HOME": str(tmp_path / "empty")})
    assert result.stdout.splitlines() == ["", "", ""]
    assert "Local PDF OCR unavailable" in result.stderr
