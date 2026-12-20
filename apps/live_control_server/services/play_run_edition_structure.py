"""Ordered Play structure proof over the owning manifest and Markdown parsers.

No content rewriting or client-supplied structure is involved. Unmarked heading
boundaries participate because they change which source ranges attach to scenes.
"""

import hashlib
import json
from typing import NamedTuple

from markdown_it import MarkdownIt
from markdown_it.token import Token

from apps.live_control_server.services.plan_playable_body_target import (
    PlayableBodyTargetError,
    _Block,
    _Marker,
    _heading_text,
    _line_blocks,
    _option_range,
    _root_markers,
    _strip_frontmatter,
)
from apps.live_control_server.services.play_run_reference_manifest import (
    DerivedV2Membership,
    PlayRunReferenceManifestError,
    scan_playable_v2,
    detect_playable_grammar_version,
)


class EditionStructureError(ValueError):
    pass


class PlayableStructure(NamedTuple):
    frontmatter: str
    membership: DerivedV2Membership
    opening_beat_id: str | None
    lines: list[str]
    tokens: list[Token]
    blocks: list[_Block]
    attached: dict[int, _Marker]

    def scene_labels(self) -> dict[str, str]:
        return {
            marker.id: _heading_text(self.tokens, block)
            for block in self.blocks
            if (marker := self.attached.get(block.token_index)) is not None and marker.kind == "scene"
        }


def parse_playable_structure(markdown: str) -> PlayableStructure:
    """Validate membership and Markdown attachments against the same source."""
    from apps.live_control_server.services.plan_playable_body_target import _attached_heading

    try:
        if detect_playable_grammar_version(markdown) != 2:
            raise EditionStructureError("Run content editions require grammar v2")
        scan = scan_playable_v2(markdown)
        # Preserve a leading UTF8 BOM with the exact frontmatter envelope while
        # parsing the same canonical header as the owning body parser.
        parse_source = markdown[1:] if markdown.startswith("\ufeff") else markdown
        source = _strip_frontmatter(parse_source)
        frontmatter = markdown[: len(markdown) - len(source)]
        source = source.replace("\r\n", "\n").replace("\r", "\n")
        lines = source.split("\n")
        tokens = MarkdownIt("commonmark", {"html": True}).parse(source)
        blocks = _line_blocks(tokens)
        markers = _root_markers(tokens, blocks, lines)
        # A marker swallowed by fenced/indented code, quotes, HTML containers or
        # frontmatter cannot masquerade as an unchanged live structural marker.
        if markdown.count("dmb-playable-element:") != len(markers):
            raise EditionStructureError(
                "Playable markers must remain active top-level directives"
            )
        if any(marker.version != "v2" for marker in markers):
            raise EditionStructureError("Mixed marker grammar is unsupported")
        attached = _attached_heading(tokens, blocks, markers, lines)
        for block in blocks:
            if block.kind != "heading" and block.token_index in attached and _option_range(tokens, block) is None:
                raise EditionStructureError(
                    "Option must attach to exactly one top-level list item"
                )
        return PlayableStructure(frontmatter, scan.membership, scan.opening_beat_id, lines, tokens, blocks, attached)
    except (PlayableBodyTargetError, PlayRunReferenceManifestError) as exc:
        raise EditionStructureError(str(exc)) from exc


def structure_signature(markdown: str) -> dict:
    """Retain ordered envelopes, attachment boundaries, parents and edge order."""
    structure = parse_playable_structure(markdown)
    ordered = []
    headings: list[tuple[int, int]] = []
    for block in structure.blocks:
        marker = structure.attached.get(block.token_index)
        if block.kind == "heading":
            while headings and headings[-1][0] >= block.level:
                headings.pop()
            ordered.append(
                {
                    "heading": block.level,
                    "parents": [position for _, position in headings],
                    "envelope": structure.lines[marker.line] if marker else None,
                }
            )
            headings.append((block.level, len(ordered) - 1))
        elif marker:
            ordered.append(
                {
                    "option": structure.lines[marker.line],
                    "parents": [position for _, position in headings],
                }
            )
    return {
        "frontmatter": structure.frontmatter,
        "ordered": ordered,
        "membership": {
            name: [
                item.model_dump(mode="json", exclude_none=True) for item in items
            ]
            for name, items in structure.membership._asdict().items()
        },
    }


def _digest(value: dict) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()


class EditionStructure(NamedTuple):
    digest: str
    membership_digest: str

    @classmethod
    def from_markdown(cls, markdown: str) -> "EditionStructure":
        signature = structure_signature(markdown)
        return cls(_digest(signature), _digest(signature["membership"]))

    def validate(self, candidate: str) -> None:
        if _digest(structure_signature(candidate)) != self.digest:
            raise EditionStructureError(
                "Run edition must preserve origin structure, order and attachment boundaries"
            )

    def check_manifest(self, manifest: dict) -> None:
        if manifest.get("schema_version") != "dmb_play_run_reference_manifest_v2":
            raise EditionStructureError("Run content editions require a sealed v2 manifest")
        membership = {name: manifest.get(name) for name in DerivedV2Membership._fields}
        if _digest(membership) != self.membership_digest:
            raise EditionStructureError("Origin structure disagrees with the sealed Run manifest")
