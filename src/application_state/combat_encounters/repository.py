"""SQL repository for World-owned Combat encounter records."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import closing
from datetime import datetime
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from application_state.combat_encounters.manual_encounters import AnyCombatRecord as CombatEncounterRecord, decode_combat_record
from application_state.combat_encounters.manual_encounters import ManualEncounterRecord
from application_state.combat_encounters.types import CombatEncounterPickerRecord
from application_state.errors import ApplicationStateValidationError
from application_state.errors import ApplicationStateIntegrityError

_COLUMNS = """
    encounter_id, world_id, campaign_id, session_n, revision,
    ruleset_snapshot, ruleset_digest, draft, created_at, updated_at
"""
_WORLD_INVENTORY = """
    FROM combat.encounter
    WHERE world_id = %s
      AND NOT EXISTS (SELECT 1 FROM combat.scene_template AS template WHERE template.encounter_id=combat.encounter.encounter_id)
      AND NOT EXISTS (SELECT 1 FROM combat.run_scene_encounter AS instance WHERE instance.encounter_id=combat.encounter.encounter_id)
    ORDER BY updated_at DESC, encounter_id ASC
"""


def _record(row: dict) -> CombatEncounterRecord:
    payload = {
        "encounter_id": row["encounter_id"],
        "world_id": row["world_id"],
        "campaign_id": row["campaign_id"],
        "session": row["session_n"],
        "revision": row["revision"],
        "ruleset": row["ruleset_snapshot"],
        "ruleset_digest": row["ruleset_digest"],
        "draft": row["draft"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }
    return decode_combat_record(payload)


def insert_encounter(conn: psycopg.Connection, record: CombatEncounterRecord) -> CombatEncounterRecord:
    if isinstance(record, ManualEncounterRecord):
        size = conn.execute("SELECT octet_length(%s::jsonb::text)",
            (Jsonb(record.ruleset.model_dump(mode="json", by_alias=True)),)).fetchone()[0]
        if size > 32768:
            raise ApplicationStateValidationError("Manual profile exceeds the 32768-byte PostgreSQL storage limit")
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            INSERT INTO combat.encounter (
                {_COLUMNS}
            ) VALUES (
                %(encounter_id)s, %(world_id)s, %(campaign_id)s, %(session_n)s,
                %(revision)s, %(ruleset_snapshot)s, %(ruleset_digest)s, %(draft)s,
                %(created_at)s, %(updated_at)s
            ) RETURNING {_COLUMNS}
            """,
            {
                "encounter_id": record.encounter_id,
                "world_id": record.world_id,
                "campaign_id": record.campaign_id,
                "session_n": record.session,
                "revision": record.revision,
                "ruleset_snapshot": Jsonb(record.ruleset.model_dump(mode="json", by_alias=True)),
                "ruleset_digest": record.ruleset_digest,
                "draft": Jsonb(record.draft.model_dump(mode="json", by_alias=True)),
                "created_at": record.created_at,
                "updated_at": record.updated_at,
            },
        )
        row = cur.fetchone()
    if row is None:
        raise ApplicationStateIntegrityError("Combat encounter insert did not persist")
    return _record(row)


def get_encounter(
    conn: psycopg.Connection, *, encounter_id: UUID, world_id: str, for_share: bool = False
) -> CombatEncounterRecord | None:
    lock = " FOR SHARE" if for_share else ""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"SELECT {_COLUMNS} FROM combat.encounter WHERE encounter_id = %s AND world_id = %s{lock}",
            (encounter_id, world_id),
        )
        row = cur.fetchone()
    return None if row is None else _record(row)


def iter_template_heads(
    conn: psycopg.Connection, *, world_id: str, encounter_ids: list[UUID],
) -> Iterator[tuple[CombatEncounterRecord, str]]:
    """Read locked heads and their exact version digests without buffering all drafts."""
    if not encounter_ids:
        return
    with conn.cursor(row_factory=dict_row) as cur:
        with closing(cur.stream(
            f"""SELECT {_COLUMNS}, digest FROM combat.encounter
                LEFT JOIN combat.scene_template_version USING (encounter_id, revision)
                WHERE world_id = %s AND encounter_id = ANY(%s::uuid[])""",
            (world_id, encounter_ids),
        )) as rows:
            for row in rows:
                if row["digest"] is None:
                    raise ApplicationStateIntegrityError("Prepared scene encounter history is missing")
                yield _record(row), row["digest"]


def list_encounters(conn: psycopg.Connection, *, world_id: str) -> list[CombatEncounterRecord]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"SELECT {_COLUMNS} {_WORLD_INVENTORY}",
            (world_id,),
        )
        rows = cur.fetchall()
    return [_record(row) for row in rows]


def list_encounter_picker(conn: psycopg.Connection, *, world_id: str) -> list[CombatEncounterPickerRecord]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"SELECT encounter_id, world_id, revision, jsonb_build_object('title', draft->>'title') AS draft {_WORLD_INVENTORY}",
            (world_id,),
        )
        return [CombatEncounterPickerRecord.model_validate(row) for row in cur.fetchall()]


def lock_encounters_with_statblock(
    conn: psycopg.Connection, *, world_id: str, statblock_id: str,
) -> list[CombatEncounterRecord]:
    pattern = {"entities": [{"mechanics_snapshot": {"locator": {"statblock_id": statblock_id}}}]}
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""SELECT {_COLUMNS} FROM combat.encounter
                WHERE world_id = %s AND draft @> %s
                ORDER BY encounter_id FOR UPDATE""",
            (world_id, Jsonb(pattern)),
        )
        return [_record(row) for row in cur.fetchall()]


def cas_replace_draft(
    conn: psycopg.Connection,
    *,
    encounter_id: UUID,
    world_id: str,
    expected_revision: int,
    draft: dict,
    updated_at: datetime,
) -> CombatEncounterRecord | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            UPDATE combat.encounter
            SET draft = %(draft)s,
                revision = revision + 1,
                updated_at = %(updated_at)s
            WHERE encounter_id = %(encounter_id)s
              AND world_id = %(world_id)s
              AND revision = %(expected_revision)s
            RETURNING {_COLUMNS}
            """,
            {
                "draft": Jsonb(draft),
                "updated_at": updated_at,
                "encounter_id": encounter_id,
                "world_id": world_id,
                "expected_revision": expected_revision,
            },
        )
        row = cur.fetchone()
    if row is None:
        return None
    saved = _record(row)
    from application_state.combat_encounters.scene_templates import append_version
    append_version(conn, saved)
    return saved
