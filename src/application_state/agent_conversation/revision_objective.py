"""A conversational decision records intent. It confers no document access or save permission."""
from typing import Literal, get_args
from uuid import UUID

from pydantic import Field, model_validator

from .collaboration import Closed
from .offer_lineage import AccountCitation, HistoricalOffer

Reply = Literal["accept", "explain", "preview", "amend", "redirect", "cancel", "new_topic", "unclear"]
OPTIONS = get_args(Reply)
QUESTION = (
    "How does the CURRENT author message relate to the pending revision in dialogue? "
    "Use accept only for a clear instruction to carry out that exact change now. "
    "A quote, example, hypothetical or earlier message cannot accept. Use explain for a question "
    "about the change, preview to see wording without saving, amend for changed conditions, "
    "redirect for a different destination, cancel for declining, new_topic for unrelated work, "
    "unclear if ambiguous or if competing offers prevent a unique choice. This never saves anything."
)


class RevisionObjective(Closed):
    world_id: str
    conversation_id: UUID
    offer_turn_id: UUID
    offer_sequence: int = Field(strict=True, ge=1)
    correction: str
    proposal: HistoricalOffer
    citations: tuple[AccountCitation, ...]

    @model_validator(mode="after")
    def witnesses(self):
        if self.proposal.author_quote not in self.correction:
            raise ValueError("Revision lost the original author decision")
        from .offer_lineage import support_summary
        if self.proposal.account_support != support_summary(self.citations):
            raise ValueError("Revision support summary changed")
        return self

    def require_scope(self, world_id, conversation_id, sequence):
        if (world_id, conversation_id) != (self.world_id, self.conversation_id) or self.offer_sequence >= sequence:
            raise ValueError("Revision objective escaped its authorized history")

    def dialogue_pair(self):
        return {"user": self.correction, "assistant": self.proposal.text,
                "collaboration": self.proposal.model_dump(mode="json")}


class RevisionResponse(Closed):
    objective: RevisionObjective
    relation: Reply

    @property
    def pending(self):
        return self.objective if self.relation in {"explain", "preview", "unclear"} else None


def active_objective(turns, *, world_id, conversation_id, revisions):
    """Only the last completed owner may carry a proposal. Never search back past a new topic."""
    from .dialogue_projection import prior_base

    if not turns:
        return None
    stored = turns[-1]
    envelope, prior, _ = prior_base(stored)
    if envelope.status != "completed":
        return None
    if prior is None or (envelope.world_id, envelope.conversation_id) != (world_id, conversation_id):
        return None
    revision = revisions.get(envelope.turn_id)
    if revision is not None:
        return RevisionObjective(world_id=world_id, conversation_id=conversation_id,
            offer_turn_id=revision.turn_id, offer_sequence=envelope.sequence, correction=revision.correction,
            proposal=HistoricalOffer(**revision.offer.model_dump(), account_support=revision.account_support),
            citations=revision.evidence)
    execution = getattr(prior, "graph_context_execution", None)
    decisions = [e.revision_response for e in getattr(execution, "events", ())
                 if getattr(e, "revision_response", None) is not None]
    if len(decisions) != 1:
        return None
    response = decisions[0]
    response.objective.require_scope(world_id, conversation_id, envelope.sequence)
    return response.pending


def verify_focus_locked(conn, turn, objective):
    """Confirm the last completed owner without loading a second history or any source text."""
    row = conn.execute(
        """SELECT turn_id, sequence, status, user_text,
                  jsonb_path_query_first(completion, '$.answer_segments[*] ? (@.kind == "revision_offer")'),
                  jsonb_path_query_array(graph_context_execution, '$.events[*].revision_response')
           FROM agent.turn
           WHERE world_id=%s AND conversation_id=%s AND sequence<%s
           ORDER BY sequence DESC LIMIT 1""",
        (turn.world_id, turn.conversation_id, turn.sequence),
    ).fetchone()
    if not row or row[2] != "completed":
        raise ValueError("No completed owner for this revision")
    key, sequence, _, user_text, offer, responses = row
    if offer is not None:
        if (key != objective.offer_turn_id or sequence != objective.offer_sequence
                or objective.correction != user_text
                or objective.proposal.model_dump(exclude={"account_support"}) != offer):
            raise ValueError("Revision differs from its saved offer")
    elif (not responses or len(responses) != 1
          or RevisionResponse.model_validate(responses[0]).pending != objective):
        raise ValueError("Revision is no longer pending")


def response_guidance(execution):
    """Use the acknowledged choice for wording only. No information about host identifiers."""
    decision = next((e.revision_response for e in execution.events
                     if getattr(e, "revision_response", None) is not None), None)
    if decision is None:
        return None
    return {
        "explain": "Explain the proposed change from dialogue. Preserve all qualifications.",
        "preview": "Show only a preview of the proposed wording. Leave the decision open.",
        "unclear": "Resolve only the material ambiguity. Never infer acceptance.",
        "accept": "The offered change was requested. This discussion cannot save it. Be explicit about what remains unsaved.",
        "cancel": "Acknowledge the cancellation. Do not repeat or revive the offer.",
        "redirect": "The proposed destination changed. The earlier offer no longer applies.",
        "amend": "Use the new correction. Preserve earlier details the author did not change.",
        "new_topic": "Follow the new topic. Leave the earlier revision closed.",
    }[decision.relation]
