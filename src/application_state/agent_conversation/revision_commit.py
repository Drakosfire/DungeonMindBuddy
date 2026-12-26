"""The accepting turn owns the effect. Only the Page owner can change Markdown."""
from dataclasses import dataclass
from hashlib import sha256
from uuid import UUID

from pydantic import Field, model_validator

from application_state.errors import ApplicationStateConflictError
from .collaboration import Closed
from .action_change import VerifiedChange
from .revision_destination import CitedParagraph
from .revision_objective import CompletedRevision, recorded_response, requires_destination, settled_destination


class RevisionCommitted(Closed):
    offer_turn_id: UUID
    accepting_turn_id: UUID
    document_title: str
    before: CitedParagraph
    after: CitedParagraph
    receipt_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class SavedPassageLink(Closed):
    turn_id: UUID
    document_id: UUID
    title: str
    change: VerifiedChange | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def require_original(self):
        if self.change is not None and self.change.before is None:
            raise ValueError("Missing original passage")
        return self

    @classmethod
    def historical(cls, receipt, replay, turn_id, answer):
        if replay is not None:
            if receipt is not None:
                raise ValueError("Multiple passage results")
            return cls.from_replay(CompletedRevision.model_validate(replay))
        if receipt is not None:
            return cls.from_receipt(RevisionCommitted.model_validate(receipt), turn_id, answer)
        return None

    @classmethod
    def from_receipt(cls, saved: RevisionCommitted, turn_id: UUID, answer: str):
        from .revision_output import SAVED
        if (saved.accepting_turn_id != turn_id or not answer.startswith(SAVED)
                or sha256(answer.removeprefix(SAVED).encode()).hexdigest() != saved.after.paragraph_sha256):
            raise ValueError("Saved passage does not match this reply")
        return cls(turn_id=turn_id, document_id=saved.after.document_id, title=saved.document_title)

    @classmethod
    def from_replay(cls, replay: CompletedRevision):
        return cls(turn_id=replay.accepting_turn_id, document_id=replay.document_id, title=replay.title)


def saved_passage_link(turn):
    """Project only the verified binding from this completed turn."""
    link = getattr(turn, "saved_passage", None)
    events = getattr(getattr(turn, "graph_context_execution", None), "events", ())
    if not events:
        return link
    return SavedPassageLink.historical(
        getattr(events[-1], "revision_receipt", None), getattr(events[-1], "revision_replay", None),
        turn.turn_id, turn.assistant_text,
    )


def _fingerprint(response, turn_id, before, after, title):
    from .types import canonical_sha256
    return canonical_sha256(dict(response=response.model_dump(mode="json"),
        accepting_turn_id=str(turn_id), before=before.model_dump(mode="json"),
        after=after.model_dump(mode="json"), document_title=title))


def receipt(turn):
    """Verify the receipt bound to the final completion, without reopening today's page."""
    execution = turn.graph_context_execution
    events = getattr(execution, "events", ())
    receipts = [e for e in events if getattr(e, "revision_receipt", None) is not None]
    if events and (reason := getattr(events[-1], "revision_no_change", None)):
        from .revision_output import eligible, no_change_text, producing_writer
        from .types import CompletionBindingEventV1
        writer = producing_writer(execution)
        if (type(events[-1]) is not CompletionBindingEventV1 or turn.status != "completed"
                or receipts or events[-1].revision_replay or not eligible(execution)
                or writer is None or (writer.prior_empty_wording is None and reason != "echoed_offer")
                or events[-1].provider_attempt_id != writer.provider_attempt_id
                or turn.assistant_text != no_change_text(reason)):
            raise ValueError("No-change outcome differs from its completed reassessment")
        return None
    if not receipts:
        if turn.status == "completed" and events and getattr(events[-1], "kind", None) == "completion_binding":
            from .revision_output import SAVED, eligible
            if (turn.assistant_text or "").startswith(SAVED) and eligible(execution):
                raise ValueError("Saved revision lost its receipt")
        return None
    from .types import CompletionBindingEventV1
    binding, = receipts
    if type(binding) is not CompletionBindingEventV1 or binding != events[-1] or turn.status != "completed":
        raise ValueError("A revision receipt must close its completed turn")
    saved = binding.revision_receipt
    response = recorded_response(execution)
    if not requires_destination(response) or saved.accepting_turn_id != turn.turn_id:
        raise ValueError("Revision receipt belongs to another turn")
    response.objective.require_scope(turn.world_id, turn.conversation_id, turn.sequence)
    from .revision_output import SAVED
    original_text = turn.assistant_text or ""
    replacement = original_text.removeprefix(SAVED).encode()
    old, new = saved.before, saved.after
    if (not original_text.startswith(SAVED) or sha256(replacement).hexdigest() != new.paragraph_sha256
            or new.end_byte - new.start_byte != len(replacement)
            or saved.offer_turn_id != response.objective.offer_turn_id
            or settled_destination(execution) != old or new.document_id != old.document_id
            or new.start_byte != old.start_byte or new.work_revision_id == old.work_revision_id
            or new.content_sha256 == old.content_sha256 or new.paragraph_sha256 == old.paragraph_sha256
            or new.object_revision != old.object_revision + 1
            or new.working_copy_revision != (old.working_copy_revision or 0) + 1
            or saved.receipt_sha256 != _fingerprint(response, saved.accepting_turn_id, old, new, saved.document_title)):
        raise ValueError("Receipt differs from the selected passage or accepted revision")
    return saved


@dataclass(frozen=True)
class RevisionInput:
    """Host identity travels with the writer call, never in its prompt."""
    accepting_turn_id: UUID
    offer_turn_id: UUID
    target: CitedParagraph
    original: str
    correction: str
    offer: str
    reply: str
    prior_replies: tuple[str, ...] = ()

    def prompt(self):
        return dict(original_paragraph=self.original, author_correction=self.correction,
                    accepted_offer=self.offer, latest_author_reply=self.reply,
                    **({"prior_author_replies": list(self.prior_replies)} if self.prior_replies else {}))


def writer_input(conn, turn, readers):
    """Reopen the same selection before generation and under the save lock."""
    from .revision_destination import bind_destination, RevisionLeads
    from .revision_objective import verify_focus_locked
    from .revision_selection import verified_request, passage_map, current_passages

    execution = turn.graph_context_execution
    response = recorded_response(execution)
    target = settled_destination(execution)
    if not requires_destination(response) or type(target) is not CitedParagraph:
        raise ApplicationStateConflictError("No verified passage for this revision")
    history = verify_focus_locked(conn, turn, response.objective)
    opening, = (e for e in execution.events if getattr(e, "revision_response", None) is not None)
    if type(opening.revision_destination) is RevisionLeads:
        request = verified_request(conn, turn, opening, readers)
        if isinstance(request, str):
            raise ApplicationStateConflictError("Passage comparison is no longer current")
        # Keep the exact alias set after title disambiguation, without rereading candidates.
        passages = request.state["passages"]
        matches = [passages[key]["text"] for key, ref in passage_map(opening.revision_destination).items()
                   if ref == target and key in passages]
        if len(matches) != 1:
            raise ApplicationStateConflictError("Selected paragraph is outside the verified comparison")
        original = matches[0]
    else:
        checked = bind_destination(conn, turn, opening, readers=readers, history=history, recheck=True)
        if checked.revision_destination != target:
            raise ApplicationStateConflictError("The cited passage changed")
        passages = current_passages(conn, turn.world_id, RevisionLeads(passages=(target,)))
        if isinstance(passages, str):
            raise ApplicationStateConflictError("The cited passage is no longer available")
        original = passages["passage1"]["text"]
    objective = response.objective
    return RevisionInput(turn.turn_id, objective.offer_turn_id, target, original,
                         objective.correction, objective.proposal.text, turn.user_text,
                         objective.detail_replies)


def commit(conn, turn, proof, *, readers, authorize_current_access, authorize_write, write_paragraph):
    """Called only after the shared producer proof and captured answer match the locked turn."""
    from .revision_output import FORMAT, producing_writer, verify_messages, resolve_wording
    from .source_writer_output import strict_json
    from application_state.content import pages
    from .revision_destination import paragraph_identity

    body = strict_json(proof.prepared_request_json)
    if body["text"]["format"]["name"] != FORMAT:
        raise ApplicationStateConflictError("Expected a verified passage writer")
    prepared = writer_input(conn, turn, readers)
    packet = verify_messages(turn.graph_context_execution, body)
    if prepared.prompt() != packet:
        raise ApplicationStateConflictError("Revision writer input changed")
    result = resolve_wording(strict_json(proof.raw_output_json), producing_writer(turn.graph_context_execution), packet)
    if isinstance(result, str):
        return result
    replacement = result.replacement

    def authorize(tx, page, size):
        return (authorize_current_access(tx, turn, None) is True
                and authorize_write(tx, turn, page, size) is True)

    target = prepared.target
    execution = turn.graph_context_execution
    response = recorded_response(execution)

    state, revision = write_paragraph(conn, world_id=turn.world_id, target=target,
        replacement=replacement, authorize_write=authorize)
    saved = pages.saved_prose_snapshot(conn, target.document_id, world_id=turn.world_id)
    end = target.start_byte + len(replacement.encode())
    if (saved is None or saved.dirty or saved.work_revision_id != revision.work_revision_id
            or saved.markdown.encode()[target.start_byte:end] != replacement.encode()):
        raise ApplicationStateConflictError("Committed passage differs from requested replacement")
    digest = sha256(replacement.encode()).hexdigest()
    after = paragraph_identity(target.document_id, saved, target.start_byte, end, digest)
    return RevisionCommitted(offer_turn_id=response.objective.offer_turn_id, accepting_turn_id=turn.turn_id,
        document_title=state.page.title, before=target,
        after=after,
        receipt_sha256=_fingerprint(response, turn.turn_id, target, after, state.page.title))


def locate_saved_paragraph(conn, world_id, target, snapshot):
    """Return the exact saved paragraph, including a verified move after unrelated edits."""
    from application_state.content import repository
    from application_state.content.markdown_source_blocks import unchanged_section_span
    from .revision_destination import paragraph_identity

    if snapshot.work_revision_id == target.work_revision_id and snapshot.content_sha256 == target.content_sha256:
        return target
    if (snapshot.object_revision > target.object_revision and snapshot.work_revision_id != target.work_revision_id
            and not snapshot.dirty and snapshot.recap_session is None):
        previous = repository.get_work_revision(conn, target.work_revision_id)
        if (previous is not None and previous.world_id == world_id and previous.work_object_id == target.document_id
                and previous.content_sha256 == target.content_sha256
                and sha256(previous.markdown.encode()).hexdigest() == target.content_sha256):
            span = unchanged_section_span(previous.markdown, snapshot.markdown, target.start_byte, target.end_byte)
            if span is not None:
                return paragraph_identity(target.document_id, snapshot, *span, target.paragraph_sha256)
    raise ApplicationStateConflictError("Page changed since this edit")


def passage_location(service, world_id: str, turn_id: UUID):
    """Resolve a saved turn against current committed prose. Never redirect to nearby text."""
    from application_state.content import pages
    from application_state.errors import ApplicationStateNotFoundError
    from .types import Turn

    turn = service.inspect_turn(world_id=world_id, turn_id=turn_id)
    if not isinstance(turn, Turn) or turn.world_id != world_id or turn.turn_id != turn_id:
        raise ValueError("Saved passage belongs to another turn")
    with pages.page_read_snapshot() as conn:
        if turn.saved_document is not None and turn.saved_document.change.before is not None:
            from .document_location import edit_location
            return edit_location(conn, turn)
        if turn.saved_passage is not None:
            from .passage_action import saved_target
            target = saved_target(conn, turn)
        else:
            saved = receipt(turn)
            if saved is None:
                raise ApplicationStateNotFoundError("No saved passage for this turn")
            target = saved.after
        snapshot = pages.saved_prose_snapshot(conn, target.document_id, world_id=world_id)
        if snapshot is None:
            raise ApplicationStateNotFoundError("Saved page unavailable")
        target = locate_saved_paragraph(conn, world_id, target, snapshot)
    body = snapshot.markdown.encode()
    passage = body[target.start_byte:target.end_byte]
    if sha256(passage).hexdigest() != target.paragraph_sha256:
        raise ValueError("Saved paragraph differs from the receipt")
    start = _source_line(body, target.start_byte)
    return {
        "turn_id": str(turn_id), "document_id": str(target.document_id),
        "content_sha256": target.content_sha256,
        "start_line": start, "end_line": start + passage.count(b"\n"),
    }


def _source_line(body: bytes, offset: int) -> int:
    # Match Markdown line boundaries without normalizing the receipt's UTF-8 offsets.
    return (1 + body.count(b"\n", 0, offset)
             + body.count(b"\r", 0, offset)
             - body.count(b"\r\n", 0, offset))
