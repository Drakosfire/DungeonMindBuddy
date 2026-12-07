"""APP native read admission and materialization under the existing turn lock.

The current concrete surface adapter is Plan; its SDK decisions and work binding
remain owned there. Record-family and corpus-body materializers share one strict
Turn admission boundary, without a new receipt, event family or provenance ledger.
Core continues to own source admission and current native source access.
"""
from contextlib import nullcontext
from copy import deepcopy
from uuid import UUID, uuid5
from dataclasses import dataclass
from hashlib import sha256
from math import log1p

from application_state.storage_observation import storage_phase

from .native_corpus import (
    NativeCorpusAuthorityV1, NativeCorpusCapture, NativeCorpusMemberV1, NativeBodySearchAuthorizedV1, NativeBodySearchObservedV1,
    NativePublishedRecapCatalogV1, published_recap_excerpt, verify_published_recap_excerpt,
    NativeInitialSourceSearchAuthorizedV1, initial_source_discovery_enabled, validate_initial_source_search,
    NativePlanRequestSearchAuthorizedV1, request_source_discovery_enabled, validate_request_source_search,
    NativeBodyReadAuthorizedV1, NativeBodyReadObservedV1, NativeBodySectionMatchV1,
    NativeEventPassageOfferV1, NativeEventPassageProjectionV1,
    build_native_body_catalog, is_corpus_metadata_section, lexical_query_text, native_corpus_search_handle, native_body_handle,
    plan_opening_excludes_corpus_discovery,
    native_full_document_handle, select_native_full_document, select_native_body_excerpt, selected_batch_covering_reads,
)
from .native_plan_statements import (
    NativePlanQueryV1, NativePlanStatementReadAuthorizedV1, NativePlanStatementReadObservedV1,
    validate_execution,
)


@dataclass(frozen=True, slots=True)
class _NativeReadOperation:
    """Closed dispatch to existing read producers, never a generic Turn callback.

    Only these owners may inspect the admitted Turn. External readers receive
    detached grant/authority/reference values at their actual callback boundary.
    """
    producer: object
    arguments: dict
    conclude_if_terminal: bool = False

    def __post_init__(self):
        from .authored_graph_references import (
            capture_native_input, authorize_native_reference,
            observe_native_reference, observe_native_source_reference,
        )
        from .native_batch_completion import conclude_selected_batch
        if self.producer not in {
            authorize_read, observe_read, observe_selected_read_locked, capture_native_input,
            authorize_native_reference, observe_native_reference, observe_native_source_reference,
            authorize_direct_sources_locked, observe_direct_source_locked, observe_direct_sources_locked,
            authorize_body_search_locked, observe_body_search_locked,
            authorize_initial_source_search_locked,
            authorize_request_source_search_locked,
            conclude_selected_batch,
            authorize_body_reads_locked, observe_body_reads_locked,
        }:
            raise ValueError('Native read requires its existing closed producer')
        if self.conclude_if_terminal and (self.producer is not observe_body_reads_locked
                or type(self.arguments.get('capture')) is not tuple):
            raise ValueError('Terminal passage closure requires detached body outcomes')

    @property
    def timing_family(self):
        if self.producer in (authorize_read, observe_read, observe_selected_read_locked):
            return "graph"
        if self.producer in (authorize_direct_sources_locked, observe_direct_sources_locked):
            return "source"
        return None

    @property
    def carries_selected_checkpoint(self):
        from .native_batch_completion import conclude_selected_batch

        if self.producer is observe_body_reads_locked:
            return type(self.arguments.get('capture')) is tuple and self.arguments.get('read') is None
        return self.producer in (
            authorize_read, observe_read, authorize_direct_sources_locked,
            observe_direct_sources_locked, conclude_selected_batch,
            authorize_body_search_locked, observe_body_search_locked, authorize_body_reads_locked,
        )

    def follows_selected_checkpoint(self, prior):
        from .build_related_pages import RelatedPageRead
        from .native_corpus import NativeDirectSourceAuthorizedV1, NativeDirectSourceObservedV1
        from .native_plan_assertions import (
            NativePlanAssertionReadAuthorizedV1, NativePlanAssertionReadObservedV1,
            NativePlanAssertionReadObservedV2,
        )
        from .native_retrieval import NativeRetrievalSelectedV1, NativeRetrievalSelectedV2

        if self.producer is observe_read:
            return (type(prior) in (NativePlanStatementReadAuthorizedV1, NativePlanAssertionReadAuthorizedV1)
                    and prior.event_id == self.arguments['authorization_event_id'])
        if self.producer is observe_direct_sources_locked:
            # The group producer checks the exact issued grant sequence and order.
            return type(prior) is NativeDirectSourceAuthorizedV1
        if self.producer is observe_body_search_locked:
            return (type(prior) is NativeBodySearchAuthorizedV1
                    and prior.event_id == self.arguments['authorization_event_id'])
        if self.producer is observe_body_reads_locked:
            # Settlement verifies the exact durable group and the captured prefix.
            return type(prior) is NativeBodyReadAuthorizedV1
        return type(prior) in (
            NativeRetrievalSelectedV1, NativeRetrievalSelectedV2, RelatedPageRead,
            NativePlanStatementReadObservedV1, NativePlanAssertionReadObservedV1,
            NativePlanAssertionReadObservedV2, NativeDirectSourceObservedV1,
            NativeBodySearchObservedV1, NativeBodyReadObservedV1,
        )

    def materialize_admitted(self, conn, turn):
        """Use only the already guarded binding for this closed producer."""
        from .native_execution import _locked_native_read_turn

        token = _locked_native_read_turn.set(turn)
        try:
            return self(conn, turn)
        finally:
            _locked_native_read_turn.reset(token)

    def __call__(self, conn, turn):
        from application_state.errors import ApplicationStateValidationError
        family = self.timing_family
        try:
            with storage_phase(f"native_{family}_event") if family else nullcontext():
                return self.producer(turn, **self.arguments)
        except (ValueError, TypeError, KeyError, AttributeError) as exc:
            raise ApplicationStateValidationError(str(exc)) from exc


def validate_execution_binding(receipt, execution):
    """One frozen native authority/query binding for every admitted read family."""
    from . import types as t
    from .native_context import SurfaceNativeContextReceiptV1
    from .native_execution import SurfaceNativeExecutionV1, validate_context_binding
    from .native_context import BuildPendingContextReceiptV1
    if type(receipt) is BuildPendingContextReceiptV1:
        from .build_pending_native import prepared_pending_source
        prepared_pending_source(receipt, execution)
        return
    if (type(receipt), type(execution)) == (SurfaceNativeContextReceiptV1, SurfaceNativeExecutionV1):
        validate_context_binding(receipt, execution)
        return
    if (type(receipt), type(execution)) not in {
        (t.PlanSourceContextReceiptV1, t.PlanSourceExecutionV1),
        (t.PlanNativeContextReceiptV1, t.PlanNativeExecutionV1),
    }:
        raise ValueError("Native reads require their exact receipt and execution")
    if (execution.context_receipt_sha256 != receipt.context_receipt_sha256
            or execution.policy.source_authority_sha256 != t.canonical_sha256(
                receipt.source_authority.model_dump(mode="json", by_alias=True))):
        raise ValueError("Native source execution differs from its frozen receipt authority")
    if isinstance(receipt, t.PlanNativeContextReceiptV1):
        validate_execution(receipt, execution)
    for event in execution.events:
        if isinstance(event, NativeBodySearchAuthorizedV1) and (
                not isinstance(receipt.source_authority, NativeCorpusAuthorityV1)
                or event.authority != receipt.source_authority):
            raise ValueError("Native source search differs from its frozen source-only authority")


from .native_plan_graph_need import effective_plan_source_authority


def _owner(turn, *, require_source=False):
    """Resolve a transaction-internal producer's actual running surface owner.

    Shared inputs come only from APP's current locked storage admission: its
    complete initial/recovery codec or exclusively owned guarded session. That
    owner validates the stored binding before IO and the materialized transition
    again before persistence; this private helper is not a standalone binder.
    """
    from .plan_jev_decision import _owner as plan_owner
    from .plan_source_context import validate_source_provenance

    from .native_context import SurfaceNativeContextReceiptV1
    from .native_execution import uses_build_source_observation
    if uses_build_source_observation(turn.graph_context_execution):
        from .build_pending_native import pending_native_owner
        receipt, execution, settlement = pending_native_owner(turn)
        if require_source and not isinstance(settlement.source_authority, NativeCorpusAuthorityV1):
            raise ValueError("Native body acquisition requires its available frozen source authority")
        return receipt, execution
    if type(turn.graph_context_receipt) is SurfaceNativeContextReceiptV1:
        from .native_retrieval import owner
        receipt, execution = owner(turn)
    else:
        receipt, execution = plan_owner(turn)
    if turn.world_id != turn.provenance.world_id:
        raise ValueError("Native read turn differs from its owning World")
    if type(receipt) is not SurfaceNativeContextReceiptV1:
        validate_execution_binding(receipt, execution)
    if require_source and not isinstance(effective_plan_source_authority(receipt, execution.events), NativeCorpusAuthorityV1):
        raise ValueError("Native body acquisition requires its available frozen source authority")
    if type(receipt) is not SurfaceNativeContextReceiptV1:
        validate_source_provenance(receipt, turn.provenance)
    return receipt, execution


def _validate_prospective_read(receipt, execution, event):
    # Shared callbacks run only inside APP's locked append transaction. Its
    # postcallback binder owns full prospective validation before persistence.
    # Preserve the earlier duplicate-ID refusal before service replay handling.
    from .native_context import SurfaceNativeContextReceiptV1
    if type(receipt) is SurfaceNativeContextReceiptV1:
        if any(prior.event_id == event.event_id for prior in execution.events):
            raise ValueError("Graph execution event IDs must be unique")
    else:
        validate_execution_binding(receipt, execution.model_copy(update={"events": [*execution.events, event]}))


def authorize_read(turn, *, event_id, record_kind, record_ids, _admitted_pending_owner=None):
    """Authorize one native record family through the shared selected-read ledger."""
    from .build_pending_native import read_selection as current_selection
    from . import types as t
    from .native_plan_assertions import NativePlanQueryV2, NativePlanAssertionReadAuthorizedV1
    from .native_retrieval import _current_selection_from_execution
    if record_kind not in {"statement", "assertion"}:
        raise ValueError("Unknown native selected-read record kind")
    if _admitted_pending_owner is None:
        receipt, execution = _owner(turn)
    else:
        receipt, execution, _ = _admitted_pending_owner
    from .native_execution import effective_native_query
    from .native_context import BuildPendingContextReceiptV1
    query = (effective_native_query(receipt, execution)
             if isinstance(receipt, (t.SurfaceNativeContextReceiptV1, BuildPendingContextReceiptV1))
             else getattr(receipt, "native_query", None))
    if (not isinstance(receipt, (t.PlanNativeContextReceiptV1,t.SurfaceNativeContextReceiptV1,BuildPendingContextReceiptV1))
            or not isinstance(query, NativePlanQueryV1)
            or record_kind == "assertion" and not isinstance(query, NativePlanQueryV2)):
        raise ValueError("Native query is unavailable for the selected record kind")
    event_type, ids_field = ((NativePlanAssertionReadAuthorizedV1, "assertion_ids")
        if record_kind == "assertion" else (NativePlanStatementReadAuthorizedV1, "statement_ids"))
    selection = (current_selection(turn) if _admitted_pending_owner is None
                 else _current_selection_from_execution(execution))
    event = event_type(event_id=event_id, sequence=len(execution.events),
        provider_attempt_id=selection.controller_attempt_id,
        query_sha256=query.sha256, **{ids_field: tuple(record_ids)})
    _validate_prospective_read(receipt, execution, event)
    return event


def observe_read(turn, *, event_id, authorization_event_id, reads, unavailable_ids):
    """The retained grant chooses the observation family, never the caller."""
    from .native_plan_assertions import NativePlanAssertionReadAuthorizedV1
    receipt, execution = _owner(turn)
    grants = [event for event in execution.events
        if isinstance(event, (NativePlanStatementReadAuthorizedV1, NativePlanAssertionReadAuthorizedV1))
        and event.event_id == authorization_event_id]
    if len(grants) != 1:
        raise ValueError("Native observation requires one exact retained read grant")
    return _observe_owned_graph_read(receipt, execution, grants[0], event_id=event_id,
        reads=reads, unavailable_ids=unavailable_ids)


def _observe_owned_graph_read(receipt, execution, grant, *, event_id, reads, unavailable_ids):
    from .native_context import SurfaceNativeContextReceiptV1
    from .native_plan_assertions import (
        NativePlanAssertionReadAuthorizedV1, NativePlanAssertionReadObservedV1,
        NativePlanAssertionReadObservedV2, compact_assertion_read,
    )

    event_type, unavailable_field = ((NativePlanAssertionReadObservedV1, "unavailable_assertion_ids")
        if isinstance(grant, NativePlanAssertionReadAuthorizedV1)
        else (NativePlanStatementReadObservedV1, "unavailable_statement_ids"))
    if event_type is NativePlanAssertionReadObservedV1 and type(receipt) is SurfaceNativeContextReceiptV1:
        event_type = NativePlanAssertionReadObservedV2
        reads = tuple(compact_assertion_read(read) for read in reads)
    event = event_type(event_id=event_id, sequence=len(execution.events),
        authorization_event_id=grant.event_id, reads=tuple(reads),
        status="partial" if unavailable_ids else "complete",
        **{unavailable_field: tuple(unavailable_ids)})
    _validate_prospective_read(receipt, execution, event)
    return event


def observe_selected_read_locked(turn, *, event_id, authorization_event_id, reads, unavailable_ids,
                                 _admitted_pending_owner=None):
    """Settle detached Core results against the exact current pending grant."""
    from .native_plan_assertions import NativePlanAssertionReadAuthorizedV1, NativePlanAssertionReadObservedV1
    from .native_execution import uses_build_source_observation
    from .native_retrieval import _current_selection_from_execution
    if not uses_build_source_observation(turn.graph_context_execution):
        raise ValueError('Guarded selected-record observation requires its actual pending Build owner')
    if _admitted_pending_owner is None:
        receipt, execution = _owner(turn)
    else:
        receipt, execution, _ = _admitted_pending_owner
    prior = _prior_event(execution, event_id,
        (NativePlanStatementReadObservedV1, NativePlanAssertionReadObservedV1),
        authorization_event_id=authorization_event_id)
    if prior is not None:
        from .native_plan_assertions import NativePlanAssertionReadObservedV2, compact_assertion_read

        previous_unavailable = (prior.unavailable_assertion_ids if isinstance(prior, NativePlanAssertionReadObservedV1)
            else prior.unavailable_statement_ids)
        replayed = tuple(compact_assertion_read(read) for read in reads) if type(prior) is NativePlanAssertionReadObservedV2 else tuple(reads)
        if prior.reads != replayed or previous_unavailable != tuple(unavailable_ids):
            raise ValueError('Selected native read replay changed the recorded outcome')
        return prior
    grants = [e for e in execution.events
        if type(e) in (NativePlanStatementReadAuthorizedV1, NativePlanAssertionReadAuthorizedV1)
        and e.event_id == authorization_event_id]
    selected = _current_selection_from_execution(execution)
    if (len(grants) != 1 or selected.operation != 'select_candidates'
            or grants[0].provider_attempt_id != selected.controller_attempt_id
            or any(isinstance(e, (NativePlanStatementReadObservedV1, NativePlanAssertionReadObservedV1))
                   and e.authorization_event_id == authorization_event_id for e in execution.events)):
        raise ValueError('Selected native read requires its unique current unobserved grant')
    return _observe_owned_graph_read(receipt, execution, grants[0], event_id=event_id,
        reads=reads, unavailable_ids=unavailable_ids)


def _prior_event(execution, event_id, model, **identity):
    prior = next((event for event in execution.events if event.event_id == event_id), None)
    if prior is not None and (not isinstance(prior, model)
            or any(getattr(prior, key) != value for key, value in identity.items())):
        raise ValueError("Native body event identity was reused with a changed target")
    return prior


def _selected_controller(turn, handle, *, execution=None):
    from .build_pending_native import read_selection as current_selection
    selected = current_selection(turn) if execution is None else _current_body_selection(turn, execution)
    if selected.operation != "select_candidates" or handle not in selected.selected_handles:
        raise ValueError("Native body acquisition was not selected by the current controller")
    return selected.controller_attempt_id


def authorize_body_search_locked(turn, *, event_id, _admitted_pending_owner=None):
    receipt, execution, authority = _source_read_owner(turn, _admitted_pending_owner)
    return _authorize_body_search(turn, receipt, execution, authority, event_id)


def _authorize_body_search(turn, receipt, execution, authority, event_id):
    query = sha256(lexical_query_text(execution, turn.user_text).encode()).hexdigest()
    prior = _prior_event(execution, event_id, NativeBodySearchAuthorizedV1, query_sha256=query)
    if prior is not None:
        return prior
    if initial_source_discovery_enabled(execution):
        raise ValueError("Readonly Plan source discovery belongs to its initial work, not a later search vote")
    return NativeBodySearchAuthorizedV1(event_id=event_id, sequence=len(execution.events),
        provider_attempt_id=_selected_controller(turn, native_corpus_search_handle(query), execution=execution),
        context_receipt_sha256=receipt.context_receipt_sha256,
        execution_policy_sha256=execution.execution_policy_sha256,
        authority=authority, query_sha256=query)


def authorize_initial_source_search_locked(turn, *, event_id):
    from .native_execution import NativePlanRequestedWorkSelectedV3
    receipt, execution = _owner(turn, require_source=True)
    work = next((event for event in execution.events
        if type(event) is NativePlanRequestedWorkSelectedV3), None)
    if work is None:
        raise ValueError("Initial source discovery requires its readonly work selection")
    prior = _prior_event(execution, event_id, NativeInitialSourceSearchAuthorizedV1,
        work_selection_event_id=work.event_id)
    if prior is not None:
        return prior
    if plan_opening_excludes_corpus_discovery(execution.events):
        raise ValueError("The admitted Plan opening does not permit corpus discovery")
    grant = NativeInitialSourceSearchAuthorizedV1(event_id=event_id, sequence=len(execution.events),
        work_selection_event_id=work.event_id, context_receipt_sha256=receipt.context_receipt_sha256,
        execution_policy_sha256=execution.execution_policy_sha256, authority=effective_plan_source_authority(receipt, execution.events),
        query_sha256=sha256(turn.user_text.encode()).hexdigest())
    validate_initial_source_search(execution, grant)
    return grant


def authorize_request_source_search_locked(turn, *, event_id):
    receipt, execution = _owner(turn, require_source=True)
    if not request_source_discovery_enabled(receipt, execution):
        raise ValueError('Request source discovery requires its actual request-admission protocol')
    manifest = receipt.assembled_input.manifest_sha256
    prior = _prior_event(execution, event_id, NativePlanRequestSearchAuthorizedV1,
        request_manifest_sha256=manifest)
    if prior is not None:
        return prior
    if plan_opening_excludes_corpus_discovery(execution.events):
        raise ValueError("The admitted Plan opening does not permit corpus discovery")
    grant = NativePlanRequestSearchAuthorizedV1(event_id=event_id, sequence=len(execution.events),
        request_manifest_sha256=manifest, context_receipt_sha256=receipt.context_receipt_sha256,
        execution_policy_sha256=execution.execution_policy_sha256, authority=effective_plan_source_authority(receipt, execution.events),
        query_sha256=sha256(turn.user_text.encode()).hexdigest())
    validate_request_source_search(execution, grant)
    return grant


def _event_passage_projection(capture, catalogs):
    from collections import defaultdict
    from .native_source_catalog import RECAP_AUTHORITY_SELECTOR

    result = capture.event_passages
    authority = capture.authority
    if result is None or (result.graph_revision_id, result.source_authority_epoch) != (
            authority.revision_id, authority.acquisition_epoch):
        return None
    by_source = {
        (catalog.source.artifact.source_artifact_id, catalog.source.revision.source_revision_id): catalog
        for catalog in catalogs if not isinstance(catalog, NativePublishedRecapCatalogV1)
    }
    by_published_source = defaultdict(list)
    for catalog, excerpt in capture.published_recaps:
        revision = catalog.source.revision
        by_published_source[revision.source_artifact_id, revision.source_revision_id].append((catalog, excerpt))
    passages = []
    bodies = {}
    complete = result.complete
    for row in result.passages:
        key = (row.source_artifact_id, row.source_revision_id)
        start, end = row.start_byte, row.end_byte
        if published := by_published_source.get(key):
            for catalog, excerpt in published:
                if (catalog.source.revision.content_sha256 != row.content_sha256
                        or not 0 <= start < end <= catalog.body_bytes):
                    return None
                section = excerpt.section
                if section.byte_start <= start < end <= section.byte_end:
                    offset = section.byte_start
                    if sha256(excerpt.text.encode()[start - offset:end - offset]).hexdigest() != row.slice_sha256:
                        return None
                    passages.append(NativeEventPassageOfferV1(
                        catalog_sha256=catalog.catalog_sha256, section_id=section.section_id,
                        label=row.label, start_byte=start, end_byte=end, slice_sha256=row.slice_sha256,
                    ))
                    break
            else:
                complete = False
            continue
        catalog = by_source.get(key)
        if catalog is None:
            # Core can nominate from admitted metadata before a containing
            # published passage is available to Buddy.
            complete = False
            continue
        if catalog.source.revision.content_sha256 != row.content_sha256:
            return None
        if key not in bodies:
            bodies[key] = capture.bodies[key].encode("utf-8")
        if not 0 <= start < end <= catalog.body_bytes:
            return None
        if sha256(bodies[key][start:end]).hexdigest() != row.slice_sha256:
            return None
        section = next((section for section in catalog.sections
            if section.byte_start <= start < end <= section.byte_end
            and not is_corpus_metadata_section(catalog, section)
            and (section.byte_start != 0 or section.byte_end != catalog.body_bytes)), None)
        if section is not None:
            passages.append(NativeEventPassageOfferV1(
                catalog_sha256=catalog.catalog_sha256, section_id=section.section_id,
                label=row.label, start_byte=start, end_byte=end, slice_sha256=row.slice_sha256,
            ))
        elif catalog.selector_policy == RECAP_AUTHORITY_SELECTOR:
            # A verified span can cross the new geometry. Keep ordinary offers
            # and record partial nomination instead of widening the read.
            complete = False
    return NativeEventPassageProjectionV1(
        graph_revision_id=result.graph_revision_id, complete=complete, passages=tuple(passages),
    )


def score_source_match(words, matched_terms, frequency, eligible_count):
    return sum(log1p(eligible_count / (1 + frequency[term])) * log1p(words[term])
               for term in matched_terms) / words.total() ** 0.30


def score_native_body_search(capture, authority, user_text, *, retained_catalogs=()):
    """Build lexical ballot inputs from the exact admitted bodies and passages."""
    from .corpus_source_search import terms
    from .native_source_catalog import RECAP_AUTHORITY_SELECTOR, SELECTOR

    from collections import Counter
    import re

    catalogs, candidates = [], []
    query = set(terms(user_text))
    frequency = Counter()
    eligible_count = 0
    retained_selectors = {
        (row.source.artifact.source_artifact_id, row.source.revision.source_revision_id): row.selector_policy
        for row in retained_catalogs if not isinstance(row, NativePublishedRecapCatalogV1)
    }

    def record(catalog, section, text):
        nonlocal eligible_count
        words = Counter(re.findall(r"\w+", text.casefold()))
        matched = tuple(sorted(query & words.keys()))
        eligible = section.byte_start != 0 or section.byte_end != catalog.body_bytes
        if eligible:
            eligible_count += 1
            frequency.update(matched)
        if matched:
            candidates.append((catalog.catalog_sha256, section.section_id, matched, words, eligible))

    for member in capture.members:
        artifact = member.artifact
        key = (artifact.source_artifact_id, member.revision.source_revision_id)
        body = capture.bodies[key]
        selector = retained_selectors.get(key)
        if selector is None:
            selector = (RECAP_AUTHORITY_SELECTOR
                        if artifact.source_classification == "dungeonbuddy.source:session_recap"
                        else SELECTOR)
        catalog = build_native_body_catalog(authority, member, body, selector_policy=selector)
        catalogs.append(catalog)
        for section in catalog.sections:
            if is_corpus_metadata_section(catalog, section):
                continue
            record(catalog, section, body[section.char_start:section.char_end])
    for catalog, excerpt in capture.published_recaps:
        if catalog.authority != authority:
            raise ValueError("Published recap discovery differs from its exact source authority")
        verify_published_recap_excerpt(catalog, excerpt)
        catalogs.append(catalog)
        record(catalog, excerpt.section, excerpt.text)

    def score(candidate):
        _, _, matched, words, _ = candidate
        return score_source_match(words, matched, frequency, eligible_count)

    scored = sorted((c for c in candidates if c[-1]), key=lambda c: (-score(c), c[0], c[1]))
    ranks = {(catalog, section): i for i, (catalog, section, *_) in enumerate(scored, 1)}
    matches = [NativeBodySectionMatchV1(catalog_sha256=catalog, section_id=section,
        matched_terms=matched, distinctiveness_rank=ranks.get((catalog, section)))
        for catalog, section, matched, _, _ in candidates]
    return tuple(catalogs), tuple(matches)


def observe_body_search_locked(turn, *, event_id, authorization_event_id, capture, _admitted_pending_owner=None):
    """Settle detached Core discovery against its original committed grant."""
    _, execution, authority = _source_read_owner(turn, _admitted_pending_owner)
    prior = _prior_event(execution, event_id, NativeBodySearchObservedV1,
        authorization_event_id=authorization_event_id)
    grant = next((event for event in execution.events if isinstance(event,
        (NativeBodySearchAuthorizedV1, NativeInitialSourceSearchAuthorizedV1, NativePlanRequestSearchAuthorizedV1))
        and event.event_id == authorization_event_id), None)
    if grant is None:
        raise ValueError("Native source search lacks its current durable authorization")
    query_text = lexical_query_text(execution, turn.user_text)
    query_sha256 = sha256(query_text.encode()).hexdigest()
    if query_sha256 != grant.query_sha256:
        raise ValueError("Native source search query differs from its grant")
    if prior is None:
        if type(grant) is NativePlanRequestSearchAuthorizedV1:
            validate_request_source_search(execution, grant)
            from . import types as t
            if any(isinstance(e, t.ProviderAttemptAuthorizedEventV1) for e in execution.events[grant.sequence + 1:]):
                raise ValueError('Request source discovery cannot resume after provider dispatch')
        elif type(grant) is NativeInitialSourceSearchAuthorizedV1:
            from .native_retrieval import NativeRetrievalAuthorizedV1
            validate_initial_source_search(execution, grant)
            if any(isinstance(event, NativeRetrievalAuthorizedV1) for event in execution.events[grant.sequence + 1:]):
                raise ValueError("Initial source discovery cannot resume after retrieval started")
        elif _selected_controller(turn, native_corpus_search_handle(grant.query_sha256),
                                  execution=execution) != grant.provider_attempt_id:
            raise ValueError("Native source search lacks its current durable authorization")
        if any(isinstance(event, NativeBodySearchObservedV1) and event.authorization_event_id == grant.event_id
                for event in execution.events):
            raise ValueError("Native source search already has an observation; reuse its receipt")
    if type(capture) is not NativeCorpusCapture:
        raise ValueError("Native source observation requires its detached Core capture")
    from .native_execution import uses_build_source_observation
    pending = uses_build_source_observation(execution)
    if capture.authority != authority and (not pending
            or capture.authority.model_dump(mode='json', exclude={'acquisition_epoch'})
                != authority.model_dump(mode='json', exclude={'acquisition_epoch'})
            or capture.authority.acquisition_epoch < authority.acquisition_epoch):
        raise ValueError("Native source capture differs from its frozen authority")
    catalog_authority = capture.authority if pending else authority
    prepared = capture.lexical_search
    if (prior is None and prepared is not None and catalog_authority == capture.authority
            and prepared[0] == query_sha256):
        _, catalogs, matches = prepared
    else:
        catalogs, matches = score_native_body_search(capture, catalog_authority, query_text,
            retained_catalogs=prior.catalogs if prior is not None else ())
    result = NativeBodySearchObservedV1(event_id=event_id,
        sequence=len(execution.events) if prior is None else prior.sequence,
        authorization_event_id=grant.event_id, catalogs=tuple(catalogs), matches=tuple(matches),
        unavailable_source_count=capture.unavailable_source_count,
        published_recaps_incomplete=capture.published_recaps_incomplete,
        event_passage_projection=_event_passage_projection(capture, catalogs))
    if prior is not None and result != prior:
        raise ValueError("Native source search replay changed its recorded outcome")
    return result


def _body_catalog(execution, search_event_id, catalog_sha256):
    search = next((event for event in execution.events if isinstance(event, NativeBodySearchObservedV1)
        and event.event_id == search_event_id), None)
    catalog = next((row for row in search.catalogs if row.catalog_sha256 == catalog_sha256), None) if search else None
    if catalog is None:
        raise ValueError("Selected native source catalog is unavailable")
    return catalog


def _body_handle(catalog, retrieval_kind, section_id):
    catalog_sha256 = catalog.catalog_sha256
    if retrieval_kind == "section":
        section = next((row for row in catalog.sections if row.section_id == section_id), None)
        if section is None:
            raise ValueError("Selected native body section is unavailable")
        if section.byte_start == 0 and section.byte_end == catalog.body_bytes:
            raise ValueError("Whole-body exposure requires an explicit full-document decision")
        handle = native_body_handle(catalog_sha256, section_id)
    elif (retrieval_kind == "full_document" and section_id is None
            and not isinstance(catalog, NativePublishedRecapCatalogV1)):
        handle = native_full_document_handle(catalog_sha256)
    else:
        raise ValueError("Native body read requires an explicit section or full-document selector")
    return handle


def _current_body_selection(turn, execution):
    from .native_context import SurfaceNativeContextReceiptV1
    from .native_execution import uses_build_source_observation
    from .native_retrieval import _current_selection_from_execution
    from .plan_jev_decision import current_selection

    # The locked read producer has already admitted this execution in _owner.
    if (type(turn.graph_context_receipt) is SurfaceNativeContextReceiptV1
            or uses_build_source_observation(execution)):
        return _current_selection_from_execution(execution)
    return current_selection(turn)


def selected_body_extents(handles, selected, covered, offered):
    """Plan one ordered extent group after the leading covered reads."""
    first = handles[0]
    if first.startswith('native-full-document:'):
        return 'full_document', ((first, first.removeprefix('native-full-document:'), None),), ()

    def extent(handle):
        digest, section = handle.removeprefix('native-body:').split(':', 1)
        return handle, digest, section

    extents = [extent(first)]
    skipped = []
    if native_full_document_handle(extents[0][1]) not in selected:
        following = selected[selected.index(first) + 1:]
        for handle, expected in zip(handles[1:], following):
            if handle != expected or not handle.startswith('native-body:'):
                break
            if covered(handle):
                if not covered(handle, current_selection_only=True):
                    break
                skipped.append(handle)
                continue
            if handle not in offered:
                break
            row = extent(handle)
            if native_full_document_handle(row[1]) in selected:
                break
            extents.append(row)
    return 'section', tuple(extents), tuple(skipped)


def _body_group(execution, grants, *, current):
    """Bind an ordered run of unread extents to one selection and its exact catalogs."""
    from . import types as t
    if not grants or len({g.event_id for g in grants}) != len(grants):
        raise ValueError('Native body group repeats a grant')
    first = grants[0]
    if any((g.search_event_id, g.provider_attempt_id)
            != (first.search_event_id, first.provider_attempt_id) for g in grants):
        raise ValueError('Native body group requires the same search and controller')
    catalogs = tuple(_body_catalog(execution, g.search_event_id, g.catalog_sha256) for g in grants)
    handles = [_body_handle(c, g.retrieval_kind, g.section_id) for c, g in zip(catalogs, grants, strict=True)]
    if len(set(handles)) != len(handles):
        raise ValueError('Native body group repeats a selected extent')
    choices = [e for e in execution.events if isinstance(e, t.PlanJevRetrievalSelectionV1)
        and e.controller_attempt_id == first.provider_attempt_id and e.operation == 'select_candidates']
    if len(choices) != 1:
        raise ValueError('Native body group lacks its exact producing selection')
    selection = choices[0]
    if current is not None:
        if current.operation != 'select_candidates' or any(h not in current.selected_handles for h in handles):
            raise ValueError("Native body acquisition was not selected by the current controller")
        if current.controller_attempt_id != selection.controller_attempt_id:
            raise ValueError('Native body group changed its current controller')
    positions = [selection.selected_handles.index(h) for h in handles]
    if positions != list(range(positions[0], positions[0] + len(positions))):
        from .native_execution import NativePlanActionV2, NativePlanActionV3

        selected_slice = selection.selected_handles[positions[0]:positions[-1] + 1]
        granted = set(handles)
        action = getattr(getattr(execution, 'policy', None), 'action', None)
        require_passage = type(action) in (NativePlanActionV2, NativePlanActionV3)
        # Recheck against the original prefix, including when settling or replaying
        # the group. Its own outcomes cannot supply missing admission evidence.
        if positions != sorted(positions) or any(
                not selected_batch_covering_reads(execution, selection, handle, before_sequence=first.sequence,
                    require_passage=require_passage, current_selection_only=True)
                for handle in selected_slice if handle not in granted):
            raise ValueError('Native body group must follow selected order across only covered sections')
    if len(grants) > 1 and (any(g.retrieval_kind != 'section' for g in grants)
            or any(native_full_document_handle(g.catalog_sha256) in selection.selected_handles for g in grants)):
        raise ValueError('Full-document coverage is a native body group boundary')
    return catalogs, selection


def authorize_body_reads_locked(turn, *, grants, _admitted_pending_owner=None):
    """Commit every extent grant before physical capture."""
    _, execution, _ = _source_read_owner(turn, _admitted_pending_owner)
    return _authorize_body_reads(execution, _current_body_selection(turn, execution), grants)


def _authorize_body_reads(execution, current, grants):
    fields = {'event_id', 'search_event_id', 'catalog_sha256', 'retrieval_kind', 'section_id'}
    if type(grants) is not tuple or not grants or any(type(g) is not dict or set(g) != fields for g in grants):
        raise ValueError('Native body grants require a nonempty closed group')
    proposed = tuple(NativeBodyReadAuthorizedV1(**g, sequence=len(execution.events) + i,
        provider_attempt_id=current.controller_attempt_id)
        for i, g in enumerate(grants))
    priors = tuple(_prior_event(execution, g['event_id'], NativeBodyReadAuthorizedV1,
        **{k: v for k, v in g.items() if k != 'event_id'}) for g in grants)
    if any(priors):
        if (not all(priors) or any(prior.provider_attempt_id != grant.provider_attempt_id
                for prior, grant in zip(priors, proposed, strict=True))
                or [g.sequence for g in priors] != list(range(priors[0].sequence, priors[0].sequence + len(priors)))):
            raise ValueError('Native body group replay is partial, reordered or cross-controller')
        _body_group(execution, priors, current=current)
        return priors
    _body_group(execution, proposed, current=current)
    observed = {e.authorization_event_id for e in execution.events if type(e) is NativeBodyReadObservedV1}
    if any(type(e) is NativeBodyReadAuthorizedV1 and e.event_id not in observed for e in execution.events):
        raise ValueError('Native body group has an unresolved capture; automatic replay is forbidden')
    return proposed


def _body_observation(auth, catalog, text, *, event_id, sequence):
    excerpt, failure = None, "native_body_unavailable"
    if text is not None:
        try:
            if isinstance(catalog, NativePublishedRecapCatalogV1):
                excerpt = published_recap_excerpt(catalog, text)
            elif auth.retrieval_kind == 'full_document':
                excerpt = select_native_full_document(catalog, text)
            else:
                excerpt = select_native_body_excerpt(catalog, text, auth.section_id)
            failure = None
        except (ValueError, UnicodeError):
            failure = "native_body_integrity_error"
    return NativeBodyReadObservedV1(event_id=event_id, sequence=sequence,
        authorization_event_id=auth.event_id, excerpt=excerpt, failure_code=failure)


@dataclass(frozen=True, slots=True)
class NativeBodyCapture:
    """In-process material from the existing Core reader for a committed group."""

    authority: NativeCorpusAuthorityV1
    member: NativeCorpusMemberV1
    text: str | None


def observe_body_reads_locked(turn, *, reads, read=None, capture=None, _admitted_pending_owner=None):
    """Settle a batch of exact extents, or its known prefix after interrupted I/O."""
    if (read is None) == (capture is None):
        raise ValueError('Native body observation requires exactly one capture owner')
    _, execution, authority = _source_read_owner(turn, _admitted_pending_owner)
    if (type(reads) is not tuple or not reads
            or any(type(r) is not dict or set(r) != {'event_id', 'authorization_event_id'} for r in reads)
            or any(type(v) is not UUID for r in reads for v in r.values())
            or len({r['event_id'] for r in reads}) != len(reads)
            or len({r['authorization_event_id'] for r in reads}) != len(reads)):
        raise ValueError('Native body observations require a nonempty unique closed group')
    command = tuple((r['event_id'], r['authorization_event_id']) for r in reads)
    priors = tuple(_prior_event(execution, r['event_id'], NativeBodyReadObservedV1,
        authorization_event_id=r['authorization_event_id']) for r in reads)
    by_id = {e.event_id: e for e in execution.events if type(e) is NativeBodyReadAuthorizedV1}
    grants = tuple(by_id.get(r['authorization_event_id']) for r in reads)
    if any(g is None for g in grants):
        raise ValueError('Native body group lacks durable grants')
    if [g.sequence for g in grants] != list(range(grants[0].sequence, grants[0].sequence + len(grants))):
        raise ValueError('Native body group grants are reordered or not contiguous')
    start, end = grants[0].sequence, grants[-1].sequence + 1
    while start and type(execution.events[start - 1]) is NativeBodyReadAuthorizedV1:
        start -= 1
    while end < len(execution.events) and type(execution.events[end]) is NativeBodyReadAuthorizedV1:
        end += 1
    issued = tuple(execution.events[start:end])
    grouped_capture = type(capture) is tuple
    if grants != issued[:len(grants)] or (not grouped_capture and grants != issued):
        raise ValueError('Native body observations must settle the complete issued group')
    current = None if any(priors) else _current_body_selection(turn, execution)
    catalogs, _ = _body_group(execution, issued, current=current)
    members = {catalog.catalog_sha256: catalog.source for catalog in catalogs}
    if grouped_capture:
        known = tuple(members)[:len(capture)]
        if (not capture or len(capture) != len(known) or any(
                type(material) is not NativeBodyCapture or material.authority != authority
                or material.member != members[key] for key, material in zip(known, capture, strict=True))):
            raise ValueError('Native body capture differs from its exact authorized members')
        text_by_catalog = dict(zip(known, (material.text for material in capture), strict=True))
        prefix = next((i for i, g in enumerate(issued) if g.catalog_sha256 not in text_by_catalog), len(issued))
        if len(reads) != prefix:
            raise ValueError('Native body observations must settle the complete captured prefix')
        texts = tuple(text_by_catalog[g.catalog_sha256] for g in grants)
        if any(text is not None and not isinstance(text, str) for text in texts):
            raise ValueError('Native body owner must return verified text or explicit unavailability')
    elif len(members) != 1:
        raise ValueError('Native body group requires detached captures for multiple members')
    group_ids = {g.event_id for g in issued}
    observations = tuple(e for e in execution.events
        if type(e) is NativeBodyReadObservedV1 and e.authorization_event_id in group_ids)
    if any(priors):
        if priors != observations:
            raise ValueError('Native body observation replay is partial or reordered')
        if grouped_capture and any(
                _body_observation(grant, catalog, text, event_id=prior.event_id, sequence=prior.sequence) != prior
                for grant, catalog, text, prior in zip(grants, catalogs[:len(grants)], texts, priors, strict=True)):
            raise ValueError('Native body observation replay changed a stored outcome')
        return priors
    if observations:
        raise ValueError('Native body group already has an observation; reuse its receipt')
    if not grouped_capture:
        member = catalogs[0].source
        if capture is not None:
            if (type(capture) is not NativeBodyCapture or capture.authority != authority
                    or capture.member != member):
                raise ValueError('Native body capture differs from its exact authorized member')
            text = capture.text
        else:
            text = read(deepcopy(authority), deepcopy(member))
        if text is not None and not isinstance(text, str):
            raise ValueError('Native body owner must return verified text or explicit unavailability')
        texts = (text,) * len(grants)
    if reads != tuple(dict(event_id=eid, authorization_event_id=aid) for eid, aid in command):
        raise ValueError('Native body group command changed during physical capture')
    return tuple(_body_observation(g, catalog, text, event_id=eid, sequence=len(execution.events) + i)
        for i, (g, catalog, text, (eid, _)) in enumerate(zip(grants, catalogs[:len(grants)], texts, command, strict=True)))


def _source_read_owner(turn, admitted_pending_owner):
    from .build_pending_native import read_source_authority

    with storage_phase("native_source_event_owner"):
        if admitted_pending_owner is None:
            receipt, execution = _owner(turn)
        else:
            receipt, execution, settlement = admitted_pending_owner
    with storage_phase("native_source_event_authority"):
        authority = (read_source_authority(receipt, execution) if admitted_pending_owner is None
                     else settlement.source_authority)
        if not isinstance(authority, NativeCorpusAuthorityV1):
            raise ValueError("Native body acquisition requires its available frozen source authority")
    return receipt, execution, authority


@storage_phase("native_source_event_selection")
def _direct_source_selection(turn, execution):
    from .build_pending_native import read_selection
    from .native_execution import SurfaceNativeExecutionV1, uses_build_source_observation
    from .native_retrieval import _current_selection_from_execution

    if type(execution) is SurfaceNativeExecutionV1 or uses_build_source_observation(execution):
        return _current_selection_from_execution(execution)
    return read_selection(turn)


def authorize_direct_sources_locked(turn, *, grants, _admitted_pending_owner=None):
    """Authorize one consecutive batch under the same acknowledged selection."""
    from .native_corpus import NativeDirectSourceAuthorizedV1, native_direct_source_handle
    from .native_context import SurfaceNativeContextReceiptV1
    from .native_execution import uses_build_source_observation

    receipt, execution, authority = _source_read_owner(turn, _admitted_pending_owner)
    if type(receipt) is not SurfaceNativeContextReceiptV1 and not uses_build_source_observation(execution):
        raise ValueError("Direct source selection requires its actual native owner")
    fields = {"event_id", "source_artifact_id", "source_revision_id", "content_sha256"}
    if not isinstance(grants, tuple) or not grants or any(
        type(row) is not dict or set(row) - {"presentation_name"} != fields for row in grants
    ):
        raise ValueError("Direct source grants require a nonempty closed batch")
    handles = [native_direct_source_handle(authority,
        row["source_artifact_id"], row["source_revision_id"], row["content_sha256"]) for row in grants]
    if len({row["event_id"] for row in grants}) != len(grants) or len(set(handles)) != len(handles):
        raise ValueError("Direct source batch repeats a grant or source")
    selection = _direct_source_selection(turn, execution)
    if selection.operation != "select_candidates" or any(handle not in selection.selected_handles for handle in handles):
        raise ValueError("Direct source batch differs from its acknowledged selection")
    positions = [selection.selected_handles.index(handle) for handle in handles]
    if positions != list(range(positions[0], positions[0] + len(positions))):
        raise ValueError("Direct source batch is not consecutive in its selected order")
    priors = [_prior_event(execution, row["event_id"], NativeDirectSourceAuthorizedV1,
        **{key: value for key, value in row.items() if key != "event_id"}) for row in grants]
    if any(priors):
        if (not all(priors) or any(prior.provider_attempt_id != selection.controller_attempt_id for prior in priors)
                or [prior.sequence for prior in priors] != list(range(priors[0].sequence, priors[0].sequence + len(priors)))):
            raise ValueError("Direct source batch replay is partial, reordered or belongs to another controller")
        return tuple(priors)
    return tuple(NativeDirectSourceAuthorizedV1(**row, sequence=len(execution.events) + index,
        provider_attempt_id=selection.controller_attempt_id, authority=authority)
        for index, row in enumerate(grants))


def observe_direct_source_locked(turn, *, event_id, authorization_event_id, read):
    from .native_corpus import NativeDirectSourceAuthorizedV1, NativeDirectSourceObservedV1, native_direct_source_handle
    from .native_context import SurfaceNativeContextReceiptV1
    from .native_execution import uses_build_source_observation
    from .build_pending_native import read_source_authority
    receipt, execution = _owner(turn, require_source=True)
    if type(receipt) is not SurfaceNativeContextReceiptV1 and not uses_build_source_observation(execution):
        raise ValueError("Direct source selection requires its actual native owner")
    authority = read_source_authority(receipt, execution)
    prior = _prior_event(execution, event_id, NativeDirectSourceObservedV1,
        authorization_event_id=authorization_event_id)
    if prior is not None:
        return prior
    auth = next((event for event in execution.events if isinstance(event, NativeDirectSourceAuthorizedV1)
        and event.event_id == authorization_event_id), None)
    if auth is None or auth.authority != authority or _selected_controller(turn, native_direct_source_handle(auth.authority,
            auth.source_artifact_id, auth.source_revision_id, auth.content_sha256)) != auth.provider_attempt_id:
        raise ValueError("Direct source read lacks its current durable selection")
    if any(isinstance(event, NativeDirectSourceObservedV1)
            and event.authorization_event_id == authorization_event_id for event in execution.events):
        raise ValueError("Direct source selection already has an observation; reuse its receipt")
    result = read(deepcopy(auth))
    catalog, excerpt = result if result is not None else (None, None)
    return NativeDirectSourceObservedV1(event_id=event_id, sequence=len(execution.events),
        authorization_event_id=auth.event_id, catalog=catalog, excerpt=excerpt,
        failure_code=None if result is not None else "native_body_unavailable")


def following_lexical_grant_id(last_observation_id):
    """Identify the lexical grant committed with an exact direct observation group."""
    return uuid5(last_observation_id, 'buddy-native-lexical-after-direct')


def _following_passage_grant_id(last_observation_id, index):
    return uuid5(last_observation_id, f'buddy-native-passage-after-direct-{index}')


def following_passage_grants(events, last_observation):
    """Return the grants in the exact mixed append after this observation."""
    grants = []
    for sequence in range(last_observation.sequence + 1, len(events)):
        grant = events[sequence]
        if (type(grant) is not NativeBodyReadAuthorizedV1
                or grant.event_id != _following_passage_grant_id(last_observation.event_id, len(grants))):
            break
        grants.append(grant)
    return tuple(grants)


def _authorize_following_passages(execution, selection, following_handles, outcomes, replay):
    from functools import partial
    from .native_execution import NativePlanActionV2, NativePlanActionV3

    prior = following_passage_grants(execution.events, outcomes[-1]) if replay else ()
    # Append references only. No Turn reconstruction, decoding, or copy of old events.
    next_sequence = outcomes[-1].sequence + 1
    prefix = execution.model_copy(update={'events': (
        execution.events[:next_sequence] if replay else [*execution.events, *outcomes]
    )})
    require_passage = type(getattr(execution.policy, 'action', None)) in (NativePlanActionV2, NativePlanActionV3)
    covered = partial(selected_batch_covering_reads, prefix, selection, require_passage=require_passage)
    for index, handle in enumerate(following_handles):
        if not covered(handle):
            break
    else:
        if prior:
            raise ValueError('Combined passage replay differs from its original grants')
        return ()
    search = next((event for event in prefix.events if isinstance(event, NativeBodySearchObservedV1)), None)
    if search is None:
        raise ValueError('Following passage grants require their observed search catalog')
    _, extents, _ = selected_body_extents(following_handles[index:], selection.selected_handles, covered,
        set(following_handles))
    grants = tuple(dict(event_id=_following_passage_grant_id(outcomes[-1].event_id, index),
        search_event_id=search.event_id, catalog_sha256=digest, retrieval_kind='section', section_id=section)
        for index, (_, digest, section) in enumerate(extents))
    proposed = _authorize_body_reads(prefix, selection, grants)
    if replay and prior != proposed:
        raise ValueError('Combined passage replay differs from its original grants')
    return proposed


def observe_direct_sources_locked(turn, *, reads, authorize_following_search=False, following_passage_handles=(),
                                  _admitted_pending_owner=None):
    """Settle a committed direct group, or its known prefix after a read error."""
    from .native_corpus import NativeDirectSourceAuthorizedV1, NativeDirectSourceObservedV1, native_direct_source_handle

    fields = {'event_id', 'authorization_event_id', 'result'}
    if (type(authorize_following_search) is not bool or type(following_passage_handles) is not tuple
            or any(type(h) is not str or not h.startswith('native-body:') for h in following_passage_handles)
            or (authorize_following_search and following_passage_handles)
            or type(reads) is not tuple or not reads
            or any(type(row) is not dict or set(row) != fields for row in reads)):
        raise ValueError('Direct source outcomes require a nonempty closed group')
    event_ids = [row['event_id'] for row in reads]
    auth_ids = [row['authorization_event_id'] for row in reads]
    if any(type(value) is not UUID for value in event_ids + auth_ids) or (
            len(set(event_ids)) != len(reads) or len(set(auth_ids)) != len(reads)):
        raise ValueError('Direct source outcomes repeat or change an event identity')
    receipt, execution, authority = _source_read_owner(turn, _admitted_pending_owner)
    selection = _direct_source_selection(turn, execution)
    events = {event.event_id: event for event in execution.events}
    grants = tuple(events.get(auth_id) for auth_id in auth_ids)
    if selection.operation != 'select_candidates' or any(
            type(grant) is not NativeDirectSourceAuthorizedV1
            or grant.authority != authority
            or grant.provider_attempt_id != selection.controller_attempt_id
            or native_direct_source_handle(authority, grant.source_artifact_id,
                grant.source_revision_id, grant.content_sha256) not in selection.selected_handles for grant in grants):
        raise ValueError('Direct source outcomes differ from their current durable selection')

    start = grants[0].sequence
    if ([grant.sequence for grant in grants] != list(range(start, start + len(grants)))
            or (start and type(execution.events[start - 1]) is NativeDirectSourceAuthorizedV1)):
        raise ValueError('Direct source outcomes must follow their issued group in order')
    previous = {event.authorization_event_id: event for event in execution.events
                if type(event) is NativeDirectSourceObservedV1}
    first_sequence = (previous[auth_ids[0]].sequence if auth_ids[0] in previous else len(execution.events))
    outcomes = []
    for index, (row, auth_id) in enumerate(zip(reads, auth_ids, strict=True)):
        result = row['result']
        catalog, excerpt = result if result is not None else (None, None)
        event_id = row['event_id']
        outcome = NativeDirectSourceObservedV1(event_id=event_id, sequence=first_sequence + index,
            authorization_event_id=auth_id, catalog=catalog, excerpt=excerpt,
            failure_code=None if result is not None else 'native_body_unavailable')
        if (auth_id in previous and previous[auth_id] != outcome
                or event_id in events and events[event_id] != outcome):
            raise ValueError('Direct source outcome differs from its original receipt')
        outcomes.append(outcome)
    replay = auth_ids[0] in previous
    if any((auth_id in previous) != replay for auth_id in auth_ids):
        raise ValueError('Direct source outcome replay is only valid for the settled prefix')
    if not authorize_following_search and not following_passage_handles and not replay:
        return tuple(outcomes)

    end = start + len(grants)
    while end < len(execution.events) and type(execution.events[end]) is NativeDirectSourceAuthorizedV1:
        end += 1
    last_prior = previous.get(execution.events[end - 1].event_id)
    if not authorize_following_search and not following_passage_handles:
        if last_prior is not None and following_lexical_grant_id(last_prior.event_id) in events:
            raise ValueError('Combined direct observation replay requires its lexical grant')
        if last_prior is not None and following_passage_grants(execution.events, last_prior):
            raise ValueError('Combined direct observation replay requires its passage grants')
        return tuple(outcomes)
    if end != start + len(grants):
        raise ValueError('A following grant requires the complete direct observation group')

    last_grant = grants[-1]
    last_handle = native_direct_source_handle(authority, last_grant.source_artifact_id,
        last_grant.source_revision_id, last_grant.content_sha256)
    next_position = selection.selected_handles.index(last_handle) + 1
    if following_passage_handles:
        if tuple(selection.selected_handles[next_position:next_position + len(following_passage_handles)]) != following_passage_handles:
            raise ValueError('Passage grants must immediately follow the direct group in the same selection')
        if replay and following_lexical_grant_id(outcomes[-1].event_id) in events:
            raise ValueError('Combined direct observation replay requires its lexical grant')
        return (*outcomes, *_authorize_following_passages(execution, selection, following_passage_handles, outcomes, replay))

    search = _authorize_body_search(turn, receipt, execution, authority, following_lexical_grant_id(event_ids[-1]))
    next_sequence = first_sequence + len(outcomes)
    if (len(selection.selected_handles) <= next_position
            or selection.selected_handles[next_position] != native_corpus_search_handle(search.query_sha256)
            or search.provider_attempt_id != selection.controller_attempt_id):
        raise ValueError('Lexical grant must immediately follow the direct group in the same selection')
    if (search.event_id in events) != replay or (replay and search.sequence != next_sequence):
        raise ValueError('Direct observation and lexical grant replay is partial or reordered')
    return (*outcomes, search.model_copy(update={'sequence': next_sequence}))
