"""Read a document change from the same committed versions that back Undo."""
from hashlib import sha256

from application_state.content import pages
from application_state.content.document_outline import DocumentOutline
from application_state.errors import ApplicationStateConflictError as Conflict
from .document_journal import _records, _link, answer
from .document_move import InsertedBlocks
from .revision_commit import _source_line


def _added(prior, version, markdown):
    outline = DocumentOutline.capture(version.document_id, version.object_revision, markdown)
    insertion = InsertedBlocks.identify(outline, prior, markdown)
    if insertion:
        body = markdown.encode()
        return insertion.start, body[insertion.start:insertion.end].rstrip(b"\r\n")


def _changed_lines(old, new):
    # For general rewrites show the whole changed line interval. A deletion
    # with no surviving line has no highlightable destination.
    before, after = old.encode().splitlines(), new.encode().splitlines()
    first = 0
    while first < min(len(before), len(after)) and before[first] == after[first]:
        first += 1
    end, prior_end = len(after), len(before)
    while end and prior_end and after[end - 1] == before[prior_end - 1]:
        end -= 1
        prior_end -= 1
    if b"".join(before[prior_end:first] + after[end:first]).strip():
        raise Conflict("Repeated lines have more than one possible location")
    raw = new.encode().splitlines(True)
    text = b"".join(raw[first:end]).rstrip(b"\r\n")
    if not text.strip():
        raise Conflict("No surviving edit location")
    return sum(map(len, raw[:first])), text


def _span(conn, change, old, new):
    fallback = _changed_lines(old, new)
    inserted = _added(old, change.after, new)
    if inserted:
        return inserted
    # A moved insertion has the same underlying page and identical added
    # blocks at a different boundary. Do not include displaced siblings.
    for previous, undo, reply in _records(conn, change.after.world_id, change.conversation_id,
                                           document=change.after.document_id):
        if (previous.after != change.before or not previous.before or undo
                or previous.actor_key != change.actor_key or reply != answer(previous.after.title)):
            continue
        base = previous.before.history(conn)[0].markdown
        original = _added(base, change.before, old)
        moved = _added(base, change.after, new)
        if original and moved and original[0] != moved[0] and original[1] == moved[1]:
            return moved
    return fallback


def edit_location(conn, turn):
    link = turn.saved_document
    rows = list(_records(conn, turn.world_id, turn.conversation_id, turns=[turn.turn_id]))
    if len(rows) != 1:
        raise Conflict("No unique edit receipt")
    change, undo, reply = rows[0]
    if (link.plan_scene_id or not change.before or undo or link != _link(change) or reply != answer(change.after.title)
            or turn.assistant_text != reply):
        raise Conflict("Edit no longer active")
    page = pages.saved_page_in_transaction(conn, link.document_id, world_id=turn.world_id)
    old = change.before.history(conn)[0].markdown
    new = change.after.history(conn)[0].markdown
    if not page or not page.revision or page.revision.markdown != new:
        raise Conflict("Saved text has changed")
    start, text = _span(conn, change, old, new)
    body = new.encode()
    if not text.strip() or body[start:start+len(text)] != text:
        raise Conflict("No surviving edit location")
    return dict(turn_id=str(turn.turn_id), document_id=str(link.document_id),
                content_sha256=sha256(body).hexdigest(), start_line=_source_line(body, start),
                end_line=_source_line(body, start + len(text)))
