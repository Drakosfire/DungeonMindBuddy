"""One current native retrieval commitment and selected-result owner.

The existing APP Turn/claim/capture ledger owns dispatch and selection. Core owns
native source identity and support. Surface work selection remains surface-owned.
Historical Plan codecs retain their exact readers; new native retrieval records
name neither a borrowed Plan surface nor an alternate provenance authority.
"""

from __future__ import annotations

from hashlib import sha256
import json
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from . import types as t
from .revision_objective import RevisionResponse, decide_response
from .revision_destination import Destination
from .hybrid_action import is_flash, FlashResult, InventoryQuery, EvidenceTarget
from .domain_link import DomainLinkV1
from .jev_retrieval_contract import WorldEvidenceReview, parse_native_retrieval_input


class NativeBuildDecisionContextV1(t.StrictModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    context_mode: Literal["default", "long_context"]
    context_phase: Literal["navigate"]
    max_question_input_tokens: int = Field(strict=True, ge=0)
    dispatch_identity_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


class NativeRetrievalAuthorizedV1(t.PlanJevProviderAuthorizedV1):
    """Reuses host commitment fields; actual kind/work/role are native."""

    kind: Literal["native_retrieval_authorized_v1"] = "native_retrieval_authorized_v1"
    build_context: NativeBuildDecisionContextV1 | None = None
    domain_step: Literal["domain_v1"] | DomainLinkV1 | None = Field(default=None, exclude_if=lambda value: value is None)
    play_intent_opening: Literal[True] | None = Field(default=None, exclude_if=lambda value: value is None)


class NativePlanOpeningAuthorizedV1(t.PlanRequestedWorkAuthorizedV2):
    """One actual SDK envelope explicitly produces work and its first batch."""
    kind: Literal['native_plan_opening_authorized_v1'] = 'native_plan_opening_authorized_v1'
    author_scope_event_id: UUID | None = Field(default=None, exclude_if=lambda value: value is None)


class NativePlanGraphNeedAuthorizedV1(t.PlanRequestedWorkAuthorizedV2):
    """An actual Plan Graph-need SDK request, before Graph acquisition."""
    kind: Literal['native_plan_graph_need_authorized_v1'] = 'native_plan_graph_need_authorized_v1'
    parent_json: str = Field(min_length=1)


class NativePlanAuthorScopeAuthorizedV1(t.PlanRequestedWorkAuthorizedV2):
    """Source-blind interpretation input. It cannot settle opening work."""

    kind: Literal['native_plan_author_scope_authorized_v1'] = 'native_plan_author_scope_authorized_v1'
    intent_opening: Literal[True] | None = Field(default=None, exclude_if=lambda value: value is None)
    prior_scope_event_id: UUID | None = Field(default=None, exclude_if=lambda value: value is None)
    scope_review_event_ids: tuple[UUID, UUID] | None = Field(
        default=None, exclude_if=lambda value: value is None)


class WorldInventory(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    world_id: str
    pages: tuple[str, ...] | None
    statblocks: tuple[str, ...] | None


class NativeRetrievalSelectedV1(t.PlanJevRetrievalSelectionV1):
    # Provider-proven description of work, never an authorization to read.
    selected_read: Literal["read_source", "inspect_relationship", "read_current_draft",
                           "read_draft_and_source", "read_saved_work", "read_saved_work_and_source"] | None = Field(
        default=None, exclude_if=lambda value: value is None)
    evidence_target: EvidenceTarget | None = Field(default=None, exclude_if=lambda value: value is None)
    inventory_query: InventoryQuery | None = Field(default=None, exclude_if=lambda value: value is None)
    inventory: WorldInventory | Literal["local_v1"] | None = Field(default=None, exclude_if=lambda value: value is None)
    creative_offer: Literal["creative_v1", "creative_v2"] | None = Field(default=None, exclude_if=lambda value: value is None)
    optional_research: Literal[True] | None = Field(default=None, exclude_if=lambda value: value is None)
    preview_capability: str | None = Field(default=None, exclude_if=lambda value: value is None)
    graph_guidance: Literal[True] | None = Field(default=None, exclude_if=lambda value: value is None)
    core_focus: Literal["page", "comparison"] | None = Field(default=None, exclude_if=lambda value: value is None)
    saved_origin: Literal["build", "plan", "play"] | None = Field(default=None, exclude_if=lambda value: value is None)
    draft_origin: t.WorldDiscussionOrigin | None = Field(default=None, exclude_if=lambda value: value is None)
    world_action: str | None = Field(default=None, exclude_if=lambda value: value is None)
    revision_response: RevisionResponse | None = Field(default=None, exclude_if=lambda value: value is None)
    revision_destination: Destination | None = Field(default=None, exclude_if=lambda value: value is None)
    kind: Literal["native_retrieval_selected_v1"] = "native_retrieval_selected_v1"
    eligible_offer_sha256: str | None = Field(
        default=None, pattern=r"^[a-f0-9]{64}$", exclude_if=lambda value: value is None)

    @field_validator("world_action")
    @classmethod
    def registered_world_action(cls, value):
        from .surface_action_catalog import ACCENT_PREVIEWS, WORLD_SUGGESTIONS, CANCEL_CONNECT, CAPABILITIES, EDITABLE_CHAT
        if (value is not None and value not in (CANCEL_CONNECT, EDITABLE_CHAT, "find", "list", "read_saved_lineup") and value not in CAPABILITIES
                and value not in WORLD_SUGGESTIONS and value not in ACCENT_PREVIEWS):
            raise ValueError("Unknown World action")
        return value

    @model_validator(mode="after")
    def separate_suggestion(self):
        if self.creative_offer and (not self.optional_research or type(self) is not NativeRetrievalSelectedV1):
            raise ValueError("Creative lookup requires an optional opening")
        from .surface_action_catalog import ACCENT_PREVIEWS, SUGGESTIONS_WITH_SOURCE, WORLD_SUGGESTIONS, EDITABLE_CHAT

        if self.core_focus and (type(self) is not NativeRetrievalSelectedV1 or self.operation != "discover_more"
                or self.saved_origin or self.draft_origin or self.world_action or self.optional_research
                or self.preview_capability or self.graph_guidance or self.selected_handles):
            raise ValueError("Core Page focus requires its own World read")
        catalog = self.world_action in ("find", "list", "read_saved_lineup")
        if self.world_action == "read_saved_lineup" and self.inventory != "local_v1":
            raise ValueError("Saved lineup requires a local read")
        if catalog != (self.inventory is not None):
            raise ValueError("Inventory snapshot requires a matching choice")
        if (catalog or self.world_action == EDITABLE_CHAT or self.world_action in WORLD_SUGGESTIONS
                or self.world_action in ACCENT_PREVIEWS):
            operation = "discover_more" if self.world_action in SUGGESTIONS_WITH_SOURCE else "finish_retrieval"
            if (type(self) is not NativeRetrievalSelectedV1 or self.operation != operation
                    or self.draft_origin or self.saved_origin or self.preview_capability or self.graph_guidance
                    or self.revision_destination or self.revision_response and self.revision_response.relation != "new_topic"):
                raise ValueError("Suggestions, previews and chat drafts require their own World opening choice")
        return self


class NativeRetrievalSelectedV2(NativeRetrievalSelectedV1):
    kind: Literal['native_retrieval_selected_v2'] = 'native_retrieval_selected_v2'
    native_follow_up: WorldEvidenceReview | None = Field(default=None, exclude_if=lambda value: value is None)
    post_read_plan: Literal['review_after_reads', 'finish_if_selected_reads_succeed']
    exhausted_continuation_offer: Literal[True] | None = Field(
        default=None, exclude_if=lambda value: value is None)


class NativePlayIntentSelectedV1(NativeRetrievalSelectedV1):
    kind: Literal["native_play_intent_selected_v1"] = "native_play_intent_selected_v1"
    requested_work: str

    @property
    def defers_source_reads(self) -> bool:
        return self.requested_work in {"clarify_request", "different_destination", "play_edit"}


NATIVE_RETRIEVAL_SELECTION_TYPES = (
    NativeRetrievalSelectedV1, NativeRetrievalSelectedV2, NativePlayIntentSelectedV1,
)


def native_selection_types():
    """Closed native acquisition selections, including the real opening batch."""
    from .native_execution import NATIVE_PLAN_OPENING_SELECTION_TYPES
    return (*NATIVE_RETRIEVAL_SELECTION_TYPES, *NATIVE_PLAN_OPENING_SELECTION_TYPES)


def prospective_selection_types():
    from .native_execution import NATIVE_PLAN_OPENING_SELECTION_TYPES
    return (NativeRetrievalSelectedV2, *NATIVE_PLAN_OPENING_SELECTION_TYPES)


def readonly_batch_enabled(execution, *, before_sequence=None):
    """Saved Prep admits work. World discussion must first settle actual discovery."""
    from .native_corpus import initial_source_discovery_enabled
    from .native_execution import SurfaceNativeExecutionV1
    from .native_play_source_settlement import NativePlaySourceSettledV1

    if type(execution) is not SurfaceNativeExecutionV1:
        return False
    if execution.policy.action.surface_id == "world":
        return any(type(event) is NativePlaySourceSettledV1 for event in execution.events[:before_sequence])
    return initial_source_discovery_enabled(execution)


def play_read_batch_enabled(execution, *, before_sequence=None):
    if getattr(getattr(execution.policy, 'action', None), 'surface_id', None) != 'play':
        return False
    return any(
        type(event) is NativePlayIntentSelectedV1 and event.requested_work == 'read_source'
        for event in execution.events[:before_sequence])


class NativeSchedulerStopV1(t.StrictModel):
    reason: Literal['exhausted', 'no_progress', 'reviewed']
    basis_event_id: UUID
    eligible_offer_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')

    review: WorldEvidenceReview | None = Field(default=None, exclude_if=lambda value: value is None)
    unavailable_pages: tuple[str, ...] = Field(default=(), exclude_if=lambda pages: not pages)

    @model_validator(mode="after")
    def reviewed_stop(self):
        if self.unavailable_pages and (self.reason != "exhausted"
                or len(set(self.unavailable_pages)) != len(self.unavailable_pages)
                or any(not h.startswith("saved-authored-page:") for h in self.unavailable_pages)):
            raise ValueError("Unavailable pages can only close exhausted research")
        if ((self.reason == "reviewed") != (self.review is not None)
                or self.review and (self.review.basis_event_id != self.basis_event_id
                                    or self.review.move not in ("finish", "clarify"))):
            raise ValueError("A review stop must close the same evidence prefix")
        return self


class NativeReadBatchConcludedV1(t.StrictModel):
    """APP conclusion over a settled selection, never a provider response."""
    kind: Literal['native_read_batch_concluded_v1'] = 'native_read_batch_concluded_v1'
    event_id: UUID
    sequence: int = Field(ge=0, strict=True)
    selection_event_id: UUID
    read_event_ids: tuple[UUID, ...]
    exhausted_continuation: Literal[True] | None = Field(
        default=None, exclude_if=lambda value: value is None)
    scheduler_stop: NativeSchedulerStopV1 | None = Field(
        default=None, exclude_if=lambda value: value is None)


def eligible_offer_sha256(candidates, allowed_operations):
    from .native_source_keywords import KEYWORD_PREFIX

    handles = sorted({row.handle for row in candidates if not row.handle.startswith(KEYWORD_PREFIX)})
    return t.canonical_sha256({'handles': handles, 'discovery': 'discover_more' in allowed_operations})


def validate_eligible_offer(event, parent):
    retained = getattr(event, 'eligible_offer_sha256', None)
    if retained is not None and retained != eligible_offer_sha256(parent.candidates, parent.allowed_operations):
        raise ValueError('Retained eligible offer differs from the actual acknowledged ballot')


def _action(execution):
    from .build_source_free import shared_build_page_catalog
    from .native_execution import NativeBuildSourceSettledV1, uses_build_source_observation
    if uses_build_source_observation(execution):
        if (any(type(row) is NativeBuildSourceSettledV1 for row in execution.events)
                or shared_build_page_catalog(execution.events) is not None):
            return execution.policy.action
        return None
    if (
        getattr(execution.policy, "policy_version", None)
        != "surface_native_execution_v1"
    ):
        return None
    from .native_execution import SurfaceNativeExecutionV1

    if type(execution) is not SurfaceNativeExecutionV1:
        raise ValueError("Native retrieval requires its concrete shared execution")
    return execution.policy.action


def owner(turn):
    from .native_execution import uses_build_source_observation
    if uses_build_source_observation(getattr(turn, 'graph_context_execution', None)):
        from .build_pending_native import pending_native_owner
        receipt, execution, _ = pending_native_owner(turn, allow_saved_page_ballot=True)
        return receipt, execution
    from .native_context import SurfaceNativeContextReceiptV1
    from .native_execution import (
        SurfaceNativeExecutionV1,
        NativeBuildActionV1,
        NativePlanActionV1, NativePlayActionV1, NativeWorldActionV1, NATIVE_PLAN_ACTION_TYPES,
        validate_request_identity,
    )

    if (
        not isinstance(turn, t.Turn)
        or turn.status != "running"
        or type(turn.graph_context_receipt) is not SurfaceNativeContextReceiptV1
        or type(turn.graph_context_execution) is not SurfaceNativeExecutionV1
        or type(turn.graph_context_execution.policy.action)
        not in (NativeBuildActionV1, NativePlayActionV1, NativeWorldActionV1, *NATIVE_PLAN_ACTION_TYPES)
        or turn.provenance.surface_resolution != "resolved"
        or turn.provenance.surface_id
        != turn.graph_context_execution.policy.action.intent.surface_id
    ):
        raise ValueError("Native retrieval requires its actual running surface owner")
    validate_request_identity(
        turn.graph_context_receipt, turn.graph_context_execution, turn
    )
    return turn.graph_context_receipt, turn.graph_context_execution


def source_pins(receipt, execution=None):
    from .native_context import BuildPendingContextReceiptV1
    from .native_execution import uses_build_source_observation

    if type(receipt) is BuildPendingContextReceiptV1 and execution is None:
        raise ValueError("Pending Build source pins require the settled execution")
    if uses_build_source_observation(execution):
        from .build_pending_native import observed_build_source
        source = observed_build_source(receipt, execution)
        if source is None:
            raise ValueError('Build retrieval requires its admitted source settlement')
        authority, query = source
    else:
        authority, query = receipt.source_authority, receipt.native_query
        from .native_context import NativePlanSourcePendingV1, NativePlayWorldPendingV1
        if type(authority) in (NativePlanSourcePendingV1, NativePlayWorldPendingV1) and execution is not None:
            from .native_execution import effective_native_query
            from .native_plan_graph_need import effective_plan_source_authority

            authority = effective_plan_source_authority(receipt, execution.events)
            query = effective_native_query(receipt, execution)
    return _source_pins(authority, query)


def _source_pins(authority, query):
    from .native_corpus import NativeCorpusAuthorityV1
    from .native_plan_statements import NativePlanQueryV1

    available = isinstance(authority, NativeCorpusAuthorityV1)
    return dict(
        source_authority_status="available" if available else "unavailable",
        source_revision=authority.revision_id if available else None,
        graph_revision=query.authority.revision_id if isinstance(query, NativePlanQueryV1) else None,
    )


def source_expansion_handle(turn, *, scope_sha256=None):
    if scope_sha256 is None:
        scope_sha256 = scope_digest(turn)
    return 'native-corpus-expand:' + t.canonical_sha256({
        'scope': scope_sha256, 'query': sha256(turn.user_text.encode()).hexdigest()})


def source_expansion_selected(turn, *, scope_sha256=None):
    handle = source_expansion_handle(turn, scope_sha256=scope_sha256)
    return any(type(event) in native_selection_types() and
        event.operation == 'select_candidates' and handle in event.selected_handles
        for event in turn.graph_context_execution.events)


def _ballot_binding(turn, *, reuse_locked_pending_turn=False):
    from .native_execution import uses_build_source_observation

    if uses_build_source_observation(getattr(turn, "graph_context_execution", None)):
        from .build_pending_native import pending_native_owner

        receipt, execution, settlement = pending_native_owner(
            turn, reuse_locked_turn=reuse_locked_pending_turn, allow_saved_page_ballot=True,
        )
        pins = (_source_pins(settlement.source_authority, settlement.native_query)
                if settlement else _source_pins(None, None))
        return receipt, execution, pins
    receipt, execution = owner(turn)
    return receipt, execution, source_pins(receipt, execution)


def retrieval_ballot_scope(turn):
    """Validate the current owner once and project the ballot scope and pins together."""
    receipt, execution, pins = _ballot_binding(turn)
    return execution, _scope_digest(turn, receipt, execution, pins), pins


def scope_digest(turn):
    _, digest, _ = retrieval_ballot_scope(turn)
    return digest


def _scope_digest(turn, receipt, execution, pins):
    value = dict(
        world_id=turn.world_id,
        conversation_id=str(turn.conversation_id),
        turn_id=str(turn.turn_id),
        product_attempt=turn.attempt,
        context_receipt_sha256=receipt.context_receipt_sha256,
        execution_policy_sha256=execution.execution_policy_sha256,
        **pins,
    )
    return sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def controller_accounting(execution):
    action = _action(execution)
    if action is not None and action.surface_id == "build":
        return execution.policy.controller_continuation_accounting.model_dump(
            mode="json"
        )
    return None


def verify_input(turn, auth, proof, *, reuse_locked_pending_turn=False, domain_trace=None):
    """Prove the exact wire before committing a new retrieval authorization."""
    from .jev_retrieval_contract import NativeBuildRetrievalDecisionInputV3, validate_wire_body

    receipt, execution, pins = _ballot_binding(turn, reuse_locked_pending_turn=reuse_locked_pending_turn)
    linked = isinstance(auth.domain_step, DomainLinkV1)
    original = proof
    if linked:
        if (not isinstance(proof, dict) or set(proof) != {
                "parent_request_json", "request_json", "domain_request_json", "domain_response_json"}
                or not all(isinstance(v, str) for v in proof.values())):
            raise ValueError("Action needs original Domain evidence")
        proof = {k: proof[k] for k in ("parent_request_json", "request_json")}
    parent = _matching_input(turn, receipt, execution, auth, proof, pins)
    if auth.domain_step is not None:
        from .domain_history import check_domain_history, verify_domain_capture
        from .domain_link import domain_question
        from .jev_retrieval_contract import validate_choice_wire

        check_domain_history((*execution.events, auth), execution.policy.action.surface_id)
        if linked:
            verify_domain_capture(turn, domain_trace, parent, auth.domain_step, original, flash=is_flash(auth))
        else:
            validate_choice_wire(domain_question(parent), proof["request_json"].encode(),
                                 descriptions=True, ordered_state=True)
        return parent
    raw = proof["request_json"]
    accounting = controller_accounting(execution)
    if accounting is None:
        if auth.build_context is not None:
            raise ValueError("Plan retrieval cannot borrow Build dispatch context")
    else:
        from .build_decision_context import validate_prepared

        validate_prepared(auth, execution, raw,
            host_phase="navigate" if isinstance(parent, NativeBuildRetrievalDecisionInputV3) else None)
    validate_wire_body(parent, raw.encode(), controller_accounting=accounting)
    return parent


def native_follow_up(events):
    """Only the original navigation decision records the accepted second call."""
    accepted = [e.native_follow_up for e in events
                if type(e) is NativeRetrievalSelectedV2 and e.native_follow_up]
    if len(accepted) > 1:
        raise ValueError("A third native request is outside the research budget")
    return accepted[0] if accepted else None


def _matching_input(turn, receipt, execution, auth, proof, pins):
    """Bind producer bytes and parent to the current authorized scope."""
    from .source_writer_output import strict_json

    if (
        type(auth) is not NativeRetrievalAuthorizedV1
        or not isinstance(proof, dict)
        or set(proof) != {"parent_request_json", "request_json"}
        or not all(isinstance(value, str) for value in proof.values())
    ):
        raise ValueError(
            "Native retrieval requires exact pre-dispatch parent and SDK bytes"
        )
    parent = parse_native_retrieval_input(strict_json(proof["parent_request_json"]),
        surface_id=execution.policy.action.surface_id)
    from .native_execution import uses_build_source_observation
    from .native_context import NativePlayWorldPendingV1
    if execution.policy.action.surface_id == "world":
        from .world_session_selection import require_offer
        from .world_statblock_selection import require_offer as require_sheet_offer
        require_offer(execution.events[:auth.sequence], parent)
        require_sheet_offer(execution.events[:auth.sequence], parent)
        from .hybrid_action import resolved_target
        from .native_corpus import lexical_query_text
        earlier = execution.events[:auth.sequence]
        target = resolved_target(earlier)
        if target and target.recap_memory:
            target.recap_memory.require_offer(
                earlier, lexical_query_text(execution, turn.user_text), getattr(parent, "candidates", ())
            )
    preceding = execution.events[:auth.sequence]
    if isinstance(auth.domain_step, DomainLinkV1):
        from .domain_history import check_domain_history
        check_domain_history((*preceding, auth), execution.policy.action.surface_id)
        preceding = tuple(e for e in preceding if getattr(e, "domain_step", None) != "domain_v1")
    if saved_origin := getattr(parent, "saved_origin", None):
        action = execution.policy.action
        if (action.surface_id != "world" or saved_origin != turn.provenance.surface_id
                or not action.intent.origin_work or action.intent.working_text is not None):
            raise ValueError("Saved context requires the original World target")
    draft_origin = getattr(parent, "draft_origin", None)
    if (draft_origin or getattr(parent, "world_opening_version", None)) and (
        execution.policy.action.surface_id != "world"
        or type(receipt.native_query) is not NativePlayWorldPendingV1
        or (draft_origin and (draft_origin != turn.provenance.surface_id
                              or execution.policy.action.intent.working_text is not None))
        or any(isinstance(e, t.ProviderAttemptAuthorizedEventV1) for e in preceding)
    ):
        raise ValueError("Only the initial World decision may use the conversation opening or request the original draft")
    objective = getattr(parent, "revision_objective", None)
    if objective is not None:
        objective.require_scope(turn.world_id, turn.conversation_id, turn.sequence)
        from .jev_retrieval_contract import NativePlayIntentDecisionInputV1
        surface = execution.policy.action.surface_id
        if (surface not in {"world", "play"} or type(receipt.native_query) is not NativePlayWorldPendingV1
                or surface == "play" and type(parent) is not NativePlayIntentDecisionInputV1
                or any(isinstance(e, t.ProviderAttemptAuthorizedEventV1) for e in preceding)):
            raise ValueError("Only the initial World or Run decision can respond to a revision")
    if (execution.policy.action.surface_id == "world" and type(receipt.native_query) is NativePlayWorldPendingV1
            and not any(isinstance(event, t.ProviderAttemptAuthorizedEventV1)
                        for event in preceding)):
        if (parent.candidates or parent.examined_candidates
                or parent.allowed_operations != ("discover_more", "finish_retrieval")):
            raise ValueError("Pending World discussion requires a source decision before discovery")
        if getattr(parent, "reference_kinds", ()) != execution.policy.action.intent.reference_kinds:
            raise ValueError("World opening differs from the submitted reference selection")
    if uses_build_source_observation(execution) and pins["source_authority_status"] == "unavailable":
        from .build_related_pages import plan_handle
        from .build_source_free import shared_build_page_catalog

        offers = {plan_handle(page) for page in shared_build_page_catalog(preceding) or ()}
        if any(candidate.handle not in offers for candidate in (*parent.candidates, *parent.examined_candidates)):
            raise ValueError("An App-only ballot can offer only its captured saved pages")
    from .jev_retrieval_contract import NativePlanBatchDecisionInputV3, NativePlayIntentDecisionInputV1
    from .jev_retrieval_contract import NativePlayBatchDecisionInputV1

    if type(parent) is NativePlayBatchDecisionInputV1 and not play_read_batch_enabled(
            execution, before_sequence=auth.sequence):
        raise ValueError("Play final-read planning requires its admitted source intent")
    play_opening = type(parent) is NativePlayIntentDecisionInputV1
    if bool(auth.play_intent_opening) != play_opening:
        raise ValueError("Play intent authorization differs from its exact producer")
    if play_opening and any(isinstance(event, t.ProviderAttemptAuthorizedEventV1)
                            for event in preceding):
        raise ValueError("Play intent ballot requires the first conversational request")
    if type(parent) is NativePlanBatchDecisionInputV3:
        from .first_read import witness
        first = witness(execution)
        from .plan_jev_rules_lookup import RULES_HANDLE
        if first and any(c.handle == RULES_HANDLE for c in parent.candidates):
            raise ValueError("Post-writer research cannot reopen Rules")
        if parent.continued_review != native_follow_up(preceding):
            raise ValueError("Navigation lost its acknowledged follow-up")
        if parent.first_gap != (first.detail if first else None):
            raise ValueError("Research question changed before selection")
        if not readonly_batch_enabled(execution, before_sequence=auth.sequence):
            raise ValueError("Prospective read plans require readonly Plan work or settled World discovery")
    if type(parent) is NativePlanBatchDecisionInputV3 and parent.world_review:
        from .native_batch_completion import review_basis

        if not review_basis(receipt, execution, parent.world_review.basis_event_id, before_sequence=auth.sequence):
            raise ValueError("Navigation request lacks its preceding World evidence")
    if type(parent) is NativePlanBatchDecisionInputV3 and parent.bounded_continuation:
        from .native_batch_completion import selected_read_closure

        # At outcome acknowledgement the current authorization and outcome are
        # already stored. Recheck the same preceding prefix used at admission.
        before = execution.events[:auth.sequence]
        if (parent.allowed_operations != ("select_candidates", "finish_retrieval")
                or not parent.candidates
                or any(not row.handle.startswith("native-body:") for row in parent.candidates)
                or not selected_read_closure(receipt, execution, parent.bounded_continuation,
                    before_sequence=len(before))):
            raise ValueError("Bounded continuation has no directly preceding settled Plan batch")
    if type(parent) is NativePlanBatchDecisionInputV3 and parent.expanded_relevance_version:
        if not source_expansion_selected(turn):
            raise ValueError("Expanded relevance requires a recorded source expansion")
    from .jev_retrieval_contract import NativePlayRetrievalDecisionInputV1
    if isinstance(parent,NativePlayRetrievalDecisionInputV1):
        from .native_play_work import producing_authored_records
        producing_authored_records(receipt.work_context,turn.provenance,parent.play_work,turn.idempotency_key)
    role = execution.policy.provider_roles.controller
    if (
        parent.digest != auth.parent_request_sha256
        or parent.request_id != auth.decision_request_id
        or parent.question != turn.user_text
        or parent.question != execution.policy.action.intent.message
        or parent.scope_sha256 != _scope_digest(turn, receipt, execution, pins)
        or parent.parent_attempt_id != auth.provider_attempt_id
        or any(
            getattr(parent, key) != value for key, value in pins.items()
        )
        or sha256(proof["request_json"].encode()).hexdigest() != auth.envelope_sha256
        or (not is_flash(auth) and ((auth.provider, auth.model, auth.api_mode) != role.identity()
            or auth.serializer_version != "typesafe-sdk-json-v1"))
        or auth.tool_schema_sha256 != sha256(b"[]").hexdigest()
        or auth.included_assertion_ids
        or auth.included_relationship_ids
        or auth.included_evidence_ref_ids
        or auth.included_graph_event_ids
        or auth.included_source_read_event_ids
    ):
        raise ValueError(
            "Native retrieval input differs from its actual scope and dispatch commitment"
        )
    from .native_source_keywords import RETAINED_KEYWORD_KIND, retained_keyword_candidates
    focus = tuple(c for c in parent.examined_candidates if c.kind == RETAINED_KEYWORD_KIND)
    if focus and focus != retained_keyword_candidates(turn):
        raise ValueError("Native keyword focus differs from its actual acknowledged scope")
    return parent


def exhausts_continuation_offer(parent, selected):
    from .jev_retrieval_contract import NativePlanBatchDecisionInputV3

    if (type(parent) is not NativePlanBatchDecisionInputV3
            or parent.bounded_continuation is None
            or parent.allowed_operations != ("select_candidates", "finish_retrieval")
            or selected.operation != "select_candidates"
            or selected.post_read_plan != "review_after_reads"
            or not parent.candidates):
        return None
    handles = {candidate.handle for candidate in parent.candidates}
    if (handles == set(selected.selected_handles)
            and all(handle.startswith("native-body:") for handle in handles)):
        return True
    return None


def verify_selection(turn, event, proof, trace, *, reuse_locked_pending_turn=False):
    from .source_writer_output import strict_json
    from .jev_retrieval_contract import decode_selection, validate_source_selection
    from generationengine.types import DecisionResult

    receipt, execution, pins = _ballot_binding(turn, reuse_locked_pending_turn=reuse_locked_pending_turn)
    if (
        type(event) not in NATIVE_RETRIEVAL_SELECTION_TYPES
        or event.revision_destination is not None
        or not isinstance(proof, dict)
        or set(proof) != {"parent_request_json", "request_json", "response_json"}
        or not all(isinstance(value, str) for value in proof.values())
    ):
        raise ValueError(
            "Native selection requires its exact precommitted SDK producer"
        )
    providers = [
        e for e in execution.events if isinstance(e, t.ProviderAttemptAuthorizedEventV1)
    ]
    auth = providers[-1] if providers else None
    if (
        type(auth) is not NativeRetrievalAuthorizedV1
        or auth.domain_step == "domain_v1"
        or auth.provider_attempt_id != event.controller_attempt_id
    ):
        raise ValueError("Native selection lacks its current native controller")
    # App already verified the semantic wire before committing this controller.
    # Both digests must match that durable authorization under the current scope.
    parent = _matching_input(
        turn, receipt, execution, auth,
        {key: proof[key] for key in ("parent_request_json", "request_json")}, pins,
    )
    from .jev_retrieval_contract import (
        NativeBuildBatchDecisionInputV1, NativePlanBatchDecisionInputV3, NativePlayBatchDecisionInputV1,
    )
    batch_input = type(parent) in (NativePlanBatchDecisionInputV3, NativeBuildBatchDecisionInputV1,
                                  NativePlayBatchDecisionInputV1)
    if (type(event) is NativeRetrievalSelectedV2) != batch_input:
        raise ValueError('Prospective selection requires its exact versioned producer')
    raw = proof["response_json"]
    digest = sha256(raw.encode()).hexdigest()
    outcomes = [
        e
        for e in execution.events
        if isinstance(e, t.ProviderOutcomeEventV1)
        and e.provider_attempt_id == auth.provider_attempt_id
    ]
    if (
        not outcomes
        or outcomes[-1].outcome != "response_received"
        or outcomes[-1].response_sha256 not in (None, digest)
        or event.controller_response_sha256 != digest
    ):
        raise ValueError("Native selection lacks its acknowledged actual result")
    from .context_trace import controller_response_item_id
    from .native_execution import uses_build_source_observation

    item_id = (controller_response_item_id(auth.provider_attempt_id, receipt.context_receipt_sha256)
               if uses_build_source_observation(execution)
               else f"unvalidated-native-retrieval-result:{auth.provider_attempt_id}")
    verify_response_capture(turn, trace, item_id, raw)
    result = (FlashResult if is_flash(auth) else DecisionResult).model_validate(strict_json(raw))
    if getattr(event, "inventory_query", None) != (result.choice.query if is_flash(auth) else None):
        raise ValueError("Changed inventory arguments")
    if getattr(event, "evidence_target", None) != (result.choice.target if is_flash(auth) else None):
        raise ValueError("Changed evidence target")
    from .jev_retrieval_contract import NativePlayIntentDecisionInputV1
    from .native_play_opening import decode_play_opening

    if (type(event) is NativePlayIntentSelectedV1) != (type(parent) is NativePlayIntentDecisionInputV1):
        raise ValueError("Play intent requires its exact versioned producer")
    if type(event) is NativePlayIntentSelectedV1 and event.requested_work != decode_play_opening(
            result, parent.revision_objective, capabilities=parent.capabilities):
        raise ValueError("Recorded Play intent differs from the actual controller choice")
    from .domain_menu import check_segment
    check_segment(parent, auth.domain_step, result, captured=proof["request_json"].encode() if is_flash(auth) else None)
    selected = decode_selection(parent, result)
    from .jev_retrieval_contract import selected_draft_origin, selected_saved_origin, selected_world_action
    from .surface_action_catalog import graph_guidance, preview_capability
    work = result.answers.get("requested_work")
    if event.preview_capability != preview_capability(work.selected if work else None, event.revision_response):
        raise ValueError("Preview differs from the World opening")
    if event.graph_guidance != graph_guidance(work.selected if work else None, event.revision_response):
        raise ValueError("Graph guidance differs from the World opening")
    from .jev_retrieval_contract import optional_research
    if event.optional_research != optional_research(parent, result):
        raise ValueError("Optional research differs from the opening scope")
    from .first_read import creative_offer
    if event.creative_offer != creative_offer(parent, auth.domain_step, event.optional_research):
        raise ValueError("Creative lookup differs from the Make opening")
    from .jev_retrieval_contract import selected_core_focus, selected_world_read
    if getattr(event, "selected_read", None) != selected_world_read(parent, result):
        raise ValueError("Writer read differs from the controller choice")
    if getattr(event, "core_focus", None) != selected_core_focus(parent, result):
        raise ValueError("Core Page scope differs from the controller choice")
    if event.saved_origin != selected_saved_origin(parent, result):
        raise ValueError("Saved read differs from the controller choice")
    if event.draft_origin != selected_draft_origin(parent, result):
        raise ValueError("Draft request differs from the controller choice")
    if event.world_action != selected_world_action(parent, result):
        raise ValueError("World action differs from the controller choice")
    if event.revision_response != revision_response(parent, result):
        raise ValueError("Revision response differs from the admitted controller decision")
    validate_eligible_offer(event, parent)
    if (type(event) is NativeRetrievalSelectedV2
            and event.exhausted_continuation_offer != exhausts_continuation_offer(parent, selected)):
        raise ValueError("Native selection differs from the accepted bounded continuation offer")
    if event.exclusion_replay is not None:
        from .jev_retrieval_contract import retrieval_exclusions_for_replay
        if event.exclusion_replay != retrieval_exclusions_for_replay(parent, result):
            raise ValueError("Replay exclusions differ from the exact native controller votes")
    validate_source_selection(
        parent,
        selected,
        expected_request_sha256=auth.parent_request_sha256,
        current_scope_sha256=_scope_digest(turn, receipt, execution, pins),
        current_source_revision=pins["source_revision"],
        current_graph_revision=pins["graph_revision"],
        current_parent_attempt_id=auth.provider_attempt_id,
    )
    if (
        event.context_receipt_sha256 != execution.context_receipt_sha256
        or event.execution_policy_sha256 != execution.execution_policy_sha256
        or event.decision_request_id != parent.request_id
        or event.parent_request_sha256 != parent.digest
        or event.controller_envelope_sha256 != auth.envelope_sha256
        or event.operation != selected.operation
        or tuple(event.selected_handles) != selected.selected_handles
        or event.actual_input_tokens != result.observation.input_tokens
        or event.actual_output_tokens != result.observation.output_tokens
        or type(event) is NativeRetrievalSelectedV2 and event.native_follow_up != (
            parent.world_review if getattr(parent, "observe_result", None) else None)
        or type(event) is NativeRetrievalSelectedV2 and event.post_read_plan != selected.post_read_plan
    ):
        raise ValueError(
            "Native selection differs from its typed result, usage or committed scope"
        )


def current_selection(turn):
    _, execution = owner(turn)
    return _current_selection_from_execution(execution)


def _current_selection_from_execution(execution):
    """Resolve the settled selection from an already validated native execution."""
    providers = [
        e for e in execution.events if isinstance(e, t.ProviderAttemptAuthorizedEventV1)
    ]
    choices = [
        e for e in execution.events if isinstance(e, t.PlanJevRetrievalSelectionV1)
    ]
    if (
        not providers
        or not choices
        or not isinstance(providers[-1], t.PlanJevProviderAuthorizedV1)
        or choices[-1].controller_attempt_id != providers[-1].provider_attempt_id
        or choices[-1].decision_request_id != providers[-1].decision_request_id
    ):
        raise ValueError("Native acquisition decision is no longer current")
    from .native_execution import uses_build_source_observation

    build_selection_types = ((NativeRetrievalSelectedV1, NativeRetrievalSelectedV2)
        if uses_build_source_observation(execution) else (NativeRetrievalSelectedV1,))
    if execution.policy.action.surface_id == "build" and (
        type(providers[-1]) is not NativeRetrievalAuthorizedV1
        or type(choices[-1]) not in build_selection_types
    ):
        raise ValueError(
            "Build acquisition cannot borrow a Plan controller or selection"
        )
    outcomes = [
        e
        for e in execution.events
        if isinstance(e, t.ProviderOutcomeEventV1)
        and e.provider_attempt_id == providers[-1].provider_attempt_id
    ]
    if not outcomes or outcomes[-1].outcome != "response_received":
        raise ValueError("Native acquisition controller has no settled result")
    return choices[-1]


def validate_decision_phases(execution):
    from . import types as t

    policy = execution.policy
    native_action = _action(execution)
    from .domain_history import check_domain_history
    check_domain_history(execution.events, getattr(native_action, "surface_id", None))
    if native_action is not None:
        from .native_execution import NativeWriterAuthorizedV1
    active = native_action is not None or isinstance(policy, t.PlanJevRetrievalPolicyV1)
    if not active:
        if any(
            isinstance(
                e,
                (
                    t.PlanRequestedWorkSelectedV1,
                    t.PlanJevRetrievalSelectionV1,
                    t.PlanJevProviderAuthorizedV1,
                    t.PlanJevWriterAuthorizedV1,
                ),
            )
            for e in execution.events
        ):
            raise ValueError("Plan Jev events require their frozen Plan policy")
        return
    intent = None
    native_plan = native_action is not None and native_action.surface_id == "plan"
    native_build = native_action is not None and native_action.surface_id == "build"
    semantic_policy = native_plan or isinstance(policy, t.PlanAuthoringPolicyV1)
    placement_policy = native_plan or isinstance(
        policy, t.PlanPlacementAuthoringPolicyV1
    )
    if native_plan:
        capture_sha = native_action.intent.plan_authoring_capture_sha256
        catalog_sha = native_action.intent.plan_placement_catalog_sha256
    else:
        capture_sha = getattr(policy, "plan_authoring_capture_sha256", None)
        catalog_sha = getattr(policy, "placement_catalog_sha256", None)
    auth = None
    outcome = None
    selected = None
    writer = None
    request_ids = set()
    pending_sources = set()
    from .authored_graph_references import (
        native_references, object_selections, AuthoredSourceReferenceV1, BuildAuthoredReferenceAuthorizedV2, BuildAuthoredReferenceReadV2)
    references = native_references(execution) if native_action is not None else None
    from .authored_graph_references import world_preparation, WorldSourceUnavailableV1
    from .native_plan_statements import NativePlanQueryUnavailableV1
    prepared = world_preparation(execution) if references else None
    pending_author_nodes = {ref.node_id for ref in object_selections(
        references, binding=prepared.authority if prepared else None)}
    if prepared and type(prepared.query) is NativePlanQueryUnavailableV1:
        pending_author_nodes.clear()
    pending_author_sources = {index for index, ref in enumerate(() if references is None else references.references)
                              if isinstance(ref, AuthoredSourceReferenceV1)}
    retrieval_started = False
    retrieval_finished = False
    initial_search = None
    events = execution.events
    from .native_execution import NativeBuildSourceSettledV1, BuildSourceScopeAuthorizedV1, uses_build_source_observation
    pending_source = uses_build_source_observation(execution)
    if pending_source:
        from .build_source_free import BuildAppPageCatalogObservedV1

        opening = next((event for event in events if type(event) is NativeBuildSourceSettledV1), None)
        if opening is None:
            opening = next((event for event in events if type(event) is BuildAppPageCatalogObservedV1
                            and event.shared_ballot is True), None)
        if opening is None:
            raise ValueError('Pending retrieval requires its admitted source or saved-page scope')
        events = events[opening.sequence + 1:]
    from .native_play_source_settlement import NativePlaySourceStartedV1
    from .first_read import witness
    for event in events:
        if type(event) is NativePlaySourceStartedV1 and event.first_read:
            if witness(execution).provider_attempt_id != writer or not retrieval_finished:
                raise ValueError("Research requires its acknowledged first response")
            writer = None
            retrieval_finished = False
            auth = outcome = selected = None
        elif isinstance(event, NativeReadBatchConcludedV1):
            # Exact read closure joins the real query at context binding;
            # this phase owner checks the actual controller intent and order.
            if (retrieval_finished or writer is not None or pending_sources
                    or pending_author_nodes or pending_author_sources
                    or selected is None
                    or selected.event_id != event.selection_event_id
                    or (event.scheduler_stop is not None and (
                        event.exhausted_continuation is not None or type(selected) not in native_selection_types()))
                    or (event.scheduler_stop is None and (
                        type(selected) not in prospective_selection_types()
                        or selected.operation != 'select_candidates'
                        or (event.exhausted_continuation is True and (
                            type(selected) is not NativeRetrievalSelectedV2
                            or selected.exhausted_continuation_offer is not True))
                        or selected.post_read_plan != (
                            'review_after_reads' if event.exhausted_continuation
                            else 'finish_if_selected_reads_succeed')))):
                raise ValueError('Read batch conclusion lacks its active prospective plan')
            retrieval_finished = True
            continue
        if isinstance(event, t.NativePlanRequestSearchAuthorizedV1):
            from .native_corpus import validate_request_source_search
            validate_request_source_search(execution, event)
            if (initial_search is not None or retrieval_started or writer is not None
                    or pending_author_nodes or pending_author_sources or intent is not None):
                raise ValueError('Request discovery requires settled human references before work/provider selection')
            initial_search = event
            pending_sources.add((type(event), event.event_id))
            continue
        if isinstance(event, t.NativeInitialSourceSearchAuthorizedV1):
            from .native_corpus import validate_initial_source_search
            validate_initial_source_search(execution, event)
            if (initial_search is not None or retrieval_started or writer is not None
                    or pending_author_nodes or pending_author_sources
                    or (not pending_source and (intent is None or event.work_selection_event_id != intent.event_id))):
                raise ValueError("Initial source discovery requires settled readonly work before retrieval")
            initial_search = event
            pending_sources.add((t.NativeInitialSourceSearchAuthorizedV1, event.event_id))
            continue
        if (isinstance(event, t.NativeBodySearchObservedV1) and initial_search is not None
                and event.authorization_event_id == initial_search.event_id):
            pending = (type(initial_search), initial_search.event_id)
            if pending not in pending_sources or retrieval_started or writer is not None:
                raise ValueError("Initial source discovery observation cannot repeat or follow retrieval")
            pending_sources.remove(pending)
            continue
        if isinstance(event, t.ProviderAttemptAuthorizedEventV1):
            if type(event) is NativeRetrievalAuthorizedV1 and event.domain_step == "domain_v1":
                request_ids.add(event.decision_request_id)
                continue
            if type(event) is NativePlanGraphNeedAuthorizedV1 and (
                    not native_plan or intent is not None or writer is not None
                    or any(type(prior) is NativePlanGraphNeedAuthorizedV1
                           for prior in execution.events[:event.sequence])):
                raise ValueError('Plan Graph-need authorization must be unique and precede opening')
            if type(event) is NativePlanOpeningAuthorizedV1 and (pending_author_nodes or pending_author_sources):
                raise ValueError('Opening provider requires settled actual human-selected references')
            identity = (event.provider, event.model, event.api_mode)
            if auth is not None and selected is None:
                raise ValueError(
                    "Plan controller must settle its decision before another provider"
                )
            if identity == execution.policy.provider_roles.controller.identity() or is_flash(event):
                from .native_execution import NativePlanActionV3, NativePlanOpeningSelectedV2, NativePlanOpeningSelectedV3
                if (type(native_action) is NativePlanActionV3 and type(intent) in (NativePlanOpeningSelectedV2, NativePlanOpeningSelectedV3)
                        and intent.requested_work == 'clarify'):
                    raise ValueError('Question-only Plan work cannot open factual retrieval')
                from .revision_selection import RevisionBallot
                if type(event) is RevisionBallot:
                    if writer is not None or pending_sources or (retrieval_started and not retrieval_finished):
                        raise ValueError("Revision comparison requires completed retrieval before writing")
                    continue
                if native_build and type(event) in (t.ProviderAttemptAuthorizedEventV5, BuildSourceScopeAuthorizedV1):
                    if (
                        writer is not None
                        or retrieval_started
                        and not retrieval_finished
                        or pending_sources
                    ):
                        raise ValueError(
                            "Build controller cannot bypass unfinished native retrieval"
                        )
                    auth, outcome, selected = None, None, None
                    continue
                if native_build and type(event) is not NativeRetrievalAuthorizedV1:
                    raise ValueError(
                        "Build retrieval requires its neutral pre-dispatch commitment"
                    )
                if native_build and not any(
                    isinstance(
                        prior,
                        (
                            t.BuildRequestedWorkResolutionV1,
                            t.BuildReviewedActionSelectionV1,
                        ),
                    )
                    for prior in execution.events[: event.sequence]
                ):
                    raise ValueError(
                        "Build retrieval requires its actual semantic or reviewed work selection"
                    )
                play_opening = (type(event) is NativeRetrievalAuthorizedV1
                                and event.play_intent_opening is True)
                if play_opening and (native_action is None or native_action.surface_id != "play" or auth is not None):
                    raise ValueError("Play intent authorization requires the first Play decision")
                world_opening = (native_action is not None and native_action.surface_id == "world"
                                 and type(event) is NativeRetrievalAuthorizedV1
                                 and (event.sequence == 0 or isinstance(event.domain_step, DomainLinkV1)))
                if ((pending_author_nodes or pending_author_sources) and not play_opening and not world_opening
                        and not isinstance(event, t.PlanRequestedWorkAuthorizedV1)):
                    raise ValueError('Native retrieval requires settled author-requested reads')
                semantic_auth = isinstance(event, t.PlanRequestedWorkAuthorizedV1)
                if semantic_auth != (semantic_policy and intent is None):
                    raise ValueError(
                        "Plan destination must be decided exactly once before retrieval"
                    )
                if (
                    writer is not None
                    or retrieval_finished
                    or not isinstance(event, t.PlanJevProviderAuthorizedV1)
                    or event.decision_request_id in request_ids
                ):
                    raise ValueError(
                        "Plan controller cannot resume or reuse an admitted decision"
                    )
                request_ids.add(event.decision_request_id)
                if not semantic_auth:
                    retrieval_started = True
                auth, outcome, selected = event, None, None
            else:
                from .native_plan_opening import anchored_discussion

                # The opening ends before the first writer. A confirmed empty
                # wording pass cannot change the selected destination.
                anchored = native_plan and intent is None and anchored_discussion(execution) is not None
                if semantic_policy and not anchored and (
                    intent is None
                    or intent.requested_work == "write_current_page"
                    and intent.target_capture_sha256 is None
                ):
                    raise ValueError(
                        "Plan writer lacks a resolved destination and captured edit target"
                    )
                writer_type = (
                    NativeWriterAuthorizedV1
                    if native_action is not None
                    else t.PlanJevWriterAuthorizedV1
                )
                from .native_execution import NativePlanActionV3, NativePlanOpeningSelectedV2, NativePlanOpeningSelectedV3
                question_only = (type(native_action) is NativePlanActionV3
                    and type(intent) in (NativePlanOpeningSelectedV2, NativePlanOpeningSelectedV3) and intent.requested_work == 'clarify')
                if (
                    not isinstance(event, writer_type)
                    or (pending_author_nodes or pending_author_sources) and not (
                        type(selected) is NativePlayIntentSelectedV1 and selected.defers_source_reads
                    )
                    or pending_sources
                    or retrieval_started
                    and not retrieval_finished
                    or not native_build and not retrieval_finished and not question_only and not anchored
                ):
                    raise ValueError(
                        "Native writer requires an explicit completed retrieval finish and settled reads"
                    )
                writer = event.provider_attempt_id
        elif (
            isinstance(event, t.ProviderOutcomeEventV1)
            and auth is not None
            and event.provider_attempt_id == auth.provider_attempt_id
        ):
            outcome = event
        elif event.kind == 'native_plan_graph_need_observed_v1':
            from .native_plan_graph_need import NativePlanGraphNeedObservedV1
            if (type(event) is not NativePlanGraphNeedObservedV1
                    or type(auth) is not NativePlanGraphNeedAuthorizedV1
                    or intent is not None or writer is not None
                    or outcome is None or outcome.outcome != 'response_received'
                    or outcome.response_sha256 not in (None, event.result_sha256)
                    or event.controller_attempt_id != auth.provider_attempt_id
                    or event.decision_request_id != auth.decision_request_id
                    or event.parent.digest != auth.parent_request_sha256
                    or event.envelope_sha256 != auth.envelope_sha256
                    or event.context_receipt_sha256 != execution.context_receipt_sha256
                    or event.execution_policy_sha256 != execution.execution_policy_sha256):
                raise ValueError('Graph need observation requires its unique settled SDK response')
            auth, outcome = None, None
        elif event.kind == 'native_plan_author_scope_observed_v1':
            from .native_plan_opening import NativePlanAuthorScopeObservedV1

            if (type(event) is not NativePlanAuthorScopeObservedV1
                    or type(auth) is not NativePlanAuthorScopeAuthorizedV1
                    or intent is not None or writer is not None
                    or outcome is None or outcome.outcome != 'response_received'
                    or outcome.response_sha256 not in (None, event.controller_response_sha256)
                    or event.controller_attempt_id != auth.provider_attempt_id
                    or event.decision_request_id != auth.decision_request_id
                    or event.parent_request_sha256 != auth.parent_request_sha256
                    or event.controller_envelope_sha256 != auth.envelope_sha256
                    or event.context_receipt_sha256 != execution.context_receipt_sha256
                    or event.execution_policy_sha256 != execution.execution_policy_sha256):
                raise ValueError('Author scope observation requires its unique settled SDK response')
            auth, outcome = None, None
        elif isinstance(event, t.PlanRequestedWorkSelectedV1):
            if (
                not semantic_policy
                or intent is not None
                or not isinstance(auth, t.PlanRequestedWorkAuthorizedV1)
                or outcome is None
                or outcome.outcome != "response_received"
                or outcome.response_sha256
                not in (None, event.controller_response_sha256)
                or event.controller_attempt_id != auth.provider_attempt_id
                or event.decision_request_id != auth.decision_request_id
                or event.parent_request_sha256 != auth.parent_request_sha256
                or event.controller_envelope_sha256 != auth.envelope_sha256
                or event.context_receipt_sha256 != execution.context_receipt_sha256
                or event.execution_policy_sha256 != execution.execution_policy_sha256
                or (
                    isinstance(event, t.PlanRequestedWorkSelectedV2)
                    and (
                        not placement_policy
                        or event.original_capture_sha256 != capture_sha
                        or event.placement_catalog_sha256 != catalog_sha
                    )
                )
                or (
                    not isinstance(event, t.PlanRequestedWorkSelectedV2)
                    and (placement_policy or event.target_capture_sha256 != capture_sha)
                )
            ):
                raise ValueError(
                    "Plan destination lacks its unique acknowledged controller and frozen target"
                )
            intent = event
            from .native_execution import NATIVE_PLAN_OPENING_SELECTION_TYPES
            if type(event) in NATIVE_PLAN_OPENING_SELECTION_TYPES:
                if type(auth) is not NativePlanOpeningAuthorizedV1:
                    raise ValueError('Opening selection requires its actual dual-purpose provider')
                binding = getattr(event, 'author_scope_binding', None)
                if auth.author_scope_event_id != (binding.observation_event_id if binding is not None else None):
                    raise ValueError('Opening result differs from its authorized author scope')
                if event.operation is not None:
                    selected = event
                    retrieval_started = True
                    retrieval_finished = event.operation == 'finish_retrieval'
                else:
                    auth, outcome = None, None
            else:
                if type(auth) in (NativePlanOpeningAuthorizedV1, NativePlanAuthorScopeAuthorizedV1):
                    raise ValueError('Current Plan SDK cannot settle as historical work-only selection')
                auth, outcome = None, None
        elif isinstance(event, t.PlanJevRetrievalSelectionV1):
            if type(event) is NativeRetrievalSelectedV2:
                if not (pending_source or readonly_batch_enabled(execution, before_sequence=event.sequence)
                        or play_read_batch_enabled(execution, before_sequence=event.sequence)):
                    raise ValueError("Prospective read plans require an eligible native source controller")
            if native_build and not (type(event) is NativeRetrievalSelectedV1
                    or pending_source and type(event) is NativeRetrievalSelectedV2):
                raise ValueError("Build cannot borrow a Plan retrieval selection")
            if (
                auth is None
                or selected is not None
                or writer is not None
                or outcome is None
                or outcome.outcome != "response_received"
                or outcome.response_sha256
                not in (None, event.controller_response_sha256)
                or event.controller_attempt_id != auth.provider_attempt_id
                or event.decision_request_id != auth.decision_request_id
                or event.parent_request_sha256 != auth.parent_request_sha256
                or event.controller_envelope_sha256 != auth.envelope_sha256
                or event.context_receipt_sha256 != execution.context_receipt_sha256
                or event.execution_policy_sha256 != execution.execution_policy_sha256
            ):
                raise ValueError(
                    "Plan decision lacks its unique acknowledged controller and frozen scope"
                )
            if event.operation == "finish_retrieval" and pending_sources:
                raise ValueError(
                    "Plan retrieval cannot finish with an unresolved source read"
                )
            selected = event
            if event.operation == "finish_retrieval":
                retrieval_finished = True
        elif isinstance(event, WorldSourceUnavailableV1) and event.authorization_event_id is not None:
            key = (BuildAuthoredReferenceAuthorizedV2, event.authorization_event_id)
            if not prepared or key not in pending_sources or event.reference_index >= len(references.references):
                raise ValueError("Unavailable World object lacks its pending read")
            pending_sources.remove(key)
            node = getattr(references.references[event.reference_index], "node_id", None)
            if node not in pending_author_nodes:
                raise ValueError("Unavailable World object differs from its pending selection")
            pending_author_nodes.remove(node)
        elif isinstance(event, (t.NativeAuthoredSourceReadV1, WorldSourceUnavailableV1)):
            if prepared and event.reference_index not in pending_author_sources:
                raise ValueError("World source selection was already resolved")
            if references is None or writer is not None or (
                retrieval_finished and not (type(selected) is NativePlayIntentSelectedV1
                    and not selected.defers_source_reads)
            ):
                raise ValueError('Human source acquisition cannot resume after retrieval or writing')
            pending_author_sources.discard(event.reference_index)
        elif isinstance(event, (BuildAuthoredReferenceAuthorizedV2, BuildAuthoredReferenceReadV2)):
            if references is None or writer is not None or (
                retrieval_finished and not (type(selected) is NativePlayIntentSelectedV1
                    and not selected.defers_source_reads)
            ):
                raise ValueError('Human acquisition cannot resume after native retrieval or writing')
            if isinstance(event, BuildAuthoredReferenceAuthorizedV2):
                pending_sources.add((BuildAuthoredReferenceAuthorizedV2, event.event_id))
            else:
                pending_sources.discard((BuildAuthoredReferenceAuthorizedV2, event.authorization_event_id))
                pending_author_nodes.discard(event.node_id)
        elif isinstance(
            event,
            (
                t.ValidatedGraphOperationEventV1,
                t.SourceScopeExtensionEventV3,
                t.SourceReadAuthorizationEventV2,
                t.ValidatedSourceReadEventV2,
                t.SourcePassageReuseEventV1,
                t.RelatedRecapContextAuthorizationEventV2,
                t.ValidatedRelatedRecapContextEventV2,
                t.CorpusSourceSearchAuthorizedV1,
                t.CorpusSourceSearchObservedV1,
                t.NativeSourceNavigationAuthorizedV1,
                t.NativeSourceCatalogObservedV1,
                t.NativeSourceSectionAuthorizedV1,
                t.NativeSourceSectionObservedV1,
            ),
        ) or (
            native_action is not None
            and isinstance(
                event,
                (
                    t.NativeDirectSourceAuthorizedV1,
                    t.NativeBodySearchAuthorizedV1,
                    t.NativeBodySearchObservedV1,
                    t.NativeBodyReadAuthorizedV1,
                    t.NativeBodyReadObservedV1,
                    t.NativePlanStatementReadAuthorizedV1,
                    t.NativePlanStatementReadObservedV1,
                    t.NativePlanAssertionReadAuthorizedV1,
                    t.NativePlanAssertionReadObservedV1,
                ),
            )
        ):
            if (
                writer is not None or retrieval_finished
                or selected is None
                or selected.operation == "finish_retrieval"
            ):
                raise ValueError(
                    "Plan acquisition requires an active completed retrieval decision"
                )
            if native_action is not None:
                native_pairs = (
                    (t.NativeDirectSourceAuthorizedV1, t.NativeDirectSourceObservedV1),
                    (t.NativeBodySearchAuthorizedV1, t.NativeBodySearchObservedV1),
                    (t.NativeBodyReadAuthorizedV1, t.NativeBodyReadObservedV1),
                    (
                        t.NativePlanStatementReadAuthorizedV1,
                        t.NativePlanStatementReadObservedV1,
                    ),
                    (
                        t.NativePlanAssertionReadAuthorizedV1,
                        t.NativePlanAssertionReadObservedV1,
                    ),
                )
                for grant_type, observed_type in native_pairs:
                    if isinstance(event, grant_type):
                        pending_sources.add((grant_type, event.event_id))
                    elif isinstance(event, observed_type):
                        pending_sources.discard(
                            (grant_type, event.authorization_event_id)
                        )
            if isinstance(event, t.NativeSourceSectionAuthorizedV1):
                pending_sources.add(("native_section", event.read_id))
            elif isinstance(event, t.NativeSourceSectionObservedV1):
                pending_sources.discard(("native_section", event.read_id))
            elif isinstance(event, t.SourceReadAuthorizationEventV2):
                pending_sources.add(("source", event.read_call_id))
            elif isinstance(event, t.ValidatedSourceReadEventV2):
                pending_sources.discard(("source", event.read_call_id))
            elif isinstance(event, t.RelatedRecapContextAuthorizationEventV2):
                pending_sources.add(("related_recap", event.read_call_id))
            elif isinstance(event, t.ValidatedRelatedRecapContextEventV2):
                pending_sources.discard(("related_recap", event.read_call_id))

def revision_response(parent, result):
    """Bind a validated Jev answer to the frozen offer without accepting a target from the model."""
    objective = getattr(parent, "revision_objective", None)
    if objective is not None:
        return decide_response(objective, result)
    return None


def verify_response_capture(turn, trace, item_id, raw):
    if (
        not isinstance(trace, dict)
        or trace.get("world_id") != turn.world_id
        or trace.get("conversation_id") != str(turn.conversation_id)
        or trace.get("turn_id") != str(turn.turn_id)
        or type(trace.get("attempt")) is not int
        or trace["attempt"] != turn.attempt
        or trace.get("capture_status") != "recording"
    ):
        raise ValueError("Native selection capture belongs to another request")
    captures = [
        m
        for o in trace.get("observations", [])
        if o.get("kind") == "context_snapshot" and o.get("stage") == "after"
        for m in o.get("materials", [])
        if m.get("item_id") == item_id
    ]
    if len(captures) != 1 or captures[0].get("text") != raw:
        raise ValueError(
            "Native selection differs from its exact protected SDK response"
        )
