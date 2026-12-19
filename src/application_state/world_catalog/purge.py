"""Catalog portion of the deletion guard. No browser or native write authority."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

import psycopg

from application_state.errors import (
    ApplicationStateConflictError,
    ApplicationStateNotFoundError,
    ApplicationStateValidationError,
)
from application_state.unit_of_work import checked_unit_of_work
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
    try:
        if not _validate_subject(actor_subject) or not world_id:
            raise ValueError
    except ValueError as exc:
        raise ApplicationStateValidationError("Missing exact purge identity.") from exc

    with checked_unit_of_work() as conn:
        try:
            binding = _lock_binding(conn, actor_subject, world_id)
        except psycopg.errors.LockNotAvailable as exc:
            raise ApplicationStateConflictError("World catalog is changing. Retry the check.") from exc
        yield conn, binding


def _lock_binding(conn, actor: str, world: str) -> PurgeBinding:
    # The parent lock also excludes new grants and admissions via their foreign keys.
    owner = conn.execute(
        """SELECT revision FROM workspace.managed_world
           WHERE world_id=%s AND owner_subject=%s FOR UPDATE NOWAIT""", (world, actor),
    ).fetchone()
    if not owner:
        raise ApplicationStateNotFoundError("Owned World not found.")
    admission = conn.execute(
        """SELECT creator_subject, revoked_at FROM workspace.hosted_world_admission
           WHERE world_id=%s FOR SHARE NOWAIT""", (world,),
    ).fetchone()
    if admission:
        policy = conn.execute(
            """SELECT enabled FROM workspace.hosted_world_creation_policy
               WHERE singleton FOR SHARE NOWAIT"""
        ).fetchone()
        if admission != (actor, None) or policy != (True,):
            raise ApplicationStateNotFoundError("Owned World not found.")

    # The unique claim index excludes inactive bindings. A row lock alone would
    # allow an alias or a release from a different World to appear after preview.
    conn.execute("""LOCK TABLE workspace.world_native_binding, workspace.guest_release,
                    workspace.guest_release_publication_receipt IN SHARE MODE NOWAIT""")
    row = conn.execute(
        """SELECT native_world_id, binding_version FROM workspace.world_native_binding
           WHERE world_id=%s AND status='active'""", (world,),
    ).fetchone()
    if not row or not row[0].strip() or row[0].strip() != row[0]:
        raise ApplicationStateConflictError("An active native World binding is required.")
    space, version = row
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


def world_library_impact(*, actor_subject: str, world_id: str) -> WorldLibraryImpact:
    """Count retained APP content in a single snapshot after checking ownership."""
    with locked_purge_binding(actor_subject=actor_subject, world_id=world_id) as (conn, binding):
        row = conn.execute(
            """SELECT count(*) FILTER (WHERE kind='worldbuilding_source'),
                      count(*) FILTER (WHERE kind='plan'),
                      count(*) FILTER (WHERE kind='runbook'),
                      (SELECT count(*) FROM content.work_revision WHERE world_id=%(world)s),
                      (SELECT count(*) FROM play.run WHERE world_id=%(world)s),
                      (SELECT count(*) FROM combat.encounter WHERE world_id=%(world)s),
                      (SELECT count(*) FROM agent.conversation WHERE world_id=%(world)s),
                      (SELECT count(*) FROM agent.turn WHERE world_id=%(world)s)
               FROM content.work_object WHERE world_id=%(world)s""",
            {"world": binding.managed_world_id},
        ).fetchone()
        return WorldLibraryImpact(*row)
