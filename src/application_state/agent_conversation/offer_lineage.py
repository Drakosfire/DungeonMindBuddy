"""Link a quoted account to its original cited segments, never to a write target."""

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from .revision_offer import RevisionOffer

# The World opening admits at most this many prior turn slots.
WORLD_HISTORY_LIMIT = 50
BUILD_HISTORY_LIMIT = 6


class HistoricalOffer(RevisionOffer):
    """Conversation-only summary. Never accepted as a writer output."""
    account_support: Literal["conversation only", "one cited source revision", "multiple cited source revisions"]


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
        return support_summary(self.evidence)


def support_summary(evidence):
    sources = {(ref.artifact, ref.revision) for ref in evidence}
    if not sources:
        return "conversation only"
    return "one cited source revision" if len(sources) == 1 else "multiple cited source revisions"


def cited_claims(turn):
    """Only previously validated citation bindings count. Ignore unclaimed reads."""
    from .build_related_pages import RelatedPageClaim

    completion = turn.completion
    for index, segment in enumerate(getattr(completion, "answer_segments", ()) or ()):
        if not isinstance(segment, RelatedPageClaim) or segment.text not in (turn.assistant_text or ""):
            continue
        # Unlike current-page citations the validated page and passage witnesses
        # live on the segment itself. The index reopens those exact witnesses.
        page = segment.page
        if page.world_id != turn.world_id:
            raise ValueError("Related claim escaped its World")
        ref = AccountCitation(turn.turn_id, turn.attempt, index,
            f"page:{page.document_id}", f"{page.registry_revision}:{page.content_sha256}")
        yield segment.text, ref
    for cite in getattr(completion, "saved_source_citations", ()):
        segment = completion.answer_segments[cite.segment_index]
        if segment.kind != "saved_source_claim" or segment.text not in (turn.assistant_text or ""):
            continue
        basis = turn.graph_context_receipt.work_context.source_basis
        if segment.content_sha256 != basis.content_sha256 or basis.world_id != turn.world_id:
            raise ValueError("Saved claim differs from its page revision")
        yield segment.text, AccountCitation(turn.turn_id, turn.attempt, cite.segment_index,
            f"page:{basis.document_id}", f"{basis.registry_revision}:{basis.content_sha256}")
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


def matches_account(turn, text, ref, quote):
    """Only visible wording supports a substring match across turns."""
    from .build_related_pages import RelatedPageClaim

    if quote in text:
        return True
    offer = getattr(turn.completion, "revision_offer", None)
    if offer is None or offer.basis_quote != quote:
        return False
    segment = turn.completion.answer_segments[ref.segment_index]
    return isinstance(segment, RelatedPageClaim) and quote in segment.account_texts(offer)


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
        claims.extend((sequence, text, ref) for text, ref in cited_claims(prior))
        if isinstance(card, RevisionOffer):
            if card.author_quote not in envelope.user_text:
                raise ValueError("Offer changed the original correction")
            # The locked opening reopens historical claims by visible text.
            # A passage behind a paraphrase belongs only to its producing offer.
            matches = dict.fromkeys(
                ref for position, text, ref in claims
                if position >= sequence - WORLD_HISTORY_LIMIT
                and (matches_account(prior, text, ref, card.basis_quote) if position == sequence
                     else card.basis_quote in text)
            )
            # A typed amendment may quote the whole pending question instead of
            # repeating the underlying account. Keep its original quoted basis
            # for destination verification, never as permission to write.
            from .revision_objective import recorded_response
            response = recorded_response(getattr(prior, "graph_context_execution", None))
            if response is not None and response.relation == "amend":
                parent = response.objective
                parent.require_scope(world_id, conversation_id, sequence)
                if parent.target:
                    # The author may have redirected away from the cited source.
                    matches = ()
                elif (not matches and parent.citations and not parent.completed and not parent.awaiting_source
                      and card.basis_quote == parent.proposal.text):
                    card = card.model_copy(update={"basis_quote": parent.proposal.basis_quote})
                    matches = parent.citations
            revisions[envelope.turn_id] = OfferedRevision(
                envelope.turn_id, envelope.user_text, card, tuple(matches))
    return revisions
