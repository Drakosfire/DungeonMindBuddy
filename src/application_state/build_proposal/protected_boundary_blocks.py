"""Verify protected Build blocks before counting their editor positions."""

from copy import copy

from markdown_it import MarkdownIt
from markdown_it.tree import SyntaxTreeNode

from application_state.agent_conversation.plan_slot_layout import (
    require_matching_prose_block,
    require_matching_prose_inline,
)
from application_state.content.markdown_source_blocks import source_block_spans

from .boundary_markdown import split_boundary_callout
from .image_move_layout import require_matching_build_image

_MARKDOWN = MarkdownIt("commonmark").enable(("table", "strikethrough"))


def _children(node: dict, kind: str, expected_attrs: dict | None = None) -> list[dict]:
    attrs = node.get("attrs", {})
    expected = expected_attrs or {}
    children = node.get("content", [])
    if (
        node.get("type") != kind or node.keys() - {"type", "attrs", "content"}
        or not isinstance(attrs, dict)
        or any(attrs.get(key) != value for key, value in expected.items())
        or any(value is not None and key not in expected and key != "pageBlockId"
               for key, value in attrs.items())
        or not isinstance(children, list) or not all(isinstance(child, dict) for child in children)
    ):
        raise ValueError("Build protected block differs from the exact Markdown")
    return children


def require_boundary_callout(node: dict, markdown: str) -> None:
    lines = markdown.rstrip("\r\n").replace("\r\n", "\n").replace("\r", "\n")
    split = split_boundary_callout(lines.split("\n"))
    if split is None:
        raise ValueError("Build callout requires its exact marker and quoted body")
    kind, label, body = split
    paragraphs = _children(node, "callout", {"kind": kind, "label": label})
    if not body.strip():
        (paragraph,) = paragraphs
        if _children(paragraph, "paragraph"):
            raise ValueError("Build empty callout differs from the captured Markdown")
        return
    source = body.encode("utf-8")
    for paragraph, (start, end) in zip(paragraphs, source_block_spans(body), strict=True):
        _children(paragraph, "paragraph")
        require_matching_prose_block(paragraph, source[start:end].decode("utf-8"))


def require_boundary_table(node: dict, markdown: str) -> None:
    root = SyntaxTreeNode(_MARKDOWN.parse(markdown))
    if len(root.children) != 1 or root.children[0].type != "table":
        raise ValueError("Build table requires its exact Markdown table")
    rows = [(row, "tableHeader" if part.type == "thead" else "tableCell")
            for part in root.children[0].children for row in part.children]
    for editor_row, (row, cell_kind) in zip(_children(node, "table"), rows, strict=True):
        for editor_cell, cell in zip(_children(editor_row, "tableRow"), row.children, strict=True):
            (paragraph,) = _children(editor_cell, cell_kind, {"colspan": 1, "rowspan": 1})
            _children(paragraph, "paragraph")
            if cell.attrs:
                raise ValueError("Build table alignment is absent from the editor capture")
            # The Build table serializer represents an editor hardBreak as the
            # exact literal <br>. Interpret only that encoding as a hard break;
            # every other HTML token remains subject to the prose validator.
            tokens = []
            for token in cell.children[0].token.children or []:
                if token.type == "html_inline" and token.content == "<br>":
                    token = copy(token)
                    token.type = "hardbreak"
                tokens.append(token)
            require_matching_prose_inline(paragraph, tokens)


def _require_matching_list(node: dict, token: SyntaxTreeNode) -> None:
    ordered = token.type == "ordered_list"
    if not ordered and token.type != "bullet_list":
        raise ValueError("Build list requires its exact Markdown list")
    expected = {"start": token.attrs.get("start", 1)} if ordered else {}
    items = _children(node, "orderedList" if ordered else "bulletList", expected)
    if ordered and type(node["attrs"]["start"]) is not int:
        raise ValueError("Build ordered list requires its exact start number")
    for item, source_item in zip(items, token.children, strict=True):
        if source_item.type != "list_item":
            raise ValueError("Build list requires its exact list items")
        blocks = _children(item, "listItem")
        if not blocks or blocks[0].get("type") != "paragraph":
            raise ValueError("Build list item requires a leading paragraph")
        source_blocks = source_item.children
        if not source_blocks or source_blocks[0].type != "paragraph":
            if _children(blocks[0], "paragraph"):
                raise ValueError("Build list item has an extra paragraph")
            blocks = blocks[1:]
        for block, source in zip(blocks, source_blocks, strict=True):
            if source.type == "paragraph":
                _children(block, "paragraph")
                require_matching_prose_inline(block, source.children[0].token.children or [])
            else:
                _require_matching_list(block, source)


def require_boundary_list(node: dict, markdown: str) -> None:
    root = SyntaxTreeNode(_MARKDOWN.parse(markdown))
    if len(root.children) != 1:
        raise ValueError("Build list requires a single exact Markdown block")
    _require_matching_list(node, root.children[0])


def require_boundary_image(node: dict, markdown: str) -> None:
    tokens = _MARKDOWN.parse(markdown)
    if [token.type for token in tokens] != ["paragraph_open", "inline", "paragraph_close"]:
        raise ValueError("Build artwork requires its exact Markdown image")
    children = tokens[1].children or []
    if len(children) != 1 or children[0].type != "image":
        raise ValueError("Build artwork requires a standalone Markdown image")
    _children(node, "paragraph")
    require_matching_build_image(node, children[0])
