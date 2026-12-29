"""Publish an exact visible map label against an explicitly linked place."""

from contextlib import contextmanager
from dataclasses import asdict
from datetime import UTC, datetime
from hashlib import sha256
import logging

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
    lock_map_publication,
    map_origin_is_current,
    pending_map_regions,
    preserve_map_depiction,
    read_map_publication,
    save_map_publication,
)
from apps.live_control_server.integrations.dungeonmind import native_registry_source as native
from apps.live_control_server.integrations.worldkeeper import registry_standing_consumer as transport
from apps.live_control_server.integrations.dungeonmind import record_document_source as records
from apps.live_control_server.services import automatic_record_document as document
from apps.live_control_server.services import automatic_record_identity as identity
from apps.live_control_server.services.automatic_markdown_commit import AutomaticPublicationPinChanged
from apps.live_control_server.services.automatic_map_grounding import match_map_label
from apps.live_control_server.services.automatic_markdown_publication import (
    NATIVE_AUDIENCE_GRAPH_SCHEMA,
    _metadata,
)
from apps.live_control_server.services.graph_writer import compile_evidence_backed_group
from graph_memory.vnext.domain_runtime import GM_LABEL, resolve_dungeonbuddy_descriptors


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


def _admit_label(repo, work, head):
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
        expected_parent_revision_id=head.revision_id,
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
        domain, profile = resolve_dungeonbuddy_descriptors(
            domain_ref=head.domain_contract_ref, profile_ref=head.semantic_profile_ref,
        )
        receipt = records.publish(
            repo, request, domain, profile, check, lambda: _current_map(work),
        )
    if (receipt.origin != origin
            or len(receipt.bindings) != 1 or receipt.bindings[0].client_ref != "map-label"):
        raise ValueError("The map transcription receipt differs from its exact region.")
    return receipt, request


def _recover_snapshot_publication(repo, work, packet):
    prepared = transport.decode_prepared(packet["prepared"])
    operation = _map_operation(work, packet["parent"])
    transport.verify_prepared_parent(prepared, packet["parent"])
    if (prepared.space_id != work.target.native_world_id or prepared.producer != _PRODUCER
            or prepared.prepared_change_id != operation or prepared.dungeonmind_publication_id != operation):
        raise ValueError("Map publication belongs to another region")
    if tuple(witness.evidence_ref_id for witness in prepared.evidence_witnesses) != (
        packet["evidence_ref_id"],
    ):
        raise ValueError("Map publication evidence differs from its saved review")

    space, publication_id = prepared.space_id, prepared.dungeonmind_publication_id
    publication = repo.get_prospective_publication(space, publication_id)
    receipt = repo.get_publication_receipt(space, publication_id)
    if publication is None and receipt is None:
        return False
    if publication is None or receipt is None or publication.publication_receipt != receipt:
        raise ValueError("Map publication receipt and saved result disagree")
    domain, profile = native.descriptors(repo, space, prepared.expected_parent_revision_id)
    verified = transport.verify_saved_publication(
        repo, publication, prepared, domain, profile,
        check=lambda: _require_current(work), confirmed_by=_PRODUCER,
    )
    if not verified.verification.exact_child_read_back:
        raise ValueError("Map publication child could not be verified")
    save_map_publication(work, "published", packet["parent"]["revision_id"], packet)
    return True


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
        elif _recover_snapshot_publication(repo, work, packet):
            return
    head = reader.head
    if prior and prior[0] == "held" and prior[1] == head.revision_id:
        return
    match = match_map_label(work.label, reader.map_candidates(work.label), selected_place_id=target.entity_id)
    if match is None:
        save_map_publication(work, "held", head.revision_id)
        return
    save_map_publication(work, "ready", head.revision_id)
    receipt, request = _admit_label(repo, work, head)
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
    verified, missing = document._resolve(
        repo, pin, request.spans, allowed=lambda: document._allowed(binding),
    )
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
    with lock_map_publication(work) as granted:
        if not granted:
            return
        prior = read_map_publication(work)
        if prior and prior[0] == "published":
            return
        repo = native.repository()
        binding = native.binding(work.target.world_id)
        reader = identity.select(repo, binding, None)
        if reader is None:
            raise ValueError("Map label publication requires record storage")
        _record_map(repo, work, prior, binding, reader)


def reconcile_map_publications(stop) -> None:
    after = None
    while not stop.is_set():
        work, after = pending_map_regions(after)
        for region in work:
            if stop.is_set():
                return
            try:
                publish_map_label(region)
            except Exception as error:
                _LOG.warning("Map label publication deferred (%s)", type(error).__name__)
        if after is None:
            return
