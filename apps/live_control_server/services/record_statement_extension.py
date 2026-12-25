"""Publish an additional passage, or reconcile its exact save across conversion."""

from functools import partial

from dungeonmind.application.vnext.errors import (
    KnowledgePublicationIdempotencyConflictError,
    KnowledgePublicationOutcomeUnknownError,
    KnowledgeStaleParentRevisionError,
    NativeTextSourceAdmissionIntegrityError,
)
from dungeonmind.application.vnext.record_extension_receipt import RecordExtensionReceipt
from dungeonmind.contracts.vnext.native_source import NativeSourceEvidenceExtensionReceiptV1
from dungeonmind.domain.errors import DungeonMindError, PersistenceUnavailableError
from dungeonmind.infrastructure.postgres.record_extension import RecordExtensionCommand
from dungeonmind.infrastructure.postgres.record_extension_routing import resolve_record_extension_if_active

from application_state.errors import ApplicationStateError

from ..integrations.dungeonmind import native_registry_source as native
from ..integrations.dungeonmind.native_document_support import document_support_restrictions
from .native_graph_record_assertion import _project
from .record_statement_write import _Scope
from .source_statements import StatementError


def _unknown(intent):
    return KnowledgePublicationOutcomeUnknownError(
        space_id=intent.space_id, publication_id=intent.publication_id,
        expected_published_revision_id=intent.expected_published_revision_id,
        reason="extension_readback_unavailable",
    )


def _release(scope, repo, request, receipt, epoch):
    # A withdrawal or host policy change may have overtaken the read transaction.
    if receipt.origin is not None:
        restriction, = document_support_restrictions(request.space_id, [(receipt.origin, request.expected_body_sha256)])
        if restriction is False:
            raise PermissionError("Source no longer available")
    if repo.open_native_source_view(request.space_id).epoch != epoch:
        raise PermissionError("Source authority changed")
    scope.allowed()
    return receipt


def _reconcile(scope, repo, request, command, intent):
    try:
        epoch = repo.open_native_source_view(request.space_id).epoch
        receipt = command.read(repo.record_database, intent)
        if not isinstance(receipt, RecordExtensionReceipt):
            raise _unknown(intent)
        receipt = RecordExtensionReceipt.model_validate(receipt.model_dump(mode="json"))
        publication = receipt.publication_receipt
        if (
            receipt.space_id != request.space_id
            or receipt.extension_id != request.extension_id
            or receipt.original_admission_id != request.original_admission_id
            or receipt.source_artifact_id != request.source_artifact_id
            or receipt.source_revision_id != request.source_revision_id
            or receipt.body_sha256 != request.expected_body_sha256
            or receipt.source_authority_epoch != request.expected_source_authority_epoch + 1
            or receipt.source_authority_epoch > epoch
            or receipt.command_sha256 != intent.command_sha256
            or publication.expected_parent_revision_id != request.expected_parent_revision_id
            or publication.published_revision_id != intent.expected_published_revision_id
            or publication.header_sha256 != intent.header_sha256
            or publication.command_sha256 != intent.command_sha256
        ):
            raise _unknown(intent)
        return _release(scope, repo, request, receipt, epoch)
    except KnowledgePublicationOutcomeUnknownError:
        raise
    except (ApplicationStateError, PermissionError, DungeonMindError, ValueError) as exc:
        raise _unknown(intent) from exc


def extend_if_active(repo, bound, principal, request, *, accept_record):
    """Only an explicit snapshot resolution may delegate to the older writer."""
    scope = _Scope(bound, principal, None, request.expected_parent_revision_id, scope_mode="world")
    db = repo.record_database
    try:
        scope.allowed()
        epoch = repo.open_native_source_view(request.space_id).epoch
        resolved = resolve_record_extension_if_active(
            db, request=request, authorize=lambda _, selected: selected == request and scope.allowed(),
            project=partial(_project, scope, principal),
            source_projection=native.project_current_document_sources,
        )
        if resolved is None:
            return None
        if isinstance(resolved, NativeSourceEvidenceExtensionReceiptV1):
            return _release(scope, repo, request, resolved, epoch)
        if not isinstance(resolved, RecordExtensionCommand) or resolved.request != request:
            raise ValueError("Extension resolution differs")
        if accept_record is not True:
            raise StatementError("statement_extension_profile_required", "Refresh to save a new passage")
        try:
            intent = resolved.prepare(db)
            # Each publication advances the epoch. A historical request that
            # prepared successfully at a later epoch already has its own receipt.
            if epoch <= request.expected_source_authority_epoch:
                try:
                    resolved.dispatch(db, intent)
                except (PersistenceUnavailableError, KnowledgePublicationOutcomeUnknownError):
                    # A lost acknowledgement may still have a durable publication.
                    pass
        except NativeTextSourceAdmissionIntegrityError as exc:
            # Only the command's refusal before append is safe to archive.
            if exc.reason == "extension_source_epoch_stale":
                raise StatementError("knowledge_stale_source_epoch", "Review the current source again") from exc
            raise
        return _reconcile(scope, repo, request, resolved, intent)
    except (StatementError, KnowledgePublicationOutcomeUnknownError, KnowledgePublicationIdempotencyConflictError):
        raise
    except KnowledgeStaleParentRevisionError as exc:
        raise StatementError(exc.code, "Refresh the selected World revision") from exc
    except (PersistenceUnavailableError, ApplicationStateError) as exc:
        raise StatementError("statement_source_unavailable", "Retry the original evidence request",
                             retry_original_packet=True) from exc
    except (PermissionError, DungeonMindError, ValueError) as exc:
        raise StatementError("statement_source_invalid", "Selected evidence unavailable") from exc
