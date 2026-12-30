"""Admit an immutable Build worldbuilding source to its managed native World."""

from __future__ import annotations

import hashlib
from contextlib import contextmanager, nullcontext
from datetime import UTC, datetime
from typing import Callable, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from application_state.content.pages import read_selected_page_body_in_transaction
from application_state.unit_of_work import unit_of_work
from application_state.world_catalog.purge import WorldRemovalPending, lock_world_publication, world_publication_guard
from apps.live_control_server import config
from . import record_document_source as records
from apps.live_control_server.services.workspace_document_registry import (
    WorkspaceDocumentSnapshot,
    get_committed_page_snapshot,
)
from apps.live_control_server.services.world_container_registry import (
    WorldContainerRegistryError,
    get_world_container,
)
from dungeonmind.application.vnext.builder import NATIVE_AUDIENCE_GRAPH_SCHEMA
from dungeonmind.application.vnext import (
    initialize_empty_knowledge_space,
    open_admitted_native_text,
    open_native_text_source_access_context,
    publish_native_text_source_evidence,
)
from dungeonmind.contracts.vnext.common import LabelsAllVisibility
from dungeonmind.contracts.vnext.native_source import (
    MAX_NATIVE_TEXT_BYTES,
    NativeSourceAdmissionReceiptV2,
    NativeTextEvidenceSpanRequestV1,
    NativeTextSourceAdmissionV1,
    NativeTextSourceOriginV1,
)
from dungeonmind.contracts.vnext import DomainContractRef
from dungeonmind.contracts.semantic_profile import SemanticProfileRef
from dungeonmind.infrastructure.postgres import (
    PostgresDatabase,
    PostgresNativeSourceEvidenceRepository,
)

from graph_memory.vnext.domain_runtime import (
    DUNGEONBUDDY_DOMAIN_DIGEST,
    DUNGEONBUDDY_PROFILE_DIGEST,
    GM_LABEL,
    DungeonBuddyDescriptorError,
    resolve_dungeonbuddy_descriptors,
    dungeonbuddy_dnd5e_semantic_profile,
    dungeonbuddy_world_domain_contract,
)

from apps.live_control_server.services.managed_world_graph_projection import (
    resolve_managed_source_identity, WorldGraphProjectionServiceError,
)


def _source_world_binding(root, managed_world_id):
    try:
        return resolve_managed_source_identity(
            managed_world_id, root=config.managed_world_data_root(root),
        )
    except (WorldGraphProjectionServiceError, config.ManagedWorldDataRootError) as exc:
        raise NativeWorldSourceAdmissionError(
            getattr(exc, "code", "managed_world_unavailable"),
            "Saved source has no verified native source identity",
            status_code=getattr(exc, "status_code", 503),
        ) from exc


SCHEMA_VERSION = "dmb_native_world_source_admission_status_v1"
SOURCE_CLASSIFICATION = "dungeonbuddy.source:worldbuilding"
ORIGIN_NAMESPACE = "dungeonbuddy.workspace-document-registry"
WHOLE_DOCUMENT_SPAN_REF = "whole-document-v1"
MAX_ADMISSION_ATTEMPTS = 2
_WORLD_SOURCE_SCOPE = object()


class NativeWorldSourceAdmissionError(RuntimeError):
    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = 409,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.status_code = status_code


class NativeWorldSourceAdmissionStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["dmb_native_world_source_admission_status_v1"] = SCHEMA_VERSION
    state: Literal["pending", "admitted"]
    code: str | None = None
    message: str | None = None
    world_id: str
    document_id: str
    loaded_revision: int
    body_sha256: str
    admission_id: str
    space_id: str
    published_revision_id: str | None = None
    source_artifact_id: str | None = None
    source_revision_id: str | None = None
    evidence_ref_id: str | None = None
    span_start_byte: int | None = None
    span_end_byte: int | None = None


def _parse_timestamp(raw: str, *, field: str) -> datetime:
    try:
        value = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise NativeWorldSourceAdmissionError(
            "source_metadata_invalid", f"{field} is not a valid timestamp"
        ) from exc
    if value.tzinfo is None or value.utcoffset() is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _stable_id(prefix: str, *parts: str) -> str:
    payload = "\0".join(parts).encode("utf-8")
    return f"{prefix}:{hashlib.sha256(payload).hexdigest()}"


def workspace_admission_id(binding, world_id, document_id, revision, digest):
    return _stable_id("dmb-world-source", binding.native_world_id, str(binding.binding_version),
                      world_id, str(document_id), str(revision), digest)


def _descriptors(repository, space_id, revision_id, *, allow_snapshot=False):
    from dungeonmind.application.vnext.errors import KnowledgeReadContextIntegrityError

    try:
        head = records.metadata(repository, space_id, revision_id)
    except KnowledgeReadContextIntegrityError as exc:
        raise NativeWorldSourceAdmissionError(
            "native_revision_missing", "Selected native World revision is unavailable"
        ) from exc
    except Exception as exc:
        raise _authority_failure(exc, default_code="native_revision_unavailable") from exc
    if head is not None:
        return _resolve_descriptors(head.domain_contract_ref, head.semantic_profile_ref)
    if not allow_snapshot:
        raise NativeWorldSourceAdmissionError(
            "native_revision_missing", "Selected native World revision is unavailable as records"
        )
    snapshot = repository.get_revision(space_id, revision_id)
    if snapshot is None:
        raise NativeWorldSourceAdmissionError("native_revision_missing", "Selected native World revision is missing")
    return _resolve_descriptors(snapshot.revision.domain_contract_ref, snapshot.revision.semantic_profile_ref)


def _resolve_descriptors(domain_ref, profile_ref):
    try:
        return resolve_dungeonbuddy_descriptors(domain_ref=domain_ref, profile_ref=profile_ref)
    except DungeonBuddyDescriptorError as exc:
        raise NativeWorldSourceAdmissionError(exc.code, str(exc), status_code=503 if exc.code == "descriptor_drift" else 409) from exc


def _genesis_descriptors():
    # Only an absent head takes the existing explicit default genesis policy.
    domain, profile = dungeonbuddy_world_domain_contract(), dungeonbuddy_dnd5e_semantic_profile()
    return _resolve_descriptors(
        DomainContractRef(domain_id=domain.domain_id, domain_revision=domain.domain_revision, descriptor_sha256=DUNGEONBUDDY_DOMAIN_DIGEST),
        SemanticProfileRef(profile_id=profile.profile_id, profile_revision=profile.profile_revision, descriptor_sha256=DUNGEONBUDDY_PROFILE_DIGEST),
    )

def _repository():
    database_url = config.world_graph_authority_database_url()
    if not database_url:
        raise NativeWorldSourceAdmissionError(
            "authority_unavailable",
            f"DungeonMind authority database URL is not configured ({config.WORLD_GRAPH_AUTHORITY_DATABASE_URL_ENV})",
            status_code=503,
        )
    try:
        return PostgresNativeSourceEvidenceRepository(PostgresDatabase(database_url))
    except Exception as exc:
        raise NativeWorldSourceAdmissionError(
            "authority_unavailable", "DungeonMind authority is unavailable", status_code=503
        ) from exc


def _authority_failure(exc: Exception, *, default_code: str) -> NativeWorldSourceAdmissionError:
    name = type(exc).__name__
    unavailable = name in {
        "PersistenceUnavailableError",
        "KnowledgePublicationOutcomeUnknownError",
    }
    return NativeWorldSourceAdmissionError(
        "authority_unavailable" if unavailable else default_code,
        "DungeonMind authority is unavailable" if unavailable else "Native World source operation failed",
        status_code=503 if unavailable else 409,
    )


def _load_exact_snapshot(
    root,
    document_id: str,
    expected_revision: int | None,
    expected_body_sha256: str | None = None,
    *,
    expected_campaign_id=_WORLD_SOURCE_SCOPE,
) -> tuple[WorkspaceDocumentSnapshot, bytes, str, str, object]:
    try:
        snapshot = get_committed_page_snapshot(root, document_id)
    except Exception as exc:
        status_code = int(getattr(exc, "status_code", 500))
        raise NativeWorldSourceAdmissionError(
            "workspace_source_unavailable", str(exc), status_code=status_code
        ) from exc
    record = snapshot.record
    if record.kind != "worldbuilding_source" or record.source_domain != "worldbuilding":
        raise NativeWorldSourceAdmissionError(
            "unsupported_source", "Only worldbuilding sources can be admitted", status_code=422
        )
    if record.status != "active" or record.content_status != "committed":
        raise NativeWorldSourceAdmissionError(
            "source_not_committed", "The worldbuilding source must be active and committed"
        )
    allowed_visibility = {"internal"} if expected_campaign_id is _WORLD_SOURCE_SCOPE else {"internal", "player_safe"}
    if record.visibility_state not in allowed_visibility:
        raise NativeWorldSourceAdmissionError(
            "unsupported_visibility", "This source must remain GM-private", status_code=422
        )
    campaign = record.world_id if expected_campaign_id is _WORLD_SOURCE_SCOPE else expected_campaign_id
    if not record.world_id or record.campaign_id != campaign:
        raise NativeWorldSourceAdmissionError(
            "managed_world_missing", "The source is not attached to one managed World"
        )
    if expected_revision is not None and snapshot.loaded_revision != expected_revision:
        raise NativeWorldSourceAdmissionError(
            "source_revision_changed",
            "The committed source changed; refresh or reselect it before admission",
        )
    body_bytes = snapshot.markdown.encode("utf-8", errors="strict")
    actual_digest = _digest(body_bytes)
    if len(body_bytes) > MAX_NATIVE_TEXT_BYTES:
        raise NativeWorldSourceAdmissionError(
            "source_too_large",
            f"The native text source exceeds the {MAX_NATIVE_TEXT_BYTES}-byte admission limit",
            status_code=413,
        )
    if not body_bytes or actual_digest != snapshot.content_sha256:
        raise NativeWorldSourceAdmissionError(
            "source_digest_mismatch", "The committed source snapshot failed its digest check"
        )
    if expected_body_sha256 is not None and actual_digest != expected_body_sha256:
        raise NativeWorldSourceAdmissionError(
            "source_body_changed",
            "The committed source bytes changed; refresh or reselect it before admission",
        )
    try:
        config.managed_world_data_root(root)
        get_world_container(record.world_id)
    except config.ManagedWorldDataRootError as exc:
        raise NativeWorldSourceAdmissionError(
            "managed_world_unavailable", "Managed World storage is unavailable",
            status_code=503,
        ) from exc
    except WorldContainerRegistryError as exc:
        raise NativeWorldSourceAdmissionError(
            "managed_world_missing", "The source World is not present in the managed World registry",
            status_code=exc.status_code,
        ) from exc
    world_binding = _source_world_binding(root, record.world_id)
    admission_id = workspace_admission_id(world_binding, record.world_id, record.document_id,
                                          snapshot.loaded_revision, actual_digest)
    return snapshot, body_bytes, actual_digest, admission_id, world_binding


def _require_source_binding(root, managed_world_id, sealed_binding):
    if _source_world_binding(root, managed_world_id) != sealed_binding:
        raise NativeWorldSourceAdmissionError(
            "native_graph_binding_changed",
            "Source World binding changed; any completed admission remains in its original native World",
        )


def _origin(snapshot: WorkspaceDocumentSnapshot) -> NativeTextSourceOriginV1:
    return NativeTextSourceOriginV1(
        namespace=ORIGIN_NAMESPACE,
        object_id=snapshot.record.document_id,
        revision_id=f"registry-revision:{snapshot.loaded_revision}",
    )


def _document_request(snapshot, native_world_id, admission_id, parent, body_bytes, body_sha256):
    span = NativeTextEvidenceSpanRequestV1(
        client_ref=WHOLE_DOCUMENT_SPAN_REF,
        evidence_role="context",
        start_byte=0,
        end_byte=len(body_bytes),
        expected_slice_sha256=body_sha256,
    )
    return NativeTextSourceAdmissionV1(
        space_id=native_world_id,
        admission_id=admission_id,
        expected_parent_revision_id=parent,
        created_at=_parse_timestamp(snapshot.record.updated_at, field="source updated_at"),
        body_text=snapshot.markdown,
        expected_body_sha256=body_sha256,
        source_classification=SOURCE_CLASSIFICATION,
        authority="primary",
        visibility=LabelsAllVisibility(labels=[GM_LABEL]),
        origin=_origin(snapshot),
        spans=[span],
    )


def _verify_receipt_and_source(
    *,
    repository,
    snapshot: WorkspaceDocumentSnapshot,
    body_bytes: bytes,
    body_sha256: str,
    admission_id: str,
    receipt,
    native_world_id: str,
    root,
    sealed_world_binding,
) -> NativeWorldSourceAdmissionStatus:
    record = snapshot.record
    world_id = record.world_id
    assert world_id is not None
    publication = receipt.publication_receipt
    revision = publication.published_revision_id
    record_receipt = isinstance(receipt, NativeSourceAdmissionReceiptV2)
    domain, profile = _descriptors(
        repository, native_world_id, revision, allow_snapshot=not record_receipt,
    )
    expected_origin = _origin(snapshot)
    if (
        publication.space_id != native_world_id
        or publication.publication_id != admission_id
        or receipt.origin != expected_origin
        or len(receipt.bindings) != 1
        or receipt.bindings[0].client_ref != WHOLE_DOCUMENT_SPAN_REF
    ):
        raise NativeWorldSourceAdmissionError(
            "admission_receipt_mismatch", "Stored native admission does not match this source revision"
        )
    binding = receipt.bindings[0]
    try:
        if record_receipt:
            request = _document_request(
                snapshot, native_world_id, admission_id, publication.expected_parent_revision_id,
                body_bytes, body_sha256,
            )
            if not records.verify(
                repository, request, domain, profile,
                lambda: _require_source_binding(root, world_id, sealed_world_binding), receipt,
            ):
                raise NativeWorldSourceAdmissionError(
                    "admission_readback_mismatch", "The saved source is no longer available"
                )
        else:
            context = records.converted_access(
                repository, native_world_id, revision, domain, GM_LABEL,
                lambda: _require_source_binding(root, world_id, sealed_world_binding),
            )
            if context is None:
                context = open_native_text_source_access_context(
                    repository=repository,
                    space_id=native_world_id,
                    revision_id=revision,
                    domain_contract=domain,
                    audience_labels=[GM_LABEL],
                )
            opened = open_admitted_native_text(context, binding.evidence_ref_id)
    except NativeWorldSourceAdmissionError:
        raise
    except Exception as exc:
        raise _authority_failure(exc, default_code="native_readback_failed") from exc
    if not record_receipt and (
        opened.status != "available"
        or opened.body_text is None
        or opened.body_text.encode("utf-8") != body_bytes
        or opened.body_sha256 != body_sha256
        or opened.span_start_byte != 0
        or opened.span_end_byte != len(body_bytes)
        or opened.span_sha256 != body_sha256
    ):
        raise NativeWorldSourceAdmissionError(
            "admission_readback_mismatch", "DungeonMind did not return the exact admitted source bytes"
        )
    _require_source_binding(root, world_id, sealed_world_binding)
    return NativeWorldSourceAdmissionStatus(
        state="admitted",
        world_id=world_id,
        space_id=native_world_id,
        document_id=record.document_id,
        loaded_revision=snapshot.loaded_revision,
        body_sha256=body_sha256,
        admission_id=admission_id,
        published_revision_id=revision,
        source_artifact_id=receipt.source_artifact_id,
        source_revision_id=receipt.source_revision_id,
        evidence_ref_id=binding.evidence_ref_id,
        span_start_byte=0,
        span_end_byte=len(body_bytes),
    )


def get_native_world_source_status(
    root, document_id: str, *, expected_revision: int | None = None
) -> NativeWorldSourceAdmissionStatus:
    snapshot, body_bytes, body_sha256, admission_id, sealed_world_binding = _load_exact_snapshot(
        root, document_id, expected_revision
    )
    world_id = snapshot.record.world_id
    assert world_id is not None
    native_world_id = sealed_world_binding.native_world_id
    try:
        repository = _repository()
    except NativeWorldSourceAdmissionError as exc:
        if exc.code != "authority_unavailable":
            raise
        return NativeWorldSourceAdmissionStatus(
            state="pending",
            code=exc.code,
            message="Source is saved; native World admission status is temporarily unavailable",
            world_id=world_id,
            space_id=native_world_id,
            document_id=document_id,
            loaded_revision=snapshot.loaded_revision,
            body_sha256=body_sha256,
            admission_id=admission_id,
        )
    try:
        receipt = records.receipt(
            repository, native_world_id, admission_id,
            lambda: _require_source_binding(root, world_id, sealed_world_binding),
        )
    except Exception as exc:
        mapped = _authority_failure(exc, default_code="native_status_failed")
        if mapped.code != "authority_unavailable":
            raise mapped from exc
        return NativeWorldSourceAdmissionStatus(
            state="pending",
            code=mapped.code,
            message="Source is saved; native World admission status is temporarily unavailable",
            world_id=world_id,
            space_id=native_world_id,
            document_id=document_id,
            loaded_revision=snapshot.loaded_revision,
            body_sha256=body_sha256,
            admission_id=admission_id,
        )
    _require_source_binding(root, world_id, sealed_world_binding)
    if receipt is None:
        return NativeWorldSourceAdmissionStatus(
            state="pending",
            code="native_admission_pending",
            message="Saved source has not yet been admitted to its native World",
            world_id=world_id,
            space_id=native_world_id,
            document_id=document_id,
            loaded_revision=snapshot.loaded_revision,
            body_sha256=body_sha256,
            admission_id=admission_id,
        )
    try:
        return _verify_receipt_and_source(
            repository=repository,
            snapshot=snapshot,
            body_bytes=body_bytes,
            body_sha256=body_sha256,
            admission_id=admission_id,
            receipt=receipt,
            native_world_id=native_world_id,
            root=root, sealed_world_binding=sealed_world_binding,
        )
    except NativeWorldSourceAdmissionError as exc:
        if exc.code != "authority_unavailable":
            raise
        return NativeWorldSourceAdmissionStatus(
            state="pending",
            code=exc.code,
            message="Saved source admission exists but native readback is temporarily unavailable",
            world_id=world_id,
            space_id=native_world_id,
            document_id=document_id,
            loaded_revision=snapshot.loaded_revision,
            body_sha256=body_sha256,
            admission_id=admission_id,
        )


def retain_pdf_in_bound_world(world_id, binding, command, raw):
    if command.space_id != binding.native_world_id:
        raise NativeWorldSourceAdmissionError("native_graph_binding_changed", "PDF belongs to another Graph.")
    try:
        with world_publication_guard(world_id, binding.native_world_id):
            return _retain_bound_pdf(world_id, binding, command, raw)
    except WorldRemovalPending as exc:
        raise NativeWorldSourceAdmissionError(
            "world_removal_pending", "World removal prevents PDF upload.",
        ) from exc


def _retain_bound_pdf(world_id, binding, command, raw):
    repository = _repository()
    _require_source_binding(None, world_id, binding)

    def before_genesis(world):
        # Retention validates every PDF before writing. Only first use can
        # also write an empty space before retention gets to check the bytes.
        from dungeonmind.application.vnext.native_source_admission import validate_native_pdf_body

        validate_native_pdf_body(raw)
        _require_source_binding(None, world, binding)

    _ensure_native_source_space(repository, world_id, binding.native_world_id, authorize_world=before_genesis)
    _require_source_binding(None, world_id, binding)
    revision = repository.retain_native_pdf_source(command, raw)
    _require_source_binding(None, world_id, binding)
    return revision


def _genesis_repository(repository):
    from dungeonmind.infrastructure.postgres.record_initialization import PostgresRecordGenesisRepository

    database = records._database(repository)
    if database is None:
        raise RuntimeError("A direct record initialization repository is required.")
    return PostgresRecordGenesisRepository(database)


def _ensure_native_source_space(repository, world_id, native_world_id, *, authorize_world=None,
                                genesis_guard=None):
    try:
        existing_head = repository.get_head(native_world_id)
    except Exception as exc:
        raise _authority_failure(exc, default_code="native_status_failed") from exc
    if existing_head is None:
        domain, profile = _genesis_descriptors()
        created_at = _parse_timestamp(
            get_world_container(world_id).created_at,
            field="managed World created_at",
        )
        initialization_id = _stable_id("dmb-world-genesis", native_world_id)
        with genesis_guard if genesis_guard is not None else nullcontext():
            if authorize_world is not None:
                authorize_world(world_id)
            try:
                initialize_empty_knowledge_space(
                    repository=_genesis_repository(repository), space_id=native_world_id,
                    initialization_id=initialization_id, created_at=created_at,
                    domain_contract=domain, semantic_profile=profile,
                    graph_schema=NATIVE_AUDIENCE_GRAPH_SCHEMA,
                )
            except Exception as exc:
                raise _authority_failure(exc, default_code="native_genesis_failed") from exc



class AuthorizedTextAdmissionRepository:
    """Recheck ownership after the pinned admission helper's last authority read."""

    def __init__(self, repository, authorize_write, write_fence=nullcontext):
        self._repository = repository
        self._authorize_write = authorize_write
        self._write_fence = write_fence

    def __getattr__(self, name):
        return getattr(self._repository, name)

    def get_head(self, space_id):
        head = self._repository.get_head(space_id)
        self._authorize_write()
        return head

    def publish_native_text_source_evidence(self, **kwargs):
        with self._write_fence():
            return self._repository.publish_native_text_source_evidence(**kwargs)


@contextmanager
def saved_source_write_fence(root, snapshot, binding, authorize_write, *, companions=()):
    """Hold the exact saved source and its World stable through a native write."""
    record = snapshot.record
    selected = (snapshot, *companions)
    if (any(page.record.world_id != record.world_id for page in selected)
            or len({page.record.document_id for page in selected}) != len(selected)):
        raise ValueError("Expected distinct pages from one World")
    with unit_of_work() as conn:
        try:
            lock_world_publication(conn, record.world_id, binding.native_world_id)
        except WorldRemovalPending as exc:
            raise NativeWorldSourceAdmissionError(
                "world_removal_pending", "World removal prevents source publication.",
            ) from exc
        # Match the reconciliation worker's lock order.
        conn.execute(
            "SELECT 1 FROM workspace.managed_world WHERE world_id = %s FOR SHARE",
            (record.world_id,),
        )
        for page in sorted(selected, key=lambda item: item.record.document_id):
            document = UUID(page.record.document_id)
            conn.execute(
                "SELECT 1 FROM content.work_object WHERE world_id = %s AND work_object_id = %s FOR SHARE",
                (record.world_id, document),
            )
            saved = read_selected_page_body_in_transaction(
                conn, document, world_id=record.world_id, object_revision=page.loaded_revision,
                title=page.record.title, visibility=page.record.visibility_state,
            )
            if saved != (page.markdown, page.content_sha256):
                raise NativeWorldSourceAdmissionError(
                    "source_revision_changed", "The saved source changed before the native write",
                )
        _require_source_binding(root, record.world_id, binding)
        authorize_write()
        yield


def bind_native_source_write(root, document_id, *, expected_revision, expected_body_sha256, expected_campaign_id, authorize_world):
    """Resolve the exact source once and return its context manager factory."""
    snapshot, _, _, _, binding = _load_exact_snapshot(
        root, document_id, expected_revision, expected_body_sha256, expected_campaign_id=expected_campaign_id,
    )

    def authorize_write():
        authorize_world(snapshot.record.world_id, binding.native_world_id)

    authorize_write()
    return lambda: saved_source_write_fence(root, snapshot, binding, authorize_write)


def admit_native_world_source(
    root, document_id: str, *, expected_revision: int, expected_body_sha256: str,
    authorize_world: Callable[[str], None] | None = None,
    expected_campaign_id=_WORLD_SOURCE_SCOPE,
) -> NativeWorldSourceAdmissionStatus:
    snapshot, body_bytes, body_sha256, admission_id, sealed_world_binding = _load_exact_snapshot(
        root, document_id, expected_revision, expected_body_sha256, expected_campaign_id=expected_campaign_id,
    )
    record = snapshot.record
    world_id = record.world_id
    assert world_id is not None
    if authorize_world is not None:
        authorize_world(world_id)
    native_world_id = sealed_world_binding.native_world_id
    repository = _repository()
    try:
        prior = records.receipt(
            repository, native_world_id, admission_id,
            lambda: _require_source_binding(root, world_id, sealed_world_binding),
        )
    except Exception as exc:
        raise _authority_failure(exc, default_code="native_status_failed") from exc
    if prior is not None:
        return _verify_receipt_and_source(
            repository=repository,
            snapshot=snapshot,
            body_bytes=body_bytes,
            body_sha256=body_sha256,
            admission_id=admission_id,
            receipt=prior,
            native_world_id=native_world_id,
            root=root, sealed_world_binding=sealed_world_binding,
        )

    _require_source_binding(root, world_id, sealed_world_binding)
    config.managed_world_data_root(root)

    def before_genesis(world):
        _require_source_binding(root, world, sealed_world_binding)
        if authorize_world is not None:
            authorize_world(world)

    try:
        _ensure_native_source_space(
            repository, world_id, native_world_id, authorize_world=before_genesis,
            genesis_guard=world_publication_guard(world_id, native_world_id),
        )
    except WorldRemovalPending as exc:
        raise NativeWorldSourceAdmissionError(
            "world_removal_pending", "World removal prevents source publication.",
        ) from exc

    for attempt in range(MAX_ADMISSION_ATTEMPTS):
        if _source_world_binding(root, world_id) != sealed_world_binding:
            raise NativeWorldSourceAdmissionError(
                "native_graph_binding_changed", "Source World binding changed during admission",
            )
        try:
            head = repository.get_head(native_world_id)
        except Exception as exc:
            raise _authority_failure(exc, default_code="native_status_failed") from exc
        _require_source_binding(root, world_id, sealed_world_binding)
        if head is None:
            raise NativeWorldSourceAdmissionError(
                "native_genesis_missing", "Native World initialization did not create a head", status_code=503
            )
        domain, profile = _descriptors(repository, native_world_id, head.head_revision_id)
        request = _document_request(
            snapshot, native_world_id, admission_id, head.head_revision_id, body_bytes, body_sha256,
        )
        _require_source_binding(root, world_id, sealed_world_binding)
        def authorize_write():
            if authorize_world is not None:
                authorize_world(world_id)

        authorize_write()
        def fence():
            return saved_source_write_fence(root, snapshot, sealed_world_binding, authorize_write)

        def check():
            _require_source_binding(root, world_id, sealed_world_binding)
            authorize_write()

        try:
            # Reserved sources can still be used by a signed initial import.
            # Keep its exact source receipt while writing evidence intervals.
            selected = repository
            if (sealed_world_binding.provisioning_id is not None
                    and get_world_container(world_id).native_graph_binding.status == "provisioning"
                    and records.metadata(repository, native_world_id, head.head_revision_id) is not None):
                from dungeonmind.infrastructure.postgres.record_first_publication import (
                    InitialPublication, PostgresFirstPublicationRepository,
                )
                initial = PostgresFirstPublicationRepository(
                    records._database(repository),
                    InitialPublication(native_world_id, _stable_id("dmb-world-genesis", native_world_id), admission_id),
                )
                if initial.accepts_source(head.head_revision_id):
                    selected = initial
            if selected is repository:
                receipt = records.publish(repository, request, domain, profile, check, fence)
            else:
                receipt = publish_native_text_source_evidence(
                    repository=AuthorizedTextAdmissionRepository(selected, authorize_write, fence),
                    request=request,
                    domain_contract=domain,
                    semantic_profile=profile,
                )
            return _verify_receipt_and_source(
                repository=repository,
                snapshot=snapshot,
                body_bytes=body_bytes,
                body_sha256=body_sha256,
                admission_id=admission_id,
                receipt=receipt,
                native_world_id=native_world_id,
                root=root, sealed_world_binding=sealed_world_binding,
            )
        except Exception as exc:
            if authorize_world is not None:
                authorize_world(world_id)
            # Core probes the receipt on publication failure and wraps a
            # missing receipt as an unknown outcome. The local write fence
            # refused before the native repository was called.
            for failure in (exc, exc.__cause__):
                if (
                    isinstance(failure, NativeWorldSourceAdmissionError)
                    and failure.code in {"source_revision_changed", "world_removal_pending"}
                ):
                    raise failure from None
            try:
                recovered = records.receipt(
                    repository, native_world_id, admission_id,
                    lambda: _require_source_binding(root, world_id, sealed_world_binding),
                )
            except Exception as probe_error:
                raise NativeWorldSourceAdmissionError(
                    "authority_unavailable",
                    "Source is saved; native admission outcome cannot yet be verified",
                    status_code=503,
                ) from probe_error
            if recovered is not None:
                return _verify_receipt_and_source(
                    repository=repository,
                    snapshot=snapshot,
                    body_bytes=body_bytes,
                    body_sha256=body_sha256,
                    admission_id=admission_id,
                    receipt=recovered,
                    native_world_id=native_world_id,
                    root=root, sealed_world_binding=sealed_world_binding,
                )
            if type(exc).__name__ != "KnowledgeStaleParentRevisionError" or attempt + 1 >= MAX_ADMISSION_ATTEMPTS:
                mapped = _authority_failure(exc, default_code="native_admission_failed")
                raise NativeWorldSourceAdmissionError(
                    mapped.code,
                    "Source is saved; native World admission is pending",
                    status_code=mapped.status_code,
                ) from exc
            latest, _, latest_digest, latest_id, latest_binding = _load_exact_snapshot(
                root, document_id, expected_revision, expected_body_sha256,
                expected_campaign_id=expected_campaign_id,
            )
            if latest_binding != sealed_world_binding:
                raise NativeWorldSourceAdmissionError(
                    "native_graph_binding_changed", "Source World binding changed during admission"
                ) from exc
            if (
                latest_id != admission_id
                or latest.loaded_revision != snapshot.loaded_revision
                or latest_digest != body_sha256
                or latest.markdown != snapshot.markdown
            ):
                raise NativeWorldSourceAdmissionError(
                    "source_revision_changed",
                    "The source changed during admission; refresh or reselect it",
                ) from exc

    raise NativeWorldSourceAdmissionError(
        "native_admission_failed", "Source is saved; native World admission is pending", status_code=503
    )
