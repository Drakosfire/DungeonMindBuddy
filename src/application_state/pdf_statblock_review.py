"""World-scoped storage for editable PDF statblock review drafts."""
from dataclasses import dataclass

from psycopg import Connection
from psycopg.types.json import Jsonb

from application_state.errors import ApplicationStateConflictError, ApplicationStateIntegrityError
from application_state.unit_of_work import checked_unit_of_work


def read_review(*, world_id, review_id):
    with checked_unit_of_work() as conn:
        row = conn.execute(
            "SELECT revision, payload FROM public.pdf_statblock_review WHERE world_id = %s AND review_id = %s",
            (world_id, review_id),
        ).fetchone()
    if row is None:
        return None
    return {"revision": row[0], **row[1]}


def list_reviews(*, world_id):
    with checked_unit_of_work() as conn:
        return conn.execute(
            """SELECT review_id, payload #>> '{definition,identity,name}',
                      ARRAY(SELECT DISTINCT jsonb_build_array(
                                crop->'source_revision_id', crop->'content_sha256')
                            FROM jsonb_array_elements(payload->'regions') crop)
               FROM public.pdf_statblock_review WHERE world_id = %s
               ORDER BY lower(payload #>> '{definition,identity,name}'), review_id""",
            (world_id,),
        ).fetchall()


def _lock_reviews(conn, world_id, *, writing):
    # A subsequent statement needs a fresh snapshot after the lock succeeds.
    lock = "pg_try_advisory_xact_lock_shared" if writing else "pg_try_advisory_xact_lock"
    isolation, acquired = conn.execute(
        f"SELECT current_setting('transaction_isolation'), {lock}(hashtextextended(%s, 0))",
        ("pdf-reviews:" + world_id,),
    ).fetchone()
    if conn.autocommit or isolation != "read committed":
        raise ApplicationStateIntegrityError("Review locking requires a read committed transaction.")
    if not acquired:
        raise ApplicationStateConflictError("PDF review inventory is busy.")


def _revision_id(value):
    if (not isinstance(value, str) or not value or value.strip() != value
            or any(ord(char) < 32 for char in value)):
        raise ApplicationStateIntegrityError("Unresolved PDF review reference.")
    return value


def review_source_ids(regions):
    if not isinstance(regions, list) or any(not isinstance(item, dict) for item in regions):
        raise ApplicationStateIntegrityError("Unresolved PDF review reference.")
    return [_revision_id(item.get("source_revision_id")) for item in regions]


@dataclass(frozen=True)
class LockedPdfInventory:
    """Acquire once per inventory. Valid only inside the caller's current transaction."""

    conn: Connection
    world_id: str
    source_revision_id: str | None = None

    def __post_init__(self):
        if self.source_revision_id is not None:
            _revision_id(self.source_revision_id)
        _lock_reviews(self.conn, self.world_id, writing=False)

    def matches_regions(self, regions) -> bool:
        ids = review_source_ids(regions)
        return self.source_revision_id is None or self.source_revision_id in ids


def locked_review_inventory(scope: LockedPdfInventory):
    """Hold until the caller commits its journal claim. Count each draft once.

    The caller verifies exclusive native binding and target bytes separately.
    Include unnamed and withdrawn drafts, even when absent from the picker.
    """
    rows = scope.conn.execute(
        """SELECT review_id, revision,
                  CASE WHEN jsonb_typeof(payload->'regions') = 'array' THEN
                      ARRAY(SELECT DISTINCT crop->'source_revision_id'
                            FROM jsonb_array_elements(payload->'regions') crop)
                  END
           FROM public.pdf_statblock_review WHERE world_id=%s ORDER BY review_id""",
        (scope.world_id,),
    )
    inventory = []
    for review_id, revision, ids in rows:
        # Preserve JSON types and validate every ID, even after an exact match.
        if not ids:
            raise ApplicationStateIntegrityError("Unresolved PDF review reference.")
        for value in ids:
            _revision_id(value)
        if scope.source_revision_id is None or scope.source_revision_id in ids:
            inventory.append((str(review_id), revision))
    return inventory


def require_writable_reviews(conn, world_id, regions):
    _lock_reviews(conn, world_id, writing=True)
    # Recheck after locking. Extraction may have started before confirmation.
    if conn.execute(
        """SELECT 1 FROM workspace.purge_operation WHERE world_id=%s AND (
               cleaned_at IS NULL OR request->>'target_kind'='world'
               OR (request->>'target_kind'='pdf_revision' AND request->>'target_id'=ANY(%s::text[]))
           ) LIMIT 1""",
        (world_id, review_source_ids(regions)),
    ).fetchone():
        raise ApplicationStateConflictError("World or source is being deleted or no longer available.")


def save_review(*, world_id, review_id, expected_revision, definition, regions, artwork=None):
    payload = {"definition": definition, "regions": regions}
    if artwork is not None:
        payload["artwork"] = artwork
    with checked_unit_of_work() as conn:
        require_writable_reviews(conn, world_id, regions)
        if expected_revision == 0:
            row = conn.execute(
                """INSERT INTO public.pdf_statblock_review (world_id, review_id, revision, payload)
                   VALUES (%s, %s, 1, %s) ON CONFLICT DO NOTHING RETURNING revision, payload""",
                (world_id, review_id, Jsonb(payload)),
            ).fetchone()
        else:
            row = conn.execute(
                """UPDATE public.pdf_statblock_review
                   SET revision = revision + 1, payload = payload || %s
                   WHERE world_id = %s AND review_id = %s AND revision = %s
                     AND payload->'regions' = %s
                   RETURNING revision, payload""",
                (Jsonb(payload), world_id, review_id, expected_revision, Jsonb(regions)),
            ).fetchone()
        if row is None:
            raise ApplicationStateConflictError("Review changed or its source regions do not match")
    return {"revision": row[0], **row[1]}
