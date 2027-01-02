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
    world_id: str, native_world_id: str, binding_version: int, *, exclude_world_purge: bool = False,
) -> GraphSupportGeneration | None:
    """Read both tokens with the exact active binding in one statement.

    Equality only proves that Buddy's support inputs did not change. The
    caller must independently check authorization, revision and Core sources.
    Build recap admission also requires excluding Worlds with a purge claim.
    A missing generation never permits reuse, even across two missing reads.
    """
    with checked_unit_of_work() as conn:
        row = conn.execute(
            """SELECT w.generation, s.generation
               FROM workspace.world_native_binding AS b
               JOIN workspace.graph_support_generation AS w USING (world_id)
               CROSS JOIN workspace.graph_support_generation AS s
               WHERE b.world_id=%s AND b.native_world_id=%s AND b.binding_version=%s
                 AND b.status='active' AND s.world_id IS NULL
                 AND (NOT %s OR NOT EXISTS (
                     SELECT FROM workspace.purge_operation AS p
                     WHERE p.world_id=b.world_id AND p.request->>'target_kind'='world'
                 ))""",
            (world_id, native_world_id, binding_version, exclude_world_purge),
        ).fetchone()
    if row is None:
        return None
    return GraphSupportGeneration(world_id, native_world_id, binding_version, *row)
