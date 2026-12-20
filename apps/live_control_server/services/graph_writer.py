"""Compile authorized Buddy graph commands into WorldKeeper intents."""

from contextlib import nullcontext
from dataclasses import dataclass
from typing import Literal

from graph_memory.vnext.domain_runtime import GM_LABEL
from worldkeeper.application import contracts as wk


@dataclass(frozen=True)
class GraphWriteBinding:
    """Host-verified context for one write or an exact replay."""

    principal_subject: str
    native_world_id: str
    expected_revision_id: str
    evidence_ref_id: str
    audience_schema: bool


@dataclass(frozen=True)
class CreateNamedObject:
    kind: Literal["person", "location", "player_character"]
    name: str


@dataclass(frozen=True)
class ConnectObjects:
    source_id: str
    predicate: str
    target_id: str


@dataclass(frozen=True)
class CreateAndConnect:
    new_object: CreateNamedObject
    existing_id: str
    predicate: str
    new_object_end: Literal["source", "target"]


def compile_evidence_backed_group(
    native_world_id: str,
    operations: tuple[wk.WorldOperation, ...],
    admitted_support_refs: frozenset[str],
    *,
    producer: str,
) -> wk.WorldChangeIntent:
    """Bind all mutations in one publication to support admitted for its source."""
    if not native_world_id or not producer or not operations or not admitted_support_refs:
        raise ValueError("An evidence-backed group requires a World, producer, operations and support")
    for operation in operations:
        if isinstance(operation, wk.CreateRelationship):
            assertions = (operation,)
        else:
            assertions = operation.facts
        if isinstance(operation, wk.CreateObject):
            named = any(
                fact.predicate == "dnd5e:name" and isinstance(fact.value, wk.LiteralFactValue)
                and isinstance(fact.value.value, str) and fact.value.value.strip()
                for fact in operation.facts
            )
            classified = any(
                fact.predicate == "dnd5e:classification" and isinstance(fact.value, wk.TermRefFactValue)
                and fact.value.term.strip()
                for fact in operation.facts
            )
            if not named or not classified:
                raise ValueError("A new Graph object requires a supported name and classification")
        for assertion in assertions:
            refs = assertion.metadata.evidence_ref_ids
            if not refs or not admitted_support_refs.issuperset(refs):
                raise ValueError("Every Graph assertion must cite admitted support for this source")
    return wk.WorldChangeIntent(space_id=native_world_id, producer=producer, operations=operations)


def commit_prepared_graph_write(repository, prepared, *, confirmed_by: str, commit_fence=nullcontext):
    """Commit or recover the exact prepared write against its original descriptors."""
    from apps.live_control_server.integrations.dungeonmind import native_registry_source as native
    from apps.live_control_server.integrations.worldkeeper import registry_standing_consumer as transport

    domain, profile = native.descriptors(repository, prepared.space_id, prepared.expected_parent_revision_id)
    runtime = transport.runtime(
        repository, domain, profile, now=prepared.prepared_at,
        operation_id=prepared.prepared_change_id,
    )
    with commit_fence():
        return runtime.commit_prepared_change(prepared, confirmed_by=confirmed_by)


def compile_graph_write(
    operation: CreateNamedObject | ConnectObjects | CreateAndConnect,
    binding: GraphWriteBinding,
    *,
    producer: str,
) -> wk.WorldChangeIntent:
    """Compile an operation after the caller checks authority and the parent."""
    if not all((
        binding.principal_subject, binding.native_world_id,
        binding.expected_revision_id, binding.evidence_ref_id,
    )):
        raise ValueError("Graph write binding is incomplete")
    new_object = operation.new_object if isinstance(operation, CreateAndConnect) else operation
    if isinstance(new_object, CreateNamedObject):
        if not new_object.name.strip() or new_object.kind not in {"person", "location", "player_character"}:
            raise ValueError("Graph objects require a name and a supported kind")
    if binding.audience_schema:
        model = wk.AudienceAssertionMetadata
        state = {"lifecycle": "active"}
    else:
        model = wk.AssertionMetadata
        state = {"standing": "established"}
    metadata = model(
        scope=(),
        visibility=wk.Visibility("labels_any", (GM_LABEL,)),
        epistemic_basis="asserted",
        claim_mode="dungeonbuddy.claim:fact",
        temporal_scope=wk.TemporalScope(kind="unknown"),
        evidence_ref_ids=(binding.evidence_ref_id,),
        **state,
    )
    operations = []
    if isinstance(new_object, CreateNamedObject):
        classification = {
            "person": "dnd5e:npc", "location": "dnd5e:location",
            "player_character": "dnd5e:player_character",
        }[new_object.kind]
        operations.append(
            wk.CreateObject(
                "new-object",
                (
                    wk.CreateFact(
                        "new-object-name",
                        "dnd5e:name",
                        wk.LiteralFactValue.from_json(new_object.name),
                        metadata,
                    ),
                    wk.CreateFact(
                        "new-object-classification",
                        "dnd5e:classification",
                        wk.TermRefFactValue(classification),
                        metadata,
                    ),
                ),
            ),
        )
    if isinstance(operation, CreateAndConnect):
        if operation.new_object_end not in {"source", "target"}:
            raise ValueError("The new object must be the source or target")
        existing = wk.DurableObjectRef(operation.existing_id)
        created = wk.ResultOf("new-object")
        source, target = (
            (created, existing) if operation.new_object_end == "source" else (existing, created)
        )
        operations.append(wk.CreateRelationship(
            "new-relationship", source, operation.predicate, target, metadata,
        ))
    elif isinstance(operation, ConnectObjects):
        operations.append(wk.CreateRelationship(
            "new-relationship",
            wk.DurableObjectRef(operation.source_id),
            operation.predicate,
            wk.DurableObjectRef(operation.target_id),
            metadata,
        ))
    return wk.WorldChangeIntent(
        space_id=binding.native_world_id,
        producer=producer,
        operations=tuple(operations),
    )
