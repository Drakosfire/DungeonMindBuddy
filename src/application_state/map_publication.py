"""Current private map-source authority and durable publication packets."""

from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from hashlib import sha256
import json
from uuid import UUID

from psycopg import Connection
from psycopg.types.json import Jsonb

from application_state.graph_depictions import GraphDepictionTarget, visual_region_id
from application_state.unit_of_work import unit_of_work
from application_state.visual_evidence import READER_VERSION


MAP_SOURCE_NAMESPACE = "dungeonbuddy.map-region.v1"


@dataclass(frozen=True, slots=True)
class MapRegionWork:
    target: GraphDepictionTarget
    asset_id: UUID
    content_sha256: str
    region_id: str
    label: str

    @property
    def origin_id(self) -> str:
        return sha256(json.dumps([
            *self.target.keys(), str(self.asset_id), self.region_id,
        ], ensure_ascii=False).encode()).hexdigest()


def retain_map_origin(conn, asset_id: UUID) -> None:
    conn.execute("INSERT INTO media.map_original(asset_id) VALUES (%s) ON CONFLICT DO NOTHING", (asset_id,))


def pending_map_regions(after: tuple[str, str, UUID] | None = None) -> tuple[list[MapRegionWork], tuple[str, str, UUID] | None]:
    """Return unresolved labels and a cursor over current depictions."""
    boundary = "AND (d.world_id, d.entity_id, d.asset_id) > (%s, %s, %s)" if after else ""
    with unit_of_work() as conn:
        rows = conn.execute(
            """
            SELECT d.world_id, d.native_world_id, d.binding_version, d.entity_id, d.asset_id,
                   a.content_sha256, r.reading
            FROM media.graph_depiction AS d
            JOIN workspace.world_native_binding AS b
              ON (b.world_id, b.native_world_id, b.binding_version) = (d.world_id, d.native_world_id, d.binding_version)
            JOIN media.asset AS a USING (asset_id)
            JOIN media.storage AS s USING (asset_id)
            JOIN media.visual_reading AS r USING (asset_id)
            LEFT JOIN media.map_original AS marked USING (asset_id)
            WHERE b.status = 'active' AND s.state IN ('staged', 'ready')
              AND r.state = 'complete' AND r.reader_version = %s
              AND (marked.asset_id IS NOT NULL OR a.provenance -> 'settings' ->> 'purpose' = 'map')
            """ + boundary + " ORDER BY d.world_id, d.entity_id, d.asset_id LIMIT 25",
            (READER_VERSION, *(after or ())),
        ).fetchall()
        candidates = []
        for world, native, binding, entity, asset, digest, reading in rows:
            target = GraphDepictionTarget(world, native, binding, entity)
            for region in reading["regions"]:
                if region["kind"] == "visible_text":
                    region_id = visual_region_id(asset, digest, reading["width"], reading["height"], region)
                    work = MapRegionWork(target, asset, digest, region_id, region["text"])
                    candidates.append((work.origin_id, work))
        published = set()
        if candidates:
            published = {origin_id for origin_id, in conn.execute(
                "SELECT origin_id FROM media.map_publication "
                "WHERE state = 'published' AND origin_id = ANY(%s)",
                ([origin_id for origin_id, _ in candidates],),
            ).fetchall()}
    # Advance even when every label in this page already has a receipt.
    cursor = (rows[-1][0], rows[-1][3], rows[-1][4]) if len(rows) == 25 else None
    return [work for origin_id, work in candidates if origin_id not in published], cursor


def read_map_publication(work: MapRegionWork):
    with unit_of_work() as conn:
        return conn.execute(
            "SELECT state, parent_revision_id, packet FROM media.map_publication WHERE origin_id = %s",
            (work.origin_id,),
        ).fetchone()


def save_map_publication(work: MapRegionWork, state: str, parent: str, packet=None) -> None:
    with unit_of_work() as conn:
        from application_state.media_deletion import guard_asset

        guard_asset(conn, work.asset_id)
        conn.execute(
            """
            INSERT INTO media.map_publication(world_id, native_world_id, binding_version, entity_id, asset_id,
                origin_id, content_sha256, region_id, state, parent_revision_id, packet)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (origin_id) DO UPDATE
                SET state = EXCLUDED.state, parent_revision_id = EXCLUDED.parent_revision_id, packet = EXCLUDED.packet
            WHERE media.map_publication.state <> 'published'
            """,
            (*work.target.keys(), work.asset_id, work.origin_id, work.content_sha256, work.region_id,
             state, parent, Jsonb(packet) if packet is not None else None),
        )


def readable_map_origins(native_world_id: str, origin_ids: set[str]) -> dict[str, str]:
    if not origin_ids:
        return {}
    with unit_of_work() as conn:
        return dict(conn.execute(
            """
            SELECT p.origin_id, p.content_sha256
            FROM media.map_publication AS p
            JOIN media.graph_depiction AS d ON
                (p.world_id, p.native_world_id, p.binding_version, p.entity_id, p.asset_id)
                = (d.world_id, d.native_world_id, d.binding_version, d.entity_id, d.asset_id)
            JOIN workspace.world_native_binding AS b ON
                (d.world_id, d.native_world_id, d.binding_version)
                = (b.world_id, b.native_world_id, b.binding_version)
            JOIN media.storage AS s ON s.asset_id = d.asset_id
            WHERE b.status = 'active' AND p.native_world_id = %s AND p.state <> 'held'
              AND p.origin_id = ANY(%s) AND s.state IN ('staged', 'ready')
            """,
            (native_world_id, list(origin_ids)),
        ).fetchall())


def map_origin_is_current(work: MapRegionWork) -> bool:
    return readable_map_origins(work.target.native_world_id, {work.origin_id}).get(work.origin_id) == work.content_sha256


@contextmanager
def lock_map_publication(work: MapRegionWork):
    with unit_of_work() as conn:
        granted, = conn.execute(
            "SELECT pg_try_advisory_xact_lock(hashtextextended(%s, 0))",
            ("map-publication:" + work.origin_id,),
        ).fetchone()
        # Keep this lock across the whole native publication, including
        # the gap between the native response and its APP receipt.
        if granted:
            granted, = conn.execute(
                "SELECT pg_try_advisory_xact_lock_shared(hashtextextended(%s,0))",
                ("buddy-world:" + work.target.world_id,),
            ).fetchone()
        if granted:
            granted = conn.execute(
                """SELECT 1 FROM workspace.purge_operation
                   WHERE world_id=%s AND request->>'target_kind'='world'""",
                (work.target.world_id,),
            ).fetchone() is None
        yield granted


@contextmanager
def preserve_map_depiction(work: MapRegionWork):
    """Keep the current depiction and binding stable through native writes."""
    with unit_of_work() as conn:
        conn.execute(
            "SELECT 1 FROM workspace.managed_world WHERE world_id = %s FOR SHARE",
            (work.target.world_id,),
        )
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(jsonb_build_array('graph-depictions', %s::text, %s::text)::text, 0))",
            (work.target.world_id, work.target.entity_id),
        )
        yield


def map_evidence_links(target: GraphDepictionTarget, *, connection: Connection | None = None) -> dict[str, str]:
    scope = unit_of_work() if connection is None else nullcontext(connection)
    with scope as conn:
        return dict(conn.execute(
            """
            SELECT p.packet ->> 'evidence_ref_id', p.region_id
            FROM media.map_publication AS p
            JOIN media.graph_depiction AS d ON
                (p.world_id, p.native_world_id, p.binding_version, p.entity_id, p.asset_id)
                = (d.world_id, d.native_world_id, d.binding_version, d.entity_id, d.asset_id)
            JOIN media.storage AS s ON s.asset_id = d.asset_id
            WHERE (d.world_id, d.native_world_id, d.binding_version, d.entity_id) = (%s, %s, %s, %s)
              AND p.state = 'published' AND s.state IN ('staged', 'ready')
              AND p.packet ->> 'evidence_ref_id' IS NOT NULL
            """,
            target.keys(),
        ).fetchall())
