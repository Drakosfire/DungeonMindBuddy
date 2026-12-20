"""An offered change is dialogue. Only the document owner can authorize or save it."""
import re
from typing import Annotated, Literal

from pydantic import Field, field_validator

from .collaboration import Closed

FORMAT = "surface_native_evidence_selectors_v12"
DIALOGUE_FORMAT = "surface_native_evidence_selectors_v13"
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

    def bind(self, *, instruction, dialogue, supported, excerpts=()):
        """Return a visible quotation claim only when the writer quoted supplied evidence directly."""
        from .dialogue_projection import visible_assistant_text

        if self.author_quote not in instruction:
            raise ValueError("Revision offer changed the author's correction")
        quote = self.basis_quote
        if (any(quote in text for text in supported)
                or any(quote in visible_assistant_text(row) for row in dialogue)):
            return None
        # Keep every match. Never infer which version to edit from a shared quote.
        literal = re.compile(r"(?<!\w)" + re.escape(quote) + r"(?!\w)")
        handles = [handle for handle, presented, original in excerpts
                   if literal.search(presented) and literal.search(original)]
        if not handles or len(set(re.findall(r"\w+", quote.casefold()))) < 4:
            raise ValueError("Revision offer lacks the earlier account")
        return dict(kind="native_body_claim", text=quote, excerpt_handles=handles)


def run_discussion(execution):
    from .native_execution import NativePlayActionV1
    from .native_retrieval import NativePlayIntentSelectedV1

    if execution is None or type(execution.policy.action) is not NativePlayActionV1:
        return False
    opening = next((e for e in execution.events if type(e) is NativePlayIntentSelectedV1), None)
    return (execution.policy.action.intent.authored_references is None and opening is not None
            and opening.requested_work in {"discuss", "read_source"})


def plan_dialogue_allowed(execution, *, has_history):
    """Keep exact Graph receipts and evidence requests on their existing contracts."""
    from .native_plan_opening import anchored_discussion

    return (has_history and execution is not None
            and execution.policy.action.surface_id == "plan"
            and not getattr(execution.policy.action, "prior_graph_save_sha256", None)
            and anchored_discussion(execution) is not None)


def offer_version(work, execution, *, resumed=None):
    # Recompose the exact unstarted authorization, including pre-dialogue writers.
    if resumed is not None and not resumed.plan_dialogue:
        return 12
    return 13 if plan_dialogue_allowed(execution, has_history=bool(work.get("dialogue_reference"))) else 12


def verified_plan_dialogue(format_name, work, execution):
    if format_name != DIALOGUE_FORMAT:
        return False
    if offer_version(work, execution) != 13:
        raise ValueError("Plan dialogue requires a verified conversation-only opening and history")
    return True


def enabled(work, rules, evidence, execution=None, *, history=False):
    from .plan_writer_output_schema import has_native_citable_evidence

    from .build_primary_context import NATIVE_WORK_SCHEMA
    from .plan_jev_graph_packet import NATIVE_WORK_SCHEMA as PLAN_WORK_SCHEMA
    from .native_execution import NativePlanActionV2, NativePlanActionV3
    plan = (work.get("schema") == PLAN_WORK_SCHEMA and work.get("requested_work") == "discuss"
            and execution is not None and type(execution.policy.action) in (NativePlanActionV2, NativePlanActionV3))
    from .native_play_work import SCHEMA as PLAY_WORK_SCHEMA
    play = work.get("schema") == PLAY_WORK_SCHEMA and run_discussion(execution)
    contract = work.get("response_contract", {})
    build = (work.get("schema") == NATIVE_WORK_SCHEMA and contract.get("purpose") == "fulfill"
             and contract.get("requested_work") == "discuss" and contract.get("operation") == "answer_from_sources")
    return ((build or plan or play or (work.get("schema") == "dmb_world_discussion_v1"
                                      and work.get("requested_work") != "write_current_page")) and not rules.lookups
            and not (work.get("current_draft") or {}).get("requested_change")
            and not any(e.revision_response.relation not in {"amend", "new_topic"}
                        for e in getattr(execution, "events", ()) if getattr(e, "revision_response", None))
            and ((build and (history or bool(work.get("artifact_under_edit", {}).get("sections"))
                              or bool(work.get("related_authored_pages", {}).get("pages"))))
                 or (play and bool(work.get("dialogue"))) or bool(work.get("dialogue_reference")) or has_native_citable_evidence(evidence)))


GUIDANCE = (
    "When the author corrects a specific earlier account and a source revision is a useful next step, "
    "use one final revision_offer segment. In text, offer the precise proposed change to that account "
    "as a question. Preserve every correction and qualifier. Keep identities and memberships "
    "exact. Never weaken membership to sympathy or association. Copy author_quote verbatim from this "
    "user message and basis_quote verbatim from the earlier assistant account or a cited claim in this "
    "answer. If quoting an original passage directly, copy a distinctive sentence from an included "
    "source excerpt and name the source in the offer when known. Use at most 500 characters each. "
    "These quotes are for continuity, "
    "never proof of permission or a destination. Use ordinary discussion for questions, brainstorming, "
    "quoted instructions, hypotheticals, previews, declines or missing quotes. Never promise or report a save."
)
