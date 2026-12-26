"""Undo one committed record connection from its exact journal and source proofs."""

from dungeonmind.application.vnext.admission import AlwaysAdmitPolicy
from dungeonmind.application.vnext.errors import KnowledgeStaleParentRevisionError
from dungeonmind.infrastructure.postgres.record_link_undo import (
    RecordLinkChanged,
    withdraw_record_link,
)
from fastapi import HTTPException

from graph_memory.vnext.domain_runtime import DUNGEONBUDDY_POLICY_ID

from . import native_graph_explorer as graph
from . import native_graph_record_admission as admission
from . import native_graph_record_commit as commit
from . import native_graph_record_prepare as preparation
from . import native_graph_record_recovery as recovery


def _require_edge(saved, assertion_id):
    if (
        saved.object_results
        or len(saved.assertion_results) != 1
        or saved.assertion_results[0].semantic_role != "relationship"
        or saved.assertion_results[0].durable_assertion_id != assertion_id
    ):
        raise RecordLinkChanged


def _withdraw(record, identity, bound, principal, assertion_id):
    graph._require_gm(principal)
    request = graph.NativeGraphExplorerConnectRequest.model_validate(record["request"])
    if (
        record["status"] != "committed"
        or record["rejected"] is not None
        or not graph._record_review(record)
    ):
        raise RecordLinkChanged
    database = graph.native.record_database()
    _, head, domain, profile = admission._inspect_head(
        request, principal, bound, database, resuming=True
    )
    if domain.admission_policy_id != DUNGEONBUDDY_POLICY_ID:
        raise ValueError("unexpected admission policy")
    context = admission.RecordWriteContext(head, domain, profile)
    source = preparation._source(record, identity, principal, bound, context)

    def recovered_epoch():
        past = commit._historical(
            record, identity, source, context, database, bound, principal
        )
        _require_edge(past.committed, assertion_id)
        return past.withdrawal_epoch

    try:
        review = recovery._review_from_source(
            record,
            source,
            identity,
            principal,
            bound,
            database,
            domain,
            profile,
            head.graph_schema,
        )
    except recovery.SourceUnavailable:
        # A previous Undo may have committed before its reply was lost.
        return recovered_epoch()

    reader = commit._writer(database, source, review, bound, principal)
    saved = reader.read_prepared_change(review)
    recovery.verify_saved_commit(record, saved)
    _require_edge(saved, assertion_id)
    selection = commit._selection(context, review, saved, record["request"])
    projection = commit._projection(review, context, principal, head.revision_id)

    def authorize(connection, selected, scope):
        graph._require_gm(principal)
        graph._assert_binding(bound, principal)
        return selected == selection and scope == projection

    epoch = withdraw_record_link(
        database,
        selection=selection,
        request=projection,
        expected_epoch=head.source_epoch,
        source=source,
        source_intent=commit._source_intent(review),
        domain_policy=AlwaysAdmitPolicy(policy_id=DUNGEONBUDDY_POLICY_ID),
        authorize=authorize,
    )
    if recovered_epoch() != epoch:
        raise ValueError("source withdrawal differs from receipt")
    return epoch


def withdraw_link(record, identity, bound, principal, assertion_id):
    """The caller holds the journal lock and has matched the requested source node."""
    try:
        try:
            return _withdraw(record, identity, bound, principal, assertion_id)
        finally:
            graph._assert_binding(bound, principal, authorize_after_read=True)
    except (HTTPException, graph.NativeGraphExplorerError):
        raise
    except (RecordLinkChanged, KnowledgeStaleParentRevisionError) as exc:
        raise graph.NativeGraphExplorerError(
            "connection_changed",
            "Undo unavailable. Open Graph to check the current connection.",
            409,
        ) from exc
    except Exception as exc:
        raise graph.NativeGraphExplorerError(
            "withdrawal_unverified", "Check Undo again.", 503
        ) from exc


def _converted_head(repo, bound, principal, request, receipt, source):
    """Recheck an older Connect on records. The caller fences withdrawal on this head."""
    from dungeonmind.infrastructure.postgres.record_assertion import open_record_assertion_if_active
    from dungeonmind.infrastructure.postgres.record_support import converted_support_is_exclusive

    from ..models.native_graph_inspection import InspectionPin
    from .native_graph_record_assertion import _options

    space = bound["native_world_id"]
    assertion_id = receipt["assertion_id"]
    conflict = graph.NativeGraphExplorerError(
        "connection_changed", "Undo unavailable. Open Graph to check the current connection.", 409
    )
    command = graph.NativeGraphExplorerConnectRequest.model_validate(request)
    head, _, _, payload, view = admission._inspect_endpoints(
        command, principal, bound, repo.record_database, resuming=True,
        ids=frozenset((command.source_id, command.target_id)),
    )
    if not graph._existing_edge(payload, view, assertion_id=assertion_id):
        raise conflict
    pin = InspectionPin(
        managed_world_id=command.managed_world_id,
        native_world_id=space,
        binding_version=command.binding_version,
        revision_id=head.revision_id,
    )
    options = _options(bound, pin, principal, assertion_id, require_access=graph._require_access)
    with open_record_assertion_if_active(
        repo.record_database, assertion_id=assertion_id, **options,
    ) as selected:
        if selected is None:
            raise conflict
        result = selected.result
        if (
            not result.available or result.completeness.status != "complete"
            or result.identity.space_id != space or result.identity.revision_id != pin.revision_id
            or result.assertion is None or result.assertion.assertion_id != assertion_id
        ):
            raise conflict
        graph._source_matches(repo, bound, request, principal.subject, selected.support, source)

    def authorize(_conn, world, original, current):
        graph._assert_binding(bound, principal)
        return (world, original, current) == (space, receipt["child_revision_id"], pin.revision_id)

    try:
        exclusive = converted_support_is_exclusive(
            repo.record_database,
            space_id=space,
            expected_head=pin.revision_id,
            original_revision_id=receipt["child_revision_id"],
            original_graph_sha256=receipt["graph_sha256"],
            source_artifact_id=source.source_artifact_id,
            source_revision_id=source.source_revision_id,
            evidence_ref_id=source.bindings[0].evidence_ref_id,
            assertion_id=assertion_id,
            authorize=authorize,
        )
    except KnowledgeStaleParentRevisionError:
        raise conflict from None
    if not exclusive:
        raise conflict
    return pin.revision_id


def converted_head(repo, bound, principal, request, receipt, source):
    try:
        try:
            return _converted_head(repo, bound, principal, request, receipt, source)
        finally:
            graph._assert_binding(bound, principal, authorize_after_read=True)
    except (HTTPException, graph.NativeGraphExplorerError):
        raise
    except Exception as exc:
        raise graph.NativeGraphExplorerError(
            "withdrawal_unverified", "Check Undo again.", 503
        ) from exc
