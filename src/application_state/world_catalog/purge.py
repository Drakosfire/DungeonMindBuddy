"""Catalog portion of the deletion guard. No browser or native write authority."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass

import psycopg

from application_state.errors import (
    ApplicationStateConflictError,
    ApplicationStateNotFoundError,
    ApplicationStateValidationError,
)
from application_state.world_catalog.purge_transactions import purge_transaction
from application_state.world_catalog.types import _validate_subject


# PostgreSQL regex whitespace varies by locale. Match str.strip() used by
# NativeGraphBindingRecord, including the four ASCII information separators.
_TRIM = ("\t\n\v\f\r\x1c\x1d\x1e\x1f \x85\xa0\u1680"
         + "".join(map(chr, range(0x2000, 0x200b))) + "\u2028\u2029\u202f\u205f\u3000")


@dataclass(frozen=True)
class PurgeBinding:
    owner_subject: str
    managed_world_id: str
    space_id: str
    catalog_revision: int
    binding_version: int


@dataclass(frozen=True)
class ProvisioningReservation:
    """Catalog evidence only. A reserved ID proves nothing about native storage."""

    owner_subject: str
    managed_world_id: str
    space_id: str
    catalog_revision: int
    binding_version: int
    provisioning_id: str


type WorldBinding = PurgeBinding | ProvisioningReservation


def world_request_identity(binding: WorldBinding) -> dict:
    identity = asdict(binding)
    if isinstance(binding, ProvisioningReservation):
        identity["absent_provisioning_id"] = identity.pop("provisioning_id")
    return identity


def require_world_reservation(binding: WorldBinding, request: dict) -> None:
    """A reservation can never inherit an active head or another reservation's claim."""
    if isinstance(binding, ProvisioningReservation):
        expected = world_request_identity(binding) | {"target_kind": "world", "target_id": binding.space_id}
        if "expected_revision_id" in request or any(
            type(request.get(key)) is not type(value) or request[key] != value for key, value in expected.items()
        ):
            raise ApplicationStateConflictError("World reservation changed before cleanup.")
    elif "absent_provisioning_id" in request:
        raise ApplicationStateConflictError("A reservation cannot remove an active World.")


def journal_world_binding(record: dict, request: dict) -> WorldBinding:
    kind = ProvisioningReservation if "absent_provisioning_id" in request else PurgeBinding
    try:
        binding = kind(**record)
    except TypeError as exc:
        raise ApplicationStateConflictError("Invalid World binding in deletion journal.") from exc
    require_world_reservation(binding, request)
    return binding


class WorldRemovalPending(ApplicationStateConflictError):
    """A competing or committed World removal excludes native writes."""


@contextmanager
def world_publication_guard(world_id: str, native_id: str):
    """Exclude World removal across native writes and any catalog activation."""
    from application_state.cli import assert_connection_at_head
    from application_state.engine import connect

    with connect() as conn:
        conn.autocommit = True
        assert_connection_at_head(conn)
        lock_world_publication(conn, world_id, native_id)
        yield


def lock_world_publication(conn: psycopg.Connection, world_id: str, native_id: str) -> None:
    """Use the caller's transaction, or the dedicated guard session during provider I/O."""
    lock = "pg_try_advisory_lock_shared" if conn.autocommit else "pg_try_advisory_xact_lock_shared"
    locks = conn.execute(f"""
        SELECT current_setting('transaction_isolation')='read committed',
               {lock}(hashtextextended('buddy-world:' || %s,0)),
               {lock}(hashtextextended('buddy-native:' || %s,0))
    """, (world_id, native_id)).fetchone()
    # A new statement after locking sees a claim committed by the preceding holder.
    if locks != (True, True, True) or conn.execute("""
        SELECT 1 FROM workspace.purge_operation WHERE request->>'target_kind'='world'
          AND (world_id=%s OR space_id=%s) LIMIT 1
    """, (world_id, native_id)).fetchone():
        raise WorldRemovalPending("World removal prevents publication.")


class GuestReleaseConflict(ApplicationStateConflictError):
    """Protected counts for the owned World only. No manifest or receipt contents."""

    def __init__(self, releases: int, revoked: int, assets: int, receipts: int, pointers: int):
        super().__init__("Guest release records prevent permanent deletion.")
        self.releases = releases
        self.revoked = revoked
        self.assets = assets
        self.receipts = receipts
        self.pointers = pointers


@contextmanager
def locked_purge_binding(*, actor_subject: str, world_id: str) -> Iterator[tuple[psycopg.Connection, PurgeBinding]]:
    """Hold the owner's exclusive catalog claim through a single authority call.

    The host supplies the authenticated subject after checking hosted access.
    Inventory, consent, native head and durable write fences are separate checks.
    Never hold this transaction while awaiting user confirmation.
    """
    with locked_world_review(actor_subject=actor_subject, world_id=world_id) as (conn, review):
        yield conn, _require_active(review)


@contextmanager
def locked_world_review(
    *, actor_subject: str, world_id: str, settlement_dsn: str | None = None,
) -> Iterator[tuple[psycopg.Connection, WorldBinding]]:
    """Check exclusive catalog ownership for active and unfinished Worlds."""
    try:
        if not _validate_subject(actor_subject) or not world_id:
            raise ValueError
    except ValueError as exc:
        raise ApplicationStateValidationError("Missing exact purge identity.") from exc

    with purge_transaction(settlement_dsn) as conn:
        try:
            binding = _lock_review_binding(conn, actor_subject, world_id)
        except psycopg.errors.LockNotAvailable as exc:
            raise ApplicationStateConflictError("World catalog is changing. Retry the check.") from exc
        yield conn, binding


def _require_active(review: WorldBinding) -> PurgeBinding:
    if not isinstance(review, PurgeBinding):
        raise ApplicationStateConflictError("An active native World binding is required.")
    return review


def _lock_review_binding(conn, actor: str, world: str) -> WorldBinding:
    # The parent lock also excludes new grants and admissions via their foreign keys.
    owner = conn.execute(
        """SELECT revision FROM workspace.managed_world
           WHERE world_id=%s AND owner_subject=%s FOR UPDATE NOWAIT""", (world, actor),
    ).fetchone()
    if not owner:
        raise ApplicationStateNotFoundError("Owned World not found.")
    if conn.execute("SELECT workspace.lock_world_admission(%s,%s)", (actor, world)).fetchone() != (True,):
        raise ApplicationStateNotFoundError("Owned World not found.")

    # The unique claim index excludes inactive bindings. A row lock alone would
    # allow an alias or a release from a different World to appear after preview.
    conn.execute("""LOCK TABLE workspace.world_native_binding, workspace.guest_release,
                    workspace.guest_release_publication_receipt IN SHARE MODE NOWAIT""")
    row = conn.execute(
        """SELECT native_world_id, binding_version, status, provisioning_id FROM workspace.world_native_binding
           WHERE world_id=%s AND status IN ('active', 'provisioning')""", (world,),
    ).fetchone()
    if not row or not row[0].strip() or row[0].strip() != row[0]:
        raise ApplicationStateConflictError("An active native World binding is required.")
    space, version, status, provisioning_id = row
    # Guest writers lock the managed World first. Inspect all retained releases,
    # including invalidated candidates and revoked copies with a cleared pointer.
    # Count each relation independently so assets never multiply receipt counts.
    shared, releases, revoked, assets, receipts, pointers = conn.execute(
        """WITH retained AS (
               SELECT release_id, state FROM workspace.guest_release WHERE world_id=%(world)s
           )
           SELECT EXISTS (
               SELECT 1 FROM workspace.world_access_grant WHERE world_id=%(world)s
               UNION ALL SELECT 1 FROM workspace.world_native_binding
                 WHERE world_id<>%(world)s AND btrim(native_world_id,%(trim)s)=%(space)s
               UNION ALL SELECT 1 FROM workspace.guest_release
                 WHERE world_id<>%(world)s AND btrim(native_world_id,%(trim)s)=%(space)s
               UNION ALL SELECT 1 FROM workspace.guest_release_publication_receipt
                 WHERE world_id<>%(world)s AND btrim(native_world_id,%(trim)s)=%(space)s
           ), count(*), count(*) FILTER (WHERE state='revoked'),
           (SELECT count(*) FROM workspace.guest_release_asset JOIN retained USING (release_id)),
           (SELECT count(*) FROM workspace.guest_release_publication_receipt WHERE world_id=%(world)s),
           (SELECT count(*) FROM workspace.guest_release_pointer WHERE world_id=%(world)s)
           FROM retained""",
        {"world": world, "trim": _TRIM, "space": space},
    ).fetchone()
    if shared:
        raise ApplicationStateConflictError("World binding or publication is shared.")
    if releases or receipts or pointers:
        raise GuestReleaseConflict(releases, revoked, assets, receipts, pointers)
    if status == "provisioning":
        return ProvisioningReservation(actor, world, space, owner[0], version, provisioning_id)
    return PurgeBinding(actor, world, space, owner[0], version)


@dataclass(frozen=True)
class WorldLibraryImpact:
    """Display counts only. Equal counts cannot prove identical contents."""

    pages: int
    adventures: int
    runbooks: int
    saved_versions: int
    sessions: int
    encounters: int
    conversations: int
    turns: int


def world_library_impacts(
    *, actor_subject: str, world_ids: list[str],
) -> dict[str, WorldLibraryImpact]:
    """Read display counts only. Missing or blocked IDs never mean zero impact.

    The caller must intersect the requested IDs with hosted access first.
    This snapshot does not fence writers. Use locked_purge_binding again for
    every native operation, even when the displayed counts have not changed.
    """
    try:
        if not _validate_subject(actor_subject) or not isinstance(world_ids, list):
            raise ValueError
        if any(not isinstance(key, str) or not key or key.strip() != key or "\x00" in key
               for key in world_ids) or len(set(world_ids)) != len(world_ids):
            raise ValueError
    except ValueError as exc:
        raise ApplicationStateValidationError("Expected distinct exact World identities.") from exc
    if not world_ids:
        return {}

    with purge_transaction() as conn:
        rows = conn.execute(
            """WITH eligible AS MATERIALIZED (
                SELECT w.world_id
                FROM workspace.managed_world w
                JOIN workspace.world_native_binding b USING (world_id)
                LEFT JOIN workspace.hosted_world_admission a USING (world_id)
                WHERE w.world_id = ANY(%(ids)s) AND w.owner_subject = %(actor)s
                  AND (a.world_id IS NULL OR (a.creator_subject = %(actor)s AND a.revoked_at IS NULL
                       AND EXISTS (SELECT FROM workspace.hosted_world_creation_policy WHERE singleton AND enabled)))
                  AND b.status IN ('active', 'provisioning') AND b.native_world_id <> ''
                  AND b.native_world_id = btrim(b.native_world_id, %(trim)s)
                  AND NOT EXISTS (SELECT FROM workspace.world_access_grant WHERE world_id=w.world_id)
                  AND NOT EXISTS (SELECT FROM workspace.guest_release_pointer WHERE world_id=w.world_id)
                  AND NOT EXISTS (SELECT FROM workspace.world_native_binding other
                                  WHERE other.world_id<>w.world_id
                                    AND btrim(other.native_world_id,%(trim)s)=b.native_world_id)
                  AND NOT EXISTS (SELECT FROM workspace.guest_release g
                                  WHERE g.world_id=w.world_id OR btrim(g.native_world_id,%(trim)s)=b.native_world_id)
                  AND NOT EXISTS (SELECT FROM workspace.guest_release_publication_receipt r
                                  WHERE r.world_id=w.world_id OR btrim(r.native_world_id,%(trim)s)=b.native_world_id)
            ), work AS (
                SELECT world_id, count(*) FILTER (WHERE kind IN ('worldbuilding_source','creative_direction')) pages,
                       count(*) FILTER (WHERE kind='plan') adventures,
                       count(*) FILTER (WHERE kind='runbook') runbooks
                FROM content.work_object JOIN eligible USING (world_id) GROUP BY world_id
            )
            SELECT world_id, coalesce(pages,0), coalesce(adventures,0), coalesce(runbooks,0),
                   coalesce(versions,0), coalesce(sessions,0), coalesce(encounters,0),
                   coalesce(conversations,0), coalesce(turns,0)
            FROM eligible LEFT JOIN work USING (world_id)
            LEFT JOIN (SELECT world_id, count(*) versions FROM content.work_revision
                       JOIN eligible USING (world_id) GROUP BY world_id) v USING (world_id)
            LEFT JOIN (SELECT world_id, count(*) sessions FROM play.run
                       JOIN eligible USING (world_id) GROUP BY world_id) s USING (world_id)
            LEFT JOIN (SELECT world_id, count(*) encounters FROM combat.encounter
                       JOIN eligible USING (world_id) GROUP BY world_id) e USING (world_id)
            LEFT JOIN (SELECT world_id, count(*) conversations FROM agent.conversation
                       JOIN eligible USING (world_id) GROUP BY world_id) c USING (world_id)
            LEFT JOIN (SELECT world_id, count(*) turns FROM agent.turn
                       JOIN eligible USING (world_id) GROUP BY world_id) t USING (world_id)""",
            {"ids": world_ids, "actor": actor_subject, "trim": _TRIM},
        ).fetchall()
    return {key: WorldLibraryImpact(*counts) for key, *counts in rows}
