"""Build's App discovery and exact saved-page reads for the shared ballot."""
from uuid import uuid4

from application_state.agent_conversation import types as ledger
from application_state.agent_conversation.build_source_free import (
    effective_pending_app_catalog, pending_work_requests_evidence, shared_build_page_catalog,
    shared_explicit_page_work,
)
from application_state.agent_conversation.native_execution import uses_build_source_observation


def _commit(adapter, method, **fields):
    from .agent_turn_service import _require_fresh_execution_append
    adapter.turn = _require_fresh_execution_append(adapter.fence.commit(method, **fields))


def acquire_selected_app_pages(adapter, document_ids, *, following_passage_handles=()):
    from .agent_turn_service import _require_fresh_execution_append
    from .build_related_pages import materialize

    requests = tuple((document_id, uuid4(), uuid4()) for document_id in document_ids)
    if not requests:
        return ()
    access = adapter.pending_build_access or adapter.build_intent_access
    updated, fresh, failure = adapter.fence.commit('read_pending_app_pages', requests=requests,
        materialize_page=materialize, authorize_current_access=access,
        **({'following_passage_handles': following_passage_handles} if following_passage_handles else {}))
    adapter.turn = _require_fresh_execution_append((updated, fresh))
    if failure is not None:
        raise failure
    if not following_passage_handles:
        return ()
    from application_state.agent_conversation.native_reads import following_passage_grants

    events = updated.graph_context_execution.events
    last = next(event for event in reversed(events) if event.event_id == requests[-1][1])
    return following_passage_grants(events, last)

def discover_pending_app_pages(adapter):
    """Offer exact App page pointers after Build intent and before source preparation."""
    execution = adapter._broker_execution()
    if not uses_build_source_observation(execution):
        return
    if any(type(event) is ledger.BuildPriorBodyEvidenceAdmittedV3 for event in execution.events):
        return
    work = [event for event in execution.events if type(event) is ledger.BuildRequestedWorkResolutionV1]
    if len(work) != 1:
        raise ValueError('Pending App navigation requires one admitted work decision')
    if not pending_work_requests_evidence(work[0], execution.policy, allow_missing_target=True):
        return
    if not callable(adapter.pending_build_access) or adapter.fence is None:
        raise ValueError('Pending App navigation requires its live claim and App access owner')
    from application_state.agent_conversation.build_source_free import direct_page_work
    catalog = effective_pending_app_catalog(adapter._broker_receipt(), execution)
    if execution.policy.action.core_page_search or direct_page_work(execution.events) is None:
        if catalog is None:
            _discover(adapter, adapter.pending_build_access)
        return
    if catalog is None:
        basis = adapter._broker_receipt().work_context.source_basis
        pointer = basis.model_dump(mode="json", exclude={"content_sha256"}) | {"title": adapter.work.build_source.title}
        _commit(adapter, 'observe_pending_build_app_catalog', event_id=uuid4(),
                discover_pages=lambda turn: [pointer], authorize_current_access=adapter.pending_build_access)
        catalog = shared_build_page_catalog(adapter._broker_execution().events)
    if not any(type(row) is ledger.RelatedPageRead for row in execution.events):
        page, = catalog
        acquire_selected_app_pages(adapter, (page.document_id,))


def discover_explicit_app_pages(adapter):
    """Offer optional pages after the admitted explicit-reference intent."""
    execution = adapter._broker_execution()
    if shared_explicit_page_work(execution) is not None and shared_build_page_catalog(execution.events) is None:
        _discover(adapter, adapter.build_intent_access)


def _discover(adapter, access):
    from .build_related_pages import discover

    _commit(adapter, 'observe_pending_build_app_catalog', event_id=uuid4(),
        # Keep the empty eligibility checkpoint even without a usable Core head.
        # Explicit current-page reads have their own exact, revision-bound grant.
        discover_pages=lambda turn: [] if turn.graph_context_execution.policy.action.core_page_search
                       else discover(adapter.request),
        authorize_current_access=access)
