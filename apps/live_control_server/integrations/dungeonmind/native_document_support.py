"""Evaluate registered document support against the current Buddy save."""

from collections.abc import Sequence
from typing import Literal
from uuid import UUID

from dungeonmind.contracts.vnext.common import LabelsAllVisibility
from dungeonmind.contracts.vnext.native_source import NativeTextSourceOriginV1
from dungeonmind.contracts.vnext.source import SourceArtifactV3, SourceRevisionV2

from application_state.ingest.document_support_work import current_document_support_policy, document_origin_is_current
from application_state.map_publication import MAP_SOURCE_NAMESPACE, readable_map_origins
from graph_memory.vnext.domain_runtime import GM_LABEL, PLAYER_LABEL

from .build_recap_origin import accessible_links, is_build_recap
from .native_world_source_admission import ORIGIN_NAMESPACE


def document_support_restrictions(
    native_world_id: str,
    sources: Sequence[tuple[NativeTextSourceOriginV1, str]],
) -> tuple[LabelsAllVisibility | Literal[False] | None, ...]:
    """Return an additional GM gate, a denial, or no change for each source.

    The gate intersects with the original Core source policy. Current access
    may restrict an admitted source but cannot extend the admitted audience.
    """
    document_ids = []
    for origin, _ in sources:
        if origin.namespace != ORIGIN_NAMESPACE:
            document_ids.append(None)
            continue
        try:
            document_ids.append(UUID(origin.object_id))
        except ValueError:
            document_ids.append(None)
    current = current_document_support_policy(
        native_world_id, {document_id for document_id in document_ids if document_id is not None},
    )
    maps = readable_map_origins(native_world_id, {
        origin.object_id for origin, _ in sources if origin.namespace == MAP_SOURCE_NAMESPACE
    })
    recaps = accessible_links(native_world_id, sources)
    restrictions = []
    for (origin, digest), document_id in zip(sources, document_ids, strict=True):
        if is_build_recap(origin):
            link = recaps.get((origin.object_id, origin.revision_id, digest))
            if link is None:
                restrictions.append(False)
            elif link["visibility_state"] == "internal":
                restrictions.append(LabelsAllVisibility(labels=[GM_LABEL]))
            else:
                restrictions.append(None)
            continue
        if origin.namespace == MAP_SOURCE_NAMESPACE:
            restrictions.append(
                LabelsAllVisibility(labels=[GM_LABEL])
                if maps.get(origin.object_id) == origin.revision_id else False
            )
            continue
        if origin.namespace != ORIGIN_NAMESPACE:
            restrictions.append(None)
            continue
        policy = current.get((document_id, digest)) if document_id is not None else None
        if policy is None or not document_origin_is_current(origin.revision_id, policy.recap_source_revision_floor):
            restrictions.append(False)
        elif policy.visibility == "internal":
            restrictions.append(LabelsAllVisibility(labels=[GM_LABEL]))
        else:
            restrictions.append(None)
    return tuple(restrictions)


def project_current_document_sources(
    native_world_id: str,
    sources: Sequence[tuple[SourceArtifactV3, SourceRevisionV2, NativeTextSourceOriginV1 | None]],
) -> tuple[SourceArtifactV3, ...]:
    """Project the intersection for Buddy's GM and player audiences."""
    restrictions = iter(document_support_restrictions(native_world_id, [
        (origin, revision.content_sha256) for _, revision, origin in sources if origin is not None
    ]))
    result = []
    for artifact, _, origin in sources:
        restriction = next(restrictions) if origin is not None else None
        if artifact.status == "active" and restriction is not None:
            # Buddy's GM has both labels. Reject unknown labels to preserve
            # Core's existing fail-closed semantics for malformed audiences.
            if restriction is False or (
                artifact.visibility.kind != "public"
                and set(artifact.visibility.labels) - {GM_LABEL, PLAYER_LABEL}
            ):
                artifact = artifact.model_copy(update={"status": "retracted"})
            else:
                artifact = artifact.model_copy(update={"visibility": restriction})
        result.append(artifact)
    return tuple(result)
