"""Detect changes to document and map support outside Core's source epoch."""

from dataclasses import dataclass
from uuid import UUID

from application_state.unit_of_work import checked_unit_of_work


@dataclass(frozen=True, slots=True)
class GraphSupportGeneration:
    world_id: str
    native_world_id: str
    binding_version: int
    local: UUID
    shared: UUID


def graph_support_generation(
    world_id: str, native_world_id: str, binding_version: int,
) -> GraphSupportGeneration | None:
    """Read both tokens with the exact active binding in one statement.

    Equality only proves that Buddy's support inputs did not change. The
    caller must independently check authorization, revision and Core sources.
    A missing generation never permits reuse, even across two missing reads.
    """
    with checked_unit_of_work() as conn:
        row = conn.execute(
            """SELECT w.generation, s.generation
               FROM workspace.world_native_binding AS b
               JOIN workspace.graph_support_generation AS w USING (world_id)
               CROSS JOIN workspace.graph_support_generation AS s
               WHERE b.world_id=%s AND b.native_world_id=%s AND b.binding_version=%s
                 AND b.status='active' AND s.world_id IS NULL""",
            (world_id, native_world_id, binding_version),
        ).fetchone()
    if row is None:
        return None
    return GraphSupportGeneration(world_id, native_world_id, binding_version, *row)
