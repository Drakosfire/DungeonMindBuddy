"""The Page owner's atomic save, verified history and single inverse for a registered correction."""
from dataclasses import dataclass
from hashlib import sha256
from typing import TYPE_CHECKING
from uuid import UUID, uuid5

from psycopg.rows import tuple_row
from psycopg.types.json import Jsonb
from pydantic import model_validator

from application_state.content import pages
from application_state.errors import ApplicationStateConflictError, ApplicationStateIntegrityError

from .action_change import InverseReceipt, VerifiedChange
from .collaboration import Closed
from .revision_commit import SavedPassageLink, locate_saved_paragraph
from .revision_destination import CitedParagraph, paragraph_identity
from .revision_output import SAVED

if TYPE_CHECKING:
    from .conversation_objective import Dispatch

KEY = "revise_passage"


@dataclass(frozen=True)
class SelectedOriginal:
    """Host evidence captured at comparison, independent of the later write arguments."""
    world: str
    conversation: UUID
    turn: UUID
    attempt: int
    instruction: str
    catalog: str
    paragraph: CitedParagraph

    @classmethod
    def capture(cls, turn, catalog, paragraph):
        return cls(turn.world_id, turn.conversation_id, turn.turn_id, turn.attempt,
                   turn.user_text, catalog, paragraph)


@dataclass(frozen=True)
class Correct:
    dispatch: "Dispatch"
    pointer_revision: int
    target: CitedParagraph
    replacement: str
    principal: object
    catalog: str
    comparison: SelectedOriginal | None


class Edit(Closed):
    turn_id: UUID
    document_title: str
    before: CitedParagraph
    after: CitedParagraph
    original: str
    replacement: str

    @model_validator(mode="after")
    def exact_difference(self):
        a, b = self.before, self.after
        if (a.document_id != b.document_id or a.start_byte != b.start_byte
                or a.object_revision + 1 != b.object_revision or a.work_revision_id == b.work_revision_id
                or a.content_sha256 == b.content_sha256 or self.original == self.replacement):
            raise ValueError("Invalid passage transition")
        for target, text in ((a, self.original), (b, self.replacement)):
            if (not text.strip() or target.end_byte - target.start_byte != len(text.encode())
                    or target.paragraph_sha256 != sha256(text.encode()).hexdigest()):
                raise ValueError("Passage bytes differ from the saved revision")
        return self

    def link(self, inverse=None):
        return SavedPassageLink(turn_id=self.turn_id, document_id=self.after.document_id, title=self.document_title,
            change=VerifiedChange(before=self.original, after=self.replacement, undo=inverse))


def _load(conn, world, conversation, answers, *, verify_history=False):
    """Read historical results in one batch without depending on the current Page."""
    with conn.cursor(row_factory=tuple_row) as cur:
        rows = cur.execute(
            """SELECT t.turn_id, s.payload, u.operation_id, u.payload
               FROM agent.turn t
               JOIN agent.capability_claim c USING (turn_id)
               JOIN agent.objective_transition a ON a.turn_id=t.turn_id AND a.capability=c.capability
                 AND a.actor_key=c.actor_key AND a.outcome='committed'
               JOIN agent.passage_receipt s ON s.turn_id=t.turn_id AND NOT s.inverse
               LEFT JOIN agent.passage_receipt u ON u.turn_id=t.turn_id AND u.inverse
               WHERE t.world_id=%s AND t.conversation_id=%s AND t.turn_id=ANY(%s)
                 AND c.capability=%s AND c.grant_basis='instruction'""",
            (world, conversation, list(answers), KEY)).fetchall()
    for turn_id, payload, operation_id, restored in rows:
        saved = Edit.model_validate(payload)
        if saved.turn_id != turn_id or answers[turn_id] != SAVED + saved.replacement:
            raise ApplicationStateIntegrityError("Saved passage differs from the originating reply")
        if verify_history:
            _, committed = _verify_revisions(conn, world, saved)
        inverse = None
        if operation_id is not None:
            undo = Edit.model_validate(restored)
            if (operation_id != uuid5(turn_id, f"undo:{KEY}") or undo.turn_id != turn_id
                    or undo.before.document_id != saved.after.document_id
                    or undo.before.object_revision < saved.after.object_revision
                    or undo.original != saved.replacement or undo.replacement != saved.original):
                raise ApplicationStateIntegrityError("Reversal differs from the saved passage")
            if verify_history:
                source, _ = _verify_revisions(conn, world, undo)
                _verify_successor(saved, committed, undo, source)
            inverse = InverseReceipt(operation_id=operation_id, receipt=str(undo.after.work_revision_id))
        yield turn_id, saved, inverse


def read_receipts(conn, world, conversation, answers):
    return {key: edit.link(undo) for key, edit, undo in _load(conn, world, conversation, answers)}


def saved_target(conn, turn):
    """The client supplies a turn ID only. Use the owner's original after-image."""
    record = next(_load(conn, turn.world_id, turn.conversation_id, {turn.turn_id: turn.assistant_text}), None)
    if not record or record[2] or record[1].link() != turn.saved_passage:
        raise ApplicationStateConflictError("This passage no longer has an active change")
    return record[1].after


def verified_change(turn):
    link = getattr(turn, "saved_passage", None)
    return link.change if link else None


def _authorize(principal, world, actor):
    from .conversation_objective import actor_key
    from apps.live_control_server.services.hosted_native_graph_access import HostedOwnerGraphPrincipal, _require_world_owner

    if (not isinstance(principal, HostedOwnerGraphPrincipal) or principal.managed_world_id != world
            or principal.role != "gm" or principal.auth_method != "hosted_owner"
            or principal.subject != f"hosted_dms:{principal.dms_subject}" or actor_key(principal.subject) != actor):
        raise ApplicationStateConflictError("Passage requires the original World owner")
    _require_world_owner(principal.dms_subject, world)


def _write(conn, world, turn_id, operation, target, text, principal, actor):
    from apps.live_control_server.services.tiptap_markdown_write import commit_verified_paragraph, markdown_lossy_diagnostics

    def authorize(tx, saved, size):
        _authorize(principal, world, actor)
        return saved.page.world_id == world and saved.page.work_object_id == target.document_id

    pages.lock_saved_page(conn, target.document_id, world_id=world)
    current = pages.saved_prose_snapshot(conn, target.document_id, world_id=world, direct=True)
    if current is None or current.dirty or current.recap_session is not None:
        raise ApplicationStateConflictError("The page is no longer clean and editable")
    inverse = operation != turn_id
    if inverse:
        target = locate_saved_paragraph(conn, world, target, current)
    elif (current.work_revision_id != target.work_revision_id or current.content_sha256 != target.content_sha256):
        raise ApplicationStateConflictError("The original passage changed")
    start, end = target.start_byte, target.end_byte
    raw = current.markdown.encode()
    original = raw[start:end].decode()
    if (target.continuation_byte is not None or not original or original.strip() != original
            or "\r" in original or markdown_lossy_diagnostics(original)):
        raise ApplicationStateConflictError("This passage cannot be restored exactly")
    state, revision = commit_verified_paragraph(conn, world_id=world, target=target,
        replacement=text, authorize_write=authorize)
    saved = pages.saved_prose_snapshot(conn, target.document_id, world_id=world, direct=True)
    if (not saved or saved.dirty or saved.work_revision_id != revision.work_revision_id
            or saved.markdown.encode() != raw[:start] + text.encode() + raw[end:]):
        raise ApplicationStateConflictError("Page differs from the requested paragraph change")
    after = paragraph_identity(target.document_id, saved, start, start + len(text.encode()),
                               sha256(text.encode()).hexdigest())
    edit = Edit(turn_id=turn_id, document_title=state.page.title, before=target, after=after,
                original=original, replacement=text)
    conn.execute("""INSERT INTO agent.passage_receipt (turn_id, inverse, operation_id, payload)
                    VALUES (%s, %s, %s, %s)""", (turn_id, inverse, operation, Jsonb(edit.model_dump(mode="json"))))
    return edit


def _require_target(conn, turn, command, actor):
    """A continuation may use only the offered destination and, on Apply, the displayed wording."""
    from .passage_question import PassageProposal, PassageReply, PendingPassage

    row = conn.execute(
        """SELECT c.origin_turn, c.answer_to, c.opening->'continuation', q.pending, o.user_text,
                  origin.grant_basis
           FROM agent.capability_claim c
           JOIN agent.capability_claim origin ON origin.turn_id=c.origin_turn
             AND origin.actor_key=c.actor_key AND origin.capability=c.capability
           JOIN agent.turn o ON o.turn_id=c.origin_turn
           LEFT JOIN agent.objective_transition q ON q.turn_id=c.answer_to AND q.outcome='question'
             AND q.actor_key=c.actor_key AND q.capability=c.capability
           WHERE c.turn_id=%s AND c.actor_key=%s AND c.capability=%s
             AND o.world_id=%s AND o.conversation_id=%s""",
        (turn.turn_id, actor, KEY, turn.world_id, turn.conversation_id)).fetchone()
    if not row:
        raise ApplicationStateConflictError("Missing original Page instruction")
    origin, previous, reply, payload, instruction, grant = row
    if previous and payload and payload.get("awaiting_title") is True:
        from .passage_question import PassageTitle
        from .revision_discovery import matching_page_ids

        question = PassageTitle.model_validate(payload)
        decision = PassageReply.model_validate(reply)
        decision.validate_for(question, turn.turn_id)
        if (grant != "instruction" or question.origin_turn != origin or question.question_turn != previous
                or question.correction.user_utterance != instruction or decision.change != "title"
                or decision.key != command.target.document_id
                or matching_page_ids(conn, turn.world_id, turn.user_text) != {decision.key}
                or command.comparison != SelectedOriginal.capture(turn, command.catalog, command.target)
                or pages.prose_catalog_digest(conn, turn.world_id, direct=True) != command.catalog):
            raise ApplicationStateConflictError("The named original changed")
        return
    if origin == turn.turn_id:
        if (reply is not None or grant != "instruction" or instruction != turn.user_text
                or command.comparison != SelectedOriginal.capture(turn, command.catalog, command.target)):
            raise ApplicationStateConflictError("Invalid direct instruction")
        # Discovery nominated this target without a GM selection. Guard the
        # comparison through the writer call, including newly competing pages.
        if pages.prose_catalog_digest(conn, turn.world_id, direct=True) != command.catalog:
            raise ApplicationStateConflictError("The original accounts changed during revision")
        return
    try:
        if command.comparison is not None:
            raise ValueError("A retained choice cannot use another comparison")
        decision = PassageReply.model_validate(reply)
        if decision.change == "apply" and grant == "preview":
            pending = PassageProposal.model_validate(payload)
            decision.validate_for(pending, turn.turn_id)
            if command.replacement != pending.replacement:
                raise ValueError("Apply would change the preview")
            target = pending.passage.target
        elif decision.change == "select" and grant == "instruction":
            pending = PendingPassage.model_validate(payload)
            decision.validate_for(pending, turn.turn_id)
            target = pending.options()[decision.key].target
        else:
            raise ValueError("This response cannot authorize a save")
        if (pending.origin_turn != origin or pending.question_turn != previous
                or pending.revision_id != command.catalog or pending.correction.user_utterance != instruction
                or target != command.target):
            raise ValueError("The original request does not match")
    except ValueError as exc:
        raise ApplicationStateConflictError("The chosen passage changed") from exc


def commit(conn, turn, command, subject, answer):
    """AtomicEffect already verified the running instruction and attempt under the turn lock."""
    from .conversation_objective import actor_key
    from .repository import get_world_state

    actor = actor_key(subject)
    _authorize(command.principal, turn.world_id, actor)
    pointer = get_world_state(conn, turn.world_id)
    if (not pointer or pointer.active_conversation_id != turn.conversation_id
            or pointer.revision != command.pointer_revision or answer != SAVED + command.replacement):
        raise ApplicationStateConflictError("Passage lost its original conversation or reply")
    conn.execute("SET LOCAL lock_timeout = '500ms'")
    pages.lock_saved_page(conn, command.target.document_id, world_id=turn.world_id)
    _require_target(conn, turn, command, actor)
    return _write(conn, turn.world_id, turn.turn_id, turn.turn_id, command.target, command.replacement,
                  command.principal, actor).link()


def _verify_revisions(conn, world, saved):
    """A receipt identifies the revisions. Only the Page history proves the original bytes."""
    from application_state.content import repository

    revisions = []
    for target, text in ((saved.before, saved.original), (saved.after, saved.replacement)):
        revision = repository.get_work_revision(conn, target.work_revision_id)
        if (revision is None or revision.world_id != world or revision.work_object_id != target.document_id
                or revision.content_sha256 != target.content_sha256
                or sha256(revision.markdown.encode()).hexdigest() != target.content_sha256
                or revision.markdown.encode()[target.start_byte:target.end_byte] != text.encode()):
            raise ApplicationStateConflictError("Passage does not match Page history")
        revisions.append(revision)
    before, after = revisions
    raw = before.markdown.encode()
    if (after.revision_n != before.revision_n + 1
            or after.markdown.encode() != raw[:saved.before.start_byte] + saved.replacement.encode() + raw[saved.before.end_byte:]):
        raise ApplicationStateConflictError("Page history does not prove a single passage change")
    return before, after


def _verify_successor(saved, committed, undo, source):
    """An older edit or a matching paragraph elsewhere cannot prove this Undo."""
    from application_state.content.markdown_source_blocks import unchanged_section_span

    start, end = saved.after.start_byte, saved.after.end_byte
    if source.work_revision_id == committed.work_revision_id:
        if undo.before == saved.after:
            return
    elif source.revision_n > committed.revision_n:
        span = unchanged_section_span(committed.markdown, source.markdown, start, end)
        if span == (undo.before.start_byte, undo.before.end_byte):
            return
    raise ApplicationStateConflictError("Page history does not prove reversal of this passage")


def undo(conn, world, turn, root, principal, key):
    """The shared Undo handler locks the original completed turn before calling the owner."""
    if turn != root or key != uuid5(turn, f"undo:{KEY}"):
        raise ApplicationStateConflictError("Wrong passage operation")
    row = conn.execute("""SELECT t.conversation_id, t.assistant_text, c.actor_key
        FROM agent.turn t JOIN agent.capability_claim c USING (turn_id)
        WHERE t.world_id=%s AND t.turn_id=%s AND t.status='completed'""", (world, turn)).fetchone()
    if not row:
        raise ApplicationStateConflictError("Missing passage turn")
    conversation, answer, actor = row
    _authorize(principal, world, actor)
    answers = {turn: answer}
    record = next(_load(conn, world, conversation, answers, verify_history=True), None)
    if not record:
        raise ApplicationStateConflictError("No committed passage to restore")
    _, saved, inverse = record
    if inverse:
        return inverse
    _write(conn, world, turn, key, saved.after, saved.original, principal, actor)
    confirmed = next(_load(conn, world, conversation, answers, verify_history=True), None)
    if not confirmed or confirmed[2] is None:
        raise ApplicationStateConflictError("Could not verify the restored passage")
    return confirmed[2]
