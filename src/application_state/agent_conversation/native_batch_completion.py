"""APP-owned fulfillment of a controller's explicit prospective read plan.

This proves only the selected batch's successful reads, never answer sufficiency
or completeness of unselected World knowledge. It performs no IO or model call.
"""
from uuid import uuid5

from . import types as t
from .native_retrieval import NativeReadBatchConcludedV1
from ..storage_observation import storage_phase


_SOURCE_BODY_PREFIXES = ('native-direct-source:', 'native-body:', 'native-full-document:')


def selected_read_closure(receipt, execution, selection_event_id, *, before_sequence=None,
                          exhausted_continuation=None, stop_reason=None):
    """Prove the reads for a prospective finish or a settled scheduler stop."""
    if stop_reason is not None:
        return stopped_round_reads(execution, selection_event_id, before_sequence=before_sequence,
                                   stop_reason=stop_reason) if exhausted_continuation is None else None
    if exhausted_continuation:
        from .native_retrieval import NativeRetrievalSelectedV2

        events = execution.events[:before_sequence]
        selection = next((event for event in reversed(events)
                          if isinstance(event, t.PlanJevRetrievalSelectionV1)), None)
        if (type(selection) is not NativeRetrievalSelectedV2
                or selection.exhausted_continuation_offer is not True):
            return None
    plan = 'review_after_reads' if exhausted_continuation else 'finish_if_selected_reads_succeed'
    return _settled_read_batch(receipt, execution, selection_event_id,
        before_sequence=before_sequence, required_plan=plan)


def round_read_ids(events):
    """Only successful durable reads can appear as evidence in a host stop."""
    from .build_related_pages import RelatedPageRead
    from .build_saved_statblock import BuildSavedStatblockReadV1

    return tuple(sorted((e.event_id for e in events if (
        isinstance(e, (RelatedPageRead, BuildSavedStatblockReadV1, t.ValidatedBuildSectionReadV1,
                       t.ValidatedSourceReadEventV2))
        or isinstance(e, t.NativeBodyReadObservedV1) and e.excerpt is not None
        or isinstance(e, (t.NativePlanStatementReadObservedV1, t.NativePlanAssertionReadObservedV1)) and e.reads
    )), key=str))


def stopped_round_reads(execution, selection_event_id, *, before_sequence, stop_reason):
    """Bind the host stop to the last acknowledged native round and its exact outputs."""
    from .native_execution import BuildPendingExecutionV1, SurfaceNativeExecutionV1
    from .native_retrieval import native_selection_types

    if (stop_reason not in {"exhausted", "no_progress"}
            or type(execution) not in (BuildPendingExecutionV1, SurfaceNativeExecutionV1)):
        return None
    events = execution.events if before_sequence is None else execution.events[:before_sequence]
    selection = next((e for e in reversed(events) if type(e) in native_selection_types()), None)
    if (selection is None or selection.event_id != selection_event_id
            or selection.operation not in {"select_candidates", "discover_more"}):
        return None
    after = events[selection.sequence + 1:]
    if any(isinstance(e, (t.ProviderAttemptAuthorizedEventV1, NativeReadBatchConcludedV1)) for e in after):
        return None
    reads = round_read_ids(after)
    return reads if stop_reason == "exhausted" or not reads else None


def terminal_passage_closure(receipt, execution, observations):
    """Close with the final source body when all selected reads have settled."""
    from .native_corpus import NativeBodyReadAuthorizedV1, NativeBodyReadObservedV1, native_body_handle
    from .native_execution import NATIVE_EXECUTION_EVENT_LIMIT
    from .native_retrieval import prospective_selection_types

    if (not observations or len(execution.events) + len(observations) >= NATIVE_EXECUTION_EVENT_LIMIT
            or any(type(event) is not NativeBodyReadObservedV1 or event.excerpt is None for event in observations)):
        return None
    selection = next((event for event in reversed(execution.events)
                      if isinstance(event, t.PlanJevRetrievalSelectionV1)), None)
    if (type(selection) not in prospective_selection_types() or selection.operation != 'select_candidates'
            or selection.post_read_plan != 'finish_if_selected_reads_succeed'):
        return None
    last = observations[-1]
    grant = next((event for event in reversed(execution.events)
                  if event.event_id == last.authorization_event_id), None)
    if type(grant) is not NativeBodyReadAuthorizedV1 or grant.retrieval_kind != 'section':
        return None
    final_body = next((handle for handle in reversed(selection.selected_handles)
                       if handle.startswith(_SOURCE_BODY_PREFIXES)), None)
    if final_body != native_body_handle(grant.catalog_sha256, grant.section_id):
        return None
    settled = execution.model_copy(update={'events': [*execution.events, *observations]})
    with storage_phase('native_batch_read_proof'):
        reads = selected_read_closure(receipt, settled, selection.event_id)
    if reads is None:
        return None
    return NativeReadBatchConcludedV1(event_id=uuid5(last.event_id, 'selected-passage-closure'),
        sequence=len(settled.events), selection_event_id=selection.event_id, read_event_ids=reads)


def _settled_read_batch(receipt, execution, selection_event_id, *, before_sequence, required_plan):
    """Check grants and observations for the caller's already validated closure policy."""
    from .native_corpus import (
        initial_source_discovery_enabled, NativeBodyReadAuthorizedV1, NativeBodyReadObservedV1,
        NativeDirectSourceAuthorizedV1, native_direct_source_handle, native_body_handle,
        native_full_document_handle, selected_batch_covering_reads,
    )
    from .native_plan_assertions import (
        NativeGraphQueryV4, NativePlanAssertionReadAuthorizedV1,
        NativePlanAssertionReadObservedV1, object_record_catalog,
    )
    from .native_plan_statements import NativePlanStatementReadAuthorizedV1, NativePlanStatementReadObservedV1
    from .native_execution import uses_build_source_observation

    pending_build = uses_build_source_observation(execution)
    from .native_retrieval import play_read_batch_enabled

    if not (pending_build or initial_source_discovery_enabled(execution)
            or play_read_batch_enabled(execution, before_sequence=before_sequence)):
        return None
    events = execution.events if before_sequence is None else execution.events[:before_sequence]
    selections = [e for e in events if isinstance(e, t.PlanJevRetrievalSelectionV1)]
    selection = selections[-1] if selections else None
    from .native_retrieval import prospective_selection_types
    if (type(selection) not in prospective_selection_types() or selection.event_id != selection_event_id
            or selection.operation != 'select_candidates'
            or selection.post_read_plan != required_plan):
        return None
    before, after = events[:selection.sequence], events[selection.sequence + 1:]
    if any(isinstance(e, (t.ProviderAttemptAuthorizedEventV1, NativeReadBatchConcludedV1)) for e in after):
        return None
    handles = selection.selected_handles
    if required_plan == 'finish_if_selected_reads_succeed':
        from .native_source_keywords import KEYWORD_PREFIX

        # An optional hint only ranks a later source offer. The explicit plan
        # ends after its verified reads succeed, leaving no offer to rank.
        handles = tuple(handle for handle in handles if not handle.startswith(KEYWORD_PREFIX))
    supported = ('native-object:', 'saved-authored-page:', *_SOURCE_BODY_PREFIXES)
    if not handles or any(not h.startswith(supported) for h in handles):
        return None  # Discovery, expansion, Rules and unknown choices require review.
    reads = set()
    object_handles = tuple(h for h in handles if h.startswith('native-object:'))
    if object_handles:
        from .native_execution import effective_native_query
        prefix = execution.model_copy(update={"events": events})
        if pending_build:
            from .native_execution import NativeBuildSourceSettledV1

            settlement = next((e for e in before if type(e) is NativeBuildSourceSettledV1), None)
            query = settlement.native_query if settlement is not None else None
        else:
            query = effective_native_query(receipt, prefix)
        if not isinstance(query, NativeGraphQueryV4):
            return None
        catalog = object_record_catalog(query)
        known = {unit.handle for unit in catalog.units}
        if not set(object_handles) <= known:
            return None
        expected_by_family = []
        for grant_type, observed_type, ids_field, assertion in (
            (NativePlanStatementReadAuthorizedV1, NativePlanStatementReadObservedV1, 'statement_ids', False),
            (NativePlanAssertionReadAuthorizedV1, NativePlanAssertionReadObservedV1, 'assertion_ids', True),
        ):
            attempted = {i for e in before if isinstance(e, grant_type) for i in getattr(e, ids_field)}
            expected = set(catalog.record_ids(object_handles, assertion=assertion, attempted=attempted))
            expected_by_family.append((assertion, attempted))
            fulfilled = set()
            for grant in after:
                if not isinstance(grant, grant_type):
                    continue
                if grant.provider_attempt_id != selection.controller_attempt_id or grant.query_sha256 != catalog.query_sha256:
                    return None
                observed = [e for e in after if isinstance(e, observed_type) and e.authorization_event_id == grant.event_id]
                if len(observed) != 1 or observed[0].status != 'complete':
                    return None
                fulfilled.update(getattr(grant, ids_field))
                reads.add(observed[0].event_id)
            if expected != fulfilled:
                return None
        for handle in object_handles:
            if not any(catalog.record_ids((handle,), assertion=assertion, attempted=attempted)
                    for assertion, attempted in expected_by_family):
                return None  # An empty or already attempted target is not a new successful read.
    saved_handles = {h for h in handles if h.startswith('saved-authored-page:')}
    if saved_handles:
        from .build_related_pages import RelatedPageRead, effective_catalog as page_catalog, plan_handle, plan_read_enabled

        if pending_build:
            from .build_source_free import shared_build_page_catalog

            authorizations = [event for event in before if isinstance(event, t.ProviderAttemptAuthorizedEventV1)]
            if not authorizations or authorizations[-1].provider_attempt_id != selection.controller_attempt_id:
                return None
            pages = shared_build_page_catalog(events[:authorizations[-1].sequence])
        else:
            if not plan_read_enabled(execution):
                return None
            pages = page_catalog(execution)
        offered = {plan_handle(page): page for page in pages or ()}
        fulfilled = set()
        for read in after:
            if not isinstance(read, RelatedPageRead):
                continue
            handle = plan_handle(read.page)
            pointer = offered.get(handle)
            if (handle not in saved_handles or handle in fulfilled or pointer is None
                    or read.selection_event_id != selection.event_id
                    or read.page.model_dump(exclude={'content_sha256'}) != pointer.model_dump()):
                return None
            fulfilled.add(handle)
            reads.add(read.event_id)
        if fulfilled != saved_handles:
            return None
    grants = [e for e in after if isinstance(e, (NativeBodyReadAuthorizedV1, NativeDirectSourceAuthorizedV1))]
    for handle in handles:
        if handle.startswith(('native-object:', 'saved-authored-page:')):
            continue
        matched = []
        for grant in grants:
            if grant.provider_attempt_id != selection.controller_attempt_id:
                return None
            if isinstance(grant, NativeDirectSourceAuthorizedV1):
                key = native_direct_source_handle(grant.authority, grant.source_artifact_id,
                    grant.source_revision_id, grant.content_sha256)
            else:
                key = (native_full_document_handle(grant.catalog_sha256) if grant.retrieval_kind == 'full_document'
                    else native_body_handle(grant.catalog_sha256, grant.section_id))
            if key == handle:
                matched.append(grant)
        if not matched and handle.startswith('native-body:'):
            covering = selected_batch_covering_reads(execution, selection, handle, before_sequence=before_sequence)
            if not covering:
                return None
            reads.update(covering)
            continue
        if len(matched) != 1:
            return None
        observations = [e for e in after if isinstance(e, NativeBodyReadObservedV1)
            and e.authorization_event_id == matched[0].event_id]
        if len(observations) != 1 or observations[0].excerpt is None:
            return None
        reads.add(observations[0].event_id)
    # No unused/pending read grant may be hidden by a successful subset.
    observed_grants = {e.authorization_event_id for e in after if isinstance(e,
        (NativeBodyReadObservedV1, NativePlanStatementReadObservedV1, NativePlanAssertionReadObservedV1))}
    if any(e.event_id not in observed_grants for e in after if isinstance(e,
            (NativeBodyReadAuthorizedV1, NativeDirectSourceAuthorizedV1,
             NativePlanStatementReadAuthorizedV1, NativePlanAssertionReadAuthorizedV1))):
        return None
    return tuple(sorted(reads, key=str)) if reads else None


def conclude_selected_batch(turn, *, event_id, selection_event_id, exhausted_continuation=None, stop_reason=None):
    from .native_retrieval import owner
    with storage_phase("native_batch_owner_binding"):
        receipt, execution = owner(turn)
    return _conclude_owned_selected_batch(receipt, execution, event_id=event_id,
        selection_event_id=selection_event_id, exhausted_continuation=exhausted_continuation, stop_reason=stop_reason)


def _conclude_owned_selected_batch(receipt, execution, *, event_id, selection_event_id, exhausted_continuation=None,
                                   stop_reason=None):
    """Prove closure against the caller's already admitted execution prefix."""
    prior = next((e for e in execution.events if e.event_id == event_id), None)
    if prior is not None:
        if (type(prior) is not NativeReadBatchConcludedV1
                or prior.selection_event_id != selection_event_id
                or prior.exhausted_continuation != exhausted_continuation or prior.stop_reason != stop_reason):
            raise ValueError('Read-batch conclusion replay changed identity')
        return prior
    with storage_phase("native_batch_read_proof"):
        reads = selected_read_closure(receipt, execution, selection_event_id,
            exhausted_continuation=exhausted_continuation, stop_reason=stop_reason)
        if reads is None:
            raise ValueError('Selected read batch has no proven conclusion')
        return NativeReadBatchConcludedV1(event_id=event_id, sequence=len(execution.events),
            selection_event_id=selection_event_id, read_event_ids=reads,
            exhausted_continuation=exhausted_continuation, stop_reason=stop_reason)
