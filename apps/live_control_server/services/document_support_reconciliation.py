"""Locate exact native admissions that no longer match a saved Buddy document."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal

from dungeonmind.application.vnext.native_source_access import _contract_visibility_visible
from dungeonmind.contracts.vnext.native_source import NativeSourceAdmissionReceiptV1

from application_state.ingest.document_support_work import DocumentSupportWork
from apps.live_control_server.integrations.dungeonmind.native_world_source_admission import ORIGIN_NAMESPACE
from graph_memory.vnext.domain_runtime import GM_LABEL, PLAYER_LABEL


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
