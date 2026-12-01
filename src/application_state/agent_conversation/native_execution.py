"""One native execution component, with closed surface-owned work commitments.

APP admits the exact shared request/work envelope. Producing SDK proof, completion
and consumer cutover remain mandatory activation gates. These structural models
and binding checks do not grant reads, reserve writes or accept grounded answers.
"""
from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from pydantic import ConfigDict, Discriminator, Tag, Field, ValidationInfo, field_validator, model_validator

from application_state.build_proposal.types import BuildWriteCapability
from application_state.build_proposal.image_move_capture import BuildImageMoveCapture
from . import types as t
from .build_intentional_response import Capabilities, known_semantics
from .build_related_pages import PagePointer
from .build_source_free import BuildAppPageCatalogObservedV1
from .build_saved_statblock import BuildSavedStatblockReadV1, validate_read as validate_saved_statblock_read
from .native_context import (
    SurfaceNativeContextReceiptV1, NativeBuildQueryPendingV1, NativeBuildSelectedSourceQueryPendingV1, NativePlanGraphQueryPendingV1, BuildWorkContextV1, PlanWorkContextV1,
    PlayWorkContextV1, NativeProviderInputV1, NativeReviewedActionInputV1, NativePlanRequestAdmissionV1, work_world_id,
)
from .native_statement_input import Strict
from .native_corpus import prior_conversation_work
from .plan_authoring import PlanAuthoringComposedSnapshotV1, PlanAuthoringOpeningCapture
from .plan_composed_targeting import ComposedColumn, ComposedPlanNominationV1, ComposedPlanPlacementCatalogV1
from .plan_placement import PlanPlacementCatalog

from .native_retrieval import (
    NativePlanAuthorScopeAuthorizedV1, NativePlanOpeningAuthorizedV1, NativePlanGraphNeedAuthorizedV1, NativeReadBatchConcludedV1,
    NativePlayIntentSelectedV1, NativeRetrievalAuthorizedV1, NativeRetrievalSelectedV1, NativeRetrievalSelectedV2,
)
from .native_play_source_settlement import (
    NativePlaySourceSettledV1, NativePlaySourceStartedV1, play_source_state,
)
from .native_plan_opening import (
    NativePlanAuthorScopeObservedV1, NativePlanOpeningScopeBindingV1, bind_opening_author_scope,
    resolve_composed_opening,
)
from .native_plan_graph_need import (
    NativePlanGraphClarificationCompletionV1, NativePlanGraphClarificationEventV1,
    NativePlanGraphNeedObservedV1, NativePlanGraphQueryAuthorizedV1, NativePlanGraphQueryStartedV1,
    NativePlanGraphQueryClosedV1, NativePlanGraphQueryFailedV1, NativePlanGraphQuerySettledV1,
)
from .authored_graph_references import BuildAuthoredReferenceAuthorizedV2, BuildAuthoredReferenceReadV2, BuildAuthoredReferenceReadV3
from .native_plan_assertions import NativeGraphQueryV4, NativePlanAssertionReadObservedV2

Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$", strict=True)]


class NativeBuildActionV1(Strict):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True, strict=True)
    surface_id: Literal["build"] = "build"
    intent: Annotated[t.BuildGraphIntentV2 | t.BuildGraphIntentV1, Field(discriminator="schema_")]
    write_capability: BuildWriteCapability | None
    image_move_capture: BuildImageMoveCapture | None = Field(default=None, exclude_if=lambda value: value is None)
    capabilities: Capabilities
    related_page_catalog: tuple[PagePointer, ...] | None
    saved_source_char_count: int = Field(ge=0, strict=True)
    requested_work_menu_sha256: Digest
    response_resolver_sha256: Digest

    @field_validator("capabilities", mode="before")
    @classmethod
    def reconstruct_capabilities(cls, value, info: ValidationInfo):
        # Reconstruct through the existing validating owner. Only JSON arrays
        # become tuples; Python callers must supply the strict tuple form.
        if isinstance(value, dict):
            data = dict(value)
            if info.mode == "json":
                for name in ("operations", "reviews"):
                    if isinstance(data.get(name), list):
                        data[name] = tuple(data[name])
            try:
                return Capabilities(**data)
            except (TypeError, ValueError) as exc:
                raise ValueError(str(exc)) from exc
        return value

    @model_validator(mode="after")
    def captured_work(self):
        if not known_semantics(self.requested_work_menu_sha256, self.response_resolver_sha256):
            raise ValueError("Unknown frozen Build semantic menu or resolver")
        cap = self.write_capability
        # Match the existing owner hash recipe, including its default field names.
        expected = None if cap is None else t.canonical_sha256(cap.model_dump(mode="json"))
        if self.intent.build_write_capability_sha256 != expected:
            raise ValueError("Captured editor capability differs from the submitted commitment")
        if ("propose_build_insertion" in self.capabilities.operations) != (cap is not None):
            raise ValueError("Offered writing differs from the captured editor capability")
        if "prepare_build_image" in self.capabilities.operations and cap is None:
            raise ValueError("Offered image preparation requires the captured editor capability")
        if cap is not None:
            from .build_world_context import validate_work_intent
            validate_work_intent(cap.basis, self.intent)
        capture = self.image_move_capture
        capture_sha256 = None if capture is None else t.canonical_sha256(capture.model_dump(mode="json"))
        if capture_sha256 != self.intent.build_image_move_capture_sha256:
            raise ValueError("Captured image movement differs from the submitted commitment")
        if capture is not None:
            from .build_world_context import validate_work_intent
            if (self.intent.client_work_state != "saved_clean"
                    or self.intent.retry_of is not None or self.intent.reviewed_step is not None):
                raise ValueError("Image movement requires an ordinary clean Build turn")
            validate_work_intent(capture.basis, self.intent)
        catalog = self.related_page_catalog
        if catalog is not None and (len({row.document_id for row in catalog}) != len(catalog)
                or any(row.world_id != self.intent.world_id
                    or str(row.document_id) == str(self.intent.primary_work.object_id) for row in catalog)):
            raise ValueError("Related page catalog differs from the actual work World")
        return self


class NativePlanActionV1(Strict):
    surface_id: Literal["plan"] = "plan"
    intent: Annotated[t.SubmittedTurnIntentV4 | t.SubmittedTurnIntentV3 | t.SubmittedTurnIntentV2, Field(discriminator="schema_")]
    authoring_capture: PlanAuthoringOpeningCapture | None
    placement_catalog: PlanPlacementCatalog | None

    @model_validator(mode="after")
    def captured_work(self):
        if not isinstance(self.intent.plan_context_policy, t.PlanContextPolicyV2):
            raise ValueError("Shared native Plan work requires its current explicit policy")
        capture, catalog = self.authoring_capture, self.placement_catalog
        if ((None if capture is None else capture.sha256) != self.intent.plan_authoring_capture_sha256
                or (None if catalog is None else catalog.sha256) != self.intent.plan_placement_catalog_sha256
                or (capture is None) != (catalog is None)):
            raise ValueError("Plan capture/catalog differs from the submitted commitments")
        if capture is not None:
            if type(capture) is PlanAuthoringComposedSnapshotV1 and type(self) is not NativePlanActionV3:
                raise ValueError("Composed capture requires contextual Plan admission")
            if capture.world_id != self.intent.world_id or capture.document_id != self.intent.primary_work.object_id:
                raise ValueError("Plan authoring capture belongs to different work")
            catalog.require_original(capture)
        return self


class NativePlayActionV1(Strict):
    surface_id: Literal["play"] = "play"
    intent: t.PlayGraphIntentV1
    bounded_source_opening: Literal[True] | None = Field(default=None, exclude_if=lambda value: value is None)
    bounded_passage_admission: Literal[True] | None = Field(default=None, exclude_if=lambda value: value is None)


class NativePlanActionV2(NativePlanActionV1):
    """Current Plan freezes the same saved-page capability used by Build."""
    action_version: Literal['plan_saved_authored_pages_v2'] = 'plan_saved_authored_pages_v2'
    related_page_catalog: tuple[PagePointer, ...] | None
    # Absent for every historical action; omitted from its canonical commitment.
    source_discovery_mode: Literal['controller_selection_v1', 'after_source_intent_v1'] | None = Field(
        default=None, exclude_if=lambda value: value is None)

    @field_validator("related_page_catalog", mode="before")
    @classmethod
    def catalog_tuple(cls, value):
        return tuple(value) if isinstance(value, list) else value

    @model_validator(mode="after")
    def saved_pages(self):
        rows = self.related_page_catalog or ()
        if (len({p.document_id for p in rows}) != len(rows)
                or any(p.world_id != self.intent.world_id
                    or str(p.document_id) == str(self.intent.primary_work.object_id) for p in rows)):
            raise ValueError("Related Plan pages differ from the actual work World")
        return self


class NativePlanActionV3(NativePlanActionV2):
    """Current Plan resolves a complete semantic target set before writing."""
    action_version: Literal['plan_contextual_targets_v3'] = 'plan_contextual_targets_v3'
    # Frozen Content metadata at plan_basis, never an inferred editor heading.
    # None supports source-only fixtures; it cannot bind a document-title ref.
    document_title: str | None = None

    @model_validator(mode="after")
    def contextual_catalog(self):
        from .plan_placement import PlanPlacementCatalogV2
        if type(self.placement_catalog) is ComposedPlanPlacementCatalogV1:
            if type(self.authoring_capture) is not PlanAuthoringComposedSnapshotV1:
                raise ValueError("Composed Plan requires its exact frozen snapshot")
            return self
        if type(self.placement_catalog) is not PlanPlacementCatalogV2 or self.authoring_capture is None:
            raise ValueError("Contextual Plan requires its frozen paragraph catalog and capture")
        if self.authoring_capture.target_kind not in {'insert_at_caret', 'replace_selection'}:
            raise ValueError("Contextual Plan does not broaden Plan Card authoring")
        return self


NATIVE_PLAN_ACTION_TYPES = (NativePlanActionV1, NativePlanActionV2, NativePlanActionV3)


def _action_kind(value):
    if isinstance(value, dict):
        surface = value.get('surface_id')
        if surface == 'plan' and value.get('action_version') == 'plan_contextual_targets_v3':
            return 'plan_contextual_targets'
        return 'plan_saved_pages' if surface == 'plan' and value.get('action_version') == 'plan_saved_authored_pages_v2' else surface
    if type(value) is NativePlanActionV3:
        return 'plan_contextual_targets'
    return 'plan_saved_pages' if type(value) is NativePlanActionV2 else getattr(value, 'surface_id', None)


NativeAction = Annotated[
    Annotated[NativeBuildActionV1, Tag('build')]
    | Annotated[NativePlanActionV1, Tag('plan')]
    | Annotated[NativePlanActionV2, Tag('plan_saved_pages')]
    | Annotated[NativePlanActionV3, Tag('plan_contextual_targets')]
    | Annotated[NativePlayActionV1, Tag('play')],
    Discriminator(_action_kind),
]


class NativeWriterEstimatedBudgetV1(Strict):
    """Current native writer reuses its trusted controller's offline counter."""
    schema_: Literal['dmb_native_writer_estimated_budget_v1'] = Field(alias='schema')
    provider: Literal['openai']
    model: Literal['gpt-6-luna', 'gpt-6.1-sol']
    api_mode: Literal['responses']
    estimator: Literal['o200k_double_plus_4096_adaptive_context_v4']
    tokenizer_version: str = Field(min_length=1, max_length=128)
    context_limit_tokens: Literal[128000] | None = 128000
    output_reserve_tokens: Literal[0, 4096] = 4096

    def identity(self):
        return self.provider, self.model, self.api_mode

    @model_validator(mode='after')
    def complete_allowance(self):
        if (self.context_limit_tokens,self.output_reserve_tokens) not in {(128000,4096),(None,0)}:
            raise ValueError('Native writer requires its complete historical or provider-owned allowance')
        return self


class SurfaceNativeExecutionPolicyV1(Strict):
    policy_version: Literal["surface_native_execution_v1"] = "surface_native_execution_v1"
    action: NativeAction
    source_authority_sha256: Digest
    native_query_sha256: Digest
    provider_roles: t.GraphControllerWriterRolesV1
    provider_input_accounting: t.GraphExecutionAccountingV1
    max_provider_attempts: int | None = Field(ge=1, strict=True)
    max_total_provider_input_tokens: int | None = Field(ge=1, strict=True)
    max_total_provider_output_tokens: int | None = Field(ge=1, strict=True)
    controller_continuation_accounting: t.BuildControllerContinuationAccountingV4 | t.BuildControllerContinuationAccountingV3 | None
    writer_context_budget: t.BuildWriterContextBudgetV1 | NativeWriterEstimatedBudgetV1 | None
    build_request_opening: Literal[True] | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def exact_roles(self):
        roles, action = self.provider_roles, self.action
        if self.build_request_opening and (type(action) is not NativeBuildActionV1
                or action.intent.reviewed_step is not None
                or getattr(action.intent, "authored_references", None) is not None
                or action.related_page_catalog is not None):
            raise ValueError("Request-owned opening requires unresolved Build work")
        if not isinstance(roles,t.GraphControllerWriterRolesV1):
            raise ValueError('Native surfaces require their actual controller/writer roles')
        if isinstance(action,NativePlayActionV1):
            from .build_decision_context import JEV_CONTROLLER_MODELS
            if (roles.controller.provider != 'typesafe' or roles.controller.model not in JEV_CONTROLLER_MODELS
                    or roles.controller.api_mode != 'decision'):
                raise ValueError('Play requires its exact native retrieval controller')
            if any(value is not None for value in (self.max_provider_attempts,
                    self.max_total_provider_input_tokens,self.max_total_provider_output_tokens)):
                raise ValueError('Native Play uses provider-owned request allowances')
        if isinstance(action, NativeBuildActionV1):
            from .build_decision_context import JEV_CONTROLLER_MODELS
            if (roles.controller.provider != "typesafe" or roles.controller.model not in JEV_CONTROLLER_MODELS
                    or roles.controller.api_mode != "typesafe_decision"
                    or self.controller_continuation_accounting is None or self.writer_context_budget is None
                    or roles.writer.identity() != self.writer_context_budget.identity()):
                raise ValueError("Native Build role/accounting differs from its actual owner contracts")
            if isinstance(self.writer_context_budget, NativeWriterEstimatedBudgetV1):
                counter = self.controller_continuation_accounting
                if (self.writer_context_budget.estimator != counter.policy
                        or self.writer_context_budget.tokenizer_version != counter.tokenizer_version):
                    raise ValueError('Native writer accounting differs from its prepared controller counter')
        elif self.controller_continuation_accounting is not None or self.writer_context_budget is not None:
            raise ValueError("Build role accounting cannot authorize another action family")
        if isinstance(action, NativePlanActionV1):
            from .build_decision_context import JEV_CONTROLLER_MODELS
            if (roles.controller.provider != 'typesafe' or roles.controller.model not in JEV_CONTROLLER_MODELS
                    or roles.controller.api_mode != 'decision'):
                raise ValueError("Plan requires its exact decision controller")
        return self


class BuildPendingExecutionPolicyV1(Strict):
    """Fresh Build policy with an observation commitment, not source authority."""
    policy_version: Literal["build_pending_execution_v1"] = "build_pending_execution_v1"
    action: NativeBuildActionV1
    source_observation_sha256: Digest
    provider_roles: t.GraphControllerWriterRolesV1
    provider_input_accounting: t.GraphExecutionAccountingV1
    max_provider_attempts: int | None = Field(ge=1, strict=True)
    max_total_provider_input_tokens: int | None = Field(ge=1, strict=True)
    max_total_provider_output_tokens: int | None = Field(ge=1, strict=True)
    controller_continuation_accounting: t.BuildControllerContinuationAccountingV4 | t.BuildControllerContinuationAccountingV3
    writer_context_budget: t.BuildWriterContextBudgetV1 | NativeWriterEstimatedBudgetV1

    @model_validator(mode="after")
    def fresh_observed_build(self):
        from .build_decision_context import JEV_CONTROLLER_MODELS
        action = self.action
        if (action.intent.reviewed_step is not None
                or getattr(action.intent, "authored_references", None) is not None):
            raise ValueError("Pending Build policy requires fresh work without authored references")
        if action.related_page_catalog is not None:
            raise ValueError("Pending Build policy cannot capture an acquired related-page catalog")
        if (self.provider_roles.controller.provider != "typesafe"
                or self.provider_roles.controller.model not in JEV_CONTROLLER_MODELS
                or self.provider_roles.controller.api_mode != "typesafe_decision"
                or self.provider_roles.writer.identity() != self.writer_context_budget.identity()):
            raise ValueError("Pending Build roles differ from their frozen role/accounting owners")
        if isinstance(self.writer_context_budget, NativeWriterEstimatedBudgetV1):
            counter = self.controller_continuation_accounting
            if (self.writer_context_budget.estimator != counter.policy
                    or self.writer_context_budget.tokenizer_version != counter.tokenizer_version):
                raise ValueError("Pending Build writer accounting differs from its controller counter")
        return self


class NativeWriterAuthorizedV1(t.ProviderAttemptAuthorizedEventV3):
    """One native producing frame and exact read set for every new surface.

    When recorded, its response_sha256 commits the selected assistant text UTF8,
    not the enclosing SDK HTTP response object.
    """
    kind: Literal["native_writer_authorized_v1"] = "native_writer_authorized_v1"
    frame_sha256: Digest
    native_read_event_ids: tuple[UUID, ...]
    compact_plan_editor_prose: Literal[True] | None = Field(default=None, exclude_if=lambda value: value is None)
    compact_plan_graph_qualifications: Literal[True] | None = Field(
        default=None, exclude_if=lambda value: value is None)

    deduplicate_plan_recap_prose: Literal[True] | None = Field(
        default=None, exclude_if=lambda value: value is None)
    alias_campaign_scope: Literal[True] | None = Field(
        default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def exact_read_ids(self):
        if self.native_read_event_ids != tuple(sorted(set(self.native_read_event_ids), key=str)):
            raise ValueError("Native writer read IDs must be sorted and unique")
        return self


class NativeBuildWriterAuthorizedV2(NativeWriterAuthorizedV1):
    """The existing writer owner commits all Build work, including unused reads."""
    kind: Literal["native_build_writer_authorized_v2"] = "native_build_writer_authorized_v2"
    work_frame_sha256: Digest


NATIVE_WRITER_TYPES = (NativeWriterAuthorizedV1, NativeBuildWriterAuthorizedV2)
NATIVE_WRITER_KINDS = frozenset({'native_writer_authorized_v1', 'native_build_writer_authorized_v2'})


class NativePlanRequestedWorkSelectedV3(t.PlanRequestedWorkSelectedV2):
    """Explicit saved-origin review, with the same retained placement proof."""
    kind: Literal['plan_requested_work_selected_v3'] = 'plan_requested_work_selected_v3'
    requested_work: Literal['discuss', 'clarify', 'write_current_page', 'different_destination', 'review_connected_page']


class NativePlanOpeningSelectedV1(NativePlanRequestedWorkSelectedV3, NativeRetrievalSelectedV2):
    """Atomic actual work and conditionally applicable first-batch votes."""
    kind: Literal['native_plan_opening_selected_v1'] = 'native_plan_opening_selected_v1'
    operation: Literal['select_candidates', 'discover_more', 'finish_retrieval'] | None
    post_read_plan: Literal['review_after_reads', 'finish_if_selected_reads_succeed'] | None

    @model_validator(mode='after')
    def applicable_read_plan(self):
        active = self.requested_work in {'discuss', 'clarify'}
        if active != (self.operation is not None and self.post_read_plan is not None):
            raise ValueError('Opening read plan differs from its actual work branch')
        if not active and (self.operation is not None or self.post_read_plan is not None or self.selected_handles):
            raise ValueError('Inactive opening work cannot authorize a read plan')
        if self.requested_work != 'discuss' and any(h.startswith('saved-authored-page:') for h in self.selected_handles):
            raise ValueError('Opening saved-page votes require actual discussion permission')
        return self


class NativePlanOpeningSelectedV2(NativePlanOpeningSelectedV1):
    """The actual intent and complete candidate set precede target authority."""
    kind: Literal['native_plan_opening_selected_v2'] = 'native_plan_opening_selected_v2'
    requested_intent: Literal['discuss', 'clarify', 'write_current_page', 'different_destination', 'review_connected_page']
    compatible_placement_selectors: tuple[str, ...]
    target_resolution: Literal['not_applicable', 'missing', 'unique', 'ambiguous']
    requested_placement_relation: Literal['captured', 'before_paragraph', 'after_paragraph',
        'before_heading', 'after_heading', 'after_section', 'end_page', 'unresolved']
    compatible_anchor_selectors: tuple[str, ...]
    direct_anchor_selectors: tuple[str, ...]
    compatible_passage_selectors: tuple[str, ...]
    compatible_section_selectors: tuple[str, ...]
    compatible_ancestor_selectors: tuple[str, ...]
    requested_paragraph_scope: Literal['unscoped', 'named', 'unresolved', 'not_applicable']
    requested_scope_qualifier: Literal['none', 'named', 'unresolved']
    author_scope_binding: NativePlanOpeningScopeBindingV1 | None = Field(
        default=None, exclude_if=lambda value: value is None)
    scope_document_title: str | None = Field(default=None, exclude_if=lambda value: value is None)
    captured_selection_version: Literal["v1"] | None = Field(
        default=None, exclude_if=lambda value: value is None)
    source_placement_relation: str | None = Field(default=None, exclude_if=lambda value: value is None)
    scope_description_matches: dict[int, tuple[str, ...]] | None = Field(
        default=None, exclude_if=lambda value: value is None)
    excluded_scope_description_matches: dict[int, tuple[str, ...]] | None = Field(
        default=None, exclude_if=lambda value: value is None)
    locator_passage_selectors: tuple[str, ...] | None = Field(
        default=None, exclude_if=lambda value: value is None)
    literal_paragraph_excerpt: str | None = Field(
        default=None, min_length=1, exclude_if=lambda value: value is None)
    scope_refused: Literal[True] | None = Field(default=None, exclude_if=lambda value: value is None)

    @field_validator('compatible_placement_selectors', 'compatible_anchor_selectors',
        'direct_anchor_selectors', 'compatible_passage_selectors', 'compatible_section_selectors',
        'compatible_ancestor_selectors', 'locator_passage_selectors', mode='before')
    @classmethod
    def selectors_tuple(cls, value):
        return tuple(value) if isinstance(value, list) else value

    @model_validator(mode='after')
    def applicable_read_plan(self):
        # A question is not an evidence answer; V1's clarification reads remain
        # historical. Current question mode uses captured request/page context.
        active = self.requested_work == 'discuss'
        if active != (self.operation is not None and self.post_read_plan is not None):
            raise ValueError('Contextual opening read plan differs from its work')
        if not active and (self.operation is not None or self.post_read_plan is not None or self.selected_handles):
            raise ValueError('Inactive contextual work cannot authorize reads')
        return self

    @model_validator(mode='after')
    def exact_resolution(self):
        from .plan_authoring import PlanAuthoringCaptureV1
        from .plan_placement import decode_plan_placement_catalog
        from .plan_contextual_targets import resolve_author_scope_targets, resolve_component_targets
        if self.original_capture is None or self.placement_catalog is None:
            raise ValueError('Contextual selection requires its original captured catalog')
        capture = PlanAuthoringCaptureV1.model_validate(self.original_capture)
        catalog = decode_plan_placement_catalog(self.placement_catalog)
        if self.author_scope_binding is not None:
            fields = resolve_author_scope_targets(capture, catalog, self.requested_intent,
                self.source_placement_relation, self.author_scope_binding.observation,
                self.direct_anchor_selectors, self.compatible_passage_selectors,
                document_title=self.scope_document_title, description_matches=self.scope_description_matches,
                excluded_description_matches=self.excluded_scope_description_matches,
                locator_passages=self.locator_passage_selectors, literal_excerpt=self.literal_paragraph_excerpt,
                scope_refused=self.scope_refused is True, page_edit_intent=self.author_scope_binding.page_edit_intent,
                captured_selection_version=self.captured_selection_version)
        else:
            if any(value is not None for value in (self.source_placement_relation, self.scope_document_title,
                    self.scope_description_matches, self.excluded_scope_description_matches,
                    self.locator_passage_selectors, self.literal_paragraph_excerpt, self.scope_refused,
                    self.captured_selection_version)):
                raise ValueError('Source relation, title and description matches require retained author scope')
            fields = resolve_component_targets(capture, catalog, self.requested_intent,
                self.requested_placement_relation, self.requested_paragraph_scope,
                self.direct_anchor_selectors, self.compatible_passage_selectors, self.compatible_section_selectors,
                self.requested_scope_qualifier, self.compatible_ancestor_selectors)
        if any(getattr(self, key) != value for key, value in fields.items()):
            raise ValueError('Contextual selection differs from its complete target resolution')
        return self


class NativePlanOpeningSelectedV3(NativePlanOpeningSelectedV1):
    """Retain the independent author interpretation and actual slot nomination."""
    kind: Literal['native_plan_opening_selected_v3'] = 'native_plan_opening_selected_v3'
    author_scope_binding: NativePlanOpeningScopeBindingV1
    author_operation: Literal['discuss', 'write_current_page'] | None
    scope_document_title: str
    composed_nomination: ComposedPlanNominationV1
    target_resolution: Literal['not_applicable', 'missing', 'unique', 'ambiguous', 'unresolved']
    column_scope_version: Literal['v1'] | None = Field(default=None, exclude_if=lambda value: value is None)
    implicit_caret_version: Literal['v1'] | None = Field(default=None, exclude_if=lambda value: value is None)
    author_column: ComposedColumn | None = Field(
        default=None, exclude_if=lambda value: value is None)

    @model_validator(mode='after')
    def applicable_read_plan(self):
        active = self.requested_work == 'discuss'
        if active != (self.operation is not None and self.post_read_plan is not None):
            raise ValueError('Composed Plan opening read plan differs from its work')
        if not active and (self.operation is not None or self.post_read_plan is not None or self.selected_handles):
            raise ValueError('Inactive composed work cannot authorize reads')
        return self

    @model_validator(mode='after')
    def exact_composed_resolution(self):
        from .plan_authoring import parse_opening_capture
        from .plan_placement import decode_plan_placement_catalog
        capture = parse_opening_capture(self.original_capture)
        catalog = decode_plan_placement_catalog(self.placement_catalog)
        if type(capture) is not PlanAuthoringComposedSnapshotV1 or type(catalog) is not ComposedPlanPlacementCatalogV1:
            raise ValueError('Composed opening requires its exact snapshot and catalog')
        if self.author_column is not None and self.column_scope_version != 'v1':
            raise ValueError('Composed column scope requires its retained interpretation version')
        expected = resolve_composed_opening(capture, catalog, self.author_scope_binding,
            self.composed_nomination, self.author_operation, author_column=self.author_column,
            implicit_caret_version=self.implicit_caret_version)
        if any(getattr(self, key) != value for key, value in expected.items()):
            raise ValueError('Composed opening differs from its complete target resolution')
        return self


NATIVE_PLAN_OPENING_SELECTION_TYPES = (
    NativePlanOpeningSelectedV1, NativePlanOpeningSelectedV2, NativePlanOpeningSelectedV3,
)
NATIVE_PLAN_WORK_SELECTION_TYPES = (NativePlanRequestedWorkSelectedV3, *NATIVE_PLAN_OPENING_SELECTION_TYPES)


def native_read_event_ids(events):
    """One inclusion inventory for the current native writer."""
    return tuple(sorted((event.event_id for event in events if isinstance(event, (
        t.NativePlanStatementReadObservedV1, t.NativePlanAssertionReadObservedV1,
        t.NativeBodyReadObservedV1, t.NativeAuthoredSourceReadV1, BuildAuthoredReferenceReadV2,
        t.BuildPriorBodyEvidenceAdmittedV1))), key=str))


class NativeBuildQuerySettledV1(Strict):
    kind: Literal["native_build_query_settled_v1"] = "native_build_query_settled_v1"
    event_id: UUID
    sequence: int = Field(ge=0, strict=True)
    controller_attempt_id: UUID
    query: NativeGraphQueryV4


class BuildSourceScopeAuthorizedV1(t.ProviderAttemptAuthorizedEventV5):
    """A source-scope ballot tied to a previously saved Build intent."""
    kind: Literal["build_source_scope_authorized_v1"] = "build_source_scope_authorized_v1"
    context_phase: Literal["source_scope"] = "source_scope"
    opening_intent_event_id: UUID
    discovered_pages: tuple[PagePointer, ...] | None = Field(default=None, exclude_if=lambda value: value is None)


class BuildAppPageSelectionAuthorizedV1(t.ProviderAttemptAuthorizedEventV5):
    """A distinct later App metadata decision, never reopening initial work."""
    kind: Literal["build_app_page_selection_authorized_v1"] = "build_app_page_selection_authorized_v1"
    context_phase: Literal["navigate"] = "navigate"
    catalog_event_id: UUID
    admitted_from_revision: int = Field(ge=1, strict=True)


class NativeBuildSourceSettledV1(Strict):
    """Full source preparation result for the distinct pending Build receipt.

    Structural closure only. The APP append owner must additionally join the
    exact request/work/pointer, current access and one-way execution prefix.
    """
    kind: Literal["native_build_source_settled_v1"] = "native_build_source_settled_v1"
    event_id: UUID
    sequence: int = Field(ge=0, strict=True)
    pending_context_receipt_sha256: Digest
    admitted_from_revision: int = Field(ge=1, strict=True)
    work_event_id: UUID
    source_authority: t.NativeCorpusAuthorityV1
    native_query: NativeGraphQueryV4 | t.NativePlanQueryUnavailableV1

    bounded_source_opening: Literal[True] | None = Field(default=None, exclude_if=lambda value: value is None)
    build_passage_admission: Literal[True] | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def same_prepared_source(self):
        source, query = self.source_authority, self.native_query
        if type(query) is t.NativePlanQueryUnavailableV1:
            if query.managed_world_id != source.managed_world_id:
                raise ValueError("Settled Build query belongs to another managed World")
        else:
            authority = query.authority
            if (query.authored_targets or authority.scope_mode != "world" or authority.campaign_id is not None
                    or authority.session_id is not None
                    or any(getattr(authority, key) != getattr(source, key) for key in (
                        "managed_world_id", "native_world_id", "binding_version", "revision_id",
                        "domain_ref", "profile_ref", "acquisition_epoch"))):
                raise ValueError("Settled Build query differs from its prepared source authority")
        return self



class NativeBuildSourceUnavailableV1(Strict):
    """Verified absence after scoped source work, without authority to read."""

    kind: Literal["native_build_source_unavailable_v1"] = "native_build_source_unavailable_v1"
    event_id: UUID
    sequence: int = Field(ge=0, strict=True)
    pending_context_receipt_sha256: Digest
    work_event_id: UUID
    failure_code: Literal["native_source_identity_unavailable", "native_source_head_unavailable"]


def effective_native_query(context, execution):
    """Return the query admitted by this prefix, or the typed pending commitment."""
    from .native_context import BuildPendingContextReceiptV1, NativeBuildRequestQueryV1

    if type(context) is BuildPendingContextReceiptV1:
        from .build_pending_native import prepared_pending_source

        _, query = prepared_pending_source(context, execution)
        return query
    query = context.native_query
    from .native_context import NativePlayWorldPendingV1

    play_source = play_source_state(context, execution)
    if type(query) is NativeBuildRequestQueryV1:
        from .build_pending_native import observed_build_source

        source = observed_build_source(context, execution)
        return source[1] if source is not None else query
    from .native_plan_graph_need import validate_pending_graph
    plan_effective = validate_pending_graph(context, execution)
    if type(query) is NativePlayWorldPendingV1:
        return play_source.query if play_source is not None else None
    if type(query) is NativePlanGraphQueryPendingV1:
        return plan_effective
    if type(query) is NativeBuildSelectedSourceQueryPendingV1:
        return _effective_selected_source_query(context, execution, query)
    settlements = [e for e in execution.events if type(e) is NativeBuildQuerySettledV1]
    if type(query) is not NativeBuildQueryPendingV1:
        if settlements:
            raise ValueError("A settled-on-admission query cannot acquire a second catalog")
        return query

    action = execution.policy.action
    if (type(action) is not NativeBuildActionV1 or action.intent.reviewed_step is not None
            or getattr(action.intent, "authored_references", None) is not None
            or query.question != action.intent.message
            or action.intent.graph_request.revision_pin not in (None, query.authority.revision_id)):
        raise ValueError("Pending Graph query differs from the admitted Build request")
    if len(settlements) > 1:
        raise ValueError("Build can settle its pending Graph query only once")
    settlement = settlements[0] if settlements else None
    conversation_work = prior_conversation_work(execution.events, allow_discussion=True)
    image_work = next((event for event in execution.events
        if type(event) is t.BuildRequestedWorkResolutionV1
        and event.requested_work == "place_generated_image"), None)
    if settlement is None and image_work is not None:
        tail = execution.events[image_work.sequence + 1:]
        binding_type = t.BuildGeneratedImageCompletionBindingV1
        if tail and (len(tail) != 1 or type(tail[0]) is not binding_type
                or tail[0].opening_event_id != image_work.event_id):
            raise ValueError("A local image review cannot acquire additional work or evidence")
        events = execution.events[:image_work.sequence]
    elif settlement is None and conversation_work is not None:
        from .native_retrieval import NativeRetrievalAuthorizedV1, NativeRetrievalSelectedV1, NativeRetrievalSelectedV2

        if any(isinstance(event, (*t.NATIVE_BODY_EVENTS, NativeRetrievalAuthorizedV1,
                                 NativeRetrievalSelectedV1, NativeRetrievalSelectedV2, t.RelatedPageRead))
               for event in execution.events):
            raise ValueError("Conversation draft without Graph settlement cannot acquire new evidence")
        events = execution.events[:conversation_work.sequence]
    else:
        events = execution.events if settlement is None else execution.events[:settlement.sequence]
    authorization = None
    responded = False
    for event in events:
        if type(event) is t.BuildDraftContextCapturedV1 and authorization is None:
            continue
        if (type(event) is t.ProviderAttemptAuthorizedEventV5 and authorization is None
                and event.context_phase == "select"
                and (event.provider, event.model, event.api_mode) == execution.policy.provider_roles.controller.identity()):
            authorization = event
            continue
        if (type(event) is t.ProviderOutcomeEventV1 and authorization is not None
                and event.provider_attempt_id == authorization.provider_attempt_id):
            responded = event.outcome == "response_received"
            continue
        raise ValueError("Graph-dependent Build work requires its settled query")
    if settlement is None:
        return query
    if (authorization is None or not responded
            or settlement.controller_attempt_id != authorization.provider_attempt_id
            or settlement.query.authority != query.authority
            or settlement.query.question != query.question
            or settlement.query.authored_targets):
        raise ValueError("Settled Graph query differs from its opening Build authorization")
    return settlement.query


def _effective_selected_source_query(context, execution, query):
    """Join a source-only selection without treating it as a Graph result."""
    from .authored_graph_references import AuthoredReferencesV2, AuthoredSourceReferenceV1
    from .native_corpus import NativeAuthoredSourceReadV1, NativeBodyProviderIncludedV1

    action = execution.policy.action
    refs = getattr(getattr(action, 'intent', None), 'authored_references', None)
    if (type(action) is not NativeBuildActionV1 or action.intent.reviewed_step is not None
            or type(refs) is not AuthoredReferencesV2 or not refs.references
            or any(type(ref) is not AuthoredSourceReferenceV1 for ref in refs.references)
            or refs.sha256 != query.selected_references_sha256
            or query.question != action.intent.message
            or action.intent.graph_request.revision_pin not in (None, query.authority.revision_id)):
        raise ValueError('Deferred selected-source query differs from the submitted source-only request')
    authority = query.authority
    if any((ref.managed_world_id, ref.native_world_id, ref.binding_version, ref.knowledge_revision)
           != (authority.managed_world_id, authority.native_world_id, authority.binding_version, authority.revision_id)
           for ref in refs.references):
        raise ValueError('Selected source differs from the deferred query authority')
    captures = [event for event in execution.events if type(event) is t.BuildAuthoredReferencesCapturedV1]
    if captures and captures[0].read_graph_revision != authority.revision_id:
        raise ValueError('Selected-source capture differs from the deferred revision')

    settlements = [e for e in execution.events if type(e) is NativeBuildQuerySettledV1]
    if len(settlements) > 1:
        raise ValueError('Build can settle its pending Graph query only once')
    settlement = settlements[0] if settlements else None
    if settlement is not None:
        # The existing Graph settlement occurs after the opening response, before
        # the selected-source acquisition or later work-resolution append.
        authorization = None
        responded = False
        for event in execution.events[:settlement.sequence]:
            if type(event) in (t.BuildAuthoredReferencesCapturedV1, t.BuildDraftContextCapturedV1) and authorization is None:
                continue
            if (type(event) is t.ProviderAttemptAuthorizedEventV5 and authorization is None
                    and event.context_phase == 'select'
                    and (event.provider, event.model, event.api_mode) == execution.policy.provider_roles.controller.identity()):
                authorization = event
                continue
            if (type(event) is t.ProviderOutcomeEventV1 and authorization is not None
                    and event.provider_attempt_id == authorization.provider_attempt_id):
                responded = event.outcome == 'response_received'
                continue
            raise ValueError('Graph-dependent Build work requires its settled query')
        if (authorization is None or not responded
                or settlement.controller_attempt_id != authorization.provider_attempt_id
                or settlement.query.authority != authority or settlement.query.question != query.question
                or settlement.query.authored_targets):
            raise ValueError('Settled Graph query differs from its opening Build authorization')
        return settlement.query

    work = [event for event in execution.events if type(event) is t.BuildRequestedWorkResolutionV1]
    reads = [event for event in execution.events if type(event) is NativeAuthoredSourceReadV1]
    if any(isinstance(event, t.NATIVE_BODY_EVENTS)
           and type(event) not in (NativeAuthoredSourceReadV1, NativeBodyProviderIncludedV1)
           for event in execution.events):
        raise ValueError('Unsettled Graph query cannot acquire additional native evidence')
    if any(type(event) is t.RelatedPageRead for event in execution.events):
        raise ValueError('Unsettled selected-source query cannot acquire related pages')
    if reads and (len(work) != 1 or work[0].requested_work != 'discuss'
                  or work[0].resolution.get('source_scope') != 'anchored'
                  or work[0].resolution.get('barrier') is not None
                  or any(read.sequence <= work[0].sequence for read in reads)):
        raise ValueError('Selected-source reads require the admitted anchored discussion')
    if any(type(event) in NATIVE_WRITER_TYPES for event in execution.events):
        if (len(work) != 1 or work[0].requested_work != 'discuss'
                or work[0].resolution.get('source_scope') != 'anchored'
                or work[0].resolution.get('barrier') is not None
                or sorted(read.reference_index for read in reads) != list(range(len(refs.references)))):
            raise ValueError('Unsettled selected-source writer requires the exact anchored source reads')
    return query


def selected_source_terminal(context, execution):
    """A selected-source terminal is proven by the exact retained execution."""
    if type(context) is not SurfaceNativeContextReceiptV1 or type(context.native_query) is not NativeBuildSelectedSourceQueryPendingV1:
        return None
    validate_context_binding(context, execution)
    if effective_native_query(context, execution) != context.native_query:
        return None  # The normal Graph retrieval owner handles a settled query.
    from .native_corpus import NativeAuthoredSourceReadV1
    refs = execution.policy.action.intent.authored_references.references
    reads = [event for event in execution.events if type(event) is NativeAuthoredSourceReadV1]
    if sorted(event.reference_index for event in reads) != list(range(len(refs))):
        return None
    return {'status': 'ready', 'reason': 'native_selected_sources_without_graph'}


# Current owner event codecs are reused. Classic Graph operations/scopes and
# source-anchor receipts deliberately have no branch in this native event union.


from .build_pending_app_coverage import (BuildAppCoverageAuthorizedV1, BuildAppCoverageDecidedV1,
    validate_coverage_authorization, validate_coverage_decision)

from .build_related_pages import PlanPageCatalogObservedV1


SurfaceNativeEvent = Annotated[
    t.ProviderAttemptAuthorizedEventV3 | t.ProviderAttemptAuthorizedEventV5
    | t.PlanJevProviderAuthorizedV1 | NativeRetrievalAuthorizedV1 | NativePlanOpeningAuthorizedV1
    | NativePlanAuthorScopeAuthorizedV1 | NativePlanAuthorScopeObservedV1 | NativePlanGraphNeedAuthorizedV1
    | NativePlanGraphNeedObservedV1 | NativePlanGraphClarificationEventV1
    | NativePlanGraphQueryAuthorizedV1 | NativePlanGraphQueryStartedV1
    | NativePlanGraphQueryClosedV1 | NativePlanGraphQueryFailedV1 | NativePlanGraphQuerySettledV1 | t.PlanRequestedWorkAuthorizedV2
    | NativeWriterAuthorizedV1 | NativeBuildWriterAuthorizedV2 | t.ProviderOutcomeEventV1 | t.CompletionBindingEventV1
    | t.BuildGraphReferenceCompletionBindingV1
    | t.BuildGeneratedImageCompletionBindingV1
    | t.BuildImageMoveCompletionBindingV1
    | t.PlanJevRetrievalSelectionV1 | NativeRetrievalSelectedV1 | NativeRetrievalSelectedV2 | NativePlayIntentSelectedV1 | NativeReadBatchConcludedV1 | t.PlanRequestedWorkSelectedV2 | NativePlanRequestedWorkSelectedV3 | NativePlanOpeningSelectedV1 | NativePlanOpeningSelectedV2 | NativePlanOpeningSelectedV3
    | NativePlaySourceStartedV1 | NativePlaySourceSettledV1
    | t.NativeBodySearchAuthorizedV1 | t.NativeInitialSourceSearchAuthorizedV1 | t.NativePlanRequestSearchAuthorizedV1 | t.NativeBodySearchObservedV1
    | t.NativeBodyReadAuthorizedV1 | t.NativeBodyReadObservedV1 | t.NativeAuthoredSourceReadV1
    | t.NativeDirectSourceAuthorizedV1 | t.NativeDirectSourceObservedV1
    | t.NativePlanStatementReadAuthorizedV1 | t.NativePlanStatementReadObservedV1
    | t.NativePlanAssertionReadAuthorizedV1 | t.NativePlanAssertionReadObservedV1
    | t.BuildDraftContextCapturedV1 | NativeBuildQuerySettledV1 | NativeBuildSourceSettledV1 | NativeBuildSourceUnavailableV1 | t.BuildPriorBodyEvidenceAdmittedV1 | t.BuildPriorBodyEvidenceAdmittedV2 | t.BuildPriorBodyEvidenceAdmittedV3
    | t.BuildSectionReadAuthorizationV1 | t.ValidatedBuildSectionReadV1
    | t.BuildOpeningIntentSelectedV1 | BuildSourceScopeAuthorizedV1
    | t.BuildRequestedWorkResolutionV1 | t.BuildReviewedActionSelectionV2 | t.BuildReviewedActionSelectionV1
    | t.BuildWriterEvidenceSelectionV1 | t.BuildWriterEvidenceSelectionV2 | t.BuildPlanOutputContractV2
    | t.RelatedPagesSelection | t.RelatedPageRead | PlanPageCatalogObservedV1 | BuildSavedStatblockReadV1
    | BuildAppPageCatalogObservedV1 | BuildAppPageSelectionAuthorizedV1
    | BuildAppCoverageAuthorizedV1 | BuildAppCoverageDecidedV1
    | t.BuildAuthoredReferencesCapturedV1 | BuildAuthoredReferenceAuthorizedV2
    | BuildAuthoredReferenceReadV2 | BuildAuthoredReferenceReadV3 | NativePlanAssertionReadObservedV2,
    Field(discriminator="kind"),
]


_BUILD_WORK_EVENTS = (
    t.BuildDraftContextCapturedV1, NativeBuildQuerySettledV1, t.BuildPriorBodyEvidenceAdmittedV1,
    t.BuildSectionReadAuthorizationV1, t.ValidatedBuildSectionReadV1,
    t.BuildRequestedWorkResolutionV1, t.BuildReviewedActionSelectionV1,
    t.BuildWriterEvidenceSelectionV1, t.BuildPlanOutputContractV2,
    t.RelatedPagesSelection, BuildSavedStatblockReadV1,
)
_PLAN_WORK_EVENTS = (t.PlanRequestedWorkAuthorizedV2, t.PlanRequestedWorkSelectedV2)


NATIVE_EXECUTION_EVENT_LIMIT = 2048


# App metadata/selected-page records are distinct from native acquisition.
# Native acquisition/terminal owners still need integration; the pending writer
# is confined to its admitted retained closure and empty acquired catalog.
BuildPendingPrefixEventV1 = Annotated[
    t.ProviderAttemptAuthorizedEventV5 | BuildAppPageSelectionAuthorizedV1 | BuildAppCoverageAuthorizedV1 | BuildAppCoverageDecidedV1 | t.ProviderOutcomeEventV1
    | t.RelatedPagesSelection | t.RelatedPageRead | t.BuildDraftContextCapturedV1 | t.BuildRequestedWorkResolutionV1
    | NativeBuildSourceSettledV1 | BuildAppPageCatalogObservedV1 | t.BuildPriorBodyEvidenceAdmittedV3
    | NativeRetrievalAuthorizedV1 | NativeRetrievalSelectedV1 | BuildSavedStatblockReadV1 | NativeRetrievalSelectedV2 | NativeReadBatchConcludedV1
    | t.NativeDirectSourceAuthorizedV1 | t.NativeDirectSourceObservedV1
    | t.NativeBodySearchAuthorizedV1 | t.NativeBodySearchObservedV1
    | t.NativeBodyReadAuthorizedV1 | t.NativeBodyReadObservedV1
    | t.NativePlanStatementReadAuthorizedV1 | t.NativePlanStatementReadObservedV1
    | t.NativePlanAssertionReadAuthorizedV1 | t.NativePlanAssertionReadObservedV1
    | t.BuildWriterEvidenceSelectionV2 | NativeBuildWriterAuthorizedV2 | t.CompletionBindingEventV1
    | t.BuildGeneratedImageCompletionBindingV1,
    Field(discriminator="kind"),
]


def _image_review_binding(work):
    if work.requested_work == "place_generated_image":
        return t.BuildGeneratedImageCompletionBindingV1
    return t.BuildImageMoveCompletionBindingV1


class BuildPendingExecutionV1(Strict):
    """Pending Build execution; structural closure grants no IO authority."""
    schema_: Literal["dmb_build_pending_execution_v1"] = Field(
        default="dmb_build_pending_execution_v1", alias="schema")
    context_receipt_sha256: Digest
    execution_policy_sha256: Digest
    policy: BuildPendingExecutionPolicyV1
    events: list[BuildPendingPrefixEventV1] = Field(max_length=NATIVE_EXECUTION_EVENT_LIMIT)

    @model_validator(mode="after")
    def observed_prefix(self):
        BuildPendingExecutionPolicyV1.model_validate_json(self.policy.model_dump_json(by_alias=True))
        expected = t.canonical_sha256(dict(schema=self.schema_,
            context_receipt_sha256=self.context_receipt_sha256,
            policy=self.policy.model_dump(mode="json", by_alias=True)))
        if self.execution_policy_sha256 != expected:
            raise ValueError("Pending Build execution policy differs from its commitment")
        t.validate_provider_execution(self)
        from .build_intentional_response import validate_native_action_events
        validate_native_action_events(self)
        from .build_source_free import validate_pending_work_records
        validate_pending_work_records(self)
        source_settlement = None
        settled = False
        app_catalog_observed = False
        work_selected = False
        app_catalog = page_controller = page_outcome = page_selection = None
        page_reads = set()
        writer = None
        image_work = None
        for event in self.events:
            if image_work is not None and (
                    type(event) is not t.BuildGeneratedImageCompletionBindingV1
                    or event.opening_event_id != image_work.event_id
                    or event.sequence != image_work.sequence + 1
                    or event.provider_attempt_id != image_work.controller_attempt_id):
                raise ValueError("Local image review closes further acquisition and dispatch")
            if type(event) is t.BuildGeneratedImageCompletionBindingV1 and image_work is None:
                raise ValueError("Local image review requires its acknowledged image decision")
            if type(event) in (BuildAppPageCatalogObservedV1, BuildAppPageSelectionAuthorizedV1,
                    t.RelatedPagesSelection, t.RelatedPageRead) and any(
                    type(prior) is BuildAppCoverageAuthorizedV1 for prior in self.events[:event.sequence]):
                raise ValueError('App coverage freezes its exact saved-page acquisition')
            if writer is not None and not (type(event) in (t.ProviderOutcomeEventV1, t.CompletionBindingEventV1)
                    and event.provider_attempt_id == writer.provider_attempt_id):
                raise ValueError('Pending writer closes all further acquisition and dispatch')
            if isinstance(event, t.ProviderAttemptAuthorizedEventV1):
                if type(event) is NativeBuildWriterAuthorizedV2:
                    from .build_source_free import validate_pending_writer_authorization
                    validate_pending_writer_authorization(self, event)
                    writer = event
                    continue
                elif type(event) is t.ProviderAttemptAuthorizedEventV5 and event.context_phase == 'writer_selection':
                    from .build_source_free import validate_pending_writer_selection_authorization
                    validate_pending_writer_selection_authorization(self, event)
                elif type(event) is NativeRetrievalAuthorizedV1:
                    if (not settled or event.build_context is None
                            or (event.provider, event.model, event.api_mode)
                            != self.policy.provider_roles.controller.identity()):
                        raise ValueError('Pending retrieval requires its settled source and actual Build controller')
                elif type(event) is BuildAppCoverageAuthorizedV1:
                    if settled:
                        raise ValueError('App coverage cannot follow native source preparation')
                    validate_coverage_authorization(self, event)
                elif type(event) is BuildAppPageSelectionAuthorizedV1:
                    if (settled or app_catalog is None or page_selection is not None
                            or event.catalog_event_id != app_catalog.event_id
                            or page_controller is not None and page_outcome != "known_not_sent"
                            or (event.provider, event.model, event.api_mode)
                            != self.policy.provider_roles.controller.identity()):
                        raise ValueError("App page controller requires its unique unresolved captured catalog phase")
                    page_controller, page_outcome = event, None
                elif (settled or work_selected or (event.provider, event.model, event.api_mode)
                        != self.policy.provider_roles.controller.identity()):
                    raise ValueError("Pending controller authorization must precede work selection")
                if (event.included_assertion_ids or event.included_relationship_ids
                        or event.included_evidence_ref_ids or event.included_graph_event_ids
                        or event.included_source_read_event_ids
                        or getattr(event, "included_source_reuse_event_ids", ())):
                    raise ValueError("Pending controller cannot include unacquired source evidence")
            elif type(event) is BuildAppCoverageDecidedV1:
                validate_coverage_decision(self, event)
            elif type(event) is t.BuildRequestedWorkResolutionV1:
                work_selected = True
                if event.requested_work == "place_generated_image":
                    image_work = event
            elif type(event) is t.CompletionBindingEventV1:
                from .build_source_free import validate_pending_completion_binding
                validate_pending_completion_binding(self, event)
            elif type(event) is t.BuildWriterEvidenceSelectionV2:
                from .build_source_free import validate_pending_writer_selection
                validate_pending_writer_selection(self, event)
            elif type(event) is t.BuildPriorBodyEvidenceAdmittedV3:
                from .build_source_free import validate_pending_retained_admission
                validate_pending_retained_admission(self, event)
            elif type(event) is BuildAppPageCatalogObservedV1:
                from .build_source_free import pending_source_work
                if app_catalog_observed or settled:
                    raise ValueError("Pending App catalog may be observed once before native settlement")
                work = pending_source_work(self.model_copy(update={'events': self.events[:event.sequence]}), allow_missing_target=True)
                if (event.work_event_id != work.event_id
                        or event.pending_context_receipt_sha256 != self.context_receipt_sha256):
                    raise ValueError("Pending App catalog differs from its evidence-seeking work")
                app_catalog_observed = True
                app_catalog = event
            elif type(event) is t.ProviderOutcomeEventV1:
                if page_controller is not None and event.provider_attempt_id == page_controller.provider_attempt_id:
                    page_outcome = event.outcome
            elif type(event) is t.RelatedPagesSelection:
                if (page_selection is not None or page_controller is None or page_outcome != "response_received"
                        or event.controller_attempt_id != page_controller.provider_attempt_id
                        or event.controller_envelope_sha256 != page_controller.envelope_sha256
                        or not set(event.document_ids).issubset({page.document_id for page in app_catalog.pages})):
                    raise ValueError("App page selection requires its acknowledged catalog controller and exact choices")
                page_selection = event
            elif type(event) is t.RelatedPageRead:
                offered = {page.document_id: page for page in app_catalog.pages} if app_catalog else {}
                if (page_selection is None or event.selection_event_id != page_selection.event_id
                        or event.page.document_id not in page_selection.document_ids
                        or event.page.document_id in page_reads
                        or event.page.document_id not in offered
                        or any(getattr(event.page, key) != getattr(offered[event.page.document_id], key)
                               for key in PagePointer.model_fields)):
                    raise ValueError("App page read differs from its exact selected saved pointer")
                page_reads.add(event.page.document_id)
            elif type(event) is NativeBuildSourceSettledV1:
                from .build_source_free import pending_source_work
                pending_source_work(self.model_copy(update={'events': self.events[:event.sequence]}), allow_missing_target=True)
                work = [e for e in self.events[:event.sequence]
                        if type(e) is t.BuildRequestedWorkResolutionV1]
                if (settled or len(work) != 1
                        or event.pending_context_receipt_sha256 != self.context_receipt_sha256
                        or event.work_event_id != work[0].event_id):
                    raise ValueError("Source settlement requires its unique evidence-seeking work decision")
                if (isinstance(event.native_query, NativeGraphQueryV4)
                        and event.native_query.question != self.policy.action.intent.message):
                    raise ValueError("Settled query changed the pending author request")
                source_settlement = event
                settled = True
            elif type(event) is BuildSavedStatblockReadV1:
                if source_settlement is None:
                    raise ValueError("Pending statblock acquisition requires settled source authority")
                validate_saved_statblock_read(event, self)
                if event.pdf_support is not None:
                    pin = event.pdf_support.scope
                    authority = source_settlement.source_authority
                    if (pin.managed_world_id, pin.native_world_id, pin.binding_version, pin.revision_id) != (
                        authority.managed_world_id, authority.native_world_id,
                        authority.binding_version, authority.revision_id,
                    ):
                        raise ValueError("Pending statblock passage differs from its settled Graph pin")
                    if any(not item.evidence_ref_id.startswith("ev:") for item in event.pdf_support.support):
                        raise ValueError("Pending statblock acquisition requires stored passage evidence")
            elif type(event) in (NativeRetrievalSelectedV1, NativeRetrievalSelectedV2, NativeReadBatchConcludedV1,
                    t.NativeDirectSourceAuthorizedV1, t.NativeDirectSourceObservedV1,
                    t.NativeBodySearchAuthorizedV1, t.NativeBodySearchObservedV1,
                    t.NativeBodyReadAuthorizedV1, t.NativeBodyReadObservedV1,
                    t.NativePlanStatementReadAuthorizedV1, t.NativePlanStatementReadObservedV1,
                    t.NativePlanAssertionReadAuthorizedV1, t.NativePlanAssertionReadObservedV1):
                if not settled:
                    raise ValueError('Pending native acquisition cannot precede its source settlement')
        if settled:
            from .native_retrieval import validate_decision_phases
            validate_decision_phases(self)
            settlement = next(e for e in self.events if type(e) is NativeBuildSourceSettledV1)
            from .native_plan_statements import validate_selected_record_events
            validate_selected_record_events(settlement.native_query, self)
            from .native_corpus import validate_native_body_events
            validate_native_body_events(self)
        return self


def _validate_build_request_events(execution):
    """Prove the existing Build action sequence independently of its storage root."""
    t.validate_provider_execution(execution)
    from .build_intentional_response import validate_native_action_events
    validate_native_action_events(execution)
    from .build_source_free import validate_pending_work_records
    validate_pending_work_records(execution)
    settled = unavailable = False
    app_catalog_observed = False
    work_selected = False
    intent_selected = False
    app_catalog = page_controller = page_outcome = page_selection = None
    page_reads = set()
    writer = None
    image_work = None
    for event in execution.events:
        if image_work is not None and (
                type(event) is not _image_review_binding(image_work)
                or event.opening_event_id != image_work.event_id
                or event.sequence != image_work.sequence + 1
                or event.provider_attempt_id != image_work.controller_attempt_id):
            raise ValueError("Local image review closes further acquisition and dispatch")
        if type(event) in (t.BuildImageMoveCompletionBindingV1, t.BuildGeneratedImageCompletionBindingV1) and image_work is None:
            raise ValueError("Local image review requires its acknowledged image decision")
        if type(event) in (BuildAppPageCatalogObservedV1, BuildAppPageSelectionAuthorizedV1,
                t.RelatedPagesSelection, t.RelatedPageRead) and any(
                type(prior) is BuildAppCoverageAuthorizedV1 for prior in execution.events[:event.sequence]):
            raise ValueError('App coverage freezes its exact saved-page acquisition')
        if writer is not None and not (type(event) in (t.ProviderOutcomeEventV1, t.CompletionBindingEventV1)
                and event.provider_attempt_id == writer.provider_attempt_id):
            raise ValueError('Pending writer closes all further acquisition and dispatch')
        if unavailable and not (type(event) is NativeBuildWriterAuthorizedV2 or writer is not None):
            raise ValueError("Unavailable source closes further acquisition")
        if isinstance(event, t.ProviderAttemptAuthorizedEventV1):
            if type(event) is NativeBuildWriterAuthorizedV2:
                from .build_source_free import validate_pending_writer_authorization
                validate_pending_writer_authorization(execution, event)
                writer = event
                continue
            elif type(event) is t.ProviderAttemptAuthorizedEventV5 and event.context_phase == 'writer_selection':
                from .build_source_free import validate_pending_writer_selection_authorization
                validate_pending_writer_selection_authorization(execution, event)
            elif type(event) is NativeRetrievalAuthorizedV1:
                if (not settled or event.build_context is None
                        or (event.provider, event.model, event.api_mode)
                        != execution.policy.provider_roles.controller.identity()):
                    raise ValueError('Pending retrieval requires its settled source and actual Build controller')
            elif type(event) is BuildSourceScopeAuthorizedV1:
                if settled:
                    raise ValueError("Build source scope cannot follow source preparation")
            elif type(event) is BuildAppCoverageAuthorizedV1:
                if settled:
                    raise ValueError('App coverage cannot follow native source preparation')
                validate_coverage_authorization(execution, event)
            elif type(event) is BuildAppPageSelectionAuthorizedV1:
                if (settled or app_catalog is None or page_selection is not None
                        or event.catalog_event_id != app_catalog.event_id
                        or page_controller is not None and page_outcome != "known_not_sent"
                        or (event.provider, event.model, event.api_mode)
                        != execution.policy.provider_roles.controller.identity()):
                    raise ValueError("App page controller requires its unique unresolved captured catalog phase")
                page_controller, page_outcome = event, None
            elif (settled or work_selected or intent_selected or event.context_phase == "source_scope"
                    or (event.provider, event.model, event.api_mode)
                    != execution.policy.provider_roles.controller.identity()):
                raise ValueError("Pending controller authorization must precede work selection")
            if (event.included_assertion_ids or event.included_relationship_ids
                    or event.included_evidence_ref_ids or event.included_graph_event_ids
                    or event.included_source_read_event_ids
                    or getattr(event, "included_source_reuse_event_ids", ())):
                raise ValueError("Pending controller cannot include unacquired source evidence")
        elif type(event) is BuildAppCoverageDecidedV1:
            validate_coverage_decision(execution, event)
        elif type(event) is t.BuildOpeningIntentSelectedV1:
            intent_selected = True
        elif type(event) is t.BuildRequestedWorkResolutionV1:
            work_selected = True
            if event.typed_image_move in {"move_existing", "unresolved"} or event.requested_work == "place_generated_image":
                image_work = event
        elif type(event) is t.CompletionBindingEventV1:
            from .build_source_free import validate_pending_completion_binding
            validate_pending_completion_binding(execution, event)
        elif type(event) is t.BuildWriterEvidenceSelectionV2:
            from .build_source_free import validate_pending_writer_selection
            validate_pending_writer_selection(execution, event)
        elif type(event) is t.BuildPriorBodyEvidenceAdmittedV3:
            from .build_source_free import validate_pending_retained_admission
            validate_pending_retained_admission(execution, event)
        elif type(event) is BuildAppPageCatalogObservedV1:
            from .build_source_free import pending_source_work
            if app_catalog_observed or settled:
                raise ValueError("Pending App catalog may be observed once before native settlement")
            work = pending_source_work(execution.model_copy(update={'events': execution.events[:event.sequence]}), allow_missing_target=True)
            if (event.work_event_id != work.event_id
                    or event.pending_context_receipt_sha256 != execution.context_receipt_sha256):
                raise ValueError("Pending App catalog differs from its evidence-seeking work")
            if event.shared_ballot is True and (
                    work.requested_work != 'discuss' or work.resolution.get('source_scope') != 'source_lookup'
                    or work.resolution.get('barrier') is not None):
                raise ValueError('Shared Build page offers require admitted source-required discussion')
            app_catalog_observed = True
            app_catalog = event
        elif type(event) is t.ProviderOutcomeEventV1:
            if page_controller is not None and event.provider_attempt_id == page_controller.provider_attempt_id:
                page_outcome = event.outcome
        elif type(event) is t.RelatedPagesSelection:
            if (app_catalog is None or app_catalog.shared_ballot is True or page_selection is not None
                    or page_controller is None or page_outcome != "response_received"
                    or event.controller_attempt_id != page_controller.provider_attempt_id
                    or event.controller_envelope_sha256 != page_controller.envelope_sha256
                    or not set(event.document_ids).issubset({page.document_id for page in app_catalog.pages})):
                raise ValueError("App page selection requires its acknowledged catalog controller and exact choices")
            page_selection = event
        elif type(event) is t.RelatedPageRead:
            if app_catalog is not None and app_catalog.shared_ballot is True:
                from .build_source_free import shared_build_page_selection

                pointer, selection = shared_build_page_selection(execution.events[:event.sequence], event.page.document_id)
                if (not settled or selection.event_id != event.selection_event_id
                        or event.page.document_id in page_reads
                        or event.page.model_dump(exclude={'content_sha256'}) != pointer.model_dump()):
                    raise ValueError('Shared Build page read differs from its exact selected saved pointer')
                page_reads.add(event.page.document_id)
                continue
            offered = {page.document_id: page for page in app_catalog.pages} if app_catalog else {}
            if (page_selection is None or event.selection_event_id != page_selection.event_id
                    or event.page.document_id not in page_selection.document_ids
                    or event.page.document_id in page_reads
                    or event.page.document_id not in offered
                    or any(getattr(event.page, key) != getattr(offered[event.page.document_id], key)
                           for key in PagePointer.model_fields)):
                raise ValueError("App page read differs from its exact selected saved pointer")
            page_reads.add(event.page.document_id)
        elif type(event) is NativeBuildSourceUnavailableV1:
            from .build_source_free import pending_source_work

            work = pending_source_work(execution.model_copy(update={'events': execution.events[:event.sequence]}),
                                       allow_missing_target=True)
            if (settled or event.pending_context_receipt_sha256 != execution.context_receipt_sha256
                    or event.work_event_id != work.event_id):
                raise ValueError("Unavailable source requires its exact unsettled source work")
            unavailable = True
        elif type(event) is NativeBuildSourceSettledV1:
            from .build_source_free import pending_source_work
            pending_source_work(execution.model_copy(update={'events': execution.events[:event.sequence]}), allow_missing_target=True)
            work = [e for e in execution.events[:event.sequence]
                    if type(e) is t.BuildRequestedWorkResolutionV1]
            if (settled or len(work) != 1
                    or event.pending_context_receipt_sha256 != execution.context_receipt_sha256
                    or event.work_event_id != work[0].event_id
                    or (work[0].resolution.get("barrier") is not None
                        and not (work[0].resolution.get("barrier") == "current_page_target_absent"
                                 and work[0].resolution.get("source_scope") == "source_lookup"
                                 and work[0].requested_work == "write_current_page"
                                 and work[0].operation == "answer_from_sources"))
                    or work[0].resolution.get("source_scope") not in {"source_lookup", "uncertain"}
                    or work[0].requested_work in {"review_blank_lore_page", "clarify_request", "clarify_creation"}):
                raise ValueError("Source settlement requires its unique evidence-seeking work decision")
            if (isinstance(event.native_query, NativeGraphQueryV4)
                    and event.native_query.question != execution.policy.action.intent.message):
                raise ValueError("Settled query changed the pending author request")
            settled = True
        elif type(event) is BuildSavedStatblockReadV1:
            if not settled:
                raise ValueError("Pending statblock acquisition requires settled source authority")
            validate_saved_statblock_read(event, execution)
            if event.pdf_support is not None:
                pin = event.pdf_support.scope
                authority = next(row.source_authority for row in execution.events[:event.sequence]
                    if type(row) is NativeBuildSourceSettledV1)
                if (pin.managed_world_id, pin.native_world_id, pin.binding_version, pin.revision_id) != (
                    authority.managed_world_id, authority.native_world_id, authority.binding_version, authority.revision_id,
                ):
                    raise ValueError("Pending statblock passage differs from its settled Graph pin")
                if any(not item.evidence_ref_id.startswith("ev:") for item in event.pdf_support.support):
                    raise ValueError("Pending statblock acquisition requires stored passage evidence")
        elif type(event) in (NativeRetrievalSelectedV1, NativeRetrievalSelectedV2, NativeReadBatchConcludedV1,
                t.NativeDirectSourceAuthorizedV1, t.NativeDirectSourceObservedV1,
                t.NativeBodySearchAuthorizedV1, t.NativePlanRequestSearchAuthorizedV1, t.NativeBodySearchObservedV1,
                t.NativeBodyReadAuthorizedV1, t.NativeBodyReadObservedV1,
                t.NativePlanStatementReadAuthorizedV1, t.NativePlanStatementReadObservedV1,
                t.NativePlanAssertionReadAuthorizedV1, t.NativePlanAssertionReadObservedV1,
                NativePlanAssertionReadObservedV2):
            if not settled:
                raise ValueError('Pending native acquisition cannot precede its source settlement')
    if settled:
        from .native_retrieval import validate_decision_phases
        validate_decision_phases(execution)
        settlement = next(e for e in execution.events if type(e) is NativeBuildSourceSettledV1)
        from .native_plan_statements import validate_selected_record_events
        validate_selected_record_events(settlement.native_query, execution)
        from .native_corpus import validate_native_body_events
        validate_native_body_events(execution)
    return execution


class SurfaceNativeExecutionV1(Strict):
    schema_: Literal["dmb_surface_native_execution_v1"] = Field(default="dmb_surface_native_execution_v1", alias="schema")
    context_receipt_sha256: Digest
    execution_policy_sha256: Digest
    policy: SurfaceNativeExecutionPolicyV1
    events: list[SurfaceNativeEvent] = Field(max_length=NATIVE_EXECUTION_EVENT_LIMIT)

    @model_validator(mode="after")
    def actual_records(self):
        # Recheck mutable owner models before trusting their frozen commitment.
        SurfaceNativeExecutionPolicyV1.model_validate(self.policy.model_dump(mode="python", by_alias=True))
        expected = t.canonical_sha256(dict(schema=self.schema_,
            context_receipt_sha256=self.context_receipt_sha256,
            policy=self.policy.model_dump(mode="json", by_alias=True)))
        if self.execution_policy_sha256 != expected:
            raise ValueError("Native execution policy differs from its frozen commitment")
        if self.policy.build_request_opening:
            if any(type(event) not in (
                    t.BuildDraftContextCapturedV1, t.ProviderAttemptAuthorizedEventV5, t.ProviderOutcomeEventV1,
                    t.BuildOpeningIntentSelectedV1, BuildSourceScopeAuthorizedV1, t.BuildRequestedWorkResolutionV1,
                    NativeBuildSourceSettledV1, NativeBuildSourceUnavailableV1, BuildSavedStatblockReadV1,
                    NativeRetrievalAuthorizedV1, NativeRetrievalSelectedV1,
                    NativeRetrievalSelectedV2, NativeReadBatchConcludedV1,
                    t.NativeDirectSourceAuthorizedV1, t.NativeDirectSourceObservedV1,
                    t.NativeBodySearchAuthorizedV1, t.NativePlanRequestSearchAuthorizedV1, t.NativeBodySearchObservedV1,
                    t.NativeBodyReadAuthorizedV1, t.NativeBodyReadObservedV1,
                    t.NativePlanStatementReadAuthorizedV1, t.NativePlanStatementReadObservedV1,
                    t.NativePlanAssertionReadAuthorizedV1, t.NativePlanAssertionReadObservedV1,
                    NativePlanAssertionReadObservedV2,
                    BuildAppPageCatalogObservedV1, BuildAppPageSelectionAuthorizedV1,
                    BuildAppCoverageAuthorizedV1, BuildAppCoverageDecidedV1,
                    t.RelatedPagesSelection, t.RelatedPageRead, t.BuildPriorBodyEvidenceAdmittedV3,
                    t.BuildWriterEvidenceSelectionV2, NativeBuildWriterAuthorizedV2, t.CompletionBindingEventV1,
                    t.BuildGeneratedImageCompletionBindingV1, t.BuildImageMoveCompletionBindingV1,
            ) or (type(event) is t.ProviderAttemptAuthorizedEventV5
                  and event.context_phase not in {"select", "writer_selection"})
                for event in self.events):
                raise ValueError("Shared Build reader rejects an event outside its request lifecycle")
            _validate_build_request_events(self)
            work = next((event for event in self.events if type(event) is t.BuildRequestedWorkResolutionV1), None)
            if work is not None:
                from .build_intentional_response import split_build_clarification

                scope = [event for event in self.events[:work.sequence] if type(event) is BuildSourceScopeAuthorizedV1]
                if split_build_clarification(self) != work and (
                        len(scope) != 1 or scope[0].provider_attempt_id != work.controller_attempt_id):
                    raise ValueError("Shared Build work requires its acknowledged separate source scope")
            return self
        if any(type(event) in (
                NativeBuildSourceSettledV1, NativeBuildSourceUnavailableV1, BuildAppPageCatalogObservedV1, BuildAppPageSelectionAuthorizedV1,
                BuildAppCoverageAuthorizedV1, BuildAppCoverageDecidedV1,
        ) for event in self.events):
            raise ValueError("Build acquisition event requires its request-owned opening")
        t.validate_provider_execution(self)
        roles = self.policy.provider_roles
        action = self.policy.action
        contextual_selection = None
        if type(action) is NativePlanActionV3:
            contextual_selection = (NativePlanOpeningSelectedV3
                if type(action.placement_catalog) is ComposedPlanPlacementCatalogV1
                else NativePlanOpeningSelectedV2)
        for event in self.events:
            if isinstance(event, t.PlanRequestedWorkSelectedV1):
                if (contextual_selection is not None and type(event) is not contextual_selection
                    or contextual_selection is None and type(event) in (NativePlanOpeningSelectedV2, NativePlanOpeningSelectedV3)):
                    raise ValueError('Plan work selection differs from its action contract version')
            if type(event) in (NativePlanOpeningSelectedV2, NativePlanOpeningSelectedV3) and event.author_scope_binding is not None:
                binding = event.author_scope_binding
                if binding != bind_opening_author_scope(
                        self.model_copy(update={'events': self.events[:event.sequence]}),
                        binding.observation_event_id, binding.observation):
                    raise ValueError('Selected page edit intent differs from its actual author observations')
                expected_title = action.document_title
                if type(event) is NativePlanOpeningSelectedV3:
                    expected_title = expected_title or ''
                    if event.author_operation != getattr(action.intent, "plan_requested_operation", None):
                        raise ValueError('Composed opening changed the submitted author operation')
                if event.scope_document_title != expected_title:
                    raise ValueError('Bound opening selection title differs from the frozen Content title')
            if isinstance(event,t.ProviderOutcomeEventV1) and event.outcome=='response_received':
                producer=next(e for e in self.events[:event.sequence]
                    if isinstance(e,t.ProviderAttemptAuthorizedEventV1) and e.provider_attempt_id==event.provider_attempt_id)
                if type(producer) in NATIVE_WRITER_TYPES and (not event.request_id or not event.response_sha256):
                    raise ValueError('Shared native writer response requires its exact selected output acknowledgement')
            if isinstance(event, _BUILD_WORK_EVENTS) and not isinstance(self.policy.action, NativeBuildActionV1):
                raise ValueError("Build work event cannot acquire another action family")
            if type(event) in (t.BuildGraphReferenceCompletionBindingV1, t.BuildImageMoveCompletionBindingV1,
                               t.BuildGeneratedImageCompletionBindingV1
                              ) and not isinstance(action, NativeBuildActionV1):
                raise ValueError("Build placement completion requires its native Build action")
            if isinstance(event, t.BuildPriorBodyEvidenceAdmittedV1):
                prefix = self.events[:event.sequence]
                work = prior_conversation_work(prefix, allow_discussion=isinstance(event, t.BuildPriorBodyEvidenceAdmittedV3))
                references = [support.reference for support in event.supports]
                if isinstance(event, t.BuildPriorBodyEvidenceAdmittedV2) and event.world_id != action.intent.world_id:
                    raise ValueError("Retained conversation differs from its Build World")
                if (work is None or work.event_id != event.work_event_id
                        or len(set((r.turn_id, r.citation_index) for r in references)) != len(references)
                        or any(isinstance(prior, t.BuildPriorBodyEvidenceAdmittedV1)
                               or type(prior) in NATIVE_WRITER_TYPES for prior in prefix)):
                    raise ValueError("Prior body evidence requires the unique producing Build work decision")
            if isinstance(event, BuildSavedStatblockReadV1):
                validate_saved_statblock_read(event, self)
            if type(event) is PlanPageCatalogObservedV1:
                prefix = self.events[:event.sequence]
                from .native_plan_graph_need import NativePlanGraphQueryClosedV1
                from .native_plan_opening import NativePlanAuthorScopeObservedV1

                source_needed = any(type(row) is NativePlanAuthorScopeObservedV1
                                    and row.scope_observation.source_use == "source_needed" for row in prefix)
                saved_page_intents = [row for row in prefix if type(row) is NativePlanAuthorScopeObservedV1
                                      and row.scope_observation.source_use == "saved_page_only"
                                      and row.scope_observation.requested_work != "clarify"]
                settlements = [row for row in prefix if type(row) is NativePlanGraphQuerySettledV1
                               or (source_needed and type(row) is NativePlanGraphQueryClosedV1)]
                authority = [*saved_page_intents, *settlements]
                if (type(action) not in (NativePlanActionV2, NativePlanActionV3)
                        or action.related_page_catalog is not None
                        or len(authority) != 1 or authority[0].event_id != event.source_decision_event_id
                        or any(type(row) is PlanPageCatalogObservedV1 for row in prefix)
                        or len({page.document_id for page in event.pages}) != len(event.pages)
                        or any(page.world_id != action.intent.world_id
                               or str(page.document_id) == str(action.intent.primary_work.object_id)
                               for page in event.pages)):
                    raise ValueError("Plan page catalog differs from the settled source-seeking work")
            if isinstance(event, t.RelatedPageRead) and type(self.policy.action) not in (NativeBuildActionV1, NativePlanActionV2, NativePlanActionV3):
                raise ValueError("Saved-page read lacks its actual surface capability")
            if isinstance(event, _PLAN_WORK_EVENTS) and not isinstance(self.policy.action, NativePlanActionV1):
                raise ValueError("Plan work event cannot acquire another action family")
            if isinstance(event, t.ProviderAttemptAuthorizedEventV1):
                identity = event.provider, event.model, event.api_mode
                if type(event) in NATIVE_WRITER_TYPES:
                    if type(event) is NativeBuildWriterAuthorizedV2 and not isinstance(self.policy.action, NativeBuildActionV1):
                        raise ValueError('Build work authorization cannot authorize another surface')
                    writer_role = roles.writer
                    if identity != writer_role.identity():
                        raise ValueError("Shared native inclusion belongs only to its exact writer role")
                    reads = native_read_event_ids(self.events[:event.sequence])
                    if event.native_read_event_ids != reads:
                        raise ValueError("Native writer changed its exact settled read inclusion set")
                if type(event) is NativeRetrievalAuthorizedV1:
                    if not isinstance(roles,t.GraphControllerWriterRolesV1) or identity!=roles.controller.identity():
                        raise ValueError("Native retrieval belongs only to its actual controller role")
                    if (isinstance(self.policy.action,NativeBuildActionV1)) != (event.build_context is not None):
                        raise ValueError("Native dispatch context differs from its concrete surface")
                if isinstance(roles, t.GraphControllerWriterRolesV1):
                    if identity == roles.writer.identity() and type(event) not in NATIVE_WRITER_TYPES:
                        raise ValueError("Native writer requires its exact shared selected-read inclusion codec")
                    if (isinstance(self.policy.action, (NativePlanActionV1,NativePlayActionV1))
                            and identity == roles.controller.identity()
                            and not isinstance(event, t.PlanJevProviderAuthorizedV1)):
                        raise ValueError("Native decision controller requires its actual producing codec")
                if (event.included_assertion_ids or event.included_relationship_ids
                        or event.included_evidence_ref_ids or event.included_graph_event_ids
                        or event.included_source_read_event_ids
                        or getattr(event, "included_source_reuse_event_ids", ())):
                    raise ValueError("Native provider cannot acquire absent classic Graph evidence")
        from .authored_graph_references import validate_native_execution
        validate_native_execution(self)
        if isinstance(self.policy.action,NativeBuildActionV1):
            from .build_intentional_response import validate_native_action_events
            validate_native_action_events(self)
            from .plan_objective import validate_events as validate_plan_output_events
            validate_plan_output_events(self)
            from .build_draft_context import validate_execution_records
            from .build_primary_context import validate_reads, validate_selection_origin
            validate_execution_records(self)
            validate_reads(self,max_chars=self.policy.action.saved_source_char_count)
            from .build_related_pages import validate_events as validate_related_events
            validate_related_events(self)
            for event in self.events:
                if isinstance(event,t.BuildWriterEvidenceSelectionV1):
                    validate_selection_origin(self,event)
                    if event.source_event_ids:
                        raise ValueError('Native World evidence cannot acquire a second classic source inclusion set')
        elif type(self.policy.action) in (NativePlanActionV2, NativePlanActionV3):
            from .build_related_pages import validate_events as validate_related_events
            validate_related_events(self)
        if isinstance(roles, t.GraphControllerWriterRolesV1):
            reviewed = [event for event in self.events if isinstance(event, t.BuildReviewedActionSelectionV1)]
            if reviewed:
                if (not isinstance(self.policy.action, NativeBuildActionV1) or len(reviewed) != 1
                        or reviewed[0].intent != self.policy.action.intent):
                    raise ValueError("Reviewed action differs from the actual native action commitment")
                # The submission/selection/reservation owners must additionally
                # validate this stored reviewed step before granting any write.
            t.validate_controller_writer_execution(self, reviewed_action=reviewed[0] if reviewed else None)
            from .native_retrieval import validate_decision_phases
            validate_decision_phases(self)
            from .native_corpus import validate_native_body_events
            validate_native_body_events(self)
        elif any(isinstance(event, t.NATIVE_BODY_EVENTS) for event in self.events):
            raise ValueError("Single-provider native body acquisition awaits its actual SDK selection proof")
        # This is retained acquisition history, not a provider request. Its event
        # bound and owner checks apply here; actual SDK envelope budgets apply at
        # dispatch. APP's shared native JSONB contract has no aggregate byte cap.
        return self


def uses_build_passage_admission(execution):
    """Apply the prospective policy once the native corpus route owns the turn."""
    return (type(execution) is SurfaceNativeExecutionV1
            and execution.policy.build_request_opening is True
            and any(type(event) is NativeBuildSourceSettledV1 and event.build_passage_admission is True
                    for event in execution.events))


def uses_bounded_corpus_admission(execution):
    action = getattr(getattr(execution, "policy", None), "action", None)
    if type(action) is NativePlayActionV1:
        return action.bounded_passage_admission is True
    return uses_build_passage_admission(execution)


def uses_build_source_observation(execution):
    """Both Build execution codecs settle source authority after opening."""
    return (type(execution) is BuildPendingExecutionV1
            or (type(execution) is SurfaceNativeExecutionV1 and execution.policy.build_request_opening is True))


def validate_context_binding(context, execution) -> SurfaceNativeExecutionV1:
    """Validate both mutable components and return the reconstructed execution."""
    _, validated = _revalidate_context_binding(context, execution)
    return validated


def _revalidate_context_binding(context, execution):
    """Return the freshly decoded pair after checking its context binding."""
    if type(context) is not SurfaceNativeContextReceiptV1 or type(execution) is not SurfaceNativeExecutionV1:
        raise ValueError("Native execution requires its concrete shared context")
    context = SurfaceNativeContextReceiptV1.model_validate(context.model_dump(mode="python", by_alias=True))
    execution = SurfaceNativeExecutionV1.model_validate(execution.model_dump(mode="python", by_alias=True))
    return context, _join_context_binding(context, execution)


def _validate_owned_context_binding(context, execution, *, validated_settlement_prefix=0):
    """Run the complete predicate owners on APP's exclusively owned prefix.

    This pure function grants no IO authority. A session caller must prove
    current storage equality and strictly decode any new events. Retained
    completion checking uses an exact slice of its already validated parent.
    Both callers preserve nonescaping ownership of the typed components.
    Initial admission, recovery and the actual writer frontier use the full codec.
    """
    if type(context) is not SurfaceNativeContextReceiptV1 or type(execution) is not SurfaceNativeExecutionV1:
        raise ValueError('Owned native binding requires its concrete complete components')
    if len(execution.events) > NATIVE_EXECUTION_EVENT_LIMIT:
        raise ValueError('Native execution exceeds its event bound')
    execution.actual_records()
    return _join_context_binding(context, execution,
        validated_settlement_prefix=validated_settlement_prefix)


def _validate_provider_accounting(assembled, execution, verified_prefix_count):
    for index, event in enumerate(execution.events[verified_prefix_count:], start=verified_prefix_count):
        if isinstance(event, t.ProviderAttemptAuthorizedEventV1):
            t.validate_provider_envelope_accounting(assembled,
                execution.model_copy(update={'events': execution.events[:index]}), event)


def _join_context_binding(context, execution, *, validated_settlement_prefix=0):
    """Join components freshly validated by the calling construction owner."""
    action, work = execution.policy.action, context.work_context
    if (action.surface_id != work.surface_id or action.intent.world_id != work_world_id(work)
            or execution.context_receipt_sha256 != context.context_receipt_sha256
            or execution.policy.source_authority_sha256 != t.canonical_sha256(context.source_authority)
            or execution.policy.native_query_sha256 != t.canonical_sha256(context.native_query)):
        raise ValueError("Native action, work and authority commitments differ")
    from .native_context import NativeBuildRequestQueryV1

    if bool(execution.policy.build_request_opening) != (type(context.native_query) is NativeBuildRequestQueryV1):
        raise ValueError("Shared Build opening policy differs from its receipt")
    if isinstance(work, BuildWorkContextV1):
        from .build_world_context import validate_work_intent
        validate_work_intent(work.source_basis, action.intent)
        if type(context.native_query) is NativeBuildRequestQueryV1:
            if context.native_query.question != action.intent.message:
                raise ValueError("Shared Build request reader requires its unchanged opening")
            from .build_source_free import _join_build_source_observation

            _join_build_source_observation(context, execution, context.source_authority,
                context.native_query.conversation_observation,
                validated_settlement_prefix=validated_settlement_prefix)
            return execution
        for event in execution.events:
            if isinstance(event, BuildSavedStatblockReadV1) and event.pdf_support is not None:
                from .authored_graph_references import native_references, object_selections
                from .native_corpus import NativeCorpusAuthorityV1

                pin = event.pdf_support.scope
                identity = (pin.managed_world_id, pin.native_world_id, pin.binding_version, pin.revision_id)
                authority = context.source_authority
                source_matches = isinstance(authority, NativeCorpusAuthorityV1) and identity == (
                    authority.managed_world_id, authority.native_world_id,
                    authority.binding_version, authority.revision_id,
                )
                if not source_matches and not any(
                    identity == (ref.managed_world_id, ref.native_world_id, ref.binding_version, ref.graph_revision)
                    for ref in object_selections(native_references(execution))
                ):
                    raise ValueError("Saved statblock PDF support differs from its admitted Graph pin")
            if isinstance(event,t.BuildDraftContextCapturedV1) and event.record.snapshot.saved_basis() != work.source_basis.model_dump(mode='json',by_alias=True):
                raise ValueError('Working draft differs from its frozen Build source basis')
            if isinstance(event,(t.BuildSectionReadAuthorizationV1,t.ValidatedBuildSectionReadV1)) and event.source_basis != work.source_basis:
                raise ValueError('Saved section differs from its frozen Build source authority')

    elif isinstance(work, PlanWorkContextV1):
        from .plan_source_context import validate_work_intent
        validate_work_intent(work, action.intent)
    elif isinstance(work, PlayWorkContextV1):
        from .play_graph_context import validate_work_intent
        validate_work_intent(work.play_basis, action.intent)
    assembled = context.assembled_input
    if (type(action) in (NativePlanActionV2, NativePlanActionV3)
            and action.source_discovery_mode is not None
            and type(assembled) is not NativePlanRequestAdmissionV1):
        raise ValueError('Controller-selected discovery requires current Plan request admission')
    if type(action) is NativePlanActionV3 and type(assembled) is not NativePlanRequestAdmissionV1:
        raise ValueError('Contextual Plan requires current request-owned admission')
    if (not isinstance(assembled, NativePlanRequestAdmissionV1)
            and any(isinstance(e, t.NativePlanRequestSearchAuthorizedV1)
                    and e.source_settlement_event_id is None for e in execution.events)):
        raise ValueError('Request-owned discovery requires its explicit Plan request-admission codec')
    if isinstance(assembled, NativeReviewedActionInputV1):
        from .reviewed_action import admission_manifest, digest
        if (not isinstance(action, NativeBuildActionV1) or action.intent.reviewed_step is None
                or assembled.submitted_intent_sha256 != t.canonical_sha256(action.intent)
                or assembled.assembled_input_sha256 != digest(admission_manifest(action.intent))):
            raise ValueError("Native reviewed admission differs from the actual author intent")
    elif isinstance(assembled, NativePlanRequestAdmissionV1):
        from .native_plan_opening import validate_request_admission
        validate_request_admission(context, execution)
        for index, event in enumerate(execution.events):
            if isinstance(event, t.ProviderAttemptAuthorizedEventV1):
                t.validate_provider_envelope_accounting(assembled,
                    execution.model_copy(update={'events': execution.events[:index]}), event)
    elif isinstance(assembled, NativeProviderInputV1):
        if isinstance(action, NativeBuildActionV1) and action.intent.reviewed_step is not None:
            raise ValueError("Native reviewed action requires its model-free admission")
        for index, event in enumerate(execution.events):
            if isinstance(event, t.ProviderAttemptAuthorizedEventV1):
                t.validate_provider_envelope_accounting(assembled,
                    execution.model_copy(update={"events": execution.events[:index]}), event)
    from .native_corpus import conversation_route_can_admit
    if (any(isinstance(event, t.BuildPriorBodyEvidenceAdmittedV1) for event in execution.events)
            and not conversation_route_can_admit(context, execution)):
        raise ValueError("Conversation body evidence requires a Graph query that was never settled")
    query = effective_native_query(context, execution)
    if isinstance(query, t.NativePlanQueryV2):
        request = action.intent.graph_request
        if query.question != action.intent.message or query.authority.scope_mode != "world":
            raise ValueError("Native query differs from the unchanged submitted World question")
        if request.revision_pin is not None and request.revision_pin != query.authority.revision_id:
            raise ValueError("Native query cannot replace an explicitly requested revision")
    from .native_plan_statements import validate_selected_record_events
    validate_selected_record_events(query, execution)
    from .authored_graph_references import validate_native_context
    if type(context.native_query) is NativePlanGraphQueryPendingV1:
        grants = [event for event in execution.events if type(event) is BuildAuthoredReferenceAuthorizedV2]
        if grants and (query is None or type(query) is NativePlanGraphQueryPendingV1
                or not hasattr(query, 'sha256') or any(event.query_sha256 != query.sha256 for event in grants)):
            raise ValueError('Pending Plan authored Graph grants require the exact settled query digest')
    if type(query) is not NativePlanGraphQueryPendingV1:
        validate_native_context(query, execution)
    from .native_batch_completion import selected_read_closure
    for event in execution.events:
        if type(event) is NativeReadBatchConcludedV1:
            expected = selected_read_closure(context, execution, event.selection_event_id,
                before_sequence=event.sequence, exhausted_continuation=event.exhausted_continuation)
            if expected is None or event.read_event_ids != expected:
                raise ValueError('Read-batch conclusion differs from its actual selected successful closure')
    return execution


def validate_submission(submission):
    """Join new native admission to the actual request, before any APP mutation."""
    receipt, execution = submission.graph_context_receipt, submission.graph_context_execution
    from .native_context import NativeBuildRequestQueryV1

    validate_context_binding(receipt, execution)
    from .native_context import validate_work_context
    validate_work_context(receipt, submission.provenance,
        play_context_receipt=submission.play_context_receipt)
    intent = execution.policy.action.intent
    if (submission.submitted_intent_v1 is not None
            or submission.submitted_intent_v2 != intent or execution.events
            or intent.world_id != submission.world_id or intent.message != submission.user_text
            or intent.surface_instance_id != submission.provenance.surface_instance_id):
        raise ValueError("Shared native admission requires its exact request and empty execution")
    if (type(receipt.native_query) is NativeBuildRequestQueryV1
            and receipt.native_query.conversation_observation.conversation_id != submission.conversation_id):
        raise ValueError("Shared Build admission belongs to a different conversation")
    binding = getattr(intent, 'reviewed_step', None)
    if binding is not None and binding.reference.conversation_id != submission.conversation_id:
        raise ValueError("Reviewed native action belongs to a different conversation")
    capture = getattr(execution.policy.action, 'authoring_capture', None)
    if capture is not None and capture.conversation_id != submission.conversation_id:
        raise ValueError("Native Plan capture belongs to a different conversation")


def validate_turn_fields(receipt, execution, provenance, intent_fingerprint, completion, assistant_text):
    """Read structural commitments without treating them as producer acceptance."""
    receipt, execution = _revalidate_context_binding(receipt, execution)
    if (t.canonical_sha256(provenance) != receipt.provenance_sha256
            or t.submitted_turn_intent_fingerprint_v2(execution.policy.action.intent) != intent_fingerprint):
        raise ValueError("Stored shared native request or provenance differs from admission")
    _join_turn_fields(receipt, execution, completion, assistant_text)


def _join_turn_fields(receipt, execution, completion, assistant_text):
    """Complete the structural join after the caller has checked the context binding."""
    if uses_build_source_observation(execution):
        from .build_source_free import _join_build_turn_completion

        return _join_build_turn_completion(receipt, execution, completion, assistant_text)
    bindings=[event for event in execution.events if isinstance(event,t.CompletionBindingEventV1)]
    clarifications = [event for event in execution.events if type(event) is NativePlanGraphClarificationEventV1]
    if completion is None:
        if assistant_text is not None or bindings or clarifications:
            raise ValueError('Shared native text requires its typed completion and binding')
        return
    if type(completion) is NativePlanGraphClarificationCompletionV1:
        completion = NativePlanGraphClarificationCompletionV1.model_validate(
            completion.model_dump(mode='python', by_alias=True))
        if (bindings or len(clarifications) != 1
                or completion.context_receipt_sha256 != receipt.context_receipt_sha256
                or completion.observation_event_id != clarifications[0].observation_event_id
                or clarifications[0].completion_sha256 != t.canonical_sha256(completion)
                or assistant_text != completion.answer_segments[0].text):
            raise ValueError('Plan Graph clarification differs from its exact terminal binding')
        return
    if clarifications:
        raise ValueError('Plan Graph clarification cannot bind another completion')
    if (len(bindings)!=1 or assistant_text!='\n'.join(s.text for s in completion.answer_segments)):
        raise ValueError('Shared native completion requires exact retained text and binding')
    from .native_completion import _join_retained_completion

    binding = bindings[0]
    _join_retained_completion(completion, receipt, execution, binding.provider_attempt_id, binding.claim_graph_event_ids)


def _join_turn_lifecycle(turn):
    if ((turn.status=='completed' and (turn.completion is None or turn.completed_at is None))
            or (turn.status!='completed' and turn.completion is not None)
            or (turn.status in {'accepted','running'} and turn.completed_at is not None)):
        raise ValueError('Stored shared native lifecycle differs from admission')


def validate_request_identity(receipt, execution, envelope):
    """One request/work join for ordinary and unclaimed completed read owners."""
    if type(receipt) is not SurfaceNativeContextReceiptV1 or type(execution) is not SurfaceNativeExecutionV1:
        raise ValueError('Stored shared native Turn requires its concrete context and execution')
    from .native_context import validate_work_context
    validate_work_context(receipt,envelope.provenance,play_context_receipt=envelope.play_context_receipt)
    _join_request_identity(receipt, execution, envelope)


def _join_request_identity(receipt, execution, envelope):
    action=execution.policy.action
    intent=action.intent
    if (envelope.submitted_intent_fingerprint_v1 is not None
            or t.submitted_turn_intent_fingerprint_v2(intent)!=envelope.submitted_intent_fingerprint_v2
            or envelope.world_id!=intent.world_id or envelope.user_text!=intent.message
            or envelope.provenance.surface_instance_id!=intent.surface_instance_id):
        raise ValueError('Stored shared native request differs from admission')
    from .native_context import NativeBuildRequestQueryV1

    if type(receipt.native_query) is NativeBuildRequestQueryV1:
        from .build_source_free import _join_build_request_identity

        _join_build_request_identity(receipt, execution, envelope, receipt.native_query.conversation_observation)
    from .authored_graph_references import validate_native_capture_identity
    validate_native_capture_identity(execution, turn_id=envelope.turn_id,
        conversation_id=envelope.conversation_id, attempt=envelope.attempt,
        fingerprint=envelope.submitted_intent_fingerprint_v2,
        allow_prior_attempt=type(receipt.native_query) is NativeBuildSelectedSourceQueryPendingV1)
    binding=getattr(intent,'reviewed_step',None)
    if binding is not None and binding.reference.conversation_id!=envelope.conversation_id:
        raise ValueError('Reviewed native action belongs to a different conversation')
    capture=getattr(action,'authoring_capture',None)
    if capture is not None and capture.conversation_id!=envelope.conversation_id:
        raise ValueError('Native Plan capture belongs to a different conversation')
