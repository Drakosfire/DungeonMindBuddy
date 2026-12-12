"""Read-only owner preview. No browser inputs for authority or dependency counts."""

from contextlib import contextmanager
from dataclasses import asdict, dataclass
from uuid import uuid4

from dungeonmind.contracts.vnext.deletion import DeletionRequest, DeletionScope
from dungeonmind.domain.canonical import canonical_sha256
from dungeonmind.infrastructure.postgres import PostgresDatabase, PostgresNativeSourceEvidenceRepository
from dungeonmind.infrastructure.postgres.vnext_deletion import PostgresDeletionAuthority
from worldkeeper import (
    NativePdfSourceRevisionPurgeTarget, OwnerScopedPurgeCoordinator, PurgePreview, PurgePreviewRequest,
)
from worldkeeper.integrations.dungeonmind import DungeonMindPurgeAuthority

from application_state.errors import ApplicationStateIntegrityError, ApplicationStateNotFoundError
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
    if any(type(n) is not int or n < 0 for n in (dependent_publications, shared_byte_references)):
        raise ApplicationStateIntegrityError("Missing or invalid PDF dependency inventory.")
    with locked_pdf_references(
        actor_subject=actor_subject, world_id=world_id, source_revision_id=source_revision_id,
    ) as (_, binding, refs):
        head = PostgresNativeSourceEvidenceRepository(database).get_head(binding.space_id)
        if head is None:
            raise ApplicationStateNotFoundError("Native World not found.")
        inventory = asdict(refs) | {
            "dependent_publications": dependent_publications,
            "shared_byte_references": shared_byte_references,
        }
        identity = asdict(binding) | {"inventory_sha256": canonical_sha256(inventory)}
        intent = DeletionRequest(
            **identity, operation_id=str(uuid4()), expected_revision_id=head.head_revision_id,
            target_kind="pdf_revision", target_id=refs.source_revision_id, content_sha256=content_sha256,
        )
        scope = DeletionScope(
            **identity, actor_subject=actor_subject, exclusive=True, mode="active",
            dependent_citations=refs.reviews + refs.acceptances + refs.revisions + refs.encounters,
            dependent_publications=dependent_publications, shared_byte_references=shared_byte_references,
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
        return PdfPurgePreview(refs, preview, adapter.native_preview)
