"""Recover a Graph record operation from the authenticated App journal.

Only callers that established record storage for this World may use this
path. Readback never dispatches a source or declares a commit.
"""

from __future__ import annotations

from datetime import UTC, datetime

from apps.live_control_server.integrations.worldkeeper.record_graph_review import (
    decode_record_review,
)
from . import native_graph_explorer as graph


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
    normalized = graph._normalize_request(model.model_validate(payload))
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
    return graph._source_request(
        normalized,
        graph._source_admission_id(identity.operation_id, principal.subject, bound),
        created_at=created.astimezone(UTC),
    )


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
    if (
        graph_schema not in ("dm_vnext_graph_v1", graph.NATIVE_AUDIENCE_GRAPH_SCHEMA)
        or record["source_admission_id"] != command.request.admission_id
        or record["prepared"] is None
        or record["status"] not in ("prepared", "unknown", "committed")
    ):
        raise ValueError("Graph record review unavailable")
    receipt = command.read(database, command.prepare(database))
    graph._assert_binding(bound, principal, authorize_after_read=True)
    if (
        receipt is None
        or receipt.publication_receipt.published_revision_id
        != record["parent_revision_id"]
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
        verified_source=receipt,
        domain_contract=domain,
        semantic_profile=profile,
    )
