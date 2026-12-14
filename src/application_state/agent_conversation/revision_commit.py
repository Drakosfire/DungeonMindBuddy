"""The accepting turn owns the effect. Only the Page owner can change Markdown."""
from dataclasses import dataclass
from hashlib import sha256
from typing import Literal
from uuid import UUID, uuid4

from pydantic import Field

from application_state.errors import ApplicationStateConflictError, ApplicationStateValidationError
from . import types as t
from .revision_destination import CitedParagraph
from .revision_objective import recorded_response, requires_destination, settled_destination


class RevisionCommitted(t.GraphExecutionEventBaseV1):
    kind: Literal["revision_committed"] = "revision_committed"
    offer_turn_id: UUID
    accepting_turn_id: UUID
    document_title: str
    before: CitedParagraph
    after: CitedParagraph
    receipt_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


def _fingerprint(response, turn_id, before, after, title):
    return t.canonical_sha256(dict(response=response.model_dump(mode="json"),
        accepting_turn_id=str(turn_id), before=before.model_dump(mode="json"),
        after=after.model_dump(mode="json"), document_title=title))


def receipt(execution):
    """Read the original receipt without rerunning a comparison or visiting today's document."""
    events = getattr(execution, "events", ())
    commits = [event for event in events if type(event) is RevisionCommitted]
    if not commits:
        return None
    if len(commits) != 1:
        raise ValueError("Only one passage commit per turn")
    saved = commits[0]
    prefix = execution.model_copy(update={"events": events[:saved.sequence]})
    response = recorded_response(prefix)
    old, new = saved.before, saved.after
    if (not requires_destination(response) or saved.offer_turn_id != response.objective.offer_turn_id
            or settled_destination(prefix) != old or new.document_id != old.document_id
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

    def prompt(self):
        return dict(original_paragraph=self.original, author_correction=self.correction,
                    accepted_offer=self.offer)


def writer_input(conn, turn, readers):
    """Reopen the same selection before generation and under the save lock."""
    from .revision_destination import bind_destination, RevisionLeads
    from .revision_objective import verify_focus_locked
    from .revision_selection import verified_request, passage_map, current_passages

    execution = turn.graph_context_execution
    response = recorded_response(execution)
    target = settled_destination(execution)
    if receipt(execution) is not None or not requires_destination(response) or type(target) is not CitedParagraph:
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
                         objective.correction, objective.proposal.text)


def commit(conn, turn, *, prepared, replacement, readers, authorize_write, write_paragraph):
    from application_state.content import pages
    from .revision_destination import paragraph_identity

    if type(prepared) is not RevisionInput or writer_input(conn, turn, readers) != prepared:
        raise ApplicationStateConflictError("Revision writer input changed")
    target = prepared.target
    execution = turn.graph_context_execution
    response = recorded_response(execution)

    state, revision = write_paragraph(conn, world_id=turn.world_id, target=target,
        replacement=replacement, authorize_write=lambda tx, page, size: authorize_write(tx, turn, page, size))
    saved = pages.saved_prose_snapshot(conn, target.document_id, world_id=turn.world_id)
    end = target.start_byte + len(replacement.encode())
    if (saved is None or saved.dirty or saved.work_revision_id != revision.work_revision_id
            or saved.markdown.encode()[target.start_byte:end] != replacement.encode()):
        raise ApplicationStateConflictError("Committed passage differs from requested replacement")
    digest = sha256(replacement.encode()).hexdigest()
    after = paragraph_identity(target.document_id, saved, target.start_byte, end, digest)
    return RevisionCommitted(sequence=len(execution.events), event_id=uuid4(),
        offer_turn_id=response.objective.offer_turn_id, accepting_turn_id=turn.turn_id,
        document_title=state.page.title, before=target,
        after=after,
        receipt_sha256=_fingerprint(response, turn.turn_id, target, after, state.page.title))
