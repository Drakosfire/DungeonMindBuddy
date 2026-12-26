"""Complete root prose boundary offers from one exact Build editor and draft."""

from __future__ import annotations

import json
from hashlib import sha256
from typing import Literal

from pydantic import ConfigDict, Field

from application_state.agent_conversation.plan_authoring import strict_json
from application_state.agent_conversation.plan_slot_layout import (
    prose_editor_node_size,
    require_matching_prose_block,
)
from application_state.content.markdown_source_blocks import source_block_spans
from .protected_boundary_blocks import (
    require_boundary_callout,
    require_boundary_image,
    require_boundary_list,
    require_boundary_table,
)
from .types import BuildProposalBasis, BuildProseBoundaryTarget, BuildWriteCapability, StrictModel


def _digest(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


class BuildProseOccurrence(StrictModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    alias: str = Field(pattern=r"^passage[1-9][0-9]*$")
    passage: str = Field(min_length=1)
    headings: tuple[str, ...]
    before: int = Field(ge=0)
    after: int = Field(ge=1)

    def choices(self):
        section = " / ".join(self.headings) or "Before the first heading"
        return tuple(dict(selector=f"{self.alias}:{operation}", operation=operation,
                          section=section, passage=self.passage)
                     for operation in ("insert_before", "insert_after"))


class BuildProseBoundaryCatalog(StrictModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["dmb_build_prose_boundary_catalog_v1"] = "dmb_build_prose_boundary_catalog_v1"
    editor_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    draft_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    editor_size: int = Field(ge=0)
    passages: tuple[BuildProseOccurrence, ...]

    @property
    def choices_sha256(self) -> str:
        # Keep the exact order/keys from the mounted Build catalog.
        choices = [choice for passage in self.passages for choice in passage.choices()]
        return _digest(json.dumps(choices, ensure_ascii=False, separators=(",", ":")))

    def target(self, alias: str, operation: Literal["insert_before", "insert_after"]) -> BuildProseBoundaryTarget:
        passage = next((candidate for candidate in self.passages if candidate.alias == alias), None)
        if passage is None:
            raise ValueError("Build requested a prose alias outside its exact catalog")
        position = passage.before if operation == "insert_before" else passage.after
        return BuildProseBoundaryTarget(
            catalog_sha256=self.choices_sha256, alias=f"{alias}:{operation}",
            operation=operation, **{"from": position, "to": position},
            before_text_sha256=_digest(passage.passage),
        )

    def target_at_caret(self, caret: int) -> BuildProseBoundaryTarget | None:
        for passage in self.passages:
            if caret == passage.before + 1:
                return self.target(passage.alias, "insert_before")
            if caret == passage.after - 1:
                return self.target(passage.alias, "insert_after")
        return None


def freeze_build_prose_catalog(
    basis: BuildProposalBasis, editor_json: str, draft: str,
) -> BuildProseBoundaryCatalog:
    """Refuse altered input, then inspect every supported root block in order."""
    if basis.selection is not None or basis.editor_sha256 != _digest(editor_json) or basis.draft_sha256 != _digest(draft):
        raise ValueError("Build prose offers require the exact draft and an unrelated collapsed caret")
    editor = strict_json(editor_json)
    if not isinstance(editor, dict) or editor.get("type") != "doc" or not isinstance(editor.get("content"), list):
        raise ValueError("Build prose offers require an exact editor document")
    source = draft.encode("utf-8")
    spans = source_block_spans(draft)
    if len(spans) != len(editor["content"]):
        raise ValueError("Build prose editor differs from its exact root Markdown")
    position = 0
    headings = []
    passages = []
    blocks = editor["content"]
    for index, (block, (start, end)) in enumerate(zip(blocks, spans, strict=True)):
        if not isinstance(block, dict):
            raise ValueError("Build requires an admitted root editor block")
        attrs = block.get("attrs", {})
        kind = block.get("type")
        markdown = source[start:end].decode("utf-8")
        inline = block.get("content", [])
        if kind == "callout":
            require_boundary_callout(block, markdown)
        elif kind in {"bulletList", "orderedList"}:
            require_boundary_list(block, markdown)
        elif kind == "table":
            require_boundary_table(block, markdown)
        elif kind == "paragraph" and isinstance(inline, list) and len(inline) == 1 and (
            isinstance(inline[0], dict) and inline[0].get("type") == "mediaImage"
        ):
            require_boundary_image(block, markdown)
        elif kind in {"heading", "paragraph", "horizontalRule"}:
            if not isinstance(attrs, dict) or any(
                value is not None and key not in {"level", "pageBlockId"} for key, value in attrs.items()
            ):
                raise ValueError("Build prose block has metadata absent from the Markdown")
            if kind == "heading" and type(attrs.get("level")) is not int:
                raise ValueError("Build prose heading requires its exact editor level")
            require_matching_prose_block(block, markdown)
        else:
            raise ValueError("Build contextual placement requires an admitted root page")
        after = position + prose_editor_node_size(block)
        text = "".join(child["text"] for child in inline if child.get("type") == "text")
        next_block = blocks[index + 1] if index + 1 < len(blocks) else None
        before_table = isinstance(next_block, dict) and next_block.get("type") == "table"
        heading_caption = (
            before_table and attrs.get("level") == 2 and text.strip()
            and all(value is None or key == "level" for key, value in attrs.items())
            and all(child["type"] == "text" and not child.get("marks") for child in inline)
        )
        if kind == "heading" and not heading_caption:
            level = attrs["level"]
            while headings and headings[-1][0] >= level:
                headings.pop()
            headings.append((level, text))
        elif kind == "paragraph" and not before_table and text.strip() and all(
            child["type"] == "text"
            and all(mark["type"] in {"bold", "italic", "strike", "code", "underline"}
                    for mark in child.get("marks", []))
            for child in inline
        ):
            passages.append(BuildProseOccurrence(
                alias=f"passage{len(passages) + 1}", passage=text,
                headings=tuple(title for _, title in headings), before=position, after=after,
            ))
        position = after
    if basis.caret > position:
        raise ValueError("Build prose caret is outside the exact editor snapshot")
    return BuildProseBoundaryCatalog(editor_sha256=basis.editor_sha256,
                                     draft_sha256=basis.draft_sha256, editor_size=position,
                                     passages=tuple(passages))


def catalog_for_build_capability(capability: BuildWriteCapability | None) -> BuildProseBoundaryCatalog | None:
    if capability is None or capability.boundary_editor_json is None:
        return None
    return freeze_build_prose_catalog(capability.basis, capability.boundary_editor_json, capability.draft_markdown)


class BuildDraftCaret(StrictModel):
    """A draft coordinate only. Commit requires independent saved revision validation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    basis: BuildProposalBasis
    passage_alias: str
    byte_offset: int = Field(ge=0)


def resolve_draft_caret(basis: BuildProposalBasis, editor_json: str, draft: str) -> BuildDraftCaret:
    """Map an exact collapsed ProseMirror position inside literal root prose."""
    catalog = freeze_build_prose_catalog(basis, editor_json, draft)
    passages = {row.before: row for row in catalog.passages}
    source = draft.encode("utf-8")
    position = 0
    blocks = strict_json(editor_json)["content"]
    for block, (start, end) in zip(blocks, source_block_spans(draft), strict=True):
        row = passages.get(position)
        if row and position < basis.caret < row.after:
            if (any(node.get("marks") for node in block["content"])
                    or source[start:end].rstrip(b"\r\n") != row.passage.encode("utf-8")):
                raise ValueError("Build caret requires literal, unformatted Markdown")
            # Each root paragraph opens with one position. A half surrogate
            # must fail decoding rather than being rounded to a nearby point.
            split = 2 * (basis.caret - position - 1)
            prefix = row.passage.encode("utf-16-le")[:split].decode("utf-16-le")
            return BuildDraftCaret(basis=basis, passage_alias=row.alias,
                                   byte_offset=start + len(prefix.encode("utf-8")))
        position += prose_editor_node_size(block)
    raise ValueError("Build caret is outside supported root prose")
