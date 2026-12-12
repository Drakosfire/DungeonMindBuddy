"""Private, receipt-only recovery after an authenticated owner reconnects."""

import json
from contextlib import contextmanager
from functools import partial
from uuid import UUID

from dungeonmind.contracts.vnext.deletion import DeletionRequest, DeletionScope
from dungeonmind.domain.canonical import canonical_sha256
from dungeonmind.infrastructure.postgres.database import PostgresDatabase
from dungeonmind.infrastructure.postgres.vnext_deletion import PostgresDeletionAuthority
from psycopg.types.json import Jsonb
from pydantic import TypeAdapter
from worldkeeper import OwnerScopedPurgeCoordinator, PurgePreview, VerifiedPurgeResult
from worldkeeper.integrations.dungeonmind import DungeonMindPurgeAuthority

from application_state.errors import (
    ApplicationStateConflictError, ApplicationStateIntegrityError, ApplicationStateNotFoundError,
)
from application_state.unit_of_work import checked_unit_of_work
from application_state.world_catalog.purge_journal import pin_receipt_sha256
from apps.live_control_server.services.pdf_purge_inventory import locked_pdf_references


_preview = TypeAdapter(PurgePreview)


def recover_purge(
    database: PostgresDatabase, *, actor_subject: str, operation_id: UUID
) -> VerifiedPurgeResult:
    result, _, _ = _recover(database, actor_subject, operation_id)
    return result


def finish_pdf_purge(
    database: PostgresDatabase, *, actor_subject: str, operation_id: UUID
) -> VerifiedPurgeResult:
    """Persist an independently read receipt before releasing the World write fence."""
    result, intent, cleaned = _recover(database, actor_subject, operation_id, pdf_only=True)
    if cleaned:
        return result

    # Eligible PDFs have no local dependents. Never remove a late local reference.
    with locked_pdf_references(
        actor_subject=actor_subject, world_id=intent.managed_world_id, source_revision_id=intent.target_id,
    ) as (conn, binding, refs):
        if binding.space_id != intent.space_id or binding.binding_version != intent.binding_version:
            raise ApplicationStateConflictError("PDF binding changed before cleanup.")
        if refs.reviews or refs.acceptances or refs.revisions or refs.encounters:
            raise ApplicationStateConflictError("PDF dependencies remain after native deletion.")
        row = conn.execute(
            """SELECT cleaned_at FROM workspace.purge_operation
               WHERE operation_id=%s AND owner_subject=%s AND purge_id=%s
                 AND acknowledgement_sha256=%s AND receipt IS NOT NULL FOR UPDATE""",
            (operation_id, actor_subject, result.purge_id, result.authority_version_after),
        ).fetchone()
        if row is None:
            raise ApplicationStateIntegrityError("Missing verified PDF receipt.")
        if row[0] is None:
            conn.execute(
                "UPDATE workspace.purge_operation SET cleaned_at=clock_timestamp() WHERE operation_id=%s",
                (operation_id,),
            )
    return result


def _recover(
    database: PostgresDatabase, actor_subject: str, operation_id: UUID, *, pdf_only: bool = False,
) -> tuple[VerifiedPurgeResult, DeletionRequest, bool]:
    """Use only the reauthenticated subject and journal, even after World removal.

    The immutable journal identity survives cleanup. Never lock its row across
    native I/O because the adapter independently commits its first observation.
    """
    with checked_unit_of_work() as conn:
        row = conn.execute(
            """SELECT request, native_preview, owner_preview, confirmation,
                      request_sha256, preview_sha256, purge_id
               FROM workspace.purge_operation WHERE operation_id=%s AND owner_subject=%s""",
            (operation_id, actor_subject),
        ).fetchone()
    if row is None:
        raise ApplicationStateNotFoundError("Purge operation not found.")
    request, native, owner, consent, digest, version, purge_id = row
    intent = DeletionRequest.model_validate(request)
    if pdf_only and intent.target_kind != "pdf_revision":
        raise ApplicationStateNotFoundError("PDF purge operation not found.")
    preview = _preview.validate_json(json.dumps(owner), strict=True)
    if (
        canonical_sha256(intent.wire()) != digest
        or intent.wire() != request
        or _preview.dump_python(preview, mode="json") != owner
        or preview.owner_id != actor_subject
        or preview.purge_id != purge_id
        or preview.authority_version != version
        or consent != {"confirmed_by": actor_subject, "confirmation": preview.confirmation}
    ):
        raise ApplicationStateIntegrityError("Stored purge consent does not match its preview.")

    @contextmanager
    def guard(candidate, action):
        if candidate != intent or action != "receipt":
            raise ApplicationStateIntegrityError("Recovery only permits the original receipt.")
        yield DeletionScope(
            actor_subject=actor_subject, owner_subject=intent.owner_subject,
            managed_world_id=intent.managed_world_id, space_id=intent.space_id,
            catalog_revision=intent.catalog_revision, binding_version=intent.binding_version,
            inventory_sha256=intent.inventory_sha256, exclusive=False, mode="recovery",
            fenced_request_sha256=digest, confirmed_purge_id=purge_id,
            confirmed_preview_sha256=version,
        )

    adapter = DungeonMindPurgeAuthority(
        authority=PostgresDeletionAuthority(database, guard=guard),
        actor_subject=actor_subject, request=request, native_preview=native,
        pin_receipt_sha256=partial(
            pin_receipt_sha256, actor_subject=actor_subject, operation_id=operation_id,
        ),
    )
    result = OwnerScopedPurgeCoordinator(adapter).recover_purge(preview, consent["confirmation"])
    receipt = adapter.native_receipt
    if receipt is None:
        raise ApplicationStateIntegrityError("Missing verified native receipt.")

    with checked_unit_of_work() as conn:
        stored, acknowledgement, cleaned = conn.execute(
            """SELECT receipt, acknowledgement_sha256, cleaned_at FROM workspace.purge_operation
               WHERE operation_id=%s AND owner_subject=%s FOR UPDATE""",
            (operation_id, actor_subject),
        ).fetchone()
        if acknowledgement != canonical_sha256(receipt) or (
            stored is not None and canonical_sha256(stored) != acknowledgement
        ):
            raise ApplicationStateIntegrityError("Native receipt differs from the journal.")
        if stored is None:
            conn.execute(
                "UPDATE workspace.purge_operation SET receipt=%s WHERE operation_id=%s",
                (Jsonb(receipt), operation_id),
            )
    return result, intent, cleaned is not None
