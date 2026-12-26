"""Graph Add and link dispatch and reconciliation for registered record Worlds."""

from __future__ import annotations

from dataclasses import asdict

from dungeonmind.application.vnext.admission import AlwaysAdmitPolicy
from dungeonmind.application.vnext.record_publication import RecordPublicationIntent
from dungeonmind.contracts.vnext.native_source import NativeSourceAdmissionReceiptV2
from dungeonmind.infrastructure.postgres.record_connected import ConnectedCreation
from dungeonmind.infrastructure.postgres.record_head import read_record_head_if_active
from dungeonmind.infrastructure.postgres.record_link_strings import (
    read_admitted_connected_strings,
    read_admitted_link_strings,
)
from dungeonmind.infrastructure.postgres.record_neighborhood import (
    RecordConnectedAdmission,
    RecordLinkAdmission,
)
from dungeonmind.infrastructure.postgres.record_object import (
    RecordConnectedSelection,
    RecordObjectSelection,
    RecordRelationshipSelection,
    read_admitted_connected_creation,
    read_admitted_record_object,
    read_admitted_record_relationship,
)
from fastapi import HTTPException
from worldkeeper.application.commit import WorldChangeCommitter
from worldkeeper.integrations.dungeonmind import compile_prepared_change_to_dungeonmind
from worldkeeper.integrations.dungeonmind.record_commit import (
    DungeonMindRecordCommitAuthority,
    RecordLinkRefused,
)

from graph_memory.vnext.domain_runtime import (
    DUNGEONBUDDY_POLICY_ID,
    DungeonBuddyVNextProjectionInput,
    build_dungeonbuddy_projection_request,
)

from . import native_graph_explorer as graph
from . import native_graph_record_admission as admission
from . import native_graph_record_prepare as preparation
from . import native_graph_record_recovery as recovery


def prepare_change(
    request, bound, principal, store, dispatch, *, receipt_only=False
):
    """Prepare a new Graph review against the record authority."""
    repo = graph.native.read_repository()
    if not isinstance(repo, graph.native.GraphReadRepository):
        raise graph.NativeGraphExplorerError(
            "native_preparation_unavailable", "Graph record storage is unavailable.", 503,
        )
    space = bound["native_world_id"]

    def authorize(connection, selected, revision):
        graph._assert_binding(bound, principal)
        return selected == space and revision is None

    try:
        head = read_record_head_if_active(
            repo.record_database,
            space_id=space,
            expected_revision_id=None,
            authorize=authorize,
        )
        if head is None:
            raise graph.NativeGraphExplorerError(
                "native_preparation_unavailable", "Graph record storage is unavailable.", 503,
            )
        if head.space_id != space:
            raise ValueError("storage selector returned a different World")
        response = preparation.prepare_record_change(
            request,
            principal,
            store=store,
            database=graph.native.record_database(),
            bound=bound,
            dispatch=dispatch,
        )
        if response["status"] == "already_exists" and not receipt_only:
            # Duplicate checks intentionally precede any journal reservation.
            current = graph._graph_envelope(bound, principal)
            if current["graph"][
                "revision_id"
            ] != request.expected_revision_id or not graph._existing_edge(
                graph._normalize_request(request), current
            ):
                raise graph.NativeGraphExplorerError(
                    "stale_revision", "Refresh the graph and check the connection.", 409
                )
            response["graph"] = current
        return response
    except graph.NativeGraphExplorerError:
        raise
    except Exception as exc:
        raise graph.NativeGraphExplorerError(
            "native_preparation_unavailable",
            "Preparation could not be verified. Check this same operation ID.",
            503,
        ) from exc
    finally:
        graph._assert_binding(bound, principal, authorize_after_read=True)


def _connected_intent(payload, context):
    return ConnectedCreation(
        payload["existing_id"],
        graph._native_predicate(payload["predicate"], context.profile),
        payload["new_object_end"],
    )


def _link_admission(payload, review, context, bound, principal):
    connected = payload["kind"] == "create_and_connect"
    ids = (
        frozenset({payload["existing_id"]})
        if connected
        else frozenset((payload["source_id"], payload["target_id"]))
    )
    projection = _projection(
        review, context, principal, review.expected_parent_revision_id
    )

    def authorize(connection, selected, scope):
        graph._require_gm(principal)
        graph._assert_binding(bound, principal)
        return selected == ids and scope == projection

    if connected:
        return RecordConnectedAdmission(
            intent=_connected_intent(payload, context),
            request=projection,
            domain_policy=AlwaysAdmitPolicy(policy_id=DUNGEONBUDDY_POLICY_ID),
            source_projection=admission.project_current_document_sources,
            authorize=authorize,
        )

    def allow_links(links):
        return not any(
            row.source_id == payload["source_id"]
            and row.target_id == payload["target_id"]
            and graph._edge_label(row.predicate) == payload["predicate"]
            for row in links
        )

    return RecordLinkAdmission(
        request=projection,
        domain_policy=AlwaysAdmitPolicy(policy_id=DUNGEONBUDDY_POLICY_ID),
        source_projection=admission.project_current_document_sources,
        authorize=authorize,
        allow_links=allow_links,
    )


def _writer(database, source, review, bound, principal, *, link_admission=None):
    # Only authorize the exact contribution compiled from the reopened review.
    plan = compile_prepared_change_to_dungeonmind(review)
    expected = plan.prospective_contribution.model_dump_json()

    def authorize(connection, contribution):
        graph._require_gm(principal)
        graph._assert_binding(bound, principal)
        return (
            contribution.space_id == bound["native_world_id"]
            and contribution.model_dump_json() == expected
        )

    return DungeonMindRecordCommitAuthority(
        database, source, authorize, link_admission=link_admission
    )


def _projection(review, context, principal, revision):
    return build_dungeonbuddy_projection_request(
        DungeonBuddyVNextProjectionInput(
            world_id=review.space_id,
            scope_mode="world",
            role=principal.role,
            revision_id=revision,
        ),
        graph_schema=context.head.graph_schema,
    )


def _selection(context, review, saved, payload):
    proof = saved.record_child
    pin = RecordPublicationIntent(
        review.space_id,
        saved.dungeonmind_publication_id,
        proof.command_sha256,
        proof.header_sha256,
    )
    if pin.expected_published_revision_id != saved.child_revision_id:
        raise ValueError("unexpected record child")
    if payload["kind"] == "connect":
        (edge,) = saved.assertion_results
        if saved.object_results or edge.semantic_role != "relationship":
            raise ValueError("unexpected connection results")
        return RecordRelationshipSelection(
            pin,
            edge.durable_assertion_id,
            payload["source_id"],
            graph._native_predicate(payload["predicate"], context.profile),
            payload["target_id"],
        )
    (created,) = saved.object_results
    if payload["kind"] == "create_and_connect":
        edge = _saved_edge(saved)
        return RecordConnectedSelection(
            pin,
            created.durable_object_id,
            frozenset(
                row.durable_assertion_id
                for row in saved.assertion_results
                if row is not edge
            ),
            edge.durable_assertion_id,
            _connected_intent(payload, context),
        )
    return RecordObjectSelection(
        pin,
        created.durable_object_id,
        frozenset(row.durable_assertion_id for row in saved.assertion_results),
    )


def _saved_edge(saved):
    (edge,) = (
        row for row in saved.assertion_results if row.semantic_role == "relationship"
    )
    if edge.client_op_id != "new-relationship":
        raise ValueError("unexpected connection operation")
    return edge


def _source_intent(review):
    parent = review.record_parent
    return RecordPublicationIntent(
        review.space_id,
        parent.source_publication_id,
        parent.source_command_sha256,
        parent.source_header_sha256,
    )


def _visible(
    database, context, source, review, saved, principal, bound, revision, payload
):
    selection = _selection(context, review, saved, payload)
    projection = _projection(review, context, principal, revision)

    def authorize(connection, selected, scope):
        graph._assert_binding(bound, principal)
        return selected == selection and scope == projection

    if payload["kind"] in ("connect", "create_and_connect") and revision is None:
        strings = (
            read_admitted_connected_strings
            if payload["kind"] == "create_and_connect"
            else read_admitted_link_strings
        )
        return strings(
            database,
            selection=selection,
            request=projection,
            predicate="dnd5e:name",
            source=source,
            source_intent=_source_intent(review),
            domain_policy=AlwaysAdmitPolicy(policy_id=DUNGEONBUDDY_POLICY_ID),
            source_projection=admission.project_current_document_sources,
            authorize=lambda connection, selected, predicate, scope: (
                predicate == "dnd5e:name" and authorize(connection, selected, scope)
            ),
        )

    if payload["kind"] == "create_and_connect":
        return read_admitted_connected_creation(
            database,
            selection=selection,
            request=projection,
            source=source,
            source_intent=_source_intent(review),
            domain_policy=AlwaysAdmitPolicy(policy_id=DUNGEONBUDDY_POLICY_ID),
            source_projection=admission.project_current_document_sources,
            authorize=authorize,
        )
    lookup = (
        read_admitted_record_relationship
        if payload["kind"] == "connect"
        else read_admitted_record_object
    )
    return lookup(
        database,
        selection=selection,
        request=projection,
        source=source,
        source_intent=_source_intent(review),
        domain_policy=AlwaysAdmitPolicy(policy_id=DUNGEONBUDDY_POLICY_ID),
        authorize=authorize,
    )


def _canvas(bound, principal, *, revision=None):
    try:
        if revision is not None:
            return graph._graph_envelope(bound, principal, revision_id=revision)
        return graph._graph_envelope(bound, principal)
    except graph.NativeGraphExplorerError as exc:
        if exc.code != "native_graph_response_limit":
            raise
        # The operation already committed. A 413 would tell conversation
        # callers the write was rejected and prevent same-ID recovery.
        raise graph.NativeGraphExplorerError(
            "receipt_unavailable",
            "The saved change cannot be displayed. Keep the original operation ID.",
            503,
        ) from exc


def _creation(visible, record, saved):
    (name_id,) = (
        item.durable_assertion_id
        for item in saved.assertion_results
        if item.client_op_id == "new-object-name"
    )
    (name,) = (row for row in visible.assertions if row.assertion_id == name_id)
    if (
        name.subject_entity_id != visible.entity_id
        or name.predicate != "dnd5e:name"
        or name.value.kind != "literal"
        or name.value.value != record["request"]["name"]
    ):
        raise ValueError("unexpected Graph creation name")
    return graph.AdmittedGraphCreation(visible.entity_id, name.value.value)


def _display_edit(context, source, payload, visible, relationship, *, admission_epoch):
    """Use only Core's admitted facts from the exact, current saved child."""
    if (
        visible.current_revision_id != visible.child_revision_id
        or source.request.expected_parent_revision_id != payload["expected_revision_id"]
        # Recovery verified the exact source receipt. Only its admission
        # may account for the epoch increase from the previous display.
        or visible.source_epoch != admission_epoch
    ):
        return None
    node = edge = None
    if payload["kind"] == "connect":
        relationship = visible.assertion
    else:
        if len(visible.assertions) != 2:
            return None
        names, terms = set(), set()
        for row in visible.assertions:
            if row.subject_entity_id != visible.entity_id:
                return None
            if row.predicate == "dnd5e:name" and row.value.kind == "literal":
                names.add(row.value.value)
            elif row.predicate == "dnd5e:classification" and row.value.kind == "term_ref":
                terms.add(row.value.term)
        if names != {payload["name"]} or len(terms) != 1:
            return None
        node = {
            "id": visible.entity_id,
            "name": graph._display_name(visible.entity_id, names),
            "kind": graph._node_kind(terms),
            "presentation": {
                "recorded_names": sorted(names),
                "classification_terms": sorted(terms),
            },
        }
    if relationship is not None:
        # Connected creation returns the edge assertion under the same
        # admission pin as the new object.
        claim = relationship
        if claim.value.kind != "entity_ref":
            return None
        edge = {
            "id": claim.assertion_id,
            "source_id": claim.subject_entity_id,
            "target_id": claim.value.entity_id,
            "predicate": graph._edge_label(claim.predicate),
        }
    return graph.DisplayEdit(
        visible.source_epoch, context.head.domain_contract_ref,
        context.head.semantic_profile_ref, node, edge,
    )


def _committed(
    record, database, context, source, review, saved, principal, bound, receipt_only
):
    # None selects the current head in Core's read-only transaction. It
    # verifies the exact historical child and present visibility together.
    current = None if receipt_only else _canvas(bound, principal)
    revision = None if current is None else current["graph"]["revision_id"]
    visible = _visible(
        database,
        context,
        source,
        review,
        saved,
        principal,
        bound,
        revision,
        record["request"],
    )
    result = graph._status_response(record, "committed", graph_value=current)
    if visible is None:
        result["message"] = (
            "The connection is committed but is no longer visible."
            if record["request"]["kind"] == "connect"
            else "The change is committed, but its object isn't visible."
        )
        return result
    relationship = labels = None
    if record["request"]["kind"] == "create_and_connect":
        if receipt_only:
            labels, visible = visible, visible.result
        relationship, visible = visible.relationship, visible.creation
    elif receipt_only and record["request"]["kind"] == "connect":
        labels, visible = visible, visible.relationship
    if (
        visible.space_id != bound["native_world_id"]
        or not visible.current_revision_id
        or (revision is not None and visible.current_revision_id != revision)
        or visible.child_revision_id != saved.child_revision_id
    ):
        raise ValueError("unexpected admitted revision")
    payload = record["request"]
    if receipt_only:
        # The saved child and the current admission pin can differ on replay.
        result["admitted_revisions"] = graph.AdmittedGraphRevisions(
            payload["expected_revision_id"], saved.child_revision_id, visible.current_revision_id,
            _display_edit(
                context, source, payload, visible, relationship,
                admission_epoch=record["source_receipt"]["source_authority_epoch"],
            ),
        )
    if payload["kind"] == "connect":
        edge = visible.assertion
        if (
            edge.assertion_id != saved.assertion_results[0].durable_assertion_id
            or edge.subject_entity_id != payload["source_id"]
            or edge.value.entity_id != payload["target_id"]
            or edge.predicate
            != graph._native_predicate(payload["predicate"], context.profile)
        ):
            raise ValueError("unexpected admitted relationship")
        if labels is not None:
            result["connection"] = graph.AdmittedGraphConnection(
                payload["source_id"],
                edge.assertion_id,
                graph._display_name(payload["source_id"], set(labels.source_values)),
                payload["predicate"],
                graph._display_name(payload["target_id"], set(labels.target_values)),
            )
            result["assertion_id"] = edge.assertion_id
            return result
        if not graph._existing_edge(payload, current, assertion_id=edge.assertion_id):
            return result
        exact = (
            current
            if revision == saved.child_revision_id
            else _canvas(bound, principal, revision=saved.child_revision_id)
        )
        if exact["graph"][
            "revision_id"
        ] != saved.child_revision_id or not graph._existing_edge(
            payload, exact, assertion_id=edge.assertion_id
        ):
            return result
        labels = {row["id"]: row["name"] for row in exact["graph"]["nodes"]}
        source_id, target_id = payload["source_id"], payload["target_id"]
        if source_id in labels and target_id in labels:
            result["assertion_id"] = edge.assertion_id
            result["connection_at_commit"] = [
                labels[source_id],
                payload["predicate"],
                labels[target_id],
            ]
        return result
    if visible.entity_id != saved.object_results[0].durable_object_id:
        raise ValueError("unexpected admitted object")
    if payload["kind"] == "create_and_connect":
        return _connected_result(
            result,
            payload,
            context,
            visible,
            relationship,
            saved,
            current,
            bound,
            principal,
            labels,
        )
    if receipt_only:
        result["creation"] = _creation(visible, record, saved)
    elif any(row["id"] == visible.entity_id for row in current["graph"]["nodes"]):
        result["created_node_id"] = visible.entity_id
    return result


def _connected_result(
    result, payload, context, visible, edge, saved, current, bound, principal, labels
):
    intent = _connected_intent(payload, context)
    created = visible.entity_id
    source, target = (
        (created, intent.existing_id)
        if intent.new_object_end == "source"
        else (intent.existing_id, created)
    )
    if (
        edge.assertion_id != _saved_edge(saved).durable_assertion_id
        or edge.subject_entity_id != source
        or edge.value.entity_id != target
        or edge.predicate != intent.predicate
    ):
        raise ValueError("unexpected connected creation relationship")

    if labels is not None:
        names = {
            created: graph._display_name(created, set(labels.created_values)),
            intent.existing_id: graph._display_name(
                intent.existing_id, set(labels.existing_values)
            ),
        }
        result["connected_creation"] = graph.AdmittedGraphConnectedCreation(
            created,
            edge.assertion_id,
            names[source],
            payload["predicate"],
            names[target],
        )
        return result

    exact = (
        current
        if visible.current_revision_id == saved.child_revision_id
        else _canvas(bound, principal, revision=saved.child_revision_id)
    )
    directed = dict(source_id=source, target_id=target, predicate=payload["predicate"])
    if (
        exact["graph"]["revision_id"] == saved.child_revision_id
        and not graph.incomplete_identity_lookup(exact["graph"])
        and all(
            {source, target}.issubset(row["id"] for row in canvas["graph"]["nodes"])
            and graph._existing_edge(directed, canvas, assertion_id=edge.assertion_id)
            for canvas in (current, exact)
        )
    ):
        result.update(created_node_id=created, assertion_id=edge.assertion_id)
    else:
        result["message"] = (
            "The change is committed, but the graph readback cannot safely identify its results for canvas placement."
        )
    return result


def _checkpoint_commit(record, saved, store, bound, principal):
    graph._assert_binding(bound, principal, authorize_after_read=True)
    if record["status"] != "committed":
        operation = record["operation_id"]
        store.mark_committed(
            operation,
            committed_json=graph.canonical_json(asdict(saved)),
            updated_at=graph._now(),
        )
        record = store.get_operation(operation)
        if record is None or record["status"] != "committed":
            raise ValueError("missing saved operation")
        recovery.verify_saved_commit(record, saved)
        # A failed display must not undo the independently verified receipt.
        store.checkpoint()
    return record


def _historical(record, identity, source, context, database, bound, principal):
    # Match the journal before asking Core to prove its contents. This
    # candidate can only enter historical readback, never confirmation.
    receipt = NativeSourceAdmissionReceiptV2.model_validate(record["source_receipt"])
    candidate = recovery._match_review(
        record,
        receipt,
        identity,
        principal,
        bound,
        context.domain,
        context.profile,
        context.head.graph_schema,
    )
    reader = _writer(database, source, candidate, bound, principal)
    past = reader.read_withdrawn_change(candidate, source_receipt=receipt)
    graph._assert_binding(bound, principal, authorize_after_read=True)
    if record["status"] == "committed":
        recovery.verify_saved_commit(record, past.committed if past else None)
    return past


def _withdrawn(
    record, identity, source, context, database, bound, principal, store, receipt_only
):
    past = _historical(record, identity, source, context, database, bound, principal)
    if past is None:
        if record["status"] == "prepared":
            store.mark_rejected(
                record["operation_id"],
                code="source_withdrawn",
                error="The source was withdrawn before confirmation.",
                updated_at=graph._now(),
            )
            return graph._rejected(store.get_operation(record["operation_id"]))
        return graph._status_response(
            record,
            "unknown",
            message="No verified Graph commit. Keep this operation ID.",
        )
    record = _checkpoint_commit(record, past.committed, store, bound, principal)
    return graph._status_response(
        record,
        "committed",
        graph_value=None if receipt_only else _canvas(bound, principal),
    )


def _resolve(record, bound, principal, store, *, confirm, resume, receipt_only, link):
    operation = record["operation_id"]
    identity = graph.NativeGraphExplorerOperationRequest(
        managed_world_id=bound["managed_world_id"], operation_id=operation
    )
    graph._require_gm(principal)
    if link:
        model = graph.NativeGraphExplorerConnectRequest
    elif record["request"]["kind"] == "create_and_connect":
        model = (
            graph.ChainedCreation
            if "next_operation_id" in record["request"]
            else graph.NativeGraphExplorerCreateAndConnectRequest
        )
    else:
        model = graph.saved_create_model(record["request"])
    request = model.model_validate(record["request"])
    has_endpoint = request.kind != "create_object"
    if (store.principal_subject, store.managed_world_id) != (
        principal.subject,
        identity.managed_world_id,
    ):
        raise ValueError("wrong Graph journal scope")
    status = record["status"]
    if record["rejected"] is not None or (
        status != "committed"
        and any(
            record[key] is not None
            for key in ("committed", "committed_json", "committed_sha256")
        )
    ):
        raise ValueError("inconsistent Graph journal")
    database = (
        graph.native.record_database()
        if confirm and status != "committed"
        else graph.native.read_repository().record_database
    )
    if has_endpoint:
        # Do not require current endpoint visibility to reconcile a past save.
        _, head, domain, profile = admission._inspect_head(
            request, principal, bound, database, resuming=True
        )
        context = admission.RecordWriteContext(head, domain, profile)
    else:
        context = admission.inspect_record_create(
            request, principal=principal, bound=bound, database=database, resuming=True
        )
    if context.domain.admission_policy_id != DUNGEONBUDDY_POLICY_ID:
        raise ValueError("unexpected admission policy")
    source = preparation._source(record, identity, principal, bound, context)
    try:
        review = recovery._review_from_source(
            record,
            source,
            identity,
            principal,
            bound,
            database,
            context.domain,
            context.profile,
            context.head.graph_schema,
        )
    except recovery.SourceUnavailable:
        return _withdrawn(
            record,
            identity,
            source,
            context,
            database,
            bound,
            principal,
            store,
            receipt_only,
        )
    if status == "prepared" and not confirm:
        # The summary contains the endpoint IDs. The source epoch can
        # change independently of the revision after preparation.
        if has_endpoint and not preparation.link_available(
            request, review.expected_parent_revision_id, principal, bound, database
        ):
            return preparation._stale(store, operation)
        return graph._status_response(
            record, "prepared", review={"summary": graph._summary(record["request"])}
        )

    gate = (
        _link_admission(record["request"], review, context, bound, principal)
        if has_endpoint
        else None
    )
    writer = _writer(database, source, review, bound, principal, link_admission=gate)
    saved = None
    if status in ("unknown", "committed"):
        saved = writer.read_prepared_change(review)
        if status == "committed":
            recovery.verify_saved_commit(record, saved)
        elif saved is None and not confirm:
            result = graph._status_response(
                record,
                "unknown",
                message="No verified Graph commit yet. Keep this operation ID.",
            )
            if resume:
                result["recovery_action"] = "retry_confirm"
            return result
    if saved is None:
        if not confirm or status not in ("prepared", "unknown"):
            raise ValueError("confirmation required")
        store.mark_unknown(operation, updated_at=graph._now())
        store.checkpoint()
        try:
            saved = WorldChangeCommitter(writer).commit_prepared_change(
                review, principal.subject
            )
        except RecordLinkRefused:
            if not has_endpoint:
                raise
            store.mark_rejected(
                operation,
                code="connection_changed",
                error="Connection unavailable. Refresh the graph and prepare again.",
                updated_at=graph._now(),
            )
            return graph._rejected(store.get_operation(operation))
        except graph.PreparedChangeStale:
            store.mark_rejected(
                operation,
                code="stale_revision",
                error="The World changed after review. Refresh and prepare again.",
                updated_at=graph._now(),
            )
            return graph._rejected(store.get_operation(operation))
    record = _checkpoint_commit(record, saved, store, bound, principal)
    return _committed(
        record, database, context, source, review, saved, principal, bound, receipt_only
    )


def resolve_change(
    record, bound, principal, store, *, confirm, resume=False, receipt_only=False
):
    link = record["request"]["kind"] == "connect"
    return _resolve_checked(
        record,
        bound,
        principal,
        store,
        confirm=confirm,
        resume=resume,
        receipt_only=receipt_only,
        link=link,
    )


def resolve_link(record, bound, principal, store, *, confirm, resume=False):
    """Internal receipt lookup for a reviewed Connect. The caller holds the journal lock."""
    return _resolve_checked(
        record,
        bound,
        principal,
        store,
        confirm=confirm,
        resume=resume,
        receipt_only=True,
        link=True,
    )


def _resolve_checked(record, bound, principal, store, **options):
    """Only an explicit confirmation can dispatch. Lookup may repair an interrupted journal."""
    try:
        try:
            return _resolve(record, bound, principal, store, **options)
        finally:
            graph._assert_binding(bound, principal, authorize_after_read=True)
    except HTTPException:
        raise
    except graph.NativeGraphExplorerError as exc:
        # A denial or binding change can follow dispatch. HTTP callers must
        # still get the denial, but it cannot establish a rejected write.
        raise graph.NativeGraphOutcomeUnverified(
            exc.code, str(exc), exc.status
        ) from exc
    except Exception as exc:
        raise graph.NativeGraphOutcomeUnverified(
            "receipt_unavailable",
            "Graph verification unavailable. Keep this operation ID.",
            503,
        ) from exc
