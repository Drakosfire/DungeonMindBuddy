"""Smoke test for corpus index builder."""

from __future__ import annotations

import json
from pathlib import Path

from scripts.build_corpus_index import build_index, render_markdown

ROOT = Path(__file__).resolve().parents[1]
CORPUS_ROOT = ROOT / "corpus" / "eldyrwild-markdown"


def test_build_corpus_index_shape():
    if not CORPUS_ROOT.is_dir():
        return
    index = build_index()
    assert index["schema"] == "dmb_corpus_index_v1"
    assert index["corpus_roots"]["primary_markdown"]["markdown_file_count"] > 0
    c1 = index["session_recaps"]["campaign_1"]
    c2 = index["session_recaps"]["campaign_2"]
    assert c1["counts"]["canonical"] >= 10
    assert c2["counts"]["_normalized"] >= 20
    md = render_markdown(index)
    assert "Campaign 1 — Session Recaps" in md
    assert "Elderwyld" in md
    json.dumps(index)  # serializable


def test_depth_limits_entries_but_keeps_recursive_counts(tmp_path):
    from scripts.build_corpus_index import _dir_tree

    root = tmp_path / "World"
    deep = root / "City" / "Gate" / "Cellar"
    deep.mkdir(parents=True)
    (deep / "note.md").touch()
    (root / "Intro.MD").touch()
    (root / "City" / "overview.md").touch()
    tree = _dir_tree(tmp_path, "World", max_depth=3)
    assert tree["markdown_at_level"] == ["World/Intro.MD"]
    city, gate = tree["directories"]
    assert city["markdown_at_level"] == ["World/City/overview.md"]
    assert city["markdown_file_count_recursive"] == 2
    assert gate["path"] == "World/City/Gate"
    assert gate["subdirectories"] == ["Cellar"]
    assert gate["markdown_file_count_recursive"] == 1


def test_campaign_and_shared_directory_boundaries(tmp_path):
    from scripts.build_corpus_index import _campaign_directories

    assert not _campaign_directories(tmp_path)["exists"]
    assert not _campaign_directories(tmp_path, "Campaign 1")["exists"]
    base = tmp_path / "Longmont Campaign"
    for folder in ["Shared", ".hidden", "Campaign 1/Campaign notes", "Campaign 1/.private"]:
        (base / folder).mkdir(parents=True)
    shared = _campaign_directories(tmp_path)
    assert "campaign" not in shared
    assert list(shared["directories"]) == ["Shared"]
    campaign = _campaign_directories(tmp_path, "Campaign 1")
    assert campaign["campaign"] == "Campaign 1"
    assert list(campaign["directories"]) == ["Campaign notes"]
