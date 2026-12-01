"""APP-owned fulfillment of a controller's explicit prospective read plan.

This proves only the selected batch's successful reads, never answer sufficiency
or completeness of unselected World knowledge. It performs no IO or model call.
"""
from . import types as t
from .native_retrieval import NativeReadBatchConcludedV1


def selected_read_closure(receipt, execution, selection_event_id, *, before_sequence=None,
                          exhausted_continuation=None):
    """Require the real controller's prospective finish plan."""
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
    handles = tuple(selection.selected_handles)
    supported = ('native-object:', 'native-direct-source:', 'native-body:',
                 'native-full-document:', 'saved-authored-page:')
    if not handles or any(not h.startswith(supported) for h in handles):
        return None  # Metadata/discovery/Rules/unknown choices still require review.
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
        from .build_related_pages import RelatedPageRead, effective_catalog, plan_handle, plan_read_enabled

        selection_prefix = execution.model_copy(update={"events": events[:selection.sequence + 1]})
        from .build_source_free import shared_build_page_catalog

        if not pending_build and not plan_read_enabled(selection_prefix):
            return None
        authorizations = [event for event in before if isinstance(event, t.ProviderAttemptAuthorizedEventV1)]
        if not authorizations or authorizations[-1].provider_attempt_id != selection.controller_attempt_id:
            return None
        pages = (shared_build_page_catalog(events[:authorizations[-1].sequence]) if pending_build
                 else effective_catalog(execution, before_sequence=authorizations[-1].sequence))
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
    source_handles = [handle for handle in handles
                      if not handle.startswith(('native-object:', 'saved-authored-page:'))]
    grants_by_handle = {}
    observations_by_grant = {}
    if source_handles:
        for event in after:
            if isinstance(event, NativeBodyReadObservedV1):
                observations_by_grant.setdefault(event.authorization_event_id, []).append(event)
            if not isinstance(event, (NativeBodyReadAuthorizedV1, NativeDirectSourceAuthorizedV1)):
                continue
            if event.provider_attempt_id != selection.controller_attempt_id:
                return None
            if isinstance(event, NativeDirectSourceAuthorizedV1):
                key = native_direct_source_handle(event.authority, event.source_artifact_id,
                    event.source_revision_id, event.content_sha256)
            else:
                key = (native_full_document_handle(event.catalog_sha256) if event.retrieval_kind == 'full_document'
                       else native_body_handle(event.catalog_sha256, event.section_id))
            grants_by_handle.setdefault(key, []).append(event)
    for handle in source_handles:
        matched = grants_by_handle.get(handle, ())
        if not matched and handle.startswith('native-body:'):
            covering = selected_batch_covering_reads(execution, selection, handle, before_sequence=before_sequence)
            if not covering:
                return None
            reads.update(covering)
            continue
        if len(matched) != 1:
            return None
        observations = observations_by_grant.get(matched[0].event_id, ())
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
    from .native_execution import uses_bounded_corpus_admission
    if uses_bounded_corpus_admission(execution):
        from .native_corpus import acquired_body_catalogs, catalog_source_identity, writer_passage_supports

        exploration = tuple(event for event in after
            if isinstance(event, NativeBodyReadObservedV1) and event.event_id in reads
            and event.excerpt is not None and event.excerpt.selector_policy == "native_full_document_v1")
        if exploration:
            prefix = execution.model_copy(update={"events": events})
            catalogs = acquired_body_catalogs(prefix)
            supported_sources = {catalog_source_identity(support.catalog)
                for support in writer_passage_supports(prefix, lambda read: str(read.event_id))}
            if any(catalog_source_identity(catalogs[read.excerpt.catalog_sha256]) not in supported_sources
                   for read in exploration):
                return None  # A different successful read cannot settle exploratory source evidence.
    return tuple(sorted(reads, key=str)) if reads else None


def conclude_selected_batch(turn, *, event_id, selection_event_id, exhausted_continuation=None):
    from .native_retrieval import owner
    receipt, execution = owner(turn)
    prior = next((e for e in execution.events if e.event_id == event_id), None)
    if prior is not None:
        if (type(prior) is not NativeReadBatchConcludedV1
                or prior.selection_event_id != selection_event_id
                or prior.exhausted_continuation != exhausted_continuation):
            raise ValueError('Read-batch conclusion replay changed identity')
        return prior
    reads = selected_read_closure(receipt, execution, selection_event_id,
        exhausted_continuation=exhausted_continuation)
    if reads is None:
        raise ValueError('Selected read batch has no proven prospective completion')
    return NativeReadBatchConcludedV1(event_id=event_id, sequence=len(execution.events),
        selection_event_id=selection_event_id, read_event_ids=reads,
        exhausted_continuation=exhausted_continuation)
