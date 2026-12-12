"""Publish an exact visible map label against an explicitly linked place."""

from contextlib import contextmanager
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
    receipt = repo.get_native_source_admission_receipt(space, admission_id)
    if receipt is None:
        domain, profile = native.descriptors(repo, space, context["revision_id"])
        repository = AuthorizedTextAdmissionRepository(
            repo, lambda: _require_current(work), write_fence=lambda: _current_map(work),
        )
        receipt = publish_native_text_source_evidence(
            repository=repository,
            domain_contract=domain,
            semantic_profile=profile,
            request=NativeTextSourceAdmissionV1(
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
            ),
        )
    if (receipt.origin != origin
            or len(receipt.bindings) != 1 or receipt.bindings[0].client_ref != "map-label"):
        raise ValueError("The map transcription receipt differs from its exact region.")
    return receipt.bindings[0].evidence_ref_id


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


def publish_map_label(work: MapRegionWork) -> None:
    space = work.target.native_world_id
    with lock_map_publication(work) as granted:
        if not granted:
            return
        prior = read_map_publication(work)
        if prior and prior[0] == "published":
            return
        repo = native.repository()
        context, access = native.access_context(repo, space)
        if prior and prior[0] == "prepared":
            packet = prior[2]
            prepared = transport.decode_prepared(packet["prepared"])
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
        evidence_id = _admit_label(repo, work, context)
        current, access = native.access_context(repo, space)
        identities, _, _ = _current_identities(repo, space, current["revision_id"], None, include_campaigns=True)
        if match_map_label(work.label, identities, selected_place_id=work.target.entity_id) != match:
            save_map_publication(work, "held", current["revision_id"])
            return
        opened = open_admitted_native_text(access, evidence_id)
        if (opened.status != "available" or opened.body_text != work.label
                or opened.span_start_byte != 0 or opened.span_end_byte != len(work.label.encode("utf-8"))):
            raise ValueError("The admitted map transcription differs from this region.")
        metadata = _metadata([evidence_id], None, access.parsed.graph_schema == NATIVE_AUDIENCE_GRAPH_SCHEMA)
        operations = (wk.UseExisting(match.entity_id, (wk.CreateFact(
            "map-label", "dnd5e:summary", wk.LiteralFactValue.from_json(f"A map labels this place “{match.label}”."), metadata,
        ),)),)
        intent = compile_evidence_backed_group(space, operations, frozenset({evidence_id}), producer=_PRODUCER)
        domain, profile = native.descriptors(repo, space, current["revision_id"])
        identity = sha256(transport.canonical([work.origin_id, current["revision_id"], current["source_epoch"]])).hexdigest()
        prepared = transport.runtime(
            repo, domain, profile, now=datetime.now(UTC), operation_id=f"automatic-map:{identity}",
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
