"""Authenticated historical native source-clause opening, never current-head fallback."""

from application_state.agent_conversation import AgentConversationService
from application_state.agent_conversation.native_statement_answer import (
    NativeStatementCompletionV1,
)
from .native_statement_answer_context import build_frame
from .agent_source_passages import SourcePassageOpenError
from application_state.agent_conversation.rules_authority_reads import MixedCompletedTurnV1
from apps.live_control_server.models.native_statement_answers import (
    NativeStatementClauseReadV1,
)


def open_clause(*, world_id, turn_id, citation_index, principal, service=None):
    if (
        isinstance(citation_index, bool)
        or not isinstance(citation_index, int)
        or citation_index < 0
    ):
        raise SourcePassageOpenError("native_clause_selector_invalid", 422)
    turn = (service or AgentConversationService()).inspect_turn(
        world_id=world_id, turn_id=turn_id
    )
    from application_state.agent_conversation import types as t
    if isinstance(turn,MixedCompletedTurnV1):
        if turn.base_projection.kind != 'approved':
            raise SourcePassageOpenError('native_clause_completion_unavailable',404)
        turn=turn.base_projection.turn
    if isinstance(turn.graph_context_receipt, (t.PlanNativeContextReceiptV1, t.SurfaceNativeContextReceiptV1,
            t.BuildPendingContextReceiptV1)):
        return _open_plan_clause(turn, world_id, turn_id, citation_index, principal)
    if (
        turn.world_id != world_id
        or turn.turn_id != turn_id
        or turn.status != "completed"
        or not isinstance(turn.completion, NativeStatementCompletionV1)
    ):
        raise SourcePassageOpenError("native_clause_completion_unavailable", 404)
    if citation_index >= len(turn.completion.native_clause_citations):
        raise SourcePassageOpenError("native_clause_not_found", 404)
    citation = turn.completion.native_clause_citations[citation_index]
    receipt = turn.graph_context_receipt
    try:
        # Core reauthorizes at the original exact R, not the current World head.
        current = build_frame(receipt.selection, principal)
        if current != receipt.frame:
            raise ValueError(
                "Pinned native context no longer admits the original complete support"
            )
        support = next(
            s for s in current.supports if s.statement_id == citation.statement_id
        )
        if (
            support.source_artifact_id != citation.source_artifact_id
            or support.source_revision_id != citation.source_revision_id
            or support.source_body_sha256 != citation.body_sha256
            or support.clause_start_byte != citation.start_byte
            or support.clause_end_byte != citation.end_byte
            or support.clause_sha256 != citation.clause_sha256
        ):
            raise ValueError("Native citation differs from original source clause")
    except (ValueError, TypeError, KeyError, AttributeError, StopIteration) as exc:
        raise SourcePassageOpenError(
            "native_clause_access_or_bytes_unavailable", 409
        ) from exc
    return NativeStatementClauseReadV1(
        world_id=world_id,
        turn_id=str(turn_id),
        citation_index=citation_index,
        citation=citation,
        content=support.clause_text,
    )


def _reopen_record(context, grant, identity, principal, *, assertion, authored_cache=None):
    from application_state.agent_conversation.authored_graph_references import BuildAuthoredReferenceAuthorizedV2
    from .native_graph_reads import read_authored_reference, read_selected
    if isinstance(grant, BuildAuthoredReferenceAuthorizedV2):
        cache = {} if authored_cache is None else authored_cache
        key = grant.event_id, assertion
        if key not in cache:
            cache[key] = read_authored_reference(context, grant, principal, historical_view=assertion)
        support = cache[key]
        reads = support.assertion_reads if assertion else support.statement_reads
        return next(read for read in reads if
            (read.assertion.assertion_id if assertion else read.support.statement_id) == identity)
    ids = 'assertion_ids' if assertion else 'statement_ids'
    reopened, unavailable = read_selected(
        context, grant.model_copy(update={ids: (identity,)}), principal, historical_view=assertion,
    )
    if unavailable or len(reopened) != 1:
        raise ValueError('Pinned native record no longer admits the original support')
    return reopened[0]


def _citation_context(turn, principal, *, support_only=True):
    from application_state.agent_conversation.native_execution import effective_native_query
    from .native_graph_reads import reopen_context
    return reopen_context(effective_native_query(turn.graph_context_receipt, turn.graph_context_execution),
                          principal, support_only=support_only)


def _retained_record(turn, citation):
    """Match the exact read and its original grant without fetching source bodies."""
    from application_state.agent_conversation import native_plan_assertions as assertions
    from application_state.agent_conversation import native_plan_statements as statements
    from application_state.agent_conversation.authored_graph_references import BuildAuthoredReferenceAuthorizedV2
    from application_state.agent_conversation.native_statement_answer import NativeStatementClauseCitationV1

    execution = turn.graph_context_execution
    clause = isinstance(citation, NativeStatementClauseCitationV1)
    if clause:
        identity = citation.statement_id
        grant_type = statements.NativePlanStatementReadAuthorizedV1
        observed, read = next((event, row) for event, row in statements.selected_read_records(execution)
                              if row.support.statement_id == identity)
    else:
        identity = citation.assertion_id
        grant_type = assertions.NativePlanAssertionReadAuthorizedV1
        observed, read = next((event, row) for event, row in assertions.selected_read_records(execution)
                              if event.event_id == citation.read_event_id and row.assertion.assertion_id == identity)
    grant = next(e for e in execution.events if isinstance(e, (grant_type, BuildAuthoredReferenceAuthorizedV2))
                 and e.event_id == observed.authorization_event_id)
    return grant, identity, read, clause


def _verified_record(context, original, authored_cache=None):
    from application_state.agent_conversation import native_plan_assertions as assertions

    grant, identity, read, clause = original
    reopened = _reopen_record(context, grant, identity, context.principal, assertion=not clause,
                              authored_cache=authored_cache)
    retained = (assertions.compact_assertion_read(reopened)
                if type(read) is assertions.NativePlanAssertionReadV2 else reopened)
    if retained != read:
        raise ValueError("Pinned native record no longer admits the original support")
    return reopened


def revision_readers(principal):
    """Only the host supplies current source authority for a conversational revision."""
    from ..integrations.dungeonmind.native_corpus_source import cited_workspace_origin, verified_page_successor
    from application_state.agent_conversation.revision_destination import RevisionReaders

    # World access is rechecked by the turn owner before every use.
    return RevisionReaders(
        may_search_pages=lambda world: (getattr(principal, "role", None) == "gm"
                                        and getattr(principal, "managed_world_id", world) == world),
        verify_successor=lambda catalog, page, saved: verified_page_successor(principal, catalog, page, saved),
        native_origin=lambda world, catalog: cited_workspace_origin(world, principal, catalog),
        graph_claim=lambda prior, citations: graph_workspace_claim(prior, citations, principal),
    )


def graph_workspace_claim(turn, citations, principal):
    """Follow only the validated Graph citations of one account, without a new search."""
    from dungeonmind.application.vnext import list_admitted_native_text_sources
    from application_state.agent_conversation.native_plan_assertions import NativeAssertionPdfCitationV1
    from application_state.agent_conversation.native_statement_answer import NativeStatementClauseCitationV1
    from ..integrations.dungeonmind.native_corpus_source import workspace_page_basis

    if not citations:
        return "unavailable"
    if any(isinstance(c, NativeAssertionPdfCitationV1) for c in citations):
        return "unsupported"
    try:
        context = _citation_context(turn, principal, support_only=False)
        authority = context.query.authority
        evidence = set()
        spans = []
        records = {}
        for c in citations:
            if (turn.world_id != c.managed_world_id or c.managed_world_id != authority.managed_world_id
                    or c.native_world_id != authority.native_world_id or c.read_revision_id != authority.revision_id):
                return "unavailable"
            clause = isinstance(c, NativeStatementClauseCitationV1)
            key = (c.statement_id,) if clause else (c.read_event_id, c.assertion_id)
            if key not in records:
                records[key] = _retained_record(turn, c)
            record = records[key][2]
            if clause:
                support = record.support
                evidence.add(support.payload["proof"]["evidence_ref_id"])
                location = (support.source_artifact_id, support.source_revision_id, support.source_body_sha256,
                            support.clause_start_byte, support.clause_end_byte, support.clause_sha256)
            else:
                span = next(s for s in record.spans if s.evidence_ref_id == c.evidence_ref_id)
                evidence.add(span.evidence_ref_id)
                location = (span.source_artifact_id, span.source_revision_id, span.body_sha256,
                            span.start_byte, span.end_byte, span.span_sha256)
            if location != (c.source_artifact_id, c.source_revision_id, c.body_sha256,
                            c.start_byte, c.end_byte, c.clause_sha256 if clause else c.span_sha256):
                return "unavailable"
            spans.append((c.start_byte, c.end_byte))
        catalog = list_admitted_native_text_sources(context.pinned[1], evidence_ref_ids=tuple(sorted(evidence)))
        if not catalog.complete or len(catalog.sources) != 1:
            return "unavailable"
        entry, = catalog.sources
        if set(entry.evidence_ref_ids) != evidence or any(
            (c.source_artifact_id, c.source_revision_id, c.body_sha256) != (
                entry.source_artifact.source_artifact_id, entry.source_revision.source_revision_id,
                entry.source_revision.content_sha256) for c in citations
        ):
            return "unavailable"
        basis = workspace_page_basis(entry.origin, entry.source_artifact, entry.source_revision)
        if basis == "recap":
            return basis
        if basis is None:
            return "unsupported"
        # Only editable workspace evidence warrants opening the retained grant.
        authored = {}
        for original in records.values():
            _verified_record(context, original, authored)
        return basis, spans
    except (ValueError, TypeError, KeyError, AttributeError, StopIteration):
        return "unavailable"


def _open_plan_clause(turn, world_id, turn_id, citation_index, principal):
    from application_state.agent_conversation import types as t
    if (turn.world_id != world_id or turn.turn_id != turn_id or turn.status != 'completed'
            or not isinstance(turn.completion, (t.SurfaceEvidenceCompletionV6,t.SurfaceNativeCompletionV1))):
        raise SourcePassageOpenError('native_clause_completion_unavailable', 404)
    if citation_index >= len(turn.completion.native_clause_citations):
        raise SourcePassageOpenError('native_clause_not_found', 404)
    citation = turn.completion.native_clause_citations[citation_index]
    try:
        read = _verified_record(_citation_context(turn, principal), _retained_record(turn, citation))
    except (ValueError, TypeError, KeyError, AttributeError, StopIteration) as exc:
        raise SourcePassageOpenError('native_clause_access_or_bytes_unavailable', 409) from exc
    return NativeStatementClauseReadV1(world_id=world_id, turn_id=str(turn_id),
        citation_index=citation_index, citation=citation, content=read.support.clause_text)


def open_assertion_source(*, world_id, turn_id, citation_index, principal, service=None):
    from application_state.agent_conversation import types as t
    from apps.live_control_server.models.native_statement_answers import (
        NativeAssertionPdfSourceReadV1, NativeAssertionSourceReadV1,
    )
    from application_state.agent_conversation.native_plan_assertions import NativeAssertionPdfCitationV1
    if isinstance(citation_index, bool) or not isinstance(citation_index, int) or citation_index < 0:
        raise SourcePassageOpenError('native_assertion_selector_invalid', 422)
    turn = (service or AgentConversationService()).inspect_turn(world_id=world_id, turn_id=turn_id)
    if isinstance(turn,MixedCompletedTurnV1):
        if turn.base_projection.kind != 'approved':
            raise SourcePassageOpenError('native_assertion_completion_unavailable',404)
        turn=turn.base_projection.turn
    if (turn.world_id != world_id or turn.turn_id != turn_id or turn.status != 'completed'
            or not isinstance(turn.completion, (t.SurfaceEvidenceCompletionV7,t.SurfaceNativeCompletionV1))):
        raise SourcePassageOpenError('native_assertion_completion_unavailable', 404)
    if citation_index >= len(turn.completion.native_assertion_citations):
        raise SourcePassageOpenError('native_assertion_citation_not_found', 404)
    citation = turn.completion.native_assertion_citations[citation_index]
    try:
        context = _citation_context(turn, principal)
        reopened = _verified_record(context, _retained_record(turn, citation))
        span = next(s for s in reopened.spans if s.evidence_ref_id == citation.evidence_ref_id)
        if isinstance(citation, NativeAssertionPdfCitationV1):
            from base64 import b64encode

            from .native_pdf_evidence import render_admitted_pdf_evidence

            evidence = next(e for e in reopened.evidence if e.evidence_ref_id == citation.evidence_ref_id)
            region, png = render_admitted_pdf_evidence(
                evidence, space_id=citation.native_world_id, load=context.repository.get_native_pdf_source,
            )
            if region != citation.region or region != span.region:
                raise ValueError('Pinned PDF assertion region differs from its citation')
            return NativeAssertionPdfSourceReadV1(
                world_id=world_id, turn_id=str(turn_id), citation_index=citation_index,
                citation=citation, png_base64=b64encode(png).decode('ascii'),
            )
    except (ValueError, TypeError, KeyError, AttributeError, StopIteration) as exc:
        raise SourcePassageOpenError('native_assertion_access_or_bytes_unavailable', 409) from exc
    return NativeAssertionSourceReadV1(world_id=world_id, turn_id=str(turn_id), citation_index=citation_index,
        citation=citation, content=span.text)
