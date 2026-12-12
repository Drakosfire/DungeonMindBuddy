"""Owner preview and durable consent only. Never dispatch native deletion here."""

from contextlib import contextmanager
from dataclasses import asdict, dataclass
from uuid import UUID, uuid4

from dungeonmind.contracts.vnext.deletion import DeletionRequest, DeletionScope
from dungeonmind.domain.canonical import canonical_sha256
from dungeonmind.infrastructure.postgres import PostgresDatabase, PostgresNativeSourceEvidenceRepository
from dungeonmind.infrastructure.postgres.vnext_deletion import PostgresDeletionAuthority
from psycopg.types.json import Jsonb
from worldkeeper import (
    NativePdfSourceRevisionPurgeTarget, OwnerScopedPurgeCoordinator, PurgePreview, PurgePreviewRequest,
)
from worldkeeper.integrations.dungeonmind import DungeonMindPurgeAuthority

from application_state.errors import (
    ApplicationStateConflictError, ApplicationStateIntegrityError, ApplicationStateNotFoundError,
)
from apps.live_control_server.services.pdf_purge_inventory import PdfReferences, locked_pdf_references


@dataclass(frozen=True)
class PdfPurgePreview:
    references: PdfReferences
    owner_preview: PurgePreview
    native_preview: dict | None


def preview_pdf_purge(
    database: PostgresDatabase, *, actor_subject: str, world_id: str,
    source_revision_id: str, content_sha256: str, dependent_publications: int,
    shared_byte_references: int,
) -> PdfPurgePreview:
    """Trusted host only. Require independent host publication and storage evidence.

    Native graph citations, publications and byte integrity are checked separately
    by the provider. Never use this preview as the confirmation write fence.
    """
    with _locked_preview(
        database, actor_subject=actor_subject, world_id=world_id,
        source_revision_id=source_revision_id, content_sha256=content_sha256,
        dependent_publications=dependent_publications, shared_byte_references=shared_byte_references,
        operation_id=uuid4(),
    ) as (_, result):
        return result


def claim_pdf_purge(
    database: PostgresDatabase, *, actor_subject: str, world_id: str,
    source_revision_id: str, content_sha256: str, dependent_publications: int,
    shared_byte_references: int, operation_id: UUID, confirmation: str,
) -> PdfPurgePreview:
    """Recompute consent under lock. Only the caller that inserts may proceed.

    A duplicate or lost response must enter receipt recovery, never redispatch.
    The host must hold its independent publication and storage checks throughout.
    """
    with _locked_preview(
        database, actor_subject=actor_subject, world_id=world_id,
        source_revision_id=source_revision_id, content_sha256=content_sha256,
        dependent_publications=dependent_publications, shared_byte_references=shared_byte_references,
        operation_id=operation_id,
    ) as (conn, result):
        owner, native = result.owner_preview, result.native_preview
        if not owner.eligible or native is None or confirmation != owner.confirmation:
            raise ApplicationStateConflictError("PDF confirmation no longer matches an eligible preview.")
        request = native["request"]
        inserted = conn.execute(
            """INSERT INTO workspace.purge_operation
               (operation_id, owner_subject, world_id, space_id, request, native_preview,
                owner_preview, confirmation, request_sha256, preview_sha256, purge_id)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
               ON CONFLICT DO NOTHING RETURNING operation_id""",
            (operation_id, actor_subject, world_id, request["space_id"], Jsonb(request), Jsonb(native),
             Jsonb(asdict(owner)), Jsonb({"confirmed_by": actor_subject, "confirmation": confirmation}),
             canonical_sha256(request), owner.authority_version, owner.purge_id),
        ).fetchone()
        if inserted is None:
            raise ApplicationStateConflictError("Purge already claimed. Check the original operation.")
    return result


def _active_scope(binding, refs, dependent_publications, shared_byte_references) -> DeletionScope:
    inventory = asdict(refs) | {
        "dependent_publications": dependent_publications,
        "shared_byte_references": shared_byte_references,
    }
    return DeletionScope(
        **asdict(binding), inventory_sha256=canonical_sha256(inventory),
        actor_subject=binding.owner_subject, exclusive=True, mode="active",
        dependent_citations=refs.reviews + refs.acceptances + refs.revisions + refs.encounters,
        dependent_publications=dependent_publications, shared_byte_references=shared_byte_references,
    )


@contextmanager
def _locked_preview(
    database: PostgresDatabase, *, actor_subject: str, world_id: str,
    source_revision_id: str, content_sha256: str, dependent_publications: int,
    shared_byte_references: int, operation_id: UUID,
):
    if any(type(n) is not int or n < 0 for n in (dependent_publications, shared_byte_references)):
        raise ApplicationStateIntegrityError("Missing or invalid PDF dependency inventory.")
    with locked_pdf_references(
        actor_subject=actor_subject, world_id=world_id, source_revision_id=source_revision_id,
    ) as (conn, binding, refs):
        head = PostgresNativeSourceEvidenceRepository(database).get_head(binding.space_id)
        if head is None:
            raise ApplicationStateNotFoundError("Native World not found.")
        scope = _active_scope(binding, refs, dependent_publications, shared_byte_references)
        intent = DeletionRequest(
            **asdict(binding), inventory_sha256=scope.inventory_sha256, operation_id=str(operation_id),
            expected_revision_id=head.head_revision_id,
            target_kind="pdf_revision", target_id=refs.source_revision_id, content_sha256=content_sha256,
        )

        @contextmanager
        def guard(request, action):
            if action != "preview" or request != intent:
                raise ApplicationStateIntegrityError("PDF preview scope changed.")
            yield scope

        adapter = DungeonMindPurgeAuthority(
            authority=PostgresDeletionAuthority(database, guard=guard),
            actor_subject=actor_subject, request=intent.wire(),
        )
        target = NativePdfSourceRevisionPurgeTarget(binding.space_id, refs.source_revision_id)
        preview = OwnerScopedPurgeCoordinator(adapter).preview_purge(PurgePreviewRequest(actor_subject, target))
        yield conn, PdfPurgePreview(refs, preview, adapter.native_preview)
