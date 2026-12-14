"""Link a quoted account to its original cited segments, never to a write target."""

from dataclasses import dataclass
from uuid import UUID

from .revision_offer import RevisionOffer


@dataclass(frozen=True)
class AccountCitation:
    turn_id: UUID
    attempt: int
    segment_index: int
    artifact: str
    revision: str


@dataclass(frozen=True)
class OfferedRevision:
    turn_id: UUID
    correction: str
    offer: RevisionOffer
    evidence: tuple[AccountCitation, ...]

    @property
    def account_support(self):
        sources = {(ref.artifact, ref.revision) for ref in self.evidence}
        if not sources:
            return "conversation only"
        return "one cited source revision" if len(sources) == 1 else "multiple cited source revisions"


def cited_claims(turn):
    """Only previously validated citation bindings count. Ignore unclaimed reads."""
    completion = turn.completion
    groups = ("native_body_citations", "native_clause_citations", "native_assertion_citations")
    for group in groups:
        for cite in getattr(completion, group, ()):
            segment = completion.answer_segments[cite.segment_index]
            if segment.kind not in {"source_passage_claim", "native_assertion_claim"}:
                continue
            if segment.text not in (turn.assistant_text or ""):
                continue
            revision = (cite.native_source_revision_id if group == "native_body_citations"
                        else cite.source_revision_id)
            yield segment.text, AccountCitation(
                turn.turn_id, turn.attempt, cite.segment_index, cite.source_artifact_id, revision)


def offered_revisions(turns, *, world_id, conversation_id):
    """Derive support from the authorized prefix ending at each offer, in order."""
    from .dialogue_projection import prior_base

    claims = []
    revisions = {}
    sequence = 0
    for stored in turns:
        envelope, prior, card = prior_base(stored)
        if (envelope.world_id, envelope.conversation_id) != (world_id, conversation_id):
            raise ValueError("Offer escaped the authorized conversation")
        if envelope.sequence <= sequence:
            raise ValueError("Offer history must be in conversation order")
        sequence = envelope.sequence
        if prior is None:
            continue
        claims.extend(cited_claims(prior))
        if isinstance(card, RevisionOffer):
            if card.author_quote not in envelope.user_text:
                raise ValueError("Offer changed the original correction")
            matches = dict.fromkeys(ref for text, ref in claims if card.basis_quote in text)
            revisions[envelope.turn_id] = OfferedRevision(
                envelope.turn_id, envelope.user_text, card, tuple(matches))
    return revisions
