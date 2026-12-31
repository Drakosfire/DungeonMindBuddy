"""Locate exact native admissions that no longer match a saved Buddy document."""

import asyncio
import logging
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal

from dungeonmind.application.vnext.native_source_access import _contract_visibility_visible
from dungeonmind.contracts.vnext.native_source import NativeSourceAdmissionReceiptV1, NativeSourceAdmissionReceiptV2
from dungeonmind.infrastructure.postgres import PostgresDatabase, PostgresNativeSourceEvidenceRepository
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from application_state.ingest.document_support_work import (
    document_origin_is_current,
    DocumentSupportWork,
    complete_document_support_work,
    pending_document_support_work,
)
from apps.live_control_server import config
from ..integrations.dungeonmind.record_document_source import origin_page
from apps.live_control_server.integrations.dungeonmind.native_world_source_admission import ORIGIN_NAMESPACE
from graph_memory.vnext.domain_runtime import GM_LABEL, PLAYER_LABEL

from .memory_watch import run_memory_operation

_LOG = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class DocumentSupportChange:
    admission: NativeSourceAdmissionReceiptV1 | NativeSourceAdmissionReceiptV2
    reason: Literal["edited", "discarded", "deleted", "visibility"]


def plan_document_support_changes(
    repository,
    *,
    native_world_id: str,
    work: DocumentSupportWork,
    saved_content_sha256: str | None,
    recap_source_revision_floor: int | None = None,
) -> Iterator[DocumentSupportChange]:
    """Plan against one epoch. Preserve reversible access changes as distinct actions."""
    if work.status == "active" and (not saved_content_sha256 or work.revision_id is None):
        raise ValueError("Active document reconciliation requires an exact saved revision")
    source_view = repository.open_native_source_view(native_world_id)
    cursor = 0
    while admissions := origin_page(
        repository,
        space_id=native_world_id,
        namespace=ORIGIN_NAMESPACE,
        object_id=str(work.source_id),
        through_epoch=source_view.epoch,
        after_epoch=cursor,
    ):
        snapshot = source_view.get_native_metadata_snapshot(
            artifact_ids=[item.source_artifact_id for item in admissions],
            revision_ids=[item.source_revision_id for item in admissions],
        )
        for admission in admissions:
            artifact = snapshot.provenance.get_artifact(admission.source_artifact_id)
            revision = snapshot.provenance.get_revision(admission.source_revision_id)
            if artifact is None or revision is None:
                raise ValueError("Retained document source provenance is missing")
            if artifact.status != "active":
                continue
            if work.status != "active":
                yield DocumentSupportChange(admission, work.status)
                continue
            if revision.content_sha256 != saved_content_sha256 or (
                recap_source_revision_floor is not None
                and not document_origin_is_current(
                    admission.origin.revision_id if admission.origin else "", recap_source_revision_floor,
                )
            ):
                yield DocumentSupportChange(admission, "edited")
                continue
            if work.visibility == "internal" and _contract_visibility_visible(
                artifact,
                audience=frozenset({PLAYER_LABEL}),
                declared_labels=frozenset({GM_LABEL, PLAYER_LABEL}),
            ):
                yield DocumentSupportChange(admission, "visibility")
        cursor = admissions[-1].source_authority_epoch


def reconcile_retired_document_support(work: DocumentSupportWork) -> bool:
    """Apply exact, irreversible withdrawals under the current App generation."""
    def apply(conn, current):
        if current.status == "discarded":
            return  # Current reads hide discarded documents until restoration.
        binding = conn.execute(
            """SELECT native_world_id FROM workspace.world_native_binding
               WHERE world_id = %s AND status IN ('active', 'provisioning') FOR SHARE""",
            (current.world_id,),
        ).fetchone()
        if binding is None:
            raise ValueError("Document support World binding unavailable")
        native_world_id = binding[0]
        repository = _repository()
        saved_digest, recap_floor = None, None
        if current.status == "active":
            row = conn.execute(
                """SELECT revision.content_sha256, metadata.recap_source_revision_floor
                   FROM content.work_object AS page
                   JOIN content.page_metadata AS metadata ON metadata.work_object_id = page.work_object_id
                   JOIN content.work_revision AS revision
                     ON revision.work_revision_id = page.current_revision_id
                     AND revision.work_object_id = page.work_object_id
                     AND revision.world_id = page.world_id
                   WHERE page.world_id = %s AND page.work_object_id = %s
                     AND page.status = 'active' AND revision.work_revision_id = %s""",
                (current.world_id, current.source_id, current.revision_id),
            ).fetchone()
            if row is None:
                raise ValueError("Current document support input does not match the saved revision")
            saved_digest, recap_floor = row
        changes = plan_document_support_changes(
            repository,
            native_world_id=native_world_id,
            work=current,
            saved_content_sha256=saved_digest,
            recap_source_revision_floor=recap_floor,
        )
        for item in changes:
            if item.reason not in {"edited", "deleted"}:
                continue
            admission = item.admission
            repository.withdraw_native_source(
                space_id=native_world_id,
                source_artifact_id=admission.source_artifact_id,
                source_revision_id=admission.source_revision_id,
            )

    return complete_document_support_work(work, apply)


def _repository() -> PostgresNativeSourceEvidenceRepository:
    dsn = config.world_graph_authority_database_url()
    if not dsn:
        raise ValueError("Native source authority is unavailable")
    options = conninfo_to_dict(dsn).get("options", "")
    bounded = make_conninfo(
        dsn, connect_timeout=5, options=(options + " -c statement_timeout=15000 -c lock_timeout=3000").strip(),
    )
    return PostgresNativeSourceEvidenceRepository(PostgresDatabase(bounded))


async def reconcile_document_support_until_stopped(stop: asyncio.Event, *, retry_seconds: float = 15) -> None:
    """Drain durable work, allowing later documents past a failed generation."""
    try:
        config.world_graph_authority_mode()
    except config.WorldGraphAuthorityConfigurationError:
        _LOG.warning("Document support worker disabled by mounted Graph authority configuration")
        return
    while not stop.is_set():
        cursor = 0
        try:
            tail = await asyncio.to_thread(pending_document_support_work, newest_first=True, limit=1)
            through = tail[0].generation if tail else 0
            while cursor < through and not stop.is_set():
                work = await asyncio.to_thread(
                    pending_document_support_work, after_generation=cursor, through_generation=through,
                )
                if not work:
                    break
                for item in work:
                    if stop.is_set():
                        return
                    cursor = item.generation
                    try:
                        await asyncio.to_thread(
                            run_memory_operation, "document_support_reconciliation", reconcile_retired_document_support, item,
                            fields=lambda generation=item.generation: {"generation": generation},
                        )
                    except Exception as exc:
                        _LOG.warning(
                            "Document support generation %s deferred (%s)",
                            cursor, type(exc).__name__,
                        )
        except Exception as exc:
            _LOG.warning("Document support queue unavailable (%s)", type(exc).__name__)
        try:
            await asyncio.wait_for(stop.wait(), timeout=retry_seconds)
        except TimeoutError:
            continue
