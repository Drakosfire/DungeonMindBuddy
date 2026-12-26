"""Pure Adventure edits against an authorized saved v2 revision.

The caller owns access, revision checks, host allocation of scene IDs and
receipt storage. No model-provided offset or heading search is used.
"""
from dataclasses import dataclass
from uuid import UUID

from markdown_it import MarkdownIt

from . import plan_playable_body_target as codec
from .play_run_reference_manifest import (
    PlayRunManifestV2Scene,
    derive_play_run_reference_elements_v2 as membership,
)


@dataclass(frozen=True)
class Card:
    identity: str
    title: str
    parent: str | None
    start: int
    end: int
    heading: int


def outline(source: str) -> tuple[Card, ...]:
    """Return root card boundaries as Python string offsets in original text."""
    plan = membership(source)
    body = codec._strip_frontmatter(source)
    offsets = [len(source) - len(body)]
    for i, char in enumerate(body, 1):
        if char == "\n" or (char == "\r" and body[i:i+1] != "\n"):
            offsets.append(offsets[0] + i)
    normalized = body.replace("\r\n", "\n").replace("\r", "\n")
    tokens = MarkdownIt("commonmark", {"html": True}).parse(normalized)
    lines = normalized.split("\n")
    blocks = codec._line_blocks(tokens)
    markers = codec._root_markers(tokens, blocks, lines)
    attached = codec._attached_heading(tokens, blocks, markers, lines)
    parents = {s.scene_id: s.beat_id for s in plan.scenes}
    roots = []
    for block in blocks:
        marker = attached.get(block.token_index)
        if block.kind != "heading":
            continue
        if marker is None:
            # Build from outline wraps each section in a marked scene but
            # preserves ordinary H3s inside its body. Only markers own IDs.
            if block.level == 3 and roots and roots[-1][0] in parents:
                continue
            if roots and block.level <= 3:
                raise ValueError("Unmarked card boundary")
            continue
        if marker.kind in ("beat", "scene", "choice"):
            roots.append((marker.id, codec._heading_text(tokens, block), offsets[marker.line], offsets[block.start]))
    expected = {b.beat_id for b in plan.beats} | parents.keys()
    if not expected or {key for key, _, _, _ in roots if not key.startswith("choice:")} != expected:
        raise ValueError("Expected matching v2 cards")
    cards = []
    end = beat_end = len(source)
    for key, title, start, heading in reversed(roots):
        if key.startswith("choice:"):
            end = start
            continue
        parent = parents.get(key)
        cards.append(Card(key, title, parent, start, end if parent else beat_end, heading))
        if not parent:
            beat_end = start
        end = start
    return tuple(reversed(cards))


@dataclass(frozen=True)
class SceneInsertion:
    original: str
    beat: str
    identity: UUID
    title: str
    prose: str

    @property
    def scene(self) -> str:
        return f"scene:{self.identity.hex}"

    def render(self, *, before: str | None = None) -> str:
        """Append to the selected beat or place before a specific sibling."""
        cards = {c.identity: c for c in outline(self.original)}
        parent = cards.get(self.beat)
        if not parent or parent.parent or self.scene in cards:
            raise ValueError("Invalid parent or duplicate scene")
        at = parent.end
        if before is not None:
            sibling = cards.get(before)
            if not sibling or sibling.parent != self.beat:
                raise ValueError("Missing sibling in the selected beat")
            at = sibling.start
        if (len(self.title.splitlines()) != 1 or self.title != self.title.strip()
                or not self.prose.strip() or "dmb-playable-element:" in self.prose):
            raise ValueError("Expected one titled card")
        newline = "\r\n" if "\r\n" in self.original else "\n"
        prefix, suffix = self.original[:at], self.original[at:]
        if not prefix.endswith(("\n", "\r")):
            prefix += newline
        prose = self.prose.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
        chunk = f"<!-- dmb-playable-element:v2 kind=scene id={self.scene} -->\n### {self.title}\n\n{prose}\n\n"
        # Confirm a subsequent card would still parse, including at EOF.
        tokens = MarkdownIt("commonmark", {"html": True}).parse(chunk + "## Boundary\n")
        blocks = codec._line_blocks(tokens)
        if (any(b.kind == "heading" and b.level <= 3 for b in blocks[2:-1])
                or blocks[1].kind != "heading" or not codec._heading_text(tokens, blocks[1]).strip()
                or blocks[-1].kind != "heading" or blocks[-1].start != chunk.count("\n")
                or not any(t.type == "text" and t.content.strip()
                           for i, token in enumerate(tokens) if i and tokens[i - 1].type == "paragraph_open"
                           for t in token.children or [])):
            raise ValueError("Expected a visible title and prose with a closed body")
        result = prefix + chunk.replace("\n", newline) + suffix
        after = outline(result)
        new = next((c for c in after if c.identity == self.scene), None)
        if not new or new.parent != self.beat or new.start != len(prefix) or new.end != len(result) - len(suffix):
            raise ValueError("Inserted card crossed a boundary")
        old = membership(self.original)
        scenes = old.scenes.copy()
        scenes.append(PlayRunManifestV2Scene(scene_id=self.scene, beat_id=self.beat))
        scenes.sort(key=lambda card: card.scene_id)
        if membership(result) != old._replace(scenes=scenes):
            raise ValueError("Unexpected playable structure change")
        return result

    def move_before(self, current: str, sibling: str) -> str:
        """Replay the saved insertion at its new location without regenerating prose."""
        if current != self.render():
            raise ValueError("The Adventure changed since insertion")
        return self.render(before=sibling)


def replace_field(source: str, scene: str, *, title: bool, value: str) -> str:
    """Only splice the chosen scene heading or prose, never an adjacent choice."""
    cards = outline(source)
    card = next((c for c in cards if c.identity == scene and c.parent), None)
    if not card or not value.strip() or "dmb-playable-element:" in value:
        raise ValueError("Expected an existing scene and visible content")
    block = source[card.heading:card.end]
    line = block.splitlines(keepends=True)[0]
    ending = line[len(line.rstrip("\r\n")):]
    if title:
        if len(value.splitlines()) != 1 or value != value.strip():
            raise ValueError("Expected a single title")
        updated = "### " + value + block[len(line.rstrip("\r\n")):]
    else:
        newline = ending or ("\r\n" if "\r\n" in source else "\n")
        raw = block[len(line):]
        prose = newline.join(value.strip().splitlines())
        if raw.strip():
            first = len(raw) - len(raw.lstrip("\r\n"))
            updated = line + raw[:first] + prose + raw[len(raw.rstrip("\r\n")):]
        else:
            updated = line.rstrip("\r\n") + newline * 2 + prose + ending + raw
    result = source[:card.heading] + updated + source[card.end:]
    if result == source or membership(result) != membership(source):
        raise ValueError("Expected one field change with unchanged playable structure")
    new = next(c for c in outline(result) if c.identity == scene)
    if (new.start != card.start or new.end != card.end + len(result) - len(source)
            or new.title != (value if title else card.title)):
        raise ValueError("Changed card boundary or unexpected title")
    if not title:
        target = codec.PlayableTarget("scene", scene)
        if codec.resolve_playable_body_target(result, target).target_body_markdown != codec._normal_body(value):
            raise ValueError("Body did not survive the playable codec")
    return result
