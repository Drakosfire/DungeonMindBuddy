"""Server side of the shared Plan Playable body codec vectors."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from markdown_it import MarkdownIt

from apps.live_control_server.services.plan_playable_body_target import (
    PlayableBodyTargetError,
    PlayableTarget,
    _heading_text,
    _line_blocks,
    resolve_playable_body_target,
    selected_playable_source_for_read,
)


_VECTORS = Path(__file__).parent / "fixtures" / "plan_playable_body_codec_v1.json"


@pytest.mark.parametrize(("source", "title"), [
    (r"### A lantern in the rain \#", "A lantern in the rain #"),
    (r"### \<b> \&amp; **The** [mill](https://example.com) `gate`", "<b> &amp; The mill gate"),
    ("### ![A **drawbridge**](https://example.com/bridge.png)", "A drawbridge"),
])
def test_scene_launch_label_uses_visible_heading_text(source: str, title: str) -> None:
    tokens = MarkdownIt("commonmark", {"html": True}).parse(source)
    heading, = _line_blocks(tokens)
    assert _heading_text(tokens, heading) == title


@pytest.mark.parametrize("vector", json.loads(_VECTORS.read_text(encoding="utf-8"))["vectors"], ids=lambda vector: vector["name"])
def test_shared_playable_body_codec_vectors(vector: dict[str, object]) -> None:
    target = vector["target"]
    expected = vector["expected"]
    assert isinstance(target, dict)
    assert isinstance(expected, dict)

    if not expected["available"]:
        with pytest.raises(PlayableBodyTargetError):
            resolve_playable_body_target(
                str(vector["draft_markdown"]),
                PlayableTarget(kind=str(target["kind"]), id=str(target["id"])),  # type: ignore[arg-type]
            )
        return

    resolved = resolve_playable_body_target(
        str(vector["draft_markdown"]),
        PlayableTarget(kind=str(target["kind"]), id=str(target["id"])),  # type: ignore[arg-type]
    )
    assert resolved.target_body_markdown == expected["body_markdown"]
    assert resolved.target_body_sha256 == expected["body_sha256"]


def test_read_only_source_range_keeps_ref_despite_editor_size_and_link_limits() -> None:
    markdown = (
        "# Plan\n<!-- dmb-playable-element:v1 kind=scene id=scene:first -->\n"
        "## First\n[External](https://example.com) [Tavern](dmb-node:obj:tavern)\n"
        + "A" * 8_001
        + "\n<!-- dmb-playable-element:v1 kind=scene id=scene:second -->\n"
        "## Second\n[Cellar](dmb-node:obj:cellar)\n"
    )
    first = PlayableTarget(kind="scene", id="scene:first")
    source = selected_playable_source_for_read(markdown, first)
    assert "dmb-node:obj:tavern" in source
    assert "dmb-node:obj:cellar" not in source
    with pytest.raises(PlayableBodyTargetError):
        resolve_playable_body_target(markdown, first)


@pytest.mark.parametrize("vector", [v for v in json.loads(_VECTORS.read_text())["vectors"] if v["name"].startswith("v2_scene_") and "table" in v["name"]], ids=lambda v:v["name"])
def test_named_table_read_source_ranges_agree_with_edit_owner(vector):
    source = selected_playable_source_for_read(vector["draft_markdown"], PlayableTarget(**vector["target"]))
    assert vector["expected"]["body_markdown"].strip() in source
    assert "Keep this scene" not in source
    if vector["name"] != "v2_scene_named_table_in_body":
        assert "Guard" not in source
    else:
        assert "After." in source and "Guard" in source


def test_option_range_retains_nested_list_and_rejects_mixed_siblings():
    first = PlayableTarget("option", "option:first")
    choice = PlayableTarget("choice", "choice:path")
    source = (
        "<!-- dmb-playable-element:v2 kind=choice id=choice:path -->\n### Path\n\nChoose.\n\n"
        "<!-- dmb-playable-element:v2 kind=option id=option:first -->\n- Left\n  - Detail\n\n"
        "<!-- dmb-playable-element:v2 kind=option id=option:second -->\n- Right\n"
    )
    assert selected_playable_source_for_read(source, first).strip() == "- Left\n  - Detail"
    assert resolve_playable_body_target(source, first).target_body_markdown == "Left\n\n- Detail\n"
    assert resolve_playable_body_target(source, choice).target_body_markdown == "Choose.\n"
    mixed = source.replace("  - Detail", "  - Detail\n- Extra")
    with pytest.raises(PlayableBodyTargetError, match="unique list item"):
        selected_playable_source_for_read(mixed, first)
    for target in (first, choice):
        with pytest.raises(PlayableBodyTargetError):
            resolve_playable_body_target(mixed, target)


def test_option_paragraph_limit_precedes_markup_error():
    source = "<!-- dmb-playable-element:v2 kind=option id=option:first -->\n- First\n\n  Second <b>detail</b>\n"
    with pytest.raises(PlayableBodyTargetError, match="multiple paragraphs"):
        resolve_playable_body_target(source, PlayableTarget("option", "option:first"))
