"""Unit tests for checkout-local canvas path resolution."""

from __future__ import annotations

from pathlib import Path

import pytest

from evals.sentence_routing_retrieval_falsification import canvas_paths


def test_default_canvas_path_is_under_checkout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DMB_CANVAS_DIR", raising=False)
    repo_root = Path(canvas_paths.__file__).resolve().parents[2]
    assert canvas_paths.default_canvas_path("foo.canvas.tsx") == (
        repo_root / "out" / "canvases" / "foo.canvas.tsx"
    )


def test_default_canvas_path_uses_override(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    monkeypatch.setenv("DMB_CANVAS_DIR", str(tmp_path))
    assert canvas_paths.default_canvas_path("foo.canvas.tsx") == tmp_path / "foo.canvas.tsx"


def test_ensure_canvas_file_for_patch_creates_parent_raises_when_missing(tmp_path: Path) -> None:
    dest = tmp_path / "ide" / "canvases" / "missing.canvas.tsx"
    with pytest.raises(FileNotFoundError, match="Canvas file"):
        canvas_paths.ensure_canvas_file_for_patch(dest)


def test_ensure_canvas_file_for_patch_noop_when_exists(tmp_path: Path) -> None:
    dest = tmp_path / "ide" / "canvases" / "x.canvas.tsx"
    dest.parent.mkdir(parents=True)
    dest.write_text("local", encoding="utf-8")
    canvas_paths.ensure_canvas_file_for_patch(dest)
    assert dest.read_text(encoding="utf-8") == "local"
