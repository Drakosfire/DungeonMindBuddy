"""Link two Jev requests to one compiled opening without sharing host identifiers."""
from hashlib import sha256
import json
from typing import Literal
from uuid import UUID

from generationengine.types import DecisionRequest, DecisionResult
from pydantic import BaseModel, ConfigDict

from .help_domain import prepare_domain_v1, selected_domain_v1
from .jev_retrieval_contract import (
    Digest, NativePlayIntentDecisionInputV1, NativeRetrievalDecisionInputV2,
    prepare_decision, validate_choice_wire,
)
from .source_writer_output import strict_json


class DomainLinkV1(BaseModel):
    """Host commitment. Verify against retained evidence before admitting Action."""
    model_config = ConfigDict(extra="forbid", frozen=True)

    version: Literal["domain_v1"] = "domain_v1"
    provider_attempt_id: UUID
    decision_request_id: UUID
    parent_sha256: Digest
    envelope_sha256: Digest
    response_sha256: Digest
    selected: Literal["remember", "understand", "imagine", "decide", "make", "change", "run"]

    def pi_vote(self):
        data = json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
        return {"selected": self.selected, "receipt": sha256(data.encode()).hexdigest()}


def _opening(parent):
    if type(parent) is not NativePlayIntentDecisionInputV1 and (
        type(parent) is not NativeRetrievalDecisionInputV2 or not parent.world_opening_version
        or parent.dialogue and parent.history_format != "complete_v2"
    ):
        raise ValueError("Domain requires a current conversation opening")
    return prepare_decision(parent)


def domain_question(parent, opening=None):
    """Use the recorded wording for both dispatch and verification."""
    return prepare_domain_v1(
        _opening(parent) if opening is None else opening, menu=parent.domain_menu,
        graph_creation=getattr(parent, "graph_domain_wording", None) == "v1",
        catalog_lookup=getattr(parent, "inventory_menu", None) in ("v2", "lineup_v1", "lineup_v2", "lineup_v3"),
    )


def bind_domain_v1(parent, request: bytes, response: str) -> DomainLinkV1:
    """Recompute from the original parent, exact provider body and retained GE result."""
    question = domain_question(parent)
    validate_choice_wire(question, request, descriptions=True, ordered_state=True)
    wire = strict_json(request)
    criteria = wire["questions"]["domain"]["criteria"]
    if tuple(criteria) != question.questions[0].options:
        raise ValueError("Domain order changed")
    result = DecisionResult.model_validate(strict_json(response))
    return DomainLinkV1(
        provider_attempt_id=parent.parent_attempt_id, decision_request_id=parent.request_id,
        parent_sha256=parent.digest, envelope_sha256=sha256(request).hexdigest(),
        response_sha256=sha256(response.encode()).hexdigest(), selected=selected_domain_v1(result),
    )


def prepare_action_v1(parent, link: DomainLinkV1) -> DecisionRequest:
    """Rebuild from the original authorized menu and its recorded policy."""
    if parent.parent_attempt_id == link.provider_attempt_id or parent.request_id == link.decision_request_id:
        raise ValueError("Action requires a distinct provider attempt and decision request")
    prior = parent.model_copy(update={
        "parent_attempt_id": link.provider_attempt_id, "request_id": link.decision_request_id,
    })
    if prior.digest != link.parent_sha256:
        raise ValueError("Action differs from the original Domain opening")
    opening = _opening(parent)
    questions = tuple(
        question.model_copy(update={"question": f"Requested help: {link.selected.title()}. {question.question}"})
        if question.name == "requested_work" else question
        for question in opening.questions
    )
    action = opening.model_copy(update={"questions": questions})
    if parent.domain_menu in ("segmented_v1", "make_v2", "change_v3", "document_v4", "placement_v5", "caret_v6"):
        from .domain_menu import segment_action
        action = segment_action(action, link.selected)
        if link.selected == "remember" and getattr(parent, "inventory_menu", None):
            from .remember_action import remember
            return remember(action, link.selected, lineup=parent.inventory_menu if parent.offers_lineup else None)
        if parent.domain_menu in ("make_v2", "change_v3", "document_v4", "placement_v5", "caret_v6") and link.selected == "make":
            from .make_action import describe_make
            wording = getattr(parent, "make_action_wording", None)
            if wording == "reply_scope_v3":
                from .surface_action_catalog import WORLD_SUGGESTIONS
                work, = (q for q in action.questions if q.name == "requested_work")
                if WORLD_SUGGESTIONS.isdisjoint(work.options):
                    action = action.model_copy(update={"questions": tuple(
                        q for q in action.questions if q.name != "requested_result"
                    )})
                wording = "reply_scope_v2"
            return describe_make(action, wording=wording)
        if parent.domain_menu in ("change_v3", "document_v4", "placement_v5", "caret_v6") and link.selected == "change":
            from .change_action import describe_change
            return describe_change(action, placement=parent.domain_menu == "placement_v5",
                                   direct_caret=parent.domain_menu == "caret_v6",
                                   draft_action=parent.draft_action_wording == "v1",
                                   drafts=getattr(parent, "authoring_intent", None) == "request_v2",
                                   play_fields=parent.play_field_wording == "v1",
                                   combat_notes=parent.combat_note_wording == "v1")
    return action


def verify_action_v1(parent, link: DomainLinkV1, *, domain_request: bytes, domain_response: str,
                     action_request: bytes, flash=False) -> None:
    """Replay from independently retained provider evidence, never a predicted vote."""
    expected = prepare_action_v1(parent, link)
    prior = parent.model_copy(update={
        "parent_attempt_id": link.provider_attempt_id, "request_id": link.decision_request_id,
    })
    if bind_domain_v1(prior, domain_request, domain_response) != link:
        raise ValueError("Action does not follow the retained Domain result")
    if flash:
        from .hybrid_action import eligible, body
        if not eligible(parent, link):
            raise ValueError("Changed Flash action")
        if action_request not in (body(expected), body(expected, historical=False)):
            raise ValueError("Changed Flash action request")
        return
    validate_choice_wire(expected, action_request, descriptions=True, ordered_state=True)
    questions = strict_json(action_request)["questions"]
    if tuple(questions) != tuple(q.name for q in expected.questions) or any(
        tuple(questions[q.name]["criteria"]) != q.options for q in expected.questions
    ):
        raise ValueError("Action menu order changed")
