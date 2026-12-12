"""First dispatch only. Reconnecting callers must use receipt recovery."""

from contextlib import contextmanager
from dataclasses import asdict
from functools import partial
from uuid import UUID

from dungeonmind.contracts.vnext.deletion import DeletionRequest, DeletionScope
from dungeonmind.domain.canonical import canonical_sha256
from dungeonmind.infrastructure.postgres import PostgresDatabase
from dungeonmind.infrastructure.postgres.vnext_deletion import PostgresDeletionAuthority
from psycopg.types.json import Jsonb
from worldkeeper import OwnerScopedPurgeCoordinator, VerifiedPurgeResult
from worldkeeper.integrations.dungeonmind import DungeonMindPurgeAuthority

from application_state.errors import ApplicationStateConflictError, ApplicationStateIntegrityError
from application_state.world_catalog.purge_journal import pin_receipt_sha256
from apps.live_control_server.integrations.dungeonmind.pdf_purge_preview import (
    _active_scope, claim_pdf_purge,
)
from apps.live_control_server.services.pdf_purge_inventory import locked_pdf_references


def execute_pdf_purge(
    database: PostgresDatabase, *, actor_subject: str, world_id: str,
    source_revision_id: str, content_sha256: str, dependent_publications: int,
    shared_byte_references: int, operation_id: UUID, confirmation: str,
) -> VerifiedPurgeResult:
    """Host must hold independent publication and storage checks through return."""
    claimed = claim_pdf_purge(
        database, actor_subject=actor_subject, world_id=world_id, source_revision_id=source_revision_id,
        content_sha256=content_sha256, dependent_publications=dependent_publications,
        shared_byte_references=shared_byte_references, operation_id=operation_id, confirmation=confirmation,
    )
    native, owner = claimed.native_preview, claimed.owner_preview
    if native is None:
        raise ApplicationStateIntegrityError("Missing confirmed PDF preview.")
    intent = DeletionRequest.model_validate(native["request"])
    digest = canonical_sha256(intent.wire())
    fence = dict(fenced_request_sha256=digest, confirmed_purge_id=owner.purge_id,
                 confirmed_preview_sha256=owner.authority_version)

    @contextmanager
    def guard(candidate, action):
        if candidate != intent or action not in ("confirm", "receipt"):
            raise ApplicationStateIntegrityError("PDF operation scope changed.")
        if action == "receipt":
            # The verified commit may already have removed the source.
            yield DeletionScope(
                actor_subject=actor_subject, owner_subject=actor_subject, managed_world_id=world_id,
                space_id=intent.space_id, catalog_revision=intent.catalog_revision,
                binding_version=intent.binding_version, inventory_sha256=intent.inventory_sha256,
                exclusive=False, mode="recovery", **fence,
            )
            return
        with locked_pdf_references(
            actor_subject=actor_subject, world_id=world_id, source_revision_id=source_revision_id,
        ) as (conn, binding, refs):
            pending = conn.execute(
                """SELECT 1 FROM workspace.purge_operation
                   WHERE operation_id=%s AND owner_subject=%s AND world_id=%s AND space_id=%s
                     AND request_sha256=%s AND preview_sha256=%s AND purge_id=%s
                     AND request=%s AND native_preview=%s AND owner_preview=%s AND confirmation=%s
                     AND acknowledgement_sha256 IS NULL AND receipt IS NULL AND cleaned_at IS NULL
                   FOR UPDATE NOWAIT""",
                (operation_id, actor_subject, world_id, binding.space_id, digest, owner.authority_version,
                 owner.purge_id, Jsonb(intent.wire()), Jsonb(native), Jsonb(asdict(owner)),
                 Jsonb({"confirmed_by": actor_subject, "confirmation": confirmation})),
            ).fetchone()
            if pending is None:
                raise ApplicationStateConflictError("Missing pending PDF claim.")
            scope = _active_scope(binding, refs, dependent_publications, shared_byte_references)
            yield scope.model_copy(update=fence)

    adapter = DungeonMindPurgeAuthority(
        authority=PostgresDeletionAuthority(database, guard=guard),
        actor_subject=actor_subject, request=intent.wire(), native_preview=native,
        pin_receipt_sha256=partial(
            pin_receipt_sha256, actor_subject=actor_subject, operation_id=operation_id,
        ),
    )
    return OwnerScopedPurgeCoordinator(adapter).commit_purge(owner, confirmation, actor_subject)
