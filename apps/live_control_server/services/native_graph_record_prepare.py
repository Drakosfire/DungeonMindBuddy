"""Prepare a named object, a directed link or both on a registered record World under the App journal lock."""

from __future__ import annotations

from functools import partial

from dungeonmind.application.vnext.errors import KnowledgeStaleParentRevisionError
from dungeonmind.application.vnext.record_add import AddLookup
from dungeonmind.infrastructure.postgres.record_add import read_record_preparation
from worldkeeper.application.authority import AuthorityIntegrityFailure
from worldkeeper.application.preparation import WorldChangePreparer
from worldkeeper.integrations.dungeonmind.record_prepare import (
    DungeonMindRecordPreparationAuthority,
)

from apps.live_control_server.integrations.worldkeeper.record_graph_review import (
    decode_record_review,
    encode_record_review,
)

from . import native_graph_explorer as graph
from . import native_graph_record_admission as admission
from . import native_graph_record_recovery as recovery


def _source(record, identity, principal, bound, context):
    # Pin the complete serialized request, including the original UTC clock.
    # The command contains mutable models and may be used in several transactions.
    def authorize(connection, request):
        graph._require_gm(principal)
        graph._assert_binding(bound, principal)
        return request.model_dump_json() == expected

    source = recovery.reserved_source(
        record,
        identity=identity,
        principal=principal,
        bound=bound,
        domain=context.domain,
        profile=context.profile,
        authorize=authorize,
    )
    expected = source.request.model_dump_json()
    return source


def _admit(database, source, current, *, resuming):
    pin = source.prepare(database)
    # A fresh reservation can dispatch directly. Core checks for replay under its write lock.
    receipt = source.read(database, pin) if resuming else None
    if receipt is None:
        if current != source.request.expected_parent_revision_id:
            raise KnowledgeStaleParentRevisionError(
                space_id=pin.space_id,
                expected_parent_revision_id=source.request.expected_parent_revision_id,
                actual_head_revision_id=current,
            )
        try:
            source.dispatch(database, pin)
        except Exception:
            # A lost reply can follow a successful commit. Never replace its ID.
            receipt = source.read(database, pin)
            if receipt is None:
                raise
        else:
            receipt = source.read(database, pin)
    if receipt is None:
        raise graph.NativeGraphExplorerError(
            "source_unverified", "Check this operation ID before retrying.", 503
        )
    return pin, receipt


def _review(database, source, pin, receipt, payload, principal, bound, context):
    (binding,) = receipt.bindings
    parent = receipt.publication_receipt.published_revision_id
    space = bound["native_world_id"]
    if payload["kind"] == "connect":
        endpoints = frozenset((payload["source_id"], payload["target_id"]))
    elif payload["kind"] == "create_and_connect":
        endpoints = frozenset((payload["existing_id"],))
    else:
        endpoints = frozenset()
    lookup = AddLookup(
        space, parent, endpoints, frozenset(), frozenset({binding.evidence_ref_id})
    )

    def authorize(connection, selected):
        graph._require_gm(principal)
        graph._assert_binding(bound, principal)
        return selected == lookup

    reader = partial(
        read_record_preparation, database, source=source, authorize=authorize
    )
    intent = graph._intent(
        payload,
        binding.evidence_ref_id,
        space,
        context.profile,
        audience_schema=context.head.graph_schema == graph.NATIVE_AUDIENCE_GRAPH_SCHEMA,
        principal_subject=principal.subject,
    )
    publication = graph._publication_id(
        payload["operation_id"], principal.subject, bound
    )
    preparer = WorldChangePreparer(
        authority=DungeonMindRecordPreparationAuthority(reader, parent, pin),
        domain_contract=context.domain,
        semantic_profile=context.profile,
        clock=graph._now,
        prepared_id_factory=lambda: publication,
    )
    try:
        plan = preparer.prepare_change(intent)
    except AuthorityIntegrityFailure as exc:
        if isinstance(exc.__cause__, KnowledgeStaleParentRevisionError):
            raise exc.__cause__
        raise
    packet = encode_record_review(plan)
    decode_record_review(
        packet,
        publication_id=publication,
        intent=intent,
        source_receipt=receipt,
        domain_contract=context.domain,
        semantic_profile=context.profile,
    )
    return packet


def link_available(request, parent, principal, bound, database):
    """Verify current admission at the exact revision produced by the source."""
    inspect = (
        admission.inspect_record_connected
        if type(request)
        in (graph.NativeGraphExplorerCreateAndConnectRequest, graph.ChainedCreation)
        else admission.inspect_record_link
    )
    try:
        selected = inspect(
            request.model_copy(update={"expected_revision_id": parent}),
            principal=principal,
            bound=bound,
            database=database,
        )
    except graph.NativeGraphExplorerError as exc:
        if exc.code in ("stale_revision", "unknown_endpoint"):
            return False
        raise
    return (
        isinstance(selected, admission.RecordConnectedContext)
        or not selected.already_connected
    )


def _stale(store, operation):
    store.mark_rejected(
        operation,
        code="stale_revision",
        error="The graph changed. Refresh and prepare again.",
        updated_at=graph._now(),
    )
    return graph._rejected(store.get_operation(operation))


def prepare_record_change(request, principal, *, store, database, bound, dispatch=None):
    """Handle a new request or an exact pre-review retry. Caller owns store.atomic().

    Completed reviews and terminal operations go through operation lookup instead.
    Only source evidence can be published here. Confirmation is a separate step.
    """
    graph._require_gm(principal)
    if type(request) in (graph.NativeGraphExplorerCreateRequest, graph.PlayerCharacterDraft):
        inspect = admission.inspect_record_create
    elif type(request) is graph.NativeGraphExplorerConnectRequest:
        inspect = admission.inspect_record_link
    elif type(request) in (
        graph.NativeGraphExplorerCreateAndConnectRequest,
        graph.ChainedCreation,
    ):
        inspect = admission.inspect_record_connected
    else:
        raise ValueError(
            "expected a standalone Graph Add or Connect or a connected creation"
        )
    bound = dict(bound)
    graph._require_access(principal, request.managed_world_id)
    if (store.principal_subject, store.managed_world_id) != (
        principal.subject,
        request.managed_world_id,
    ):
        raise ValueError("wrong Graph journal scope")
    payload = graph._normalize_request(request)
    operation = payload["operation_id"]
    identity = graph.NativeGraphExplorerOperationRequest(
        managed_world_id=request.managed_world_id, operation_id=operation
    )
    request_json = graph.canonical_json(payload)
    record = store.get_operation(operation)
    resuming = record is not None
    if resuming:
        if record["request_json"] != request_json:
            raise graph.NativeGraphExplorerError(
                "operation_id_conflict", "The saved operation has different input.", 409
            )
        if record["status"] not in ("reserved", "unknown") or any(
            record[key] is not None
            for key in (
                "prepared",
                "committed",
                "rejected",
                "parent_revision_id",
                "source_receipt",
                "source_admission_id",
            )
        ):
            raise ValueError("expected an intact pre-review reservation")
        recovery._reservation(record, identity, principal, bound)
    context = inspect(
        request,
        principal=principal,
        bound=bound,
        database=database,
        resuming=resuming,
    )
    if isinstance(context, admission.RecordLinkContext) and context.already_connected:
        if record is None:
            return graph._status_response(
                payload,
                "already_exists",
                message=(
                    "That directed native relationship already exists. "
                    "Existing independent assertions were left unchanged."
                ),
            )
        # This reservation has no prepared change. A concurrent link is
        # never proof of our own success, even after our source was saved.
        return _stale(store, operation)
    if record is None:
        record = graph._reserve_operation(store, payload, request_json, bound, dispatch)

    if record["request_json"] != request_json:
        raise ValueError("Graph reservation changed")
    source = _source(record, identity, principal, bound, context)
    store.mark_unknown(operation, updated_at=graph._now())
    store.checkpoint()
    try:
        pin, receipt = _admit(database, source, context.head.revision_id, resuming=resuming)
        packet = _review(
            database, source, pin, receipt, payload, principal, bound, context
        )
    except KnowledgeStaleParentRevisionError:
        return _stale(store, operation)
    finally:
        graph._assert_binding(bound, principal, authorize_after_read=True)

    parent = receipt.publication_receipt.published_revision_id
    # Existence in the prepared plan alone cannot prove current visibility.
    if isinstance(
        context, (admission.RecordLinkContext, admission.RecordConnectedContext)
    ) and not link_available(request, parent, principal, bound, database):
        return _stale(store, operation)
    store.mark_prepared(
        operation,
        source_admission_id=pin.publication_id,
        source_receipt_json=receipt.model_dump_json(),
        parent_revision_id=parent,
        prepared_json=graph.canonical_json(packet),
        updated_at=graph._now(),
    )
    saved = store.get_operation(operation)
    if (
        saved is None
        or saved["status"] != "prepared"
        or saved["parent_revision_id"] != parent
        or saved["source_admission_id"] != pin.publication_id
        or saved["request_json"] != request_json
        or saved["prepared_json"] != graph.canonical_json(packet)
        or saved["source_receipt_json"] != receipt.model_dump_json()
    ):
        raise ValueError("record preparation journal readback failed")
    graph._assert_binding(bound, principal, authorize_after_read=True)
    return graph._status_response(
        saved, "prepared", review={"summary": graph._summary(payload)}
    )
