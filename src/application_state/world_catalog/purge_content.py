"""Private database content stamp for World confirmation. Never a deletion capability."""

from dataclasses import dataclass
from hashlib import sha256

import psycopg

from application_state.errors import ApplicationStateConflictError
from application_state.mechanics_revisions.purge import PurgeTarget
from application_state.media_deletion import check_foreign_image_links
from application_state.world_catalog.purge import ProvisioningReservation, WorldBinding
from application_state.world_catalog.purge_sessions import SESSION_CONFLICT


# Static, reviewed ownership paths only. The journal must not change its own
# input stamp when it records a claim. Guest releases and grants block earlier.
_DIRECT = {
    "agent": """
        automatic_retry_grant build_image_move_review
        build_proposal build_proposal_review command_receipt command_resolution
        composer_draft conversation conversation_draft_revision
        conversation_name creative_origin creative_revision import_receipt turn
        turn_retry work_plan world_state""",
    "combat": """encounter mechanics_adoption run_scene_cancellation run_scene_encounter
        scene_template scene_template_cancellation""",
    "content": "connected_page_operation work_object work_revision",
    "ingest": "document_revision_work document_support_work statement_proposal_operation",
    "loose_ends": """thread decision manual_evidence scene_pin history_scan history_source
        recap_observations conversation_effect recap_setting recap_review recap_decision""",
    "mechanics_revision": "cancellation operation pdf_portrait purge",
    "media": "graph_depiction map_publication",
    "plan_action": "action",
    "play": "run run_edition scene_edit_proposal session_creation_cancellation session_preparation",
    "public": """character_decision character_draft pdf_statblock_review player_inventory_observation player_sheet_revision
        player_sheet_save player_sheet_source""",
    "source": "artifact",
    "workspace": """guest_world_owner_generation hosted_world_admission hosted_world_creation_receipt
        managed_world world_native_binding""",
    "world_mechanics": "association",
}

# Each child has one owning parent. Dependencies pointing into the World
# from elsewhere need a separate blocker check, never an expanded delete set.
_CHILDREN = {
    ("agent.turn", "turn_id"): """
        agent.capability_claim agent.lore_page_confirmation agent.lore_page_save_review
        agent.objective_transition agent.passage_receipt agent.plan_execution_checkpoint agent.plan_execution_event
        agent.turn_client_identity agent.turn_context_trace agent.turn_graph_write
        agent.turn_reference agent.turn_reviewed_action agent.turn_rules_execution""",
    ("agent.composer_draft", "draft_id"): "agent.draft_reference",
    ("agent.conversation_draft_revision", "turn_id, revision"): """
        agent.conversation_variant_review agent.conversation_variant_save""",
    ("content.work_object", "work_object_id"): """
        content.page_metadata content.working_copy content.page_layout_writer_profile
        workspace.guest_source_status_generation""",
    ("content.work_revision", "work_revision_id"): "content.page_presentation",
    ("combat.scene_template", "encounter_id"): "combat.scene_template_version combat.scene_roster_receipt",
    ("play.run", "run_id"): """
        play.active_run play.prepared_table_receipt play.run_manifest play.session_review_revision""",
    ("play.run_edition", "run_id"): "play.run_edition_revision",
    ("source.artifact", "source_artifact_id"): "source.revision",
    ("ingest.document_revision_work", "work_id"): """
        ingest.document_publication_assessment ingest.document_publication_candidate
        ingest.processing_operation ingest.processing_request""",
}


def _paths() -> dict[str, str]:
    paths = {f"{schema}.{name}": "WHERE item.world_id = %(world)s"
             for schema, names in _DIRECT.items() for name in names.split()}
    for (parent, keys), children in _CHILDREN.items():
        for child in children.split():
            paths[child] = f"JOIN {parent} parent USING ({keys}) WHERE parent.world_id = %(world)s"
    paths["agent.conversation_variant_portrait"] = """
        JOIN agent.conversation_variant_review USING (review_id)
        JOIN agent.conversation_draft_revision parent USING (turn_id, revision)
        WHERE parent.world_id = %(world)s"""
    paths["application_state.native_graph_explorer_operations"] = """
        WHERE item.managed_world_id = %(world)s"""
    # A source ID with conflicting scope blocks the entire review below.
    paths["ingest.run"] = """
        JOIN source.artifact parent USING (source_artifact_id)
        WHERE parent.world_id = %(world)s"""
    paths["ingest.component_payload"] = """
        JOIN ingest.run r USING (run_id)
        JOIN source.artifact parent USING (source_artifact_id)
        WHERE parent.world_id = %(world)s"""
    # Only the hosted World namespace conveys ownership. Links and
    # matching image bytes never bring an account asset into the delete set.
    paths["media.asset"] = "WHERE item.owner_id = 'hosted_world:' || %(world)s"
    for child in ("storage", "map_original", "visual_reading"):
        paths[f"media.{child}"] = """
            JOIN media.asset parent USING (asset_id)
            WHERE parent.owner_id = 'hosted_world:' || %(world)s"""
    return paths


# These cascades do not include world_id in the foreign key. Check both
# directions and treat a campaign-only parent as outside the selected World.
_CASCADE_CONFLICT = """
    SELECT 1 FROM loose_ends.recap_observations observation
    JOIN content.work_revision revision USING (work_revision_id)
    WHERE (observation.world_id = %(world)s OR revision.world_id = %(world)s)
      AND observation.world_id IS DISTINCT FROM revision.world_id
    UNION ALL
    SELECT 1 FROM ingest.document_revision_work d
    JOIN content.work_object w ON w.work_object_id = d.source_id
    WHERE (d.world_id = %(world)s OR w.world_id = %(world)s)
      AND d.world_id IS DISTINCT FROM w.world_id
    UNION ALL
    SELECT 1 FROM ingest.document_revision_work d
    JOIN content.work_revision r ON r.work_revision_id = d.revision_id
    WHERE (d.world_id = %(world)s OR r.world_id = %(world)s)
      AND d.world_id IS DISTINCT FROM r.world_id
"""
CONVERSATION_CONFLICT = """
    SELECT 1 FROM agent.capability_claim c
    JOIN agent.turn t ON t.turn_id = c.turn_id
    JOIN agent.turn origin ON origin.turn_id IN (c.origin_turn, c.answer_to)
    WHERE (t.world_id = %(world)s OR origin.world_id = %(world)s)
      AND t.world_id IS DISTINCT FROM origin.world_id
    UNION ALL
    SELECT 1 FROM agent.objective_transition o
    JOIN agent.turn t ON t.turn_id = o.turn_id
    JOIN agent.turn parent ON parent.turn_id = o.previous_question
    WHERE (t.world_id = %(world)s OR parent.world_id = %(world)s)
      AND t.world_id IS DISTINCT FROM parent.world_id
"""

# Hash the binary representation inside PostgreSQL. Ordering fixed-width hashes
# makes scan order irrelevant and preserves duplicates. No row bodies leave PG.
# A rebuild with different type OIDs can require a fresh preview.
_STAMP = " UNION ALL ".join(
    f"""SELECT '{table}', count(*), sha256(string_agg(h, ''::bytea ORDER BY h))
        FROM (SELECT sha256(pg_catalog.record_send(item.*)) h FROM {table} item {path}) scoped"""
    for table, path in sorted(_paths().items())
)


# Before the journal insert the reservation rows do not exist. Check the
# proposed pairs in the same snapshot as the stamp. The journal independently
# enforces these boundaries again when it reserves the exact revisions.
_REVIEWED_MECHANICS = """
    SELECT 'mechanics:Review saved statblocks again.', 1, NULL::bytea WHERE EXISTS (
        WITH reviewed AS (
            SELECT * FROM unnest(%(drafts)s::uuid[], %(statblocks)s::text[]) AS r(draft_id, statblock_id)
        )
        SELECT FROM mechanics_revision.operation o
        WHERE o.world_id=%(world)s AND (o.state IN ('prepared','outcome_unknown')
            OR NOT EXISTS (SELECT FROM reviewed r WHERE r.draft_id=o.draft_id AND r.statblock_id=o.statblock_id))
        UNION ALL SELECT FROM mechanics_revision.pdf_portrait i
        WHERE i.world_id=%(world)s AND NOT EXISTS (
            SELECT FROM reviewed r WHERE r.draft_id=i.draft_id AND r.statblock_id=i.statblock_id)
        UNION ALL SELECT FROM mechanics_revision.purge WHERE world_id=%(world)s AND NOT complete
        UNION ALL SELECT FROM world_mechanics.association a
            JOIN world_mechanics.association b ON b.association_id=a.previous_association_id
            WHERE %(world)s IN (a.world_id,b.world_id) AND a.world_id<>b.world_id
    ) UNION ALL
"""


def world_content_stamp(conn: psycopg.Connection, binding: WorldBinding,
                        *, reviewed_statblocks: tuple[PurgeTarget, ...] = ()) -> str:
    return review_world_content(conn, binding, reviewed_statblocks=reviewed_statblocks).stamp


@dataclass(frozen=True)
class WorldContentReview:
    stamp: str
    name: str
    counts: dict[str, int]


def review_world_content(conn: psycopg.Connection, binding: WorldBinding,
                         *, reviewed_statblocks: tuple[PurgeTarget, ...] = ()) -> WorldContentReview:
    """Call inside locked_world_review. The native authority separately verifies the head or absence.

    Scoped to the current APP database. Does not prove exclusive ownership of
    media, native graph state or external files.
    """
    reserved = isinstance(binding, ProvisioningReservation)
    if any(t.world_id != binding.managed_world_id for t in reviewed_statblocks):
        raise ApplicationStateConflictError("Expected saved statblocks from the reviewed World.")
    rows = conn.execute(
        """SELECT 'identity', 1, NULL::bytea WHERE NOT EXISTS (
            SELECT FROM workspace.managed_world w JOIN workspace.world_native_binding b USING (world_id)
            WHERE w.world_id=%(world)s AND w.owner_subject=%(actor)s AND w.revision=%(revision)s
              AND b.native_world_id=%(space)s AND b.binding_version=%(version)s
              AND b.status=%(status)s
              AND (b.status='active' OR b.provisioning_id=%(reservation)s)
        ) UNION ALL """
        "SELECT 'crossing', 1, NULL::bytea WHERE EXISTS (" + _CASCADE_CONFLICT
        + " UNION ALL " + CONVERSATION_CONFLICT + " UNION ALL " + SESSION_CONFLICT + ") UNION ALL "
        + "SELECT 'guest_graph', 1, NULL::bytea WHERE workspace.guest_graph_blocked(%(actor)s,%(world)s,%(space)s) UNION ALL "
        + "SELECT 'explorer', 1, NULL::bytea WHERE workspace.explorer_conflict(%(world)s,%(space)s) UNION ALL "
        + "SELECT 'media', 1, NULL::bytea WHERE workspace.media_conflict(%(world)s) UNION ALL "
        + "SELECT 'extraction', 1, NULL::bytea WHERE workspace.extraction_conflict(%(world)s) UNION ALL "
        + "SELECT 'foreign_draft', 1, NULL::bytea WHERE workspace.foreign_player_draft(%(world)s,%(actor)s) UNION ALL "
        + (_REVIEWED_MECHANICS if reviewed_statblocks else
           "SELECT 'mechanics:' || reason, 1, NULL::bytea FROM workspace.mechanics_blocker(%(world)s) reason "
           "WHERE reason IS NOT NULL UNION ALL ")
        + """SELECT 'name:' || name, 0, NULL::bytea FROM workspace.managed_world
               WHERE world_id=%(world)s AND owner_subject=%(actor)s
           UNION ALL SELECT 'kind:' || kind, count(*), NULL::bytea FROM content.work_object
               WHERE world_id=%(world)s GROUP BY kind UNION ALL """
        + _STAMP + """ UNION ALL SELECT 'private', 1, workspace.private_conversation_stamp(
            %(actor)s, %(world)s, %(space)s)""",
        {
            "drafts": [t.draft_id for t in reviewed_statblocks],
            "statblocks": [t.statblock_id for t in reviewed_statblocks],
            "actor": binding.owner_subject, "world": binding.managed_world_id,
            "revision": binding.catalog_revision, "version": binding.binding_version,
            "space": binding.space_id,
            "status": "provisioning" if reserved else "active",
            "reservation": binding.provisioning_id if reserved else None,
        },
    ).fetchall()
    digest = sha256(b"buddy-world-content-v1\0")
    counts = {}
    name = None
    for table, size, fingerprint in sorted(rows):
        # Display metadata comes from the same snapshot. Both source tables
        # already participate in the digest through their full row hashes.
        if table.startswith("name:"):
            name = table.removeprefix("name:")
            continue
        if table.startswith("kind:"):
            counts[table] = size
            continue
        if table.startswith("mechanics:"):
            raise ApplicationStateConflictError(table.removeprefix("mechanics:"))
        if table == "guest_graph":
            raise ApplicationStateConflictError("A guest graph or snapshot still depends on this World.")
        if table == "explorer":
            raise ApplicationStateConflictError("Resolve the uncertain Explorer operation before removing this World.")
        if table == "media":
            raise ApplicationStateConflictError("World image is busy, has unresolved storage or is linked from another World.")
        if table == "extraction":
            raise ApplicationStateConflictError("Extraction history conflicts with World ownership.")
        if table == "foreign_draft":
            raise ApplicationStateConflictError("Private character draft belongs to another owner.")
        if table == "crossing":
            raise ApplicationStateConflictError("A cascading reference crosses World boundaries.")
        if size and fingerprint is None:
            raise ApplicationStateConflictError("World unavailable during review.")
        counts[table] = size
        digest.update(table.encode("ascii") + b"\0" + size.to_bytes(8, "big"))
        if size:
            digest.update(fingerprint)
    check_foreign_image_links(conn, binding.managed_world_id)
    if not name:
        raise ApplicationStateConflictError("World unavailable during review.")
    return WorldContentReview(digest.hexdigest(), name, {
        "pages": counts.get("kind:worldbuilding_source", 0) + counts.get("kind:creative_direction", 0),
        "adventures": counts.get("kind:plan", 0),
        "runbooks": counts.get("kind:runbook", 0),
        "saved_versions": counts["content.work_revision"],
        "sessions": counts["play.run"],
        "encounters": counts["combat.encounter"],
        "loose_ends": counts["loose_ends.thread"],
        "historical_scans": counts["loose_ends.history_scan"],
        "conversations": counts["agent.conversation"],
        "turns": counts["agent.turn"],
        "images": counts["media.asset"],
        "source_artifacts": counts["source.artifact"],
    })


def lock_world_confirmation(conn: psycopg.Connection, binding: WorldBinding) -> None:
    """Take before the fresh content stamp and hold through the committed claim."""
    if conn.autocommit or conn.execute(
        """SELECT current_setting('transaction_isolation')='read committed'
                  AND pg_try_advisory_xact_lock(hashtextextended('buddy-world:' || %s, 0))""",
        (binding.managed_world_id,),
    ).fetchone() != (True,):
        raise ApplicationStateConflictError("World has a concurrent writer. Review it again.")
