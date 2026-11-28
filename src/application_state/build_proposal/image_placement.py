"""Exact postimage proof for placing one already-generated Build image."""

from markdown_it import MarkdownIt

from application_state.agent_conversation.plan_authoring import strict_json
from application_state.agent_conversation.plan_slot_layout import prose_editor_node_size
from application_state.build_proposal.image_move_layout import require_matching_build_image
from application_state.build_proposal.prose_catalog import freeze_build_prose_catalog
from application_state.build_proposal.types import BuildGeneratedImagePlacement
from application_state.content.markdown_source_blocks import source_block_spans
from application_state.errors import ApplicationStateConflictError


def require_postimage(
    placement: BuildGeneratedImagePlacement, editor_json: str, draft: str, after_editor_json: str, after_draft: str,
) -> None:
    """Bind both representations to one block at the offered root boundary."""
    try:
        catalog = freeze_build_prose_catalog(placement.basis, editor_json, draft)
        alias, _ = placement.boundary.alias.rsplit(":", 1)
        if catalog.target(alias, placement.boundary.operation) != placement.boundary:
            raise ValueError("The offered image placement boundary changed")
        before = strict_json(editor_json)
        after = strict_json(after_editor_json)
        original = before["content"]
        position = 0
        indexes = {0: 0}
        for index, block in enumerate(original, start=1):
            position += prose_editor_node_size(block)
            indexes[position] = index
        index = indexes[placement.boundary.from_]
        blocks = after["content"]
        if (
            not isinstance(blocks, list)
            or len(blocks) != len(original) + 1
            or {**after, "content": blocks[:index] + blocks[index + 1:]} != before
        ):
            raise ValueError("Image placement would change unrelated editor blocks")
        image = _require_draft_insertion(placement, draft, after_draft, index, len(original))
        inserted = blocks[index]
        if not isinstance(inserted, dict) or inserted.keys() - {"type", "attrs", "content"}:
            raise ValueError("Image placement must insert one managed image")
        attrs = inserted.get("attrs", {})
        if not isinstance(attrs, dict) or any(
            value is not None and key != "pageBlockId" for key, value in attrs.items()
        ):
            raise ValueError("Image placement introduced unsupported block attributes")
        block_id = attrs.get("pageBlockId")
        expected_id = f"page-generated-image-{placement.boundary.catalog_sha256[:32]}-{placement.boundary.from_}"
        before_ids = {block.get("attrs", {}).get("pageBlockId") for block in original}
        if (block_id is None and any(before_ids)) or (
            block_id is not None and (block_id != expected_id or block_id in before_ids)
        ):
            raise ValueError("Image placement changed the assigned block identity")
        require_matching_build_image(inserted, image)
    except (KeyError, TypeError, ValueError) as exc:
        raise ApplicationStateConflictError(str(exc)) from exc

def _require_draft_insertion(placement: BuildGeneratedImagePlacement, before: str, after: str, index: int, before_count: int):
    original = before.encode("utf-8")
    updated = after.encode("utf-8")
    spans = source_block_spans(after)
    if len(spans) != before_count + 1:
        raise ValueError("Image placement would change the saved page blocks")
    start, end = spans[index]
    block = updated[start:end]
    fragment = block.strip(b"\n")
    start += len(block) - len(block.lstrip(b"\n"))
    prefix = updated[:start]
    suffix = updated[start + len(fragment):]
    separator = b"\n\n"
    if not (
        (prefix.endswith(separator) and prefix[:-len(separator)] + suffix == original)
        or (suffix.startswith(separator) and prefix + suffix[len(separator):] == original)
    ):
        raise ValueError("Image placement would change unrelated Markdown bytes")
    parsed = MarkdownIt("commonmark").parse(fragment.decode("utf-8"))
    if [token.type for token in parsed] != ["paragraph_open", "inline", "paragraph_close"]:
        raise ValueError("Image placement must serialize as one image block")
    images = parsed[1].children or []
    if len(images) != 1 or images[0].type != "image":
        raise ValueError("Image placement must serialize as one image")
    image = images[0]
    if (
        image.attrs != {"src": f"dmb-media:{placement.asset_id}", "alt": ""}
        or "".join(child.content for child in image.children or []) != placement.alt
    ):
        raise ValueError("The image differs from the authorized asset or description")
    return image
