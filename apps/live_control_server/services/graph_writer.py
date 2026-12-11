"""Compile authorized Buddy graph commands into WorldKeeper intents."""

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
    kind: Literal["person", "location"]
    name: str


@dataclass(frozen=True)
class ConnectObjects:
    source_id: str
    predicate: str
    target_id: str


def compile_graph_write(
    operation: CreateNamedObject | ConnectObjects,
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
    if isinstance(operation, CreateNamedObject):
        if not operation.name.strip() or operation.kind not in {"person", "location"}:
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
    if isinstance(operation, CreateNamedObject):
        classification = (
            "dnd5e:npc" if operation.kind == "person" else "dnd5e:location"
        )
        operations = (
            wk.CreateObject(
                "new-object",
                (
                    wk.CreateFact(
                        "new-object-name",
                        "dnd5e:name",
                        wk.LiteralFactValue.from_json(operation.name),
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
    else:
        operations = (
            wk.CreateRelationship(
                "new-relationship",
                wk.DurableObjectRef(operation.source_id),
                operation.predicate,
                wk.DurableObjectRef(operation.target_id),
                metadata,
            ),
        )
    return wk.WorldChangeIntent(
        space_id=binding.native_world_id,
        producer=producer,
        operations=operations,
    )
