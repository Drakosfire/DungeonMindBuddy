"""Resolve pinned work for explicit reads and scoped writer orientation."""
from hashlib import sha256
from uuid import uuid4

from application_state.agent_conversation.model_markdown import project_retained_source_markdown
from application_state.agent_conversation.native_execution import NATIVE_WRITER_TYPES, SavedDiscussionExcerpt

from .plan_playable_body_target import PlayableTarget, selected_playable_source_for_read


def orientation_text(text):
    """Page framing and section names only. Never expand to the document body."""
    from markdown_it import MarkdownIt
    tokens = MarkdownIt("commonmark").parse(text)
    blocks = [t for t in tokens if t.level == 0 and t.nesting != -1]
    # The first paragraph can introduce an outline under its first heading.
    # Never skip intervening blocks or copy a document's only prose block.
    body = [t for t in blocks if t.type != "heading_open"]
    has_more = any(t.type in {"paragraph_open", "bullet_list_open", "ordered_list_open"} for t in body[1:])
    lead = body[0] if has_more and body[0].type == "paragraph_open" else None
    parts = []
    headings = 0
    for i, token in enumerate(tokens):
        if token.type == "heading_open" and token.level == 0:
            headings += 1
            parts.append(tokens[i + 1].content)
        elif token is lead and (headings <= 1 or (headings == 2 and blocks[0].tag == "h1"
                                                and blocks[1].tag == "h2")):
            parts.append(tokens[i + 1].content)
    summary = "\n".join(parts)
    if not summary:
        return "Title only"
    return summary


def _excerpt(world, origin, work, *, orientation=False):
    pin = origin.work
    if (work.world_id != world or work.owner_id != world or work.owner_kind != "world"
            or work.kind != pin.kind or work.object_id != pin.object_id
            or work.revision != pin.expected_revision or work.changed_since_expected):
        raise ValueError("Saved work changed")
    if pin.kind == "run":
        receipt = work.play_context_receipt
        target = origin.play_target
        basis = pin.play_content_basis
        if (receipt.world_id != world or receipt.run_id != pin.object_id
                or receipt.run_revision != pin.expected_revision
                or receipt.beat_id != target.beat_id or receipt.scene_id != target.scene_id
                or receipt.inspected_scene_id != target.inspected_scene_id
                or receipt.content_sha256 != basis.content_sha256
                or receipt.edition_revision != basis.edition_revision
                or receipt.edition_revision_id != basis.edition_revision_id):
            raise ValueError("Run focus or edition changed")
        moment = work.surface_context.current_play
        part = moment.inspected_scene or moment.current_scene or moment.current_beat
        if part.element_id != (target.inspected_scene_id or target.scene_id or target.beat_id):
            raise ValueError("Run passage changed")
        title, text = part.title, part.body_markdown
    else:
        if pin.kind == "build":
            page = work.build_source
            if (page.document_id != pin.object_id or page.world_id != world
                    or page.revision != pin.expected_revision or page.content_sha256 != pin.expected_content_sha256):
                raise ValueError("Build page changed")
            title, text = page.title, page.markdown
            if not orientation and page.recap_reference is not None:
                from application_state.agent_conversation.native_execution import FocusedRecapRead

                read = FocusedRecapRead(read_id=uuid4(), page=page.recap_reference, markdown=text)
                if page.title != read.page.title:
                    raise ValueError("Saved recap title changed")
                if "dmb-playable-element:" not in text:
                    heading, prose, truncated = read.visible_excerpt()
                    return SavedDiscussionExcerpt(world_id=world, target=origin, title=heading,
                        text=prose, truncated=truncated, focused_recap=read)
        else:
            basis = work.content_basis
            if (basis.document_id != pin.object_id or basis.world_id != world
                    or basis.object_revision != pin.expected_revision or basis.revision_n != pin.expected_revision_n
                    or basis.content_sha256 != pin.expected_content_sha256):
                raise ValueError("Adventure changed")
            title, text = "Saved Adventure", work.plan_markdown
        if sha256(text.encode()).hexdigest() != pin.expected_content_sha256:
            raise ValueError("Saved text changed")
        if target := origin.playable_target:
            text = selected_playable_source_for_read(text, PlayableTarget(target.kind, target.id))
    # Resolve scope on the exact bytes first. Remove product-only locators
    # before taking a bounded excerpt so truncation cannot split a control.
    if orientation and pin.kind == "build":
        from application_state.content.page_presentation import leading_yaml

        # A Build header can look like a heading or open a code fence.
        # Remove it before parsing links or extracting the introduction.
        if "\x00" in text:
            raise ValueError("No usable saved text")
        if header := leading_yaml(text):
            text = text.removeprefix(header)
            if not text.strip():
                text = "Title only"
    title = project_retained_source_markdown(title)
    text = project_retained_source_markdown(text)
    if "dmb-playable-element:" in text:
        from markdown_it import MarkdownIt
        from .plan_playable_body_target import _line_blocks, _root_markers
        lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        tokens = MarkdownIt("commonmark", {"html": True}).parse("\n".join(lines))
        for marker in _root_markers(tokens, _line_blocks(tokens), lines):
            lines[marker.line] = ""
        text = "\n".join(lines)
    if not text.strip() or "\x00" in title + text:
        raise ValueError("No usable saved text")
    (title + text).encode()
    if orientation:
        text = orientation_text(text)
    return SavedDiscussionExcerpt(world_id=world, target=origin, title=title[:512],
                                  text=text[:8000], truncated=orientation or len(text)>8000 or len(title)>512)


def saved_context(adapter, turn, surface, *, orientation=False):
    intent = turn.graph_context_execution.policy.action.intent
    origin = intent.origin_work
    if (not origin or surface != intent.surface_id or origin != adapter.request.origin_work
            or turn.world_id != intent.world_id or intent.surface_instance_id != adapter.request.surface.instance_id):
        raise ValueError("Saved read differs from the original request")
    last = turn.graph_context_execution.events[-1]
    if type(last) in NATIVE_WRITER_TYPES:
        if orientation and last.discussion_saved is None:
            return None
        # An admitted request must replay the exact same bytes and scope.
        if last.discussion_saved != "unavailable":
            if adapter.authorize_saved_context(turn.world_id) is not None:
                raise ValueError("Cannot resume a saved read without authorization")
        return last.discussion_saved
    if orientation and (not callable(getattr(adapter, "authorize_saved_context", None))
                        or not callable(getattr(adapter, "resolve_saved_context", None))):
        return None
    if adapter.authorize_saved_context(turn.world_id) is not None:
        raise ValueError("Cannot read saved work without authorization")
    try:
        resolve = getattr(adapter, "resolve_discussion_page", adapter.resolve_saved_context)
        work = resolve(adapter.request, {"kind":"world", "id":turn.world_id})
        excerpt = _excerpt(turn.world_id, origin, work, orientation=orientation)
    except Exception:
        # Source failures remove this optional context. Never expose exception text to the model.
        excerpt = "unavailable"
    if adapter.authorize_saved_context(turn.world_id) is not None:
        raise ValueError("Saved work authorization expired")
    return excerpt
