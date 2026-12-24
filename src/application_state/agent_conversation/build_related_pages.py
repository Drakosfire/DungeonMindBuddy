"""Exact related authored pages, separate from World evidence and write authority."""

from __future__ import annotations
from hashlib import sha256
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, model_validator

POLICY = "selected_exact_related_authored_pages_v1"
ROLE = "saved_authored_reference_not_world_or_played_truth"
RECAP_ROLE = "saved_session_recap_v1"
RECAP_SCOPE = (
    "A session recap can establish events and participation it explicitly records, even as the sole account. "
    "Use the cited passage directly. A heading, mention, plan, background or interpretation alone cannot "
    "establish participation or an outcome. Keep conflicting accounts distinct."
)


def read_role(pointer):
    return RECAP_ROLE if pointer.recap is not None else ROLE


def evidence_roles(reads):
    """Keep historical reads conservative and group campaigns without exposing storage keys."""
    groups = {}
    for read in reads:
        if read.role == RECAP_ROLE:
            recap = read.page.recap
            yield dict(role=RECAP_ROLE, session=recap.session,
                       campaign_group=groups.setdefault(recap.campaign_id, len(groups) + 1),
                       scope=RECAP_SCOPE)
        else:
            yield dict(role=ROLE)


class Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SavedRecap(Frozen):
    """A saved page designation, scoped to the owning pointer and revision."""

    document_class: Literal["recap"]
    campaign_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    session: int = Field(strict=True, ge=1, le=2147483647)


class PagePointer(Frozen):
    world_id: str = Field(min_length=1)
    document_id: UUID
    registry_revision: int = Field(strict=True, ge=1)
    title: str = Field(min_length=1)
    visibility: Literal["internal", "player_safe"]
    recap: SavedRecap | None = Field(default=None, exclude_if=lambda value: value is None)


class PageReference(PagePointer):
    content_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")

    @classmethod
    def from_snapshot(cls, pointer: PagePointer, snapshot: dict):
        expected = set(pointer.model_dump()) | {"content_sha256", "markdown"}
        if type(snapshot) is not dict or set(snapshot) != expected:
            raise ValueError("Pending page materialization must return the exact public App snapshot")
        page = cls.model_validate({key: value for key, value in snapshot.items() if key != "markdown"})
        if any(getattr(page, key) != getattr(pointer, key) for key in PagePointer.model_fields):
            raise ValueError("Pending page materialization changed the selected saved pointer")
        return page


class PlanSessionPin(Frozen):
    world_id: str = Field(min_length=1)
    run_id: UUID
    review_revision: int = Field(strict=True, ge=1)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class PlanPageCatalogObservedV1(Frozen):
    kind: Literal["plan_page_catalog_observed_v1"] = "plan_page_catalog_observed_v1"
    event_id: UUID
    sequence: int = Field(strict=True, ge=0)
    source_decision_event_id: UUID
    pages: tuple[PagePointer, ...]
    # Host-only review identities. Never offer a session as an editable page.
    sessions: tuple[PlanSessionPin, ...] = Field(default=(), max_length=3, exclude_if=lambda pins: not pins)


def plan_session_pins(execution):
    return tuple(pin for event in execution.events if type(event) is PlanPageCatalogObservedV1
                 for pin in event.sessions)


def plan_session_references(execution, provenance):
    """Use one set of exact references without changing the admission fingerprint."""
    from .types import HistoricalReference

    pins = plan_session_pins(execution)
    existing = tuple(ref for ref in provenance.supporting_work if ref.kind == "session_evidence_v1")
    if not pins:
        return existing
    if existing or any(pin.world_id != provenance.world_id for pin in pins):
        raise ValueError("Plan session evidence has conflicting owners")
    return tuple(HistoricalReference(resolution="resolved", kind="session_evidence_v1",
                 object_id=str(pin.run_id), revision=str(pin.review_revision), content_sha256=pin.sha256)
                 for pin in pins)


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
    role: Literal["saved_authored_reference_not_world_or_played_truth", "saved_session_recap_v1"] = ROLE
    markdown: str

    @model_validator(mode="after")
    def exact(self):
        if self.role == RECAP_ROLE and self.page.recap is None:
            raise ValueError("Recap evidence requires a saved recap binding")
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


class RelatedPagePassage(Frozen):
    start_byte: int = Field(strict=True, ge=0)
    end_byte: int = Field(strict=True, gt=0)
    content_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")

    @model_validator(mode="after")
    def ordered(self):
        if self.end_byte <= self.start_byte:
            raise ValueError("Related page passage must have a nonempty byte range")
        return self


class RelatedPageClaim(RelatedPageDraftClaim):
    page: PageReference
    passages: list[RelatedPagePassage] = Field(default_factory=list, exclude_if=lambda value: not value)

    def account_texts(self, offer):
        """Keep a paraphrase and its exact quoted basis on the same citation."""
        yield self.text
        if offer is None or offer.basis_quote in self.text:
            return
        quote = offer.basis_quote.encode("utf-8")
        digest = sha256(quote).hexdigest()
        if any(p.end_byte - p.start_byte == len(quote) and p.content_sha256 == digest
               for p in self.passages):
            yield offer.basis_quote


def question_name(index):
    return f"related_page_{index}"


def question_text(page, *, semantic=False):
    label = page.title if semantic else f"{page.title} (revision {page.registry_revision})"
    return f"Read this exact saved authored page to serve the current request: {label}? Read requested existing pages before choosing people or shops. Skip unrelated pages. A title is navigation, not evidence."


def catalog(policy):
    if getattr(policy, 'policy_version', None) == 'surface_native_execution_v1':
        from .native_execution import SurfaceNativeExecutionPolicyV1, NativeBuildActionV1, NativePlanActionV2, NativePlanActionV3
        if type(policy) is SurfaceNativeExecutionPolicyV1 and type(policy.action) in (NativeBuildActionV1, NativePlanActionV2, NativePlanActionV3):
            return policy.action.related_page_catalog
        return None
    if getattr(policy, "related_page_context_policy", None) != POLICY:
        return None
    return policy.related_page_catalog


def world_page_catalog(execution):
    """Non-World actions never acquire a World page offer from the shared settlement."""
    from .native_play_source_settlement import NativePlaySourceSettledV1

    if getattr(getattr(execution.policy, "action", None), "surface_id", None) == "world":
        return next((e.world_pages for e in execution.events if type(e) is NativePlaySourceSettledV1), ())
    return None


def effective_catalog(execution):
    from .native_execution import BuildSourceScopeAuthorizedV1

    if getattr(getattr(execution.policy, "action", None), "shared_saved_page_ballot", False):
        from .build_source_free import shared_build_page_catalog

        return shared_build_page_catalog(execution.events)
    world_pages = world_page_catalog(execution)
    if world_pages:
        return world_pages
    discovered = [event.discovered_pages for event in execution.events
                  if type(event) is BuildSourceScopeAuthorizedV1 and event.discovered_pages is not None]
    if discovered:
        return discovered[0]
    observed = [event.pages for event in execution.events if type(event) is PlanPageCatalogObservedV1]
    if observed:
        return observed[0]
    return catalog(execution.policy)


def records(execution):
    return [e for e in execution.events if isinstance(e, RelatedPageRead)]


def writer_pages(execution, excerpt):
    """Keep catalog reads separate from the focused proof. Use one alias per page."""
    reads = records(execution)
    focus = getattr(excerpt, "focused_recap", None)
    if focus is None:
        return reads
    if any(row.read_id == focus.read_id for row in reads):
        raise ValueError("Focused read identity already used")
    for i, row in enumerate(reads):
        if row.page.document_id == focus.page.document_id:
            if row.page != focus.page or row.role != RECAP_ROLE or row.markdown != focus.markdown:
                raise ValueError("Conflicting saved recap revisions")
            reads[i] = focus
            return reads
    return [*reads, focus]


def citation_pages(execution):
    """Only the producing writer can contribute a focused citation."""
    from .native_execution import NATIVE_WRITER_TYPES

    if not any(type(e) in NATIVE_WRITER_TYPES and getattr(e.discussion_saved, "focused_recap", None)
               for e in execution.events):
        return records(execution)
    from .revision_output import producing_writer

    writer = producing_writer(execution)
    return writer_pages(execution, writer.discussion_saved if writer else None)


def is_anchored_conversation_draft(execution, selection):
    from .types import BuildDraftContextCapturedV1
    from .build_intentional_response import is_anchored_chat_draft

    return (is_anchored_chat_draft(selection)
            and any(isinstance(event, BuildDraftContextCapturedV1) for event in execution.events))


def is_anchored_current_page_edit(selection):
    from .types import BuildRequestedWorkResolutionV1

    return (
        isinstance(selection, BuildRequestedWorkResolutionV1)
        and selection.requested_work == "write_current_page"
        and selection.operation == "propose_build_insertion"
        and selection.resolution.get("source_scope") == "anchored"
    )


def project(execution):
    from .native_execution import uses_build_source_observation
    if uses_build_source_observation(execution):
        from .build_pending_app_coverage import pending_related_pages_project
        return pending_related_pages_project(execution)
    if effective_catalog(execution) is None:
        return None
    plan = is_plan_catalog(execution)
    if plan or getattr(getattr(execution.policy, "action", None), "shared_saved_page_ballot", False):
        if plan and not discussion_page_read_enabled(execution):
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
    # Older turns may already own a completed optional-page wave. Preserve
    # that evidence when reconstructing their original writer context.
    if not choices and any(is_anchored_current_page_edit(event) for event in execution.events):
        if records(execution):
            raise ValueError("Anchored edit has related reads without a selection")
        return None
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
    empty_reviewed = not effective_catalog(execution) and not choices and any(isinstance(e, BuildReviewedActionSelectionV1) for e in execution.events)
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
            for p in effective_catalog(execution)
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


def discussion_page_read_enabled(execution):
    if world_page_catalog(execution):
        return True
    from . import types as t
    choices = [e for e in execution.events if isinstance(e, t.PlanRequestedWorkSelectedV2)]
    from .plan_jev_decision import connected_page_review_enabled
    return is_plan_catalog(execution) and len(choices) == 1 and (choices[0].requested_work == 'discuss'
        or connected_page_review_enabled(execution))


def plan_catalog_available(context, execution):
    """Conditional opening metadata does not grant a saved-page body read."""
    from .native_plan_opening import opening_metadata_available
    return discussion_page_read_enabled(execution) or opening_metadata_available(context, execution)


def plan_handle(page):
    return f"saved-authored-page:{page.document_id}"


def _validate_ballot_reads(execution):
    """Use the admitted native selection; never create a second vote ledger."""
    from .native_retrieval import NativeRetrievalSelectedV1
    from . import types as t
    offered = {p.document_id: p for p in (effective_catalog(execution) or ())}
    if is_plan_catalog(execution) or world_page_catalog(execution) is not None:
        can_read = discussion_page_read_enabled(execution)
    else:
        from .build_source_free import shared_explicit_page_work

        can_read = shared_explicit_page_work(execution) is not None
    from .first_read import witness
    research = witness(execution)
    seen, read_ids = set(), set()
    for event in execution.events:
        if isinstance(event, (RelatedPagesSelection, RelatedPageInclusion)):
            raise ValueError("Shared saved pages use their native selection and writer inclusion")
        if not isinstance(event, RelatedPageRead):
            continue
        if not can_read:
            raise ValueError("Shared saved-page context lacks its admitted work")
        prior = execution.events[:event.sequence]
        choices = [e for e in prior if isinstance(e, NativeRetrievalSelectedV1)]
        selection = choices[-1] if choices else None
        pointer = offered.get(event.page.document_id)
        auths = [e for e in prior if isinstance(e, t.ProviderAttemptAuthorizedEventV1)]
        if (pointer is None or event.page.model_dump(exclude={"content_sha256"}) != pointer.model_dump()
                or selection is None or selection.event_id != event.selection_event_id
                or selection.operation != 'select_candidates'
                or plan_handle(pointer) not in selection.selected_handles
                or not auths or auths[-1].provider_attempt_id != selection.controller_attempt_id
                or event.page.document_id in seen or event.read_id in read_ids
                or any((e.provider,e.model,e.api_mode) == execution.policy.provider_roles.writer.identity()
                    for e in auths if research is None or e.provider_attempt_id != research.provider_attempt_id)):
            raise ValueError("Saved-page read differs from its current acknowledged selection and catalogue")
        seen.add(event.page.document_id)
        read_ids.add(event.read_id)


def validate_events(execution):
    if (is_plan_catalog(execution) or world_page_catalog(execution) is not None
            or getattr(getattr(execution.policy, "action", None), "shared_saved_page_ballot", False)):
        return _validate_ballot_reads(execution)
    from .types import (
        ProviderAttemptAuthorizedEventV3,
        ProviderOutcomeEventV1,
        BuildWriterEvidenceSelectionV1,
    )

    offered = effective_catalog(execution)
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


def should_read_page(page, question, answer, *, semantic=False):
    """Resolve only optional eligible-page acquisition, preserving raw votes.

    A tie requests a read, not authoring action or factual authority. Exact
    World/revision/digest checks still govern the subsequent acquisition.
    """
    import math

    probs = answer.probabilities
    if (
        question.get("instructions") != question_text(page, semantic=semantic)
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

    offered = effective_catalog(execution)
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


def project_claim(segment, reads, *, passage_quotes=(), locate=None):
    """Derive the existing page pin from one actual read, never model metadata."""
    selected = RelatedPageDraftClaim.model_validate(segment)
    rows = [read for read in reads if read.read_id == selected.read_id]
    if len(rows) != 1:
        raise ValueError("Related page claim selects an unadmitted read")
    from .source_quote_binding import unique_quote_span

    read = rows[0]
    passages = {}
    for quote in passage_quotes:
        span = locate(quote) if locate else unique_quote_span(read.markdown, quote)
        if span is None:
            passages.clear()
            break
        start, end = span
        start_byte = len(read.markdown[:start].encode("utf-8"))
        excerpt = read.markdown[start:end].encode("utf-8")
        passages[span] = RelatedPagePassage(
            start_byte=start_byte,
            end_byte=start_byte + len(excerpt),
            content_sha256=sha256(excerpt).hexdigest(),
        )
    return RelatedPageClaim(
        **selected.model_dump(), page=read.page,
        passages=[passages[span] for span in sorted(passages)],
    )


def validate_claims(completion, execution):
    from .native_execution import FocusedRecapRead

    rows = {e.read_id: e for e in citation_pages(execution)}
    for claim in completion.answer_segments:
        if not isinstance(claim, RelatedPageClaim):
            continue
        read = rows.get(claim.read_id)
        if read is None or claim.page != read.page:
            raise ValueError("Related page claim selects an unincluded exact page")
        if isinstance(read, FocusedRecapRead) and not claim.passages:
            raise ValueError("Focused recap requires an exact visible passage")
        content = read.markdown.encode("utf-8")
        for passage in claim.passages:
            excerpt = content[passage.start_byte:passage.end_byte]
            if (len(excerpt) != passage.end_byte - passage.start_byte
                    or sha256(excerpt).hexdigest() != passage.content_sha256):
                raise ValueError("Related page passage differs from its exact saved bytes")
            try:
                quote = excerpt.decode("utf-8")
                if isinstance(read, FocusedRecapRead):
                    start = len(content[:passage.start_byte].decode("utf-8"))
                    span = (start, start + len(quote))
                    if read.locate(quote) != span and span not in read.offered_spans().values():
                        raise ValueError("Focused recap passage outside visible evidence")
            except UnicodeDecodeError as error:
                raise ValueError("Related page passage must contain complete UTF-8 characters") from error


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
