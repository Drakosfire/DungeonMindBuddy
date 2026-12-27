"""Record-backed authoring for the existing guest operation journal."""

import logging
from dataclasses import replace
from datetime import datetime
from functools import partial
from typing import Any

from dungeonmind.application.vnext.errors import (
    KnowledgePublicationIdempotencyConflictError,
    KnowledgeStaleParentRevisionError,
)
from dungeonmind.application.vnext.record_add import AddLookup
from dungeonmind.contracts.vnext.native_source import NativeSourceAdmissionReceiptV1
from dungeonmind.infrastructure.postgres.database import PostgresDatabase
from dungeonmind.infrastructure.postgres.record_add import read_record_preparation
from dungeonmind.infrastructure.postgres.record_append import _header
from dungeonmind.infrastructure.postgres.record_copy_link import (
    CopiedRecordLink,
    CopiedRecordLinkSelection,
    read_copied_record_link,
)
from dungeonmind.infrastructure.postgres.record_source import RecordSourceCommand
from worldkeeper.application.commit import (
    PreparedChangeStale,
    WorldChangeCommitter,
)
from worldkeeper.application.preparation import WorldChangePreparer
from worldkeeper.integrations.dungeonmind.record_commit import (
    DungeonMindRecordCommitAuthority,
)
from worldkeeper.integrations.dungeonmind.record_prepare import (
    DungeonMindRecordPreparationAuthority,
)
from worldkeeper.integrations.dungeonmind.vnext_prepare import (
    compile_prepared_change_to_dungeonmind,
)

from apps.live_control_server.integrations.worldkeeper.record_graph_review import (
    decode_record_review,
    encode_record_review,
)

from .record_display import committed_display_patch
from .service import ConnectNames, DemoError, NativeGraphDemoService, _iso_now, _now
from .storage import canonical_json

_SCHEMA = "dmb_native_demo_record_review_v1"
_LOG = logging.getLogger(__name__)


def native_database(service: NativeGraphDemoService) -> PostgresDatabase | None:
    db = getattr(service._repository, "record_database", None)
    if db is None:
        db = getattr(service._repository, "_database", None)
    return db if isinstance(db, PostgresDatabase) else None


def database_for(service: NativeGraphDemoService) -> PostgresDatabase | None:
    db = native_database(service)
    if db is None:
        return None
    with db.transaction() as conn:
        if conn.execute(
            """SELECT 1 FROM dungeonmind.knowledge_graph_storage
               WHERE space_id=%s AND record_backed""",
            (service._space_id,),
        ).fetchone():
            return db
    return None


def is_record_review(record: dict[str, Any]) -> bool:
    packet = record.get("prepared")
    return isinstance(packet, dict) and packet.get("schema") == _SCHEMA


def copied_link(
    service: NativeGraphDemoService, request: dict[str, str],
) -> CopiedRecordLink | None:
    database = native_database(service)
    if database is None or service._source_snapshot is None:
        return None
    assert service._space_id is not None
    pin = CopiedRecordLinkSelection(
        service._allocation_id, service._space_id, request["expected_revision_id"],
        request["source_id"], request["target_id"], "dnd5e:name",
    )
    return read_copied_record_link(database, selection=pin, authorize=lambda _, selected: selected == pin)


def _source_command(service, request, created_at, *, connect_names: ConnectNames | None = None):
    if request["kind"] == "connect" and connect_names is None:
        link = copied_link(service, request)
        if link is not None:
            connect_names = (link.source_name, link.target_name)
    admission = service._operation_source_request(
        request,
        expected_parent_revision_id=request["expected_revision_id"],
        created_at=created_at,
        connect_names=connect_names,
    )
    expected = admission.model_dump_json()
    return RecordSourceCommand(
        admission, service._domain, service._profile,
        lambda _, selected: selected.model_dump_json() == expected,
    )


def _publication_id(request):
    return f"prepared:{request['operation_id'].replace('-', '')}"


def _intent(service, db, request, receipt):
    (citation,) = receipt.bindings
    if citation.client_ref != request["operation_id"]:
        raise DemoError("operation_source_conflict", "The saved source belongs to another operation.", 409)
    parent = receipt.publication_receipt.published_revision_id
    with db._revision_snapshot() as conn:
        revision, _ = _header(conn, service._space_id, parent)
    intent, summary = service._intent_for_request(
        request,
        evidence_ref_id=citation.evidence_ref_id,
        source_revision_id=parent,
        graph_schema=revision.graph_schema,
    )
    return intent, citation, summary


def _prepared_response(service, request, parent):
    return {
        "operation_id": request["operation_id"],
        "parent_revision_id": parent,
        "review": {"summary": service._summary_for_request(request)},
        "status": "prepared",
    }


def prepare_reserved(
    service: NativeGraphDemoService,
    db: PostgresDatabase,
    request: dict[str, str],
    reservation: dict[str, Any],
    *,
    allow_source_admission: bool,
    connect_names: ConnectNames | None = None,
) -> dict[str, Any]:
    operation_id = request["operation_id"]
    parent = reservation["parent_revision_id"]
    try:
        stamp = reservation["updated_at"]
        created_at = stamp if isinstance(stamp, datetime) else datetime.fromisoformat(stamp)
        source = _source_command(service, request, created_at, connect_names=connect_names)
        source_intent = source.prepare(db)
        try:
            receipt = source.read(db, source_intent)
        except KnowledgePublicationIdempotencyConflictError:
            with db.transaction() as conn:
                legacy = conn.execute(
                    """SELECT 1 FROM dungeonmind.knowledge_native_source_admissions
                       WHERE space_id=%s AND admission_id=%s
                         AND schema_version='dm_native_source_admission_receipt_v1'""",
                    (source_intent.space_id, source_intent.publication_id),
                ).fetchone()
            if legacy is None:
                raise
            saved = service._existing_operation_source(request)
            if (
                not isinstance(saved, NativeSourceAdmissionReceiptV1)
                or saved.publication_receipt.expected_parent_revision_id != parent
            ):
                raise DemoError("operation_source_conflict", "The saved source belongs to another review.", 409)
            service._verify_operation_source(saved, request)
            return service._reject_reservation(
                operation_id,
                code="stale_revision",
                error="The Graph was converted after source admission. Review the current Graph and prepare again.",
            )
        if receipt is None:
            if not allow_source_admission:
                current = service._repository.get_head(service._space_id)
                current_id = current.head_revision_id if current is not None else None
                if current_id != parent:
                    raise KnowledgeStaleParentRevisionError(
                        space_id=source_intent.space_id, expected_parent_revision_id=parent,
                        actual_head_revision_id=current_id,
                    )
                service._store.remove_reservation(operation_id)
                return {"operation_id": operation_id, "status": "not_found"}
            try:
                # Core checks the expected head under the write lock.
                source.dispatch(db, source_intent)
            except Exception:
                receipt = source.read(db, source_intent)
                if receipt is None:
                    raise
            else:
                receipt = source.read(db, source_intent)
        if receipt is None:
            raise DemoError("native_source_unverified", "Check this operation again before retrying.", 503)
        intent, citation, _ = _intent(service, db, request, receipt)
        source_parent = receipt.publication_receipt.published_revision_id
        ids = frozenset()
        if request["kind"] == "connect":
            ids = frozenset((request["source_id"], request["target_id"]))
        lookup = AddLookup(
            intent.space_id, source_parent, ids, frozenset(), frozenset({citation.evidence_ref_id}),
        )
        reader = partial(
            read_record_preparation, db, source=source, authorize=lambda _, selected: selected == lookup,
        )
        preparer = WorldChangePreparer(
            authority=DungeonMindRecordPreparationAuthority(reader, source_parent, source_intent),
            domain_contract=service._domain,
            semantic_profile=service._profile,
            clock=_now,
            prepared_id_factory=lambda: _publication_id(request),
        )
        prepared = preparer.prepare_change(intent)
        packet = encode_record_review(prepared)
        decode_record_review(
            packet, publication_id=_publication_id(request), intent=intent, source_receipt=receipt,
            domain_contract=service._domain, semantic_profile=service._profile,
        )
    except Exception as exc:
        if isinstance(exc.__cause__, KnowledgeStaleParentRevisionError):
            exc = exc.__cause__
        mapped = service._map_native_error(exc, "The guest change could not be prepared.")
        if mapped.status < 500:
            return service._reject_reservation(operation_id, code=mapped.code, error=str(mapped))
        if mapped is exc:
            raise
        raise mapped from exc
    service._store.promote_reservation(
        operation_id,
        parent_revision_id=prepared.expected_parent_revision_id,
        prepared_json=canonical_json({
            "schema": _SCHEMA,
            "source_created_at": created_at.isoformat(),
            "review": packet,
        }),
        updated_at=_iso_now(),
    )
    return _prepared_response(service, request, prepared.expected_parent_revision_id)


def _open_review(service, db, record):
    request, wire = service._validate_prepare_request(record["request"])
    if request["operation_id"] != record["operation_id"] or wire != record["request_json"]:
        raise DemoError("journal_integrity_failure", "The saved guest request changed.", 503)
    packet = record["prepared"]
    if set(packet) != {"schema", "source_created_at", "review"}:
        raise DemoError("journal_integrity_failure", "The saved guest review changed.", 503)
    source = _source_command(service, request, datetime.fromisoformat(packet["source_created_at"]))
    source_intent = source.prepare(db)
    receipt = source.read(db, source_intent)
    if receipt is None:
        raise DemoError("native_source_unverified", "The reviewed source cannot be verified.", 503)
    intent, _, _ = _intent(service, db, request, receipt)
    prepared = decode_record_review(
        packet["review"], publication_id=_publication_id(request), intent=intent, source_receipt=receipt,
        domain_contract=service._domain, semantic_profile=service._profile,
    )
    if prepared.expected_parent_revision_id != record["parent_revision_id"]:
        raise DemoError("journal_integrity_failure", "The saved guest review has a different parent.", 503)
    plan = compile_prepared_change_to_dungeonmind(prepared)
    prospective = plan.prospective_contribution.model_dump_json()
    authority = DungeonMindRecordCommitAuthority(
        db, source, lambda _, contribution: contribution.model_dump_json() == prospective,
    )
    return prepared, authority, source_intent


def _saved_result(result):
    child = result.record_child
    if child is None or not result.verification.exact_child_read_back:
        raise DemoError("native_result_unverified", "The guest record child could not be verified.", 503)
    return {
        "prepared_change_id": result.prepared_change_id,
        "publication_id": result.dungeonmind_publication_id,
        "parent_revision_id": result.expected_parent_revision_id,
        "child_revision_id": result.child_revision_id,
        "record_header_sha256": child.header_sha256,
        "record_command_sha256": child.command_sha256,
        "objects": [
            {"client_op_id": item.client_op_id, "id": item.durable_object_id}
            for item in result.object_results
        ],
        "assertions": [
            {"client_op_id": item.client_op_id, "id": item.durable_assertion_id, "role": item.semantic_role}
            for item in result.assertion_results
        ],
    }


def read_or_confirm(
    service: NativeGraphDemoService, record: dict[str, Any], *, confirm: bool = False,
    record_receipt_only: bool = False,
    include_order_keys: bool = False,
) -> dict[str, Any]:
    operation_id = record["operation_id"]
    db = database_for(service)
    if db is None:
        raise DemoError("native_authority_unavailable", "The guest record Graph is unavailable.", 503)
    try:
        prepared, authority, source_intent = _open_review(service, db, record)
        if confirm and record["status"] == "prepared":
            authority = replace(
                authority,
                checkpoint_before_dispatch=partial(service._mark_operation_unknown_before_dispatch, operation_id),
            )
            result = WorldChangeCommitter(authority).commit_prepared_change(
                prepared, confirmed_by="native-graph-demo-user",
            )
        else:
            result = authority.read_prepared_change(prepared)
        if result is None:
            if record["status"] == "prepared":
                return _prepared_response(service, record["request"], record["parent_revision_id"])
            return {
                "operation_id": operation_id,
                "status": "unknown",
                "message": "No complete native receipt is available yet. The operation remains recoverable.",
            }
        saved = _saved_result(result)
        if record["status"] == "committed":
            if record["committed"] != saved:
                raise DemoError("journal_integrity_failure", "The saved guest result changed.", 503)
        else:
            service._store.mark_operation_committed(
                operation_id, committed_json=canonical_json(saved), updated_at=_iso_now(),
            )
        request = record["request"]
        response: dict[str, Any] = {"operation_id": operation_id, "status": "committed"}
        if record_receipt_only:
            change = {
                "kind": request["kind"],
                "expected_revision_id": request["expected_revision_id"],
                "committed_revision_id": saved["child_revision_id"],
                "verified_revision_id": saved["child_revision_id"],
            }
            if request["kind"] == "connect":
                # The record commit verifier matches this one relationship to
                # the prepared operation before returning its result.
                (assertion,) = saved["assertions"]
                change["assertion_id"] = assertion["id"]
            service._add_created_node_id(change, prepared, request, saved)
            response.update(schema="dmb_guest_graph_change_v1", world_id=service._space_id, change=change)
            try:
                patch = committed_display_patch(
                    service, db, request, source_intent, saved, change, remember_size=confirm,
                    include_order_keys=include_order_keys,
                )
            except Exception:
                # A display proof failure cannot change the verified save outcome.
                _LOG.exception("Guest Graph display update could not be verified")
            else:
                if patch is not None:
                    response["display_patch"] = patch
        else:
            response["graph"] = service._read_graph()
            if confirm:
                service._remember_full_graph_size(response["graph"]["revision_id"])
            service._add_created_node_id(response, prepared, request, saved)
        return response
    except PreparedChangeStale:
        message = "The graph changed after review. Review the current graph and prepare a new operation."
        service._store.mark_operation_rejected(
            operation_id, code="stale_revision", error=message, updated_at=_iso_now(),
        )
        return {"operation_id": operation_id, "status": "rejected", "code": "stale_revision", "error": message}
    except Exception as exc:
        mapped = service._map_native_error(exc, "The guest operation outcome could not be verified.")
        if mapped.status >= 500:
            return {"operation_id": operation_id, "status": "unknown", "message": str(mapped)}
        if mapped is exc:
            raise
        raise mapped from exc
