"""Publish an exact visible map label against an explicitly linked place."""

from contextlib import contextmanager
from dataclasses import asdict
from datetime import UTC, datetime
from hashlib import sha256
import logging

from dungeonmind.application.vnext import open_admitted_native_text, publish_native_text_source_evidence
from dungeonmind.contracts.vnext.common import LabelsAllVisibility
from dungeonmind.contracts.vnext.native_source import (
    NativeTextEvidenceSpanRequestV1,
    NativeTextSourceAdmissionV1,
    NativeTextSourceOriginV1,
)
from dungeonmind.infrastructure.postgres.record_admission import RecordAdmissionSelection
import worldkeeper.application.contracts as wk

from application_state.map_publication import (
    MAP_SOURCE_NAMESPACE,
    MapRegionWork,
    current_map_regions,
    lock_map_publication,
    map_origin_is_current,
    preserve_map_depiction,
    read_map_publication,
    save_map_publication,
)
from apps.live_control_server.integrations.dungeonmind import native_registry_source as native
from apps.live_control_server.integrations.dungeonmind.native_world_source_admission import AuthorizedTextAdmissionRepository
from apps.live_control_server.integrations.worldkeeper import registry_standing_consumer as transport
from apps.live_control_server.integrations.dungeonmind import record_document_source as records
from apps.live_control_server.services import automatic_record_document as document
from apps.live_control_server.services import automatic_record_identity as identity
from apps.live_control_server.services.automatic_markdown_commit import AutomaticPublicationPinChanged
from apps.live_control_server.services.automatic_map_grounding import match_map_label
from apps.live_control_server.services.automatic_markdown_publication import (
    NATIVE_AUDIENCE_GRAPH_SCHEMA,
    _current_identities,
    _metadata,
)
from apps.live_control_server.services.graph_writer import commit_prepared_graph_write, compile_evidence_backed_group
from graph_memory.vnext.domain_runtime import GM_LABEL


_LOG = logging.getLogger(__name__)
_PRODUCER = "dungeonbuddy:automatic-map"


def _require_current(work: MapRegionWork) -> None:
    if not map_origin_is_current(work):
        raise ValueError("The map is no longer linked to this place.")


@contextmanager
def _current_map(work):
    with preserve_map_depiction(work):
        _require_current(work)
        yield


def _admit_label(repo, work, context):
    space = work.target.native_world_id
    admission_id = "map-region:" + work.origin_id
    origin = NativeTextSourceOriginV1(
        namespace=MAP_SOURCE_NAMESPACE, object_id=work.origin_id, revision_id=work.content_sha256,
    )
    body = work.label.encode("utf-8")
    digest = sha256(body).hexdigest()
    request = NativeTextSourceAdmissionV1(
        space_id=space,
        admission_id=admission_id,
        expected_parent_revision_id=context["revision_id"],
        created_at=datetime.now(UTC),
        body_text=work.label,
        expected_body_sha256=digest,
        source_classification="dungeonbuddy.source:worldbuilding",
        authority="derived",
        visibility=LabelsAllVisibility(labels=[GM_LABEL]),
        origin=origin,
        spans=[NativeTextEvidenceSpanRequestV1(
            client_ref="map-label", evidence_role="support", start_byte=0, end_byte=len(body),
            expected_slice_sha256=digest,
        )],
    )
    def check():
        _require_current(work)

    receipt = records.receipt(repo, space, admission_id, check)
    if receipt is None:
        domain, profile = native.descriptors(repo, space, context["revision_id"])
        def fence():
            return _current_map(work)

        receipt = records.publish_if_active(repo, request, domain, profile, check, fence)
        if receipt is None:
            receipt = publish_native_text_source_evidence(
                repository=AuthorizedTextAdmissionRepository(repo, check, write_fence=fence),
                domain_contract=domain, semantic_profile=profile, request=request,
            )
    if (receipt.origin != origin
            or len(receipt.bindings) != 1 or receipt.bindings[0].client_ref != "map-label"):
        raise ValueError("The map transcription receipt differs from its exact region.")
    return receipt, request


def _snapshot(work, packet):
    prepared = transport.decode_prepared(packet["prepared"])
    operation = _map_operation(work, packet["parent"])
    transport.verify_prepared_parent(prepared, packet["parent"])
    if (prepared.space_id != work.target.native_world_id or prepared.producer != _PRODUCER
            or prepared.prepared_change_id != operation or prepared.dungeonmind_publication_id != operation):
        raise ValueError("Map publication belongs to another region")

    return prepared


def _commit(repo, work, prepared, packet):
    @contextmanager
    def keep_current():
        if repo.get_publication_receipt(prepared.space_id, prepared.dungeonmind_publication_id):
            yield
            return
        with _current_map(work):
            native.verify_current_source_basis(repo, prepared.space_id, packet["parent"])
            yield

    commit_prepared_graph_write(repo, prepared, confirmed_by=_PRODUCER, commit_fence=keep_current)
    save_map_publication(work, "published", packet["parent"]["revision_id"], packet)


def _map_operation(work, context):
    key = [work.origin_id, context["revision_id"], context["source_epoch"]]
    return "automatic-map:" + sha256(transport.canonical(key)).hexdigest()


def _finish_record(repo, work, binding, packet):
    parent = packet["parent"]
    selected = parent["document_selection"]
    if (selected["admission_id"] != "map-region:" + work.origin_id
            or selected["body_sha256"] != sha256(work.label.encode()).hexdigest()
            or selected["evidence_ref_id"] != packet["evidence_ref_id"]):
        raise ValueError("Map publication differs from the linked region")
    document.commit(
        repo, binding, parent, packet["prepared"], lambda: _current_map(work),
        _PRODUCER, _map_operation(work, parent),
    )
    save_map_publication(work, "published", parent["revision_id"], packet)


def _record_map(repo, work, prior, binding, reader):
    target = work.target
    if (binding["native_world_id"], binding["binding_version"]) != (
        target.native_world_id, target.binding_version,
    ):
        raise ValueError("Map World binding changed")
    if prior and prior[0] == "prepared":
        packet = prior[2]
        if "document_selection" in packet["parent"]:
            try:
                _finish_record(repo, work, binding, packet)
                return
            except AutomaticPublicationPinChanged:
                reader = identity.select(repo, binding, None)
        else:
            prepared = _snapshot(work, packet)
            if repo.get_publication_receipt(target.native_world_id, prepared.dungeonmind_publication_id):
                _commit(repo, work, prepared, packet)
                return
    head = reader.head
    if prior and prior[0] == "held" and prior[1] == head.revision_id:
        return
    match = match_map_label(work.label, reader.map_candidates(work.label), selected_place_id=target.entity_id)
    if match is None:
        save_map_publication(work, "held", head.revision_id)
        return
    save_map_publication(work, "ready", head.revision_id)
    receipt, request = _admit_label(repo, work, {"revision_id": head.revision_id})
    reader = identity.select(repo, binding, None)
    head = reader.head
    if match_map_label(work.label, reader.map_candidates(work.label), selected_place_id=target.entity_id) != match:
        save_map_publication(work, "held", head.revision_id)
        return
    evidence = receipt.bindings[0].evidence_ref_id
    pin = RecordAdmissionSelection(
        head.space_id, head.revision_id, head.source_epoch, request.admission_id, evidence,
        receipt.source_artifact_id, receipt.source_revision_id, request.expected_body_sha256,
    )
    verified, missing = document._resolve(repo, binding, pin, request.spans)
    if missing or verified != {"map-label": evidence}:
        raise ValueError("Map label passage differs from the saved region")
    parent = {"space_id": head.space_id, "revision_id": head.revision_id, "source_epoch": head.source_epoch,
              "document_selection": asdict(pin)}
    intent = _change(work, match, evidence, head.graph_schema)
    prepared = document.prepare(repo, binding, parent, _map_operation(work, parent), intent, frozenset({evidence}))
    packet = {"parent": parent, "prepared": prepared, "evidence_ref_id": evidence}
    save_map_publication(work, "prepared", head.revision_id, packet)
    _finish_record(repo, work, binding, packet)


def _change(work, match, evidence_id, schema):
    metadata = _metadata([evidence_id], None, schema == NATIVE_AUDIENCE_GRAPH_SCHEMA)
    operations = (wk.UseExisting(match.entity_id, (wk.CreateFact(
        "map-label", "dnd5e:summary", wk.LiteralFactValue.from_json(f"A map labels this place “{match.label}”."), metadata,
    ),)),)
    return compile_evidence_backed_group(
        work.target.native_world_id, operations, frozenset({evidence_id}), producer=_PRODUCER,
    )


def publish_map_label(work: MapRegionWork) -> None:
    space = work.target.native_world_id
    with lock_map_publication(work) as granted:
        if not granted:
            return
        prior = read_map_publication(work)
        if prior and prior[0] == "published":
            return
        repo = native.repository()
        if type(repo) is native._GraphRepository:
            binding = native.binding(work.target.world_id)
            reader = identity.select(repo, binding, None)
            if reader is not None:
                return _record_map(repo, work, prior, binding, reader)
        context, access = native.access_context(repo, space)
        if prior and prior[0] == "prepared":
            packet = prior[2]
            prepared = _snapshot(work, packet)
            if (repo.get_publication_receipt(space, prepared.dungeonmind_publication_id)
                    or context == packet["parent"]):
                _commit(repo, work, prepared, packet)
                return
        if prior and prior[0] == "held" and prior[1] == context["revision_id"]:
            return

        identities, _, _ = _current_identities(repo, space, context["revision_id"], None, include_campaigns=True)
        match = match_map_label(work.label, identities, selected_place_id=work.target.entity_id)
        if match is None:
            save_map_publication(work, "held", context["revision_id"])
            return

        save_map_publication(work, "ready", context["revision_id"])
        receipt, _ = _admit_label(repo, work, context)
        evidence_id = receipt.bindings[0].evidence_ref_id
        current, access = native.access_context(repo, space)
        identities, _, _ = _current_identities(repo, space, current["revision_id"], None, include_campaigns=True)
        if match_map_label(work.label, identities, selected_place_id=work.target.entity_id) != match:
            save_map_publication(work, "held", current["revision_id"])
            return
        opened = open_admitted_native_text(access, evidence_id)
        if (opened.status != "available" or opened.body_text != work.label
                or opened.span_start_byte != 0 or opened.span_end_byte != len(work.label.encode("utf-8"))):
            raise ValueError("The admitted map transcription differs from this region.")
        intent = _change(work, match, evidence_id, access.parsed.graph_schema)
        domain, profile = native.descriptors(repo, space, current["revision_id"])
        prepared = transport.runtime(
            repo, domain, profile, now=datetime.now(UTC), operation_id=_map_operation(work, current),
        ).prepare_change(intent)
        transport.verify_prepared_parent(prepared, current)
        packet = {"parent": current, "prepared": transport.encode_prepared(prepared), "evidence_ref_id": evidence_id}
        save_map_publication(work, "prepared", current["revision_id"], packet)
        _commit(repo, work, prepared, packet)


def reconcile_map_publications(stop) -> None:
    after = None
    while not stop.is_set():
        work, after = current_map_regions(after)
        for region in work:
            if stop.is_set():
                return
            try:
                publish_map_label(region)
            except Exception as error:
                _LOG.warning("Map label publication deferred (%s)", type(error).__name__)
        if after is None:
            return
