"""Saved-page coverage events and read/recovery checks for retained Build turns."""
from typing import Literal
from uuid import UUID
from pydantic import Field
from .native_statement_input import Strict

from . import types as t
from .build_source_free import _pending_evidence_work, _validated_app_navigation

class BuildAppCoverageAuthorizedV1(t.ProviderAttemptAuthorizedEventV5):
    kind: Literal['build_app_coverage_authorized_v1'] = 'build_app_coverage_authorized_v1'
    context_phase: Literal['navigate'] = 'navigate'
    work_event_id: UUID
    read_event_ids: tuple[UUID, ...] = Field(min_length=1)
    admitted_from_revision: int = Field(ge=1, strict=True)


class BuildAppCoverageDecidedV1(Strict):
    kind: Literal['build_app_coverage_decided_v1'] = 'build_app_coverage_decided_v1'
    event_id: UUID
    sequence: int = Field(ge=0, strict=True)
    controller_attempt_id: UUID
    controller_envelope_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    controller_response_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    verdict: Literal['saved_pages_sufficient', 'native_sources_required']


def pending_app_coverage_reads(receipt, execution, *, allow_missing_target=False):
    """Require the complete exact App read phase, never a title-only shortcut."""
    receipt, execution = _validated_app_navigation(receipt, execution)
    authorizations = [row for row in execution.events if type(row) is BuildAppCoverageAuthorizedV1]
    if authorizations:
        execution = execution.model_copy(update={'events': execution.events[:authorizations[0].sequence]})
    _pending_evidence_work(execution, allow_missing_target=allow_missing_target)
    selections = [row for row in execution.events if type(row) is t.RelatedPagesSelection]
    reads = [row for row in execution.events if type(row) is t.RelatedPageRead]
    if (len(selections) != 1 or not selections[0].document_ids
            or {row.page.document_id for row in reads} != set(selections[0].document_ids)
            or len(reads) != len(selections[0].document_ids)
            or any(row.selection_event_id != selections[0].event_id for row in reads)):
        raise ValueError('App evidence coverage requires every exact selected saved-page read')
    return tuple(sorted(reads, key=lambda row: str(row.page.document_id)))


def validate_coverage_authorization(execution, authorization):
    prefix = execution.model_copy(update={'events': execution.events[:authorization.sequence]})
    # Fresh component decoding belongs to the outer receipt binding owner.
    _pending_evidence_work(prefix, allow_missing_target=True)
    reads = sorted((row for row in prefix.events if type(row) is t.RelatedPageRead),
        key=lambda row: str(row.page.document_id))
    choices = [row for row in prefix.events if type(row) is t.RelatedPagesSelection]
    work = [row for row in prefix.events if type(row) is t.BuildRequestedWorkResolutionV1]
    if (type(authorization) is not BuildAppCoverageAuthorizedV1 or len(work) != 1
            or authorization.work_event_id != work[0].event_id
            or not reads or len(choices) != 1
            or {row.page.document_id for row in reads} != set(choices[0].document_ids)
            or len(reads) != len(choices[0].document_ids)
            or authorization.read_event_ids != tuple(row.event_id for row in reads)
            or any(type(row) in (BuildAppCoverageAuthorizedV1, BuildAppCoverageDecidedV1) for row in prefix.events)
            or (authorization.provider, authorization.model, authorization.api_mode)
                != execution.policy.provider_roles.controller.identity()):
        raise ValueError('App coverage requires its unique exact completed saved-page phase')


def validate_coverage_decision(execution, decision):
    prefix = execution.events[:decision.sequence]
    controllers = [row for row in prefix if isinstance(row, t.ProviderAttemptAuthorizedEventV1)]
    auth = controllers[-1] if controllers else None
    outcomes = [row.outcome for row in prefix if type(row) is t.ProviderOutcomeEventV1
        and row.provider_attempt_id == decision.controller_attempt_id]
    if (type(decision) is not BuildAppCoverageDecidedV1 or type(auth) is not BuildAppCoverageAuthorizedV1
            or auth.provider_attempt_id != decision.controller_attempt_id
            or auth.envelope_sha256 != decision.controller_envelope_sha256
            or outcomes[-1:] != ['response_received']
            or any(type(row) is BuildAppCoverageDecidedV1 for row in prefix)):
        raise ValueError('App coverage verdict requires its acknowledged unique controller')


def pending_app_writer_terminal(execution):
    """Read-only phase classification; actual claim/access/proof remains host-owned."""
    from .native_execution import uses_build_source_observation, NativeBuildSourceSettledV1
    if not uses_build_source_observation(execution):
        return None
    from .build_source_free import direct_page_work

    work = direct_page_work(execution.events)
    if work is not None and any(type(row) is t.RelatedPageRead and row.selection_event_id == work.event_id
                                for row in execution.events):
        return {'status': 'ready', 'reason': 'pending_saved_app_pages_sufficient'}
    decisions = [row for row in execution.events if type(row) is BuildAppCoverageDecidedV1]
    if (len(decisions) != 1 or decisions[0].verdict != 'saved_pages_sufficient'
            or any(type(row) is NativeBuildSourceSettledV1 for row in execution.events)):
        return None
    validate_coverage_decision(execution, decisions[0])
    return {'status': 'ready', 'reason': 'pending_saved_app_pages_sufficient'}


def pending_writer_access_pages(turn):
    """Exact acquired App references; no source/citation authority is inferred."""
    return tuple(row.page for row in turn.graph_context_execution.events
        if type(row) is t.RelatedPageRead) or None


def pending_related_pages_project(execution):
    from .native_execution import uses_build_source_observation
    from .build_source_free import BuildAppPageCatalogObservedV1
    from .build_related_pages import POLICY, ROLE
    if not uses_build_source_observation(execution):
        raise ValueError('Pending related pages require their concrete execution')
    execution = type(execution).model_validate_json(execution.model_dump_json(by_alias=True))
    catalogs = [row for row in execution.events if type(row) is BuildAppPageCatalogObservedV1]
    if not catalogs:
        return None
    reads = [row for row in execution.events if type(row) is t.RelatedPageRead]
    from .build_source_free import current_page_only
    acquired = {row.page.document_id for row in reads}
    return {'policy': POLICY, 'role': ROLE,
        'catalog_scope': ('current_saved_page' if current_page_only(execution.events)
                          else 'active_committed_worldbuilding_pages_in_this_world_excluding_current'),
        'absence_authority': 'not_proven_by_this_saved_page_catalog',
        'availability': [{'page': page.model_dump(mode='json'),
            'acquisition': 'read' if page.document_id in acquired else 'not_read'} for page in catalogs[0].pages],
        'pages': [{'read_id': str(row.read_id), 'page': row.page.model_dump(mode='json'),
            'markdown': row.markdown} for row in reads]}
