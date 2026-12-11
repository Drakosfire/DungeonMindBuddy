"""Locate exact native admissions that no longer match a saved Buddy document."""

import asyncio
import logging
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal

from dungeonmind.application.vnext.native_source_access import _contract_visibility_visible
from dungeonmind.contracts.vnext.native_source import NativeSourceAdmissionReceiptV1

from application_state.ingest.document_support_work import (
    DocumentSupportWork,
    complete_document_support_work,
    pending_document_support_work,
)
from apps.live_control_server.integrations.dungeonmind.native_world_source_admission import (
    ORIGIN_NAMESPACE,
    _repository,
    _source_world_binding,
)
from graph_memory.vnext.domain_runtime import GM_LABEL, PLAYER_LABEL


_LOG = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class DocumentSupportChange:
    admission: NativeSourceAdmissionReceiptV1
    reason: Literal["edited", "discarded", "deleted", "visibility"]


def plan_document_support_changes(
    repository,
    *,
    native_world_id: str,
    work: DocumentSupportWork,
    saved_content_sha256: str | None,
) -> Iterator[DocumentSupportChange]:
    """Plan against one epoch. Preserve reversible access changes as distinct actions."""
    if work.status == "active" and (not saved_content_sha256 or work.revision_id is None):
        raise ValueError("Active document reconciliation requires an exact saved revision")
    source_view = repository.open_native_source_view(native_world_id)
    cursor = 0
    while admissions := repository.list_native_origin_admissions(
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
            if revision.content_sha256 != saved_content_sha256:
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
        binding = _source_world_binding(None, current.world_id)
        repository = _repository()
        saved_digest = None
        if current.status == "active":
            row = conn.execute(
                """SELECT revision.content_sha256
                   FROM content.work_object AS page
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
            saved_digest = row[0]
        changes = plan_document_support_changes(
            repository,
            native_world_id=binding.native_world_id,
            work=current,
            saved_content_sha256=saved_digest,
        )
        for item in changes:
            if item.reason not in {"edited", "deleted"}:
                continue
            if _source_world_binding(None, current.world_id) != binding:
                raise ValueError("Document support World binding changed")
            admission = item.admission
            repository.withdraw_native_source(
                space_id=binding.native_world_id,
                source_artifact_id=admission.source_artifact_id,
                source_revision_id=admission.source_revision_id,
            )

    return complete_document_support_work(work, apply)


async def reconcile_document_support_until_stopped(stop: asyncio.Event, *, retry_seconds: float = 15) -> None:
    """Drain durable work, allowing later documents past a failed generation."""
    while not stop.is_set():
        cursor = 0
        try:
            while not stop.is_set():
                work = await asyncio.to_thread(pending_document_support_work, after_generation=cursor)
                if not work:
                    break
                for item in work:
                    if stop.is_set():
                        return
                    cursor = item.generation
                    try:
                        await asyncio.to_thread(reconcile_retired_document_support, item)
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
