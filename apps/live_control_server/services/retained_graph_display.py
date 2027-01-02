"""Optional restart cache for authorized compact Graph response bytes."""

from dataclasses import dataclass
from functools import cache
from hashlib import sha256
import re

import psycopg
from dungeonmind.domain.canonical import canonical_sha256

from application_state.config import load_runtime_dsn
from application_state.errors import ApplicationStateUnavailableError
from application_state.storage_observation import connect_with_observation
from application_state.world_catalog.service import world_read_statement

from apps.live_control_server.config import repo_root

_SLOT_COUNT = 4


@dataclass(frozen=True, slots=True)
class StoredDisplay:
    validator: str
    revalidation: str
    body: bytes


@cache
def _backend_stamp() -> str | None:
    try:
        stamp = (repo_root() / ".buddy-graph-cache-build").read_text(encoding="ascii").strip()
    except (OSError, UnicodeError):
        return None
    return stamp if re.fullmatch(r"[a-f0-9]{64}", stamp) else None


def _scope_key(scope: tuple[str, ...]) -> tuple[str, int] | None:
    stamp = _backend_stamp()
    if stamp is None:
        return None
    key = canonical_sha256(["buddy-retained-owner-graph-v1", stamp, *scope])
    return key, int(key[:2], 16) % _SLOT_COUNT


def load(scope: tuple[str, ...], world: str, owner: str, display_token: str) -> StoredDisplay | None:
    identity = _scope_key(scope)
    if identity is None:
        return None
    key, slot = identity
    try:
        with world_read_statement() as conn:
            row = conn.execute("""
                SELECT cache.validator, cache.revalidation, cache.body
                FROM workspace.graph_display_cache AS cache
                JOIN workspace.managed_world AS world USING (world_id)
                WHERE cache.slot=%s AND cache.scope_key=%s AND cache.world_id=%s
                  AND world.owner_subject=%s AND cache.display_token=%s
            """, (slot, key, world, owner, display_token)).fetchone()
    except (ApplicationStateUnavailableError, psycopg.Error):
        return None
    if row is None:
        return None
    validator, revalidation, body = row
    if sha256(body).hexdigest() != validator:
        return None
    return StoredDisplay(validator, revalidation, body)


def save(
    scope: tuple[str, ...], world: str, owner: str, display_token: str, started_ns: int, entry: StoredDisplay,
) -> None:
    identity = _scope_key(scope)
    if identity is None:
        return
    key, slot = identity
    try:
        with connect_with_observation(load_runtime_dsn(), connect_timeout=2) as conn:
            conn.execute("SET LOCAL lock_timeout = '150ms'")
            conn.execute("SET LOCAL statement_timeout = '1s'")
            conn.execute("""
                INSERT INTO workspace.graph_display_cache
                    (slot, world_id, scope_key, display_token, validator, revalidation, body, started_ns)
                SELECT %s, world_id, %s, %s, %s, %s, %s, %s
                FROM workspace.managed_world WHERE world_id = %s AND owner_subject = %s
                ON CONFLICT (slot) DO UPDATE SET
                    world_id = EXCLUDED.world_id,
                    scope_key = EXCLUDED.scope_key,
                    display_token = EXCLUDED.display_token,
                    validator = EXCLUDED.validator,
                    revalidation = EXCLUDED.revalidation,
                    body = EXCLUDED.body,
                    started_ns = EXCLUDED.started_ns
                WHERE workspace.graph_display_cache.started_ns <= EXCLUDED.started_ns
            """, (slot, key, display_token, entry.validator, entry.revalidation, entry.body, started_ns, world, owner))
    except (ApplicationStateUnavailableError, psycopg.Error):
        # The response was already assembled and remains usable if this copy fails.
        return
