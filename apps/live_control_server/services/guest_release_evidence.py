"""Bind an admitted native Graph evidence span to an exact release excerpt."""
from __future__ import annotations

import hashlib

from dungeonmind.application.vnext import list_admitted_native_text_sources, open_admitted_native_text


class GuestReleaseEvidenceError(ValueError):
    """Native evidence does not prove the selected release citation."""


def verified_native_span(access, evidence_id: str, digest: str) -> tuple[str, int, int]:
    """Check the admitted bytes once and return character offsets for exact slicing."""
    opened = open_admitted_native_text(access, evidence_id)
    if opened.status != "available" or opened.body_sha256 != digest or not isinstance(opened.body_text, str):
        raise GuestReleaseEvidenceError("Native evidence body is unavailable")
    body = opened.body_text
    encoded = body.encode("utf-8")
    if hashlib.sha256(encoded).hexdigest() != digest:
        raise GuestReleaseEvidenceError("Release excerpt differs from native source")
    start, end = opened.span_start_byte, opened.span_end_byte
    if (type(start) is not int or type(end) is not int or not 0 <= start < end <= len(encoded)
        or hashlib.sha256(encoded[start:end]).hexdigest() != opened.span_sha256):
        raise GuestReleaseEvidenceError("Release excerpt differs from admitted evidence span")
    try:
        left = len(encoded[:start].decode("utf-8"))
        return body, left, left + len(encoded[start:end].decode("utf-8"))
    except UnicodeDecodeError as exc:
        raise GuestReleaseEvidenceError("Evidence splits a character") from exc


def verify_source_citation(*, evidence_id: str, access, excerpt: dict, source_binding: tuple,
                           expected_native_world_id: str, expected_graph_revision: str) -> str:
    """Return a release-local excerpt ID only for an exact admitted source span.

    The caller supplies an owner-scoped access context from the same exact Graph
    revision as the field, and the private binding produced during page selection.
    No host identity or native evidence identifier is returned to the guest.
    """
    if access.space_id != expected_native_world_id or access.revision_id != expected_graph_revision:
        raise GuestReleaseEvidenceError("Evidence Graph identity differs")
    native_evidence = access.parsed.get_evidence(evidence_id)
    if (native_evidence is None or native_evidence.evidence_role not in {"support", "context"}
        or excerpt.get("evidence_role") != native_evidence.evidence_role):
        raise GuestReleaseEvidenceError("Native evidence role differs or is unsupported")
    excerpt_id, document_id, _, _, _, digest, start, end, registry_revision = source_binding
    text = excerpt.get("text")
    if excerpt.get("id") != str(excerpt_id) or not isinstance(text, str):
        raise GuestReleaseEvidenceError("Release excerpt binding differs")
    catalog = list_admitted_native_text_sources(access, evidence_ref_ids=[evidence_id])
    candidates = [item for item in catalog.sources if evidence_id in item.evidence_ref_ids]
    if not catalog.complete or len(candidates) != 1:
        raise GuestReleaseEvidenceError("Native evidence is unavailable or ambiguous")
    source = candidates[0]
    origin = source.origin
    if (origin is None or origin.namespace != "dungeonbuddy.workspace-document-registry"
        or origin.object_id != str(document_id)
        or origin.revision_id != f"registry-revision:{registry_revision}"
        or source.source_revision.content_sha256 != digest):
        raise GuestReleaseEvidenceError("Native evidence is bound to a different source")
    body, left, right = verified_native_span(access, evidence_id, digest)
    if (type(start) is not int or type(end) is not int or not left <= start < end <= right
        or body[start:end] != text
        or (native_evidence.evidence_role == "support" and (start, end) != (left, right))):
        raise GuestReleaseEvidenceError("Release excerpt differs from admitted evidence span")
    return str(excerpt_id)


def verify_relationship_citation(*, edge, evidence_id: str, access, excerpt: dict, source_binding: tuple,
                                 expected_native_world_id: str, expected_graph_revision: str) -> str:
    if evidence_id not in edge.evidence_ref_ids:
        raise GuestReleaseEvidenceError("Evidence does not support the relationship")
    return verify_source_citation(evidence_id=evidence_id, access=access, excerpt=excerpt,
        source_binding=source_binding, expected_native_world_id=expected_native_world_id,
        expected_graph_revision=expected_graph_revision)
