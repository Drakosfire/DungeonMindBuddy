"""Recover a Graph record operation from the authenticated App journal.

Only callers that established record storage for this World may use this
path. Readback never dispatches a source or declares a commit.
"""

from __future__ import annotations

from dataclasses import asdict
from datetime import UTC, datetime

from apps.live_control_server.integrations.worldkeeper.record_graph_review import (
    decode_record_review,
)
from . import native_graph_explorer as graph


def checked_followup(request, identity):
    """Validate the frozen second instruction before deriving its source reference."""
    from .pi_graph_connect import dependent_id

    if request.next_operation_id != dependent_id(identity):
        raise ValueError("unexpected dependent Graph operation")
    # The created ID is not allocated yet. Reuse the connected draft's
    # target and label validation without fabricating a source object.
    target = graph.NativeGraphExplorerCreateAndConnectRequest(
        managed_world_id=identity.managed_world_id,
        native_world_id=request.native_world_id,
        binding_version=request.binding_version,
        expected_revision_id=request.expected_revision_id,
        operation_id=request.next_operation_id,
        kind="create_and_connect",
        name=request.name,
        object_kind=request.object_kind,
        existing_id=request.next_target_id,
        new_object_end="source",
        predicate=request.next_predicate,
    )
    if graph._normalize_request(target)["predicate"] != request.next_predicate:
        raise ValueError("noncanonical dependent Graph predicate")
    if (
        request.new_object_end == "source"
        and request.existing_id == target.existing_id
        and request.predicate == target.predicate
    ):
        raise ValueError("duplicate dependent Graph instruction")
    return target


def _reservation(record, identity, principal, bound):
    graph._require_gm(principal)
    if (
        record["principal_subject"] != principal.subject
        or record["managed_world_id"] != identity.managed_world_id
        or record["operation_id"] != identity.operation_id
        or identity.managed_world_id != bound["managed_world_id"]
        or record["native_world_id"] != bound["native_world_id"]
        or type(record["binding_version"]) is not int
        or record["binding_version"] != bound["binding_version"]
    ):
        raise ValueError("Graph reservation scope changed")
    graph._assert_binding(bound, principal)
    payload = record["request"]
    model = {
        "create_object": graph.NativeGraphExplorerCreateRequest,
        "connect": graph.NativeGraphExplorerConnectRequest,
        "create_and_connect": graph.NativeGraphExplorerCreateAndConnectRequest,
    }.get(payload["kind"])
    if model is None:
        raise ValueError("unsupported Graph request")
    if (
        model is graph.NativeGraphExplorerCreateAndConnectRequest
        and "next_operation_id" in payload
    ):
        model = graph.ChainedCreation
    request = model.model_validate(payload)
    normalized = graph._normalize_request(request)
    if (
        normalized != payload
        or graph.canonical_json(normalized) != record["request_json"]
        or graph.sha256_text(record["request_json"]) != record["request_sha256"]
        or any(
            normalized[key] != record[key]
            for key in (
                "managed_world_id",
                "native_world_id",
                "operation_id",
                "binding_version",
                "expected_revision_id",
            )
        )
    ):
        raise ValueError("Graph request differs from reservation")
    # PostgreSQL can return the same instant with another session offset.
    # Core binds the serialized timestamp to the source command.
    created = record["created_at"]
    if not isinstance(created, datetime) or created.utcoffset() is None:
        raise ValueError("Graph reservation timestamp must include a time zone")
    source = graph._source_request(
        normalized,
        graph._source_admission_id(identity.operation_id, principal.subject, bound),
        created_at=created.astimezone(UTC),
    )
    if type(request) is graph.ChainedCreation:
        checked_followup(request, identity)
        # Keep the admission ID stable. A changed instruction must conflict
        # with the original source even if the local checksum was recomputed.
        source = source.model_copy(
            update={"foreign_refs": [f"dmb:graph-chain:v1:{record['request_sha256']}"]}
        )
    return source


def reserved_source(record, *, identity, principal, bound, domain, profile, authorize):
    """Rebuild the typed source with the same clock and scoped admission ID."""
    request = _reservation(record, identity, principal, bound)
    try:
        from dungeonmind.infrastructure.postgres.record_source import (
            RecordSourceCommand,
        )
    except ModuleNotFoundError as exc:
        if exc.name != "dungeonmind.infrastructure.postgres.record_source":
            raise
        raise ValueError("record source support required") from exc
    return RecordSourceCommand(request, domain, profile, authorize)


def reopen_record_review(
    record,
    *,
    identity,
    principal,
    bound,
    database,
    domain,
    profile,
    graph_schema,
    authorize,
):
    """Reconcile with Core before reopening a review for commit or read-only recovery."""
    command = reserved_source(
        record,
        identity=identity,
        principal=principal,
        bound=bound,
        domain=domain,
        profile=profile,
        authorize=authorize,
    )
    return _review_from_source(
        record, command, identity, principal, bound, database, domain, profile, graph_schema
    )


class SourceUnavailable(ValueError):
    """An empty active read alone proves neither withdrawal nor a commit."""


def _review_from_source(
    record, command, identity, principal, bound, database, domain, profile, graph_schema
):
    if (
        graph_schema not in ("dm_vnext_graph_v1", graph.NATIVE_AUDIENCE_GRAPH_SCHEMA)
        or record["source_admission_id"] != command.request.admission_id
        or record["prepared"] is None
        or record["status"] not in ("prepared", "unknown", "committed")
    ):
        raise ValueError("Graph record review unavailable")
    try:
        receipt = command.read(database, command.prepare(database))
    finally:
        graph._assert_binding(bound, principal, authorize_after_read=True)
    if receipt is None:
        raise SourceUnavailable("Graph source readback unavailable")
    return _match_review(
        record, receipt, identity, principal, bound, domain, profile, graph_schema
    )


def _match_review(
    record, receipt, identity, principal, bound, domain, profile, graph_schema
):
    """Compare the exact request to a receipt. The caller must verify its authority separately."""
    if (
        receipt.publication_receipt.published_revision_id != record["parent_revision_id"]
        or graph.canonical_json(receipt.model_dump(mode="json"))
        != graph.canonical_json(record["source_receipt"])
    ):
        raise ValueError("Graph source readback differs from journal")
    intent = graph._intent(
        record["request"],
        receipt.bindings[0].evidence_ref_id,
        bound["native_world_id"],
        profile,
        audience_schema=graph_schema == graph.NATIVE_AUDIENCE_GRAPH_SCHEMA,
        principal_subject=principal.subject,
    )
    return decode_record_review(
        record["prepared"],
        publication_id=graph._publication_id(
            identity.operation_id, principal.subject, bound
        ),
        intent=intent,
        source_receipt=receipt,
        domain_contract=domain,
        semantic_profile=profile,
    )


def _read_commit(database, command, authorize_change, review):
    try:
        from worldkeeper.integrations.dungeonmind.record_commit import (
            DungeonMindRecordCommitAuthority,
        )
    except ModuleNotFoundError as exc:
        if exc.name != "worldkeeper.integrations.dungeonmind.record_commit":
            raise
        raise ValueError("record commit support required") from exc
    authority = DungeonMindRecordCommitAuthority(database, command, authorize_change)
    return authority.read_prepared_change(review)


def reconcile_record_commit(
    record,
    *,
    identity,
    principal,
    bound,
    database,
    domain,
    profile,
    graph_schema,
    authorize,
    authorize_change,
):
    """Read the original commit. Absence leaves an interrupted save unresolved."""
    command = reserved_source(
        record,
        identity=identity,
        principal=principal,
        bound=bound,
        domain=domain,
        profile=profile,
        authorize=authorize,
    )
    status = record["status"]
    if status not in ("unknown", "committed") or record["rejected"] is not None:
        raise ValueError("Graph operation is not awaiting commit reconciliation")
    if status == "unknown" and any(
        record[key] is not None
        for key in ("committed", "committed_json", "committed_sha256")
    ):
        raise ValueError("unexpected Graph commit in unresolved operation")
    review = _review_from_source(
        record, command, identity, principal, bound, database, domain, profile, graph_schema
    )
    try:
        verified = _read_commit(database, command, authorize_change, review)
    finally:
        graph._assert_binding(bound, principal, authorize_after_read=True)
    if status == "committed":
        verify_saved_commit(record, verified)
    return verified


def verify_saved_commit(record, verified):
    """Compare the complete App receipt with WorldKeeper's independent readback."""
    if verified is None:
        raise ValueError("Graph commit missing from authority")
    expected = graph.canonical_json(asdict(verified))
    if (
        record["committed_json"] != expected
        or graph.canonical_json(record["committed"]) != expected
        or record["committed_sha256"] != graph.sha256_text(expected)
    ):
        raise ValueError("Graph commit readback differs from journal")
