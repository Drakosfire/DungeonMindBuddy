"""Prepare, journal and recover one exact automatic Graph publication."""

from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime
from hashlib import sha256

from fastapi.encoders import jsonable_encoder

from graph_memory.extraction.processing_timing import span
from application_state.ingest.document_publication import PublicationCandidate, save_publication_candidate
from apps.live_control_server.integrations.dungeonmind import native_registry_source as native
from apps.live_control_server.integrations.worldkeeper import registry_standing_consumer as transport
from apps.live_control_server.services.graph_writer import commit_prepared_graph_write, compile_evidence_backed_group

PRODUCER = "dungeonbuddy:automatic-markdown"


class AutomaticPublicationPinChanged(ValueError):
    """A first commit must be replanned at a fresh authority pin."""


class AutomaticPublicationBindingChanged(AutomaticPublicationPinChanged):
    """Retain the old packet without touching a Graph outside the authorized binding."""


def prepare_automatic_candidate(repository, context, candidate, operations, support_refs, *, binding, assessment, entity_id=None):
    """Save the complete packet before allowing any Graph mutation."""
    if candidate.state != "deferred":
        raise ValueError("Only an unpublished candidate can be prepared")
    space = context["space_id"]
    if binding["native_world_id"] != space or candidate.binding_version != binding["binding_version"]:
        raise AutomaticPublicationBindingChanged("Current World binding differs from the preparation pin")
    intent = compile_evidence_backed_group(space, tuple(operations), support_refs, producer=PRODUCER)
    domain, profile = native.descriptors(repository, space, context["revision_id"])
    operation_keys = [
        space, candidate.binding_version, candidate.work_id, candidate.kind, candidate.candidate_id, candidate.generation,
    ]
    operation_id = f"automatic-markdown:{sha256(transport.canonical(operation_keys)).hexdigest()}"
    prepared = transport.runtime(
        repository, domain, profile, now=datetime.now(UTC), operation_id=operation_id,
    ).prepare_change(intent)
    transport.verify_prepared_parent(prepared, context)
    if prepared.prepared_operations != intent.operations:
        raise ValueError("Automatic Graph preparation changed candidate operations")
    return save_publication_candidate(replace(candidate, state="prepared", payload={
        "parent": context, "binding": binding, "prepared": transport.encode_prepared(prepared), "entity_id": entity_id,
        "assessment": assessment,
    }))


@span("graph_commit")
def commit_automatic_candidate(repository, candidate: PublicationCandidate, *, binding, source_fence):
    """Recover committed packets directly. Hold the saved revision on first commit."""
    if candidate.state != "prepared":
        raise ValueError("Automatic publication requires a durable prepared packet")
    parent = candidate.payload["parent"]
    if (candidate.payload["binding"] != binding or parent["space_id"] != binding["native_world_id"]
            or candidate.binding_version != binding["binding_version"]):
        raise AutomaticPublicationBindingChanged("Prepared publication belongs to a previous World binding")
    prepared = transport.decode_prepared(candidate.payload["prepared"])
    transport.verify_prepared_parent(prepared, parent)
    if prepared.producer != PRODUCER:
        raise ValueError("Automatic publication packet has another producer")

    @contextmanager
    def fence_first_commit():
        if repository.get_publication_receipt(prepared.space_id, prepared.dungeonmind_publication_id) is not None:
            yield
            return
        with source_fence():
            current, _ = native.access_context(repository, prepared.space_id)
            if parent != current:
                raise AutomaticPublicationPinChanged("Native Graph or admitted source changed before publication")
            yield

    result = commit_prepared_graph_write(
        repository, prepared, confirmed_by=PRODUCER, commit_fence=fence_first_commit,
    )
    return save_publication_candidate(replace(candidate, state="published", payload={
        "parent": parent, "binding": binding, "result": jsonable_encoder(result),
        "entity_id": candidate.payload.get("entity_id"), "assessment": candidate.payload.get("assessment", {}),
    }))
