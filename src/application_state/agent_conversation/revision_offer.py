"""An offered change is dialogue. Only the document owner can authorize or save it."""
from typing import Annotated, Literal

from pydantic import Field, field_validator

from .collaboration import Closed

FORMAT = "surface_native_evidence_selectors_v12"
Quote = Annotated[str, Field(strict=True, min_length=1, max_length=500)]


class RevisionOffer(Closed):
    kind: Literal["revision_offer"]
    text: str = Field(strict=True, min_length=1, max_length=2000)
    author_quote: Quote
    basis_quote: Quote

    @field_validator("text", "author_quote", "basis_quote")
    @classmethod
    def readable(cls, value):
        if not value.strip() or "\x00" in value:
            raise ValueError("A revision offer needs readable wording and literal quotes")
        return value

    def bind(self, *, instruction, dialogue, supported):
        """Check the two witnesses. Prior dialogue is only a lead for source resolution."""
        from .dialogue_projection import visible_assistant_text

        if self.author_quote not in instruction:
            raise ValueError("Revision offer changed the author's correction")
        if not (any(self.basis_quote in text for text in supported)
                or any(self.basis_quote in visible_assistant_text(row) for row in dialogue)):
            raise ValueError("Revision offer lacks the earlier account")


def enabled(work, rules, evidence, execution=None, *, history=False):
    from .plan_writer_output_schema import has_native_citable_evidence

    from .build_primary_context import NATIVE_WORK_SCHEMA
    contract = work.get("response_contract", {})
    build = (work.get("schema") == NATIVE_WORK_SCHEMA and contract.get("purpose") == "fulfill"
             and contract.get("requested_work") == "discuss" and contract.get("operation") == "answer_from_sources")
    return ((build or work.get("schema") == "dmb_world_discussion_v1") and not rules.lookups
            and not (work.get("current_draft") or {}).get("requested_change")
            and not any(e.revision_response.relation not in {"amend", "redirect", "new_topic"}
                        for e in getattr(execution, "events", ()) if getattr(e, "revision_response", None))
            and ((build and (history or bool(work.get("artifact_under_edit", {}).get("sections"))
                              or bool(work.get("related_authored_pages", {}).get("pages"))))
                 or bool(work.get("dialogue_reference")) or has_native_citable_evidence(evidence)))


GUIDANCE = (
    "When the author corrects a specific earlier account and a source revision is a useful next step, "
    "use one final revision_offer segment. In text, offer the precise proposed change to that account "
    "as a question. Preserve every correction and qualifier. Keep identities and memberships "
    "exact. Never weaken membership to sympathy or association. Copy author_quote verbatim from this "
    "user message and basis_quote verbatim from the earlier assistant account or a cited claim in this "
    "answer. Use a distinctive excerpt, at most 500 characters each. These quotes are for continuity, "
    "never proof of permission or a destination. Use ordinary discussion for questions, brainstorming, "
    "quoted instructions, hypotheticals, previews, declines or missing quotes. Never promise or report a save."
)
