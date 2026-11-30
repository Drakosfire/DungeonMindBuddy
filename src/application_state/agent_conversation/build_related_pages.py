"""Exact related authored pages, separate from World evidence and write authority."""

from __future__ import annotations
from hashlib import sha256
from dataclasses import dataclass
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, model_validator

POLICY = "selected_exact_related_authored_pages_v1"
ROLE = "saved_authored_reference_not_world_or_played_truth"


class Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class PagePointer(Frozen):
    world_id: str = Field(min_length=1)
    document_id: UUID
    registry_revision: int = Field(strict=True, ge=1)
    title: str = Field(min_length=1)
    visibility: Literal["internal", "player_safe"]


class PageReference(PagePointer):
    content_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


class PlanPageCatalogObservedV1(Frozen):
    kind: Literal["plan_page_catalog_observed_v1"] = "plan_page_catalog_observed_v1"
    event_id: UUID
    sequence: int = Field(strict=True, ge=0)
    source_decision_event_id: UUID
    pages: tuple[PagePointer, ...]


class RelatedPagesSelection(Frozen):
    kind: Literal["build_related_pages_selected_v1"] = "build_related_pages_selected_v1"
    event_id: UUID
    sequence: int = Field(strict=True, ge=0)
    controller_attempt_id: UUID
    controller_envelope_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    controller_response_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    document_ids: list[UUID]

    @model_validator(mode="after")
    def unique(self):
        if self.document_ids != sorted(set(self.document_ids), key=str):
            raise ValueError("Related page choices must be sorted and distinct")
        return self


class RelatedPageRead(Frozen):
    kind: Literal["build_related_page_read_v1"] = "build_related_page_read_v1"
    event_id: UUID
    sequence: int = Field(strict=True, ge=0)
    read_id: UUID
    selection_event_id: UUID
    page: PageReference
    role: Literal["saved_authored_reference_not_world_or_played_truth"] = ROLE
    markdown: str

    @model_validator(mode="after")
    def exact(self):
        if (
            sha256(self.markdown.encode("utf-8")).hexdigest()
            != self.page.content_sha256
        ):
            raise ValueError(
                "Related authored page differs from its exact saved digest"
            )
        return self


class RelatedPageInclusion(Frozen):
    kind: Literal["build_related_page_inclusion_v1"] = "build_related_page_inclusion_v1"
    event_id: UUID
    sequence: int = Field(strict=True, ge=0)
    provider_attempt_id: UUID
    envelope_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    read_ids: list[UUID]


class RelatedPageDraftClaim(Frozen):
    kind: Literal["related_page_claim"]
    text: str = Field(min_length=1)
    read_id: UUID


class RelatedPageClaim(RelatedPageDraftClaim):
    page: PageReference


def question_name(index):
    return f"related_page_{index}"


def question_text(page, *, semantic=False, current_offer=False, is_current=False):
    label = page.title if semantic else f"{page.title} (revision {page.registry_revision})"
    text = f"Read this exact saved authored page to serve the current request: {label}? Read requested existing pages before choosing people or shops. Skip unrelated pages. A title is navigation, not evidence."
    if current_offer:
        text += (" This is the open page's saved revision. Read it when the request asks what the current saved page says."
                 if is_current else " This is a different page. Skip it when the request is limited to the current page unless it is independently needed.")
    return text


def catalog(policy):
    if getattr(policy, 'policy_version', None) == 'surface_native_execution_v1':
        from .native_execution import SurfaceNativeExecutionPolicyV1, NativeBuildActionV1, NativePlanActionV2, NativePlanActionV3
        if type(policy) is SurfaceNativeExecutionPolicyV1 and type(policy.action) in (NativeBuildActionV1, NativePlanActionV2, NativePlanActionV3):
            return policy.action.related_page_catalog
        return None
    if getattr(policy, "related_page_context_policy", None) != POLICY:
        return None
    return policy.related_page_catalog


def records(execution):
    return [e for e in execution.events if isinstance(e, RelatedPageRead)]

def effective_catalog(execution, *, before_sequence=None):
    events = execution.events if before_sequence is None else execution.events[:before_sequence]
    observed = [event.pages for event in events if type(event) is PlanPageCatalogObservedV1]
    if observed:
        return observed[0]
    return catalog(execution.policy)

@dataclass(frozen=True)
class RetainedSavedPageReference:
    """Completion-scoped selector over admitted bytes; not an acquisition event."""
    read_id: UUID
    page: PageReference
    markdown: str


def retained_saved_page_references(execution):
    from uuid import uuid5
    from .retained_conversation import admission
    from .native_execution import uses_build_source_observation

    value = admission(execution)
    if value is None or value.presentation_policy not in {'retained_conversation_semantic_v4', 'retained_conversation_semantic_v5'}:
        return ()  # Historical producing frames and v3 citations stay unchanged.
    if (not uses_build_source_observation(execution)
            or value.world_id != execution.policy.action.intent.world_id):
        raise ValueError('Retained saved citations require their current pending World owner')
    turns = {row.turn_id: row for row in value.history}
    selected, snapshots = [], set()
    for index, row in enumerate(value.authored_context):
        if row.role != 'related_authored':
            continue  # A draft or a partial saved section is not a full saved page.
        basis = row.source_basis
        if (not row.occurrences or not isinstance(row.title, str) or not row.title.strip()
                or basis.world_id != value.world_id
                or sha256(row.text.encode('utf-8')).hexdigest() != basis.content_sha256):
            raise ValueError('Retained saved page differs from its original full snapshot')
        for occurrence in row.occurrences:
            prior = turns.get(occurrence.turn_id)
            if (prior is None or not prior.base_approved or prior.assistant_text is None
                    or prior.attempt != occurrence.attempt or prior.sequence >= value.conversation_sequence):
                raise ValueError('Retained saved page lacks its approved producing occurrence')
        page = PageReference(world_id=basis.world_id, document_id=UUID(basis.document_id),
            registry_revision=basis.registry_revision, title=row.title,
            visibility=basis.visibility, content_sha256=basis.content_sha256)
        identity = page.model_dump_json()
        if identity in snapshots:
            raise ValueError('Retained saved page repeats an exact snapshot')
        snapshots.add(identity)
        selected.append(RetainedSavedPageReference(
            read_id=uuid5(value.event_id, f'retained-authored:{index}'),
            page=page, markdown=row.text))
    return tuple(selected)


def citation_records(execution):
    """Return citable reads and historical snapshots without recording new reads."""
    rows = (*records(execution), *retained_saved_page_references(execution))
    if len({row.read_id for row in rows}) != len(rows):
        raise ValueError('Saved-page citation selectors collide')
    return rows


def retained_saved_page_project(execution):
    rows = retained_saved_page_references(execution)
    if not rows:
        return None
    citation_records(execution)  # Refuse collisions before offering local aliases.
    return {'policy': POLICY, 'role': ROLE,
        'catalog_scope': 'exact_historical_saved_pages_in_retained_conversation',
        'absence_authority': 'not_proven_by_retained_saved_pages',
        'availability': [{'page': row.page.model_dump(mode='json'), 'acquisition': 'read'} for row in rows],
        'pages': [{'read_id': str(row.read_id), 'page': row.page.model_dump(mode='json'),
                   'markdown': row.markdown} for row in rows]}


def is_anchored_conversation_draft(execution, selection):
    from .types import BuildDraftContextCapturedV1, BuildRequestedWorkResolutionV1

    return (isinstance(selection, BuildRequestedWorkResolutionV1)
            and selection.requested_work == "draft_in_conversation"
            and selection.resolution.get("source_scope") == "anchored"
            and any(isinstance(event, BuildDraftContextCapturedV1) for event in execution.events))


def project(execution):
    from .native_execution import uses_build_source_observation
    if uses_build_source_observation(execution):
        from .build_pending_app_coverage import pending_related_pages_project
        retained = retained_saved_page_project(execution)
        return retained if retained is not None else pending_related_pages_project(execution)
    if effective_catalog(execution) is None:
        return None
    if is_plan_catalog(execution):
        if not plan_read_enabled(execution):
            return None
        acquired = {e.page.document_id for e in records(execution)}
        return {"policy": POLICY, "role": ROLE,
            "catalog_scope": "active_committed_worldbuilding_pages_in_this_world_excluding_current",
            "absence_authority": "not_proven_by_this_saved_page_catalog",
            "availability": [{"page": p.model_dump(mode="json"),
                "acquisition": "read" if p.document_id in acquired else "not_read"}
                for p in effective_catalog(execution)],
            "pages": [{"read_id": str(e.read_id), "page": e.page.model_dump(mode="json"),
                "markdown": e.markdown} for e in records(execution)]}
    choices = [e for e in execution.events if isinstance(e, RelatedPagesSelection)]
    from .build_intentional_response import is_anchored_discussion
    if any(is_anchored_discussion(event) for event in execution.events):
        if choices or records(execution):
            raise ValueError("Anchored discussion cannot acquire optional related pages")
        return None
    from .build_intentional_response import is_variant_approval

    from .types import BuildPriorBodyEvidenceAdmittedV1

    if any(isinstance(event, BuildPriorBodyEvidenceAdmittedV1) for event in execution.events):
        if choices or records(execution):
            raise ValueError("Conversation-only drafting cannot acquire related pages")
        return None
    if not choices and any(
        is_variant_approval(event) or is_anchored_conversation_draft(execution, event)
        for event in execution.events
    ):
        if records(execution):
            raise ValueError("Scoped authoring without a related-page selection cannot acquire related pages")
        return None
    from .types import BuildReviewedActionSelectionV1
    empty_reviewed = not catalog(execution.policy) and not choices and any(isinstance(e, BuildReviewedActionSelectionV1) for e in execution.events)
    if not empty_reviewed and (len(choices) != 1 or set(choices[0].document_ids) != {
        e.page.document_id for e in records(execution)
    }):
        raise ValueError("Related authoring context requires all selected saved reads")
    return {
        "policy": POLICY,
        "role": ROLE,
        "catalog_scope": "active_committed_worldbuilding_pages_in_this_world_excluding_current",
        "absence_authority": "not_proven_by_this_saved_page_catalog",
        "availability": [
            {
                "page": p.model_dump(mode="json"),
                "acquisition": "read"
                if p.document_id in choices[0].document_ids
                else "not_read",
            }
            for p in catalog(execution.policy)
        ],
        "pages": [
            {
                "read_id": str(e.read_id),
                "page": e.page.model_dump(mode="json"),
                "markdown": e.markdown,
            }
            for e in records(execution)
        ],
    }


def is_plan_catalog(execution):
    from .native_execution import NativePlanActionV2, NativePlanActionV3
    return type(getattr(execution.policy,'action',None)) in (NativePlanActionV2, NativePlanActionV3)


def plan_read_enabled(execution):
    from . import types as t
    choices = [e for e in execution.events if isinstance(e, t.PlanRequestedWorkSelectedV2)]
    from .plan_jev_decision import connected_page_review_enabled
    return is_plan_catalog(execution) and len(choices) == 1 and (choices[0].requested_work == 'discuss'
        or connected_page_review_enabled(execution))


def plan_catalog_available(context, execution):
    """Conditional opening metadata does not grant a saved-page body read."""
    from .native_plan_opening import opening_metadata_available
    return plan_read_enabled(execution) or opening_metadata_available(context, execution)


def plan_handle(page):
    return f"saved-authored-page:{page.document_id}"


def _validate_plan_reads(execution):
    """Use the admitted native selection; never create a second vote ledger."""
    from .native_retrieval import NativeRetrievalSelectedV1
    from . import types as t
    seen, read_ids = set(), set()
    for event in execution.events:
        if isinstance(event, (RelatedPagesSelection, RelatedPageInclusion)):
            raise ValueError("Plan saved pages use their native selection and writer inclusion")
        if not isinstance(event, RelatedPageRead):
            continue
        if not plan_read_enabled(execution):
            raise ValueError("Plan saved-page context lacks its requested discussion or connected-page review")
        prior = execution.events[:event.sequence]
        choices = [e for e in prior if isinstance(e, NativeRetrievalSelectedV1)]
        selection = choices[-1] if choices else None
        auths = [e for e in prior if isinstance(e, t.ProviderAttemptAuthorizedEventV1)]
        offered = effective_catalog(execution, before_sequence=auths[-1].sequence) if auths else None
        pointer = next((page for page in offered or () if page.document_id == event.page.document_id), None)
        if (pointer is None or event.page.model_dump(exclude={"content_sha256"}) != pointer.model_dump()
                or selection is None or selection.event_id != event.selection_event_id
                or selection.operation != 'select_candidates'
                or plan_handle(pointer) not in selection.selected_handles
                or not auths or auths[-1].provider_attempt_id != selection.controller_attempt_id
                or event.page.document_id in seen or event.read_id in read_ids
                or any((e.provider,e.model,e.api_mode) == execution.policy.provider_roles.writer.identity()
                    for e in auths)):
            raise ValueError("Plan saved-page read differs from its current acknowledged selection and catalogue")
        seen.add(event.page.document_id)
        read_ids.add(event.read_id)


def validate_events(execution):
    if is_plan_catalog(execution):
        return _validate_plan_reads(execution)
    from .types import (
        ProviderAttemptAuthorizedEventV3,
        ProviderOutcomeEventV1,
        BuildWriterEvidenceSelectionV1,
    )

    offered = catalog(execution.policy)
    events = [
        e
        for e in execution.events
        if isinstance(e, (RelatedPagesSelection, RelatedPageRead))
    ]
    inclusions = [e for e in execution.events if isinstance(e, RelatedPageInclusion)]
    if offered is None:
        if events or inclusions:
            raise ValueError("Related pages lack their frozen capability")
        return
    selections = [e for e in events if isinstance(e, RelatedPagesSelection)]
    if len(selections) > 1:
        raise ValueError("A turn selects related authored pages once")
    pointers = {p.document_id: p for p in offered or []}
    if len(pointers) != len(offered or []):
        raise ValueError("Duplicate related page catalog identity")
    for inclusion in inclusions:
        if offered is None or inclusion.read_ids != sorted(
            {e.read_id for e in records(execution) if e.sequence < inclusion.sequence},
            key=str,
        ):
            raise ValueError(
                "Related page inclusion differs from complete acquired reads"
            )
    from .build_draft_context import native_build_action
    for auth in [
        e
        for e in execution.events
        if native_build_action(execution) is None and isinstance(e, ProviderAttemptAuthorizedEventV3)
        and (e.provider, e.model, e.api_mode)
        == execution.policy.provider_roles.writer.identity()
    ]:
        included = [
            e
            for e in inclusions
            if e.provider_attempt_id == auth.provider_attempt_id
            and e.sequence < auth.sequence
        ]
        if offered is not None and (
            len(included) != 1 or included[0].envelope_sha256 != auth.envelope_sha256
        ):
            raise ValueError(
                "Related authored page writer lacks its producing exact input"
            )
    seen = set()
    read_ids = set()
    for event in events:
        if any(
            isinstance(e, (BuildWriterEvidenceSelectionV1, RelatedPageInclusion))
            or isinstance(e, ProviderAttemptAuthorizedEventV3)
            and (e.provider, e.model, e.api_mode)
            == execution.policy.provider_roles.writer.identity()
            for e in execution.events[: event.sequence]
        ):
            raise ValueError(
                "Related authoring reads cannot change after writer selection or inclusion"
            )
        if isinstance(event, RelatedPagesSelection):
            auths = [
                e
                for e in execution.events[: event.sequence]
                if isinstance(e, ProviderAttemptAuthorizedEventV3)
            ]
            if (
                not auths
                or auths[-1].provider_attempt_id != event.controller_attempt_id
                or auths[-1].envelope_sha256 != event.controller_envelope_sha256
                or (auths[-1].provider, auths[-1].model, auths[-1].api_mode)
                != execution.policy.provider_roles.controller.identity()
                or not any(
                    isinstance(e, ProviderOutcomeEventV1)
                    and e.provider_attempt_id == event.controller_attempt_id
                    and e.outcome == "response_received"
                    for e in execution.events[: event.sequence]
                )
                or not set(event.document_ids) <= set(pointers)
            ):
                raise ValueError(
                    "Related page selection lacks its exact acknowledged controller"
                )
        else:
            selected = next(
                (
                    s
                    for s in selections
                    if s.event_id == event.selection_event_id
                    and s.sequence < event.sequence
                ),
                None,
            )
            if (
                selected is None
                or event.page.document_id not in selected.document_ids
                or event.page.model_dump(exclude={"content_sha256"})
                != pointers[event.page.document_id].model_dump()
                or event.page.document_id in seen
                or event.read_id in read_ids
            ):
                raise ValueError(
                    "Related page read differs from its selected exact catalog pointer"
                )
            seen.add(event.page.document_id)
            read_ids.add(event.read_id)


def should_read_page(page, question, answer, *, semantic=False, current_offer=False, is_current=False):
    """Resolve only optional eligible-page acquisition, preserving raw votes.

    A tie requests a read, not authoring action or factual authority. Exact
    World/revision/digest checks still govern the subsequent acquisition.
    """
    import math

    probs = answer.probabilities
    if (
        question.get("instructions") != question_text(page, semantic=semantic, current_offer=current_offer, is_current=is_current)
        or set(question.get("criteria", {})) != {"read", "skip"}
        or answer.selected not in {"read", "skip"}
        or set(probs) != {"read", "skip"}
        or any(not math.isfinite(v) or not 0 <= v <= 1 for v in probs.values())
        or abs(sum(probs.values()) - 1) > 0.02
        or probs[answer.selected] != max(probs.values())
    ):
        raise ValueError("Unresolved related page choice")
    return probs["read"] >= probs["skip"]


def validate_selection(turn, event, proof, trace):
    from .native_context import is_semantic_build_input
    return validate_selection_records(turn.graph_context_execution, event, proof, trace,
        world_id=turn.world_id, current_document_id=turn.provenance.primary_work.object_id,
        semantic=is_semantic_build_input(turn.graph_context_receipt))


def validate_selection_records(execution, event, proof, trace, *, world_id, current_document_id, semantic=False):
    """One exact controller vote proof over actual execution and work identity.

    The locked Turn owner supplies protected trace and work identity at admission;
    this pure reconstruction does not grant a page read or dispatch by itself.
    """
    from generationengine.types import DecisionResult
    from .source_writer_output import strict_json

    offered = catalog(execution.policy)
    if (
        offered is None
        or not isinstance(proof, dict)
        or set(proof) != {"request_json", "response_json"}
    ):
        raise ValueError(
            "Related page selection requires its producing request and response"
        )
    request = strict_json(proof["request_json"])
    response = DecisionResult.model_validate(strict_json(proof["response_json"]))
    from .build_draft_context import native_build_action
    state = (request['state']['decision']['state'] if native_build_action(execution) is not None and not semantic
        else request['state'])
    if (
        sha256(proof["request_json"].encode()).hexdigest()
        != event.controller_envelope_sha256
        or sha256(proof["response_json"].encode()).hexdigest()
        != event.controller_response_sha256
        or (state.get("interaction", {}).get("related_page_labels") != [p.title for p in offered]
            if semantic else state.get("interaction", {}).get("related_page_catalog") != [p.model_dump(mode="json") for p in offered])
        or any(
            p.world_id != world_id
            or str(p.document_id) == str(current_document_id)
            for p in offered
        )
    ):
        raise ValueError("Related page selection differs from frozen World catalog")
    captured = [
        m
        for o in (trace or {}).get("observations", [])
        if o["kind"] == "context_snapshot"
        for m in o["materials"]
        if m["item_id"].startswith(
            f"unvalidated-controller-decision:{event.controller_attempt_id}:"
        )
    ]
    if len(captured) != 1 or captured[0].get("text") != proof["response_json"]:
        raise ValueError(
            "Related page selection response was not captured for this attempt"
        )
    chosen = []
    for i, page in enumerate(offered):
        key = question_name(i)
        q = request["questions"][key]
        answer = response.answers[key]
        if should_read_page(page, q, answer, semantic=semantic):
            chosen.append(page.document_id)
    if sorted(chosen, key=str) != event.document_ids:
        raise ValueError("Related page selection differs from actual controller votes")


def validate_packet(packet, execution):
    expected = project(execution)
    if expected is None:
        if "related_authored_pages" in packet:
            raise ValueError("Historical input cannot gain related authored pages")
    elif packet.get("related_authored_pages") != expected:
        raise ValueError("Related authored pages differ from exact admitted reads")


def project_claim(segment, reads):
    """Derive the page pin from one admitted read or retained reference, never model metadata."""
    selected = RelatedPageDraftClaim.model_validate(segment)
    rows = [read for read in reads if read.read_id == selected.read_id]
    if len(rows) != 1:
        raise ValueError("Related page claim selects an unadmitted read")
    return RelatedPageClaim(**selected.model_dump(), page=rows[0].page)


def validate_claims(completion, execution):
    rows = {e.read_id: e for e in citation_records(execution)}
    for claim in completion.answer_segments:
        if isinstance(claim, RelatedPageClaim) and (
            claim.read_id not in rows or claim.page != rows[claim.read_id].page
        ):
            raise ValueError("Related page claim selects an unincluded exact page")


def validate_inclusion(event, execution, request_json):
    from .source_writer_output import strict_json

    if (
        not isinstance(request_json, str)
        or sha256(request_json.encode()).hexdigest() != event.envelope_sha256
    ):
        raise ValueError("Related pages require their exact producing envelope")
    request = strict_json(request_json)
    from .build_draft_context import native_build_action
    if native_build_action(execution) is not None:
        from .build_primary_context import NATIVE_WORK_SCHEMA
        from .source_writer_output import responses_text_frame
        if request.get('model') != execution.policy.provider_roles.writer.model:
            raise ValueError('Related pages differ from the frozen writer model')
        packet = responses_text_frame(request_json, schemas={NATIVE_WORK_SCHEMA}, label='Related authored pages')
    else:
        packet = (
            strict_json(request["input"])
            if isinstance(request.get("input"), str)
            else request.get("input")
        )
    if not isinstance(packet, dict):
        raise ValueError("Related authored writer input must be an object")
    validate_packet(packet, execution)
