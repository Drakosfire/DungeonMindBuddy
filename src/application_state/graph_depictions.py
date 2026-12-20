"""Explicit visual references on Graph objects, backed by immutable media."""

from contextlib import nullcontext
from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
import json
from uuid import UUID

from psycopg import Connection
from psycopg.rows import dict_row

from application_state.errors import ApplicationStateConflictError, ApplicationStateNotFoundError
from application_state.unit_of_work import unit_of_work
from application_state.visual_evidence import READER_VERSION, admit_visual_reading


@dataclass(frozen=True, slots=True)
class GraphDepictionTarget:
    world_id: str
    native_world_id: str
    binding_version: int
    entity_id: str

    def keys(self):
        return self.world_id, self.native_world_id, self.binding_version, self.entity_id


@dataclass(frozen=True, slots=True)
class GraphDepiction:
    asset_id: UUID
    content_sha256: str
    media_type: str
    width: int
    height: int
    visual_state: str | None = None
    visual_width: int | None = None
    visual_height: int | None = None
    visual_regions: list[dict] | None = None


def visual_region_id(asset_id: UUID, content_sha256: str, width: int, height: int, region: dict) -> str:
    return sha256(json.dumps([
        str(asset_id), content_sha256, READER_VERSION, width, height, region,
    ], sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def list_graph_depictions(target: GraphDepictionTarget, *, media_owner: str, connection: Connection | None = None) -> tuple[GraphDepiction, ...]:
    """Return current retained originals; delivery remains subject to media access."""
    scope = unit_of_work() if connection is None else nullcontext(connection)
    with scope as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """SELECT asset.asset_id, asset.content_sha256, asset.mime_type AS media_type, asset.width, asset.height,
                      reading.state AS visual_state, reading.reading -> 'regions' AS visual_regions,
                      (reading.reading ->> 'width')::integer AS visual_width,
                      (reading.reading ->> 'height')::integer AS visual_height
               FROM media.graph_depiction AS depiction
               JOIN workspace.world_native_binding AS binding
                 ON binding.world_id = depiction.world_id
                AND binding.native_world_id = depiction.native_world_id
                AND binding.binding_version = depiction.binding_version
               JOIN media.asset AS asset ON asset.asset_id = depiction.asset_id
               JOIN media.storage AS storage ON storage.asset_id = asset.asset_id
               LEFT JOIN media.visual_reading AS reading ON reading.asset_id = asset.asset_id
                     AND reading.reader_version = %s
               WHERE (depiction.world_id, depiction.native_world_id, depiction.binding_version, depiction.entity_id)
                     = (%s, %s, %s, %s)
                 AND asset.owner_id = %s AND storage.state IN ('staged', 'ready') AND binding.status = 'active'
               ORDER BY depiction.created_at, asset.asset_id""",
            (READER_VERSION, *target.keys(), media_owner),
        )
        depictions = []
        for row in cur.fetchall():
            regions = row["visual_regions"]
            if regions is not None:
                row["visual_regions"] = [
                    {
                        **region,
                        "region_id": visual_region_id(
                            row["asset_id"], row["content_sha256"],
                            row["visual_width"], row["visual_height"], region,
                        ),
                    }
                    for region in regions
                ]
            depictions.append(GraphDepiction(**row))
        return tuple(depictions)


def save_graph_depiction(
    target: GraphDepictionTarget,
    *,
    media_owner: str,
    asset_id: UUID | None = None,
    previous_asset_id: UUID | None = None,
    authorize: Callable[[Connection], None],
) -> None:
    """Attach, replace, or remove a specific depiction in one App transaction."""
    if asset_id is None and previous_asset_id is None:
        raise ValueError("Select an image to attach or remove.")
    with unit_of_work() as conn:
        conn.execute(
            "SELECT 1 FROM workspace.managed_world WHERE world_id = %s FOR SHARE",
            (target.world_id,),
        )
        current = conn.execute(
            """SELECT 1 FROM workspace.world_native_binding
               WHERE world_id = %s AND native_world_id = %s AND binding_version = %s AND status = 'active'""",
            target.keys()[:3],
        ).fetchone()
        if current is None:
            raise ApplicationStateConflictError("Graph World binding changed.")
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(jsonb_build_array('graph-depictions', %s::text, %s::text)::text, 0))",
            (target.world_id, target.entity_id),
        )
        authorize(conn)
        if asset_id is not None:
            from application_state.media_deletion import guard_asset

            guard_asset(conn, asset_id)
            retained = conn.execute(
                """SELECT 1 FROM media.asset AS asset JOIN media.storage AS storage USING (asset_id)
                   WHERE asset.asset_id = %s AND asset.owner_id = %s AND storage.state IN ('staged', 'ready')""",
                (asset_id, media_owner),
            ).fetchone()
            if retained is None:
                raise ApplicationStateNotFoundError("Saved image is unavailable.")
        existing = {
            row[0] for row in conn.execute(
                """SELECT asset_id FROM media.graph_depiction
                   WHERE (world_id, native_world_id, binding_version, entity_id) = (%s, %s, %s, %s)
                     AND asset_id IN (%s, %s)""",
                (*target.keys(), asset_id, previous_asset_id),
            )
        }
        if previous_asset_id is not None and previous_asset_id not in existing:
            if asset_id is None or asset_id in existing:
                return
            raise ApplicationStateConflictError("The depiction changed before replacement.")
        if asset_id is not None:
            conn.execute(
                """INSERT INTO media.graph_depiction (world_id, native_world_id, binding_version, entity_id, asset_id)
                   VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING""",
                (*target.keys(), asset_id),
            )
            admit_visual_reading(conn, asset_id)
        if previous_asset_id is not None and previous_asset_id != asset_id:
            conn.execute(
                """DELETE FROM media.graph_depiction
                   WHERE (world_id, native_world_id, binding_version, entity_id, asset_id) = (%s, %s, %s, %s, %s)""",
                (*target.keys(), previous_asset_id),
            )
