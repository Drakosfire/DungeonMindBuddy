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


_CARDS = """<!-- dmb-playable-element:v2 kind=beat id=beat:bay beat_kind=spine -->
## Bay 🐦

<!-- dmb-playable-element:v2 kind=scene id=scene:gate -->
### Tide

Keep this.

<!-- dmb-playable-element:v2 kind=choice id=choice:path scene=scene:gate -->
### Which way?

<!-- dmb-playable-element:v2 kind=option id=option:west -->
- West

<!-- dmb-playable-element:v2 kind=option id=option:east -->
- East

<!-- dmb-playable-element:v2 kind=beat id=beat:hill beat_kind=spine -->
## Bay 🐦

<!-- dmb-playable-element:v2 kind=scene id=scene:ridge -->
### Tide

Other card."""


def _insert(source=_CARDS, beat="beat:bay", title="Night", prose="A gull cries."):
    from uuid import UUID

    from apps.live_control_server.services.plan_scene_location import SceneInsertion

    return SceneInsertion(source, beat, UUID(int=8), title, prose)


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_scene_insertion_and_relocation_preserve_siblings(newline):
    from apps.live_control_server.services.plan_scene_location import outline

    original = _CARDS.replace("\n", newline)
    edit = _insert(original)
    first = edit.render()
    card = next(c for c in outline(first) if c.identity == edit.scene)
    chunk = first[card.start:card.end]
    assert chunk.splitlines()[1:] == ["### Night", "", "A gull cries.", ""]
    hill = original.index("<!-- dmb-playable-element:v2 kind=beat id=beat:hill")
    assert first == original[:hill] + chunk + original[hill:]
    moved = edit.move_before(first, "scene:gate")
    gate = original.index("<!-- dmb-playable-element:v2 kind=scene id=scene:gate")
    assert moved == original[:gate] + chunk + original[gate:]
    with pytest.raises(ValueError, match="changed"):
        edit.move_before(first + "!", "scene:gate")
    with pytest.raises(ValueError, match="sibling"):
        edit.move_before(first, "scene:ridge")


def test_scene_insert_at_eof_and_move():
    edit = _insert(beat="beat:hill")
    saved = edit.render()
    assert saved.startswith(_CARDS + "\n<!--")
    assert edit.move_before(saved, "scene:ridge").endswith("Other card.")


@pytest.mark.parametrize("change", [
    {"beat": "scene:gate"}, {"beat": "beat:lost"}, {"title": "Line\nBreak"},
    {"prose": "## Another beat"}, {"prose": "~~~\nopen"},
    {"prose": "<!-- dmb-playable-element:v2 kind=scene id=scene:extra -->\n### Extra"},
])
def test_scene_rejects_invalid_parent_or_structure(change):
    with pytest.raises(ValueError):
        _insert(**change).render()


def test_scene_range_stops_at_choice():
    from apps.live_control_server.services.plan_scene_location import outline

    gate = next(c for c in outline(_CARDS) if c.identity == "scene:gate")
    assert _CARDS[gate.end:].startswith("<!-- dmb-playable-element:v2 kind=choice")


@pytest.mark.parametrize("change", [
    {"title": "#"}, {"prose": "#### Details"}, {"prose": "<!-- invisible -->"}, {"prose": "Text\n\n~~~\nopen"},
])
def test_scene_rejects_empty_or_unclosed_content_at_eof(change):
    with pytest.raises(ValueError):
        _insert(beat="beat:hill", **change).render()


def test_imported_subheadings_remain_scene_content():
    from apps.live_control_server.services.plan_scene_location import outline

    body = "### The Toll Keeper\n\nA ferryman asks for a story.\n\n### Bell Tower\n\nBells ring."
    source = _CARDS.replace("Keep this.", body)
    assert outline(source)[1].title == "Tide"
    assert len(outline(source)) == len(outline(_CARDS))
    edit = _insert(source)
    saved = edit.render()
    moved = edit.move_before(saved, "scene:gate")
    for version in (saved, moved):
        assert version.count(body) == 1
    assert moved.index(edit.scene) < moved.index("scene:gate")
    with pytest.raises(ValueError):
        _insert(source, prose=body).render()
    with pytest.raises(ValueError):
        outline(source.replace("### Bell Tower", "## Bell Tower"))


def test_move_preserves_previously_supported_detail_headings():
    edit = _insert(prose="A gull cries.\n\n#### Details\n\nA feather falls.")
    moved = edit.move_before(edit.render(), "scene:gate")
    assert moved.count(edit.prose) == 1


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_field_edit_preserves_duplicate_title_choice_and_offsets(newline):
    from apps.live_control_server.services.plan_scene_location import replace_field

    original = _CARDS.replace("\n", newline)
    renamed = replace_field(original, "scene:gate", title=True, value="Sparrow’s nest")
    assert renamed == original.replace("### Tide", "### Sparrow’s nest", 1)
    edited = replace_field(renamed, "scene:gate", title=False, value="First.\n\nSecond.")
    assert edited == renamed.replace("Keep this.", f"First.{newline}{newline}Second.")
    for scene, title, value in (("beat:bay", True, "X"), ("scene:missing", True, "X"),
                                ("scene:gate", True, "X\nY"), ("scene:gate", False, ""),
                                ("scene:gate", False, "dmb-playable-element:"),
                                ("scene:gate", False, "Keep this.")):
        with pytest.raises(ValueError):
            replace_field(original, scene, title=title, value=value)


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_recover_card_insertion_for_next_edit(newline):
    from dataclasses import replace
    from types import SimpleNamespace
    from uuid import uuid4, uuid5

    from application_state.agent_conversation.scene_document import insertion
    from application_state.errors import ApplicationStateConflictError
    from apps.live_control_server.services.plan_scene_location import replace_field

    def version(text):
        return SimpleNamespace(history=lambda conn: (SimpleNamespace(markdown=text), None))

    turn = uuid4()
    original = _CARDS.replace("\n", newline)
    edit = replace(_insert(original), identity=uuid5(turn, "adventure-card"))
    current = edit.render()
    saved = SimpleNamespace(before=version(original), after=version(current),
                            plan_scene_id=edit.scene, turn_id=turn)
    recovered = insertion(None, saved)
    assert recovered.render(before="scene:gate") == edit.render(before="scene:gate")
    renamed = replace_field(current, recovered.scene, title=True, value="Dawn")
    assert renamed == current.replace("### Night", "### Dawn")
    saved.after = version(current + "!")
    with pytest.raises(ApplicationStateConflictError):
        insertion(None, saved)


def test_field_change_has_no_insertion_identity():
    from types import SimpleNamespace
    from uuid import uuid4
    from application_state.agent_conversation.scene_document import insertion
    from application_state.errors import ApplicationStateConflictError

    # Reject before loading or parsing any version of the renamed card.
    saved = SimpleNamespace(turn_id=uuid4(), plan_scene_id="scene:gate")
    with pytest.raises(ApplicationStateConflictError, match="not a card insertion"):
        insertion(None, saved)
