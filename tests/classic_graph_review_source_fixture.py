"""Fresh source selection and binding for historical Classic Graph Review fixtures."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from apps.live_control_server.models.graph_authoring_overlay import (
    AuthoredGraphAssertion,
    GraphAuthoringSourceAnchor,
    normalize_selected_text,
)
from apps.live_control_server.services.graph_object_authoring_prepare import (
    GraphObjectAuthoringCommitRequest,
    GraphObjectAuthoringError,
    GraphObjectAuthoringPrepareRequest,
    VerifiedGraphReviewSpan,
    _source_span_error,
    authored_world_id,
    graph_review_source_evidence_ref_id,
)


def _selected_passage(
    anchor: GraphAuthoringSourceAnchor | None,
    passages: list[tuple[str, str]],
) -> tuple[str, str]:
    """Resolve a server-owned passage; selection coordinates are hints, not proof."""
    if anchor is None or not normalize_selected_text(anchor.selected_text):
        raise _source_span_error(
            "Select source text with a readable passage, then prepare Graph Review again."
        )
    selected = normalize_selected_text(anchor.selected_text)
    explicit = (anchor.source_span_ref_id or "").strip()
    matches = [
        (span_id, content)
        for span_id, content in passages
        if selected in normalize_selected_text(content)
        and (not explicit or span_id == explicit)
    ]
    if not explicit and len(matches) > 1 and anchor.paragraph_ordinal is not None:
        ordinal = anchor.paragraph_ordinal
        if 1 <= ordinal <= len(passages) and passages[ordinal - 1] in matches:
            matches = [passages[ordinal - 1]]
    if len(matches) != 1:
        raise _source_span_error(
            "The selected text does not identify one current source passage. "
            "Select an exact passage and prepare Graph Review again."
        )
    return matches[0]


def _worldbuilding_run_passages(resolved_source, *, root: Path, artifact_id: str, digest: str, text: str):
    """Join manual assertions to the exact run's frozen index, never registry latest."""
    from graph_memory.source_span import source_span_index_from_dict, validate_source_span_index
    from application_state.errors import ApplicationStateError
    from application_state.ingest.components import get_component_bytes

    try:
        if getattr(resolved_source, "document_source_selector", None) is not None:
            from apps.live_control_server.services.source_artifact_registry import load_source_span_index
            from graph_memory.source_span import source_span_index_to_dict
            payload = source_span_index_to_dict(load_source_span_index(root, artifact_id))
            raw = (json.dumps(payload, sort_keys=True, ensure_ascii=False) + "\n").encode()
        else:
            raw = get_component_bytes(
                run_id=getattr(resolved_source, "run_id", None), kind="source_span_index",
                content_sha256=getattr(resolved_source, "source_span_index_sha256", None),
            )
        expected = getattr(resolved_source, "source_span_index_sha256", None)
        if not isinstance(expected, str) or hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("Frozen source index differs from the run's component digest")
        payload = json.loads(raw.decode("utf-8"))
        if (not isinstance(payload, dict) or not isinstance(payload.get("spans"), list)
                or any(type(span.get(field)) is not int
                       for span in payload["spans"] for field in ("start_line", "end_line"))):
            raise ValueError("Frozen source span ranges must be integers")
        index = source_span_index_from_dict(payload)
        validate_source_span_index(index, source_artifact_id=artifact_id, content_sha256=digest)
        lines, seen, previous_end = text.splitlines(), set(), 0
        passages = []
        for span in index.spans:
            if (span.source_span_id in seen or span.start_line <= previous_end
                    or span.end_line < span.start_line or span.end_line > len(lines)):
                raise ValueError("Invalid or overlapping frozen source spans")
            seen.add(span.source_span_id)
            previous_end = span.end_line
            passages.append((span.source_span_id, "\n".join(lines[span.start_line - 1:span.end_line])))
        return passages, hashlib.sha256(raw).hexdigest()
    except (ApplicationStateError, OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError) as exc:
        raise _source_span_error(
            "The exact run's frozen source span index is unreadable or changed. Prepare again.", drift=True,
        ) from exc


def verify_graph_review_assertion_spans(
    *,
    assertions: list[AuthoredGraphAssertion],
    resolved_source: Any,
    source_root: Path,
    world_id: str,
    campaign_id: str,
) -> dict[str, VerifiedGraphReviewSpan]:
    """Re-read registered bytes and bind each assertion to one exact passage."""
    from apps.live_control_server.config import artifact_data_root
    from apps.live_control_server.integrations.dungeonmind.world_graph_reads import (
        extract_span_from_revision_bound_text,
        split_recap_body_paragraphs,
    )
    from apps.live_control_server.services.worldbuilding_source_span_read import (
        read_admitted_worldbuilding_span,
    )
    from graph_memory.retrieval.errors import WorldGraphRetrievalError

    artifact = _buddy_source_artifact(resolved_source)
    _scope_check_buddy_artifact(
        artifact, authored_world=world_id, authored_campaign=campaign_id
    )
    artifact_id = str(getattr(artifact, "source_artifact_id", "") or "")
    digest = str(getattr(artifact, "content_sha256", "") or "").removeprefix("sha256:").lower()
    revision_id = str(getattr(resolved_source, "source_revision_id", "") or "")
    visibility = str(getattr(artifact, "visibility_state", "") or "")
    domain = str(getattr(artifact, "source_domain", "") or "")
    if domain == "recap":
        domain = "session_recap"
    if (
        len(digest) != 64
        or any(char not in "0123456789abcdef" for char in digest)
        or revision_id != f"sha256:{digest}"
        or not visibility
        or str(getattr(artifact, "status", "active")) != "active"
    ):
        raise _source_span_error(
            "The admitted source revision or visibility is not current. Prepare again.",
            drift=True,
        )
    root = artifact_data_root(source_root)
    try:
        if getattr(resolved_source, "document_source_selector", None) is not None:
            from apps.live_control_server.services.source_artifact_registry import load_registered_source_artifact_bytes
            stored, raw = load_registered_source_artifact_bytes(root, artifact_id)
            if stored != artifact:
                raise ValueError("Registered document source changed")
        else:
            from apps.live_control_server.services.source_artifact_registry import load_source_input_bytes
            raw = load_source_input_bytes(artifact)
        text = raw.decode("utf-8")
    except (OSError, ValueError) as exc:
        raise _source_span_error("The admitted source body is unreadable. Prepare again.", drift=True) from exc
    if hashlib.sha256(raw).hexdigest() != digest:
        raise _source_span_error("The admitted source body changed. Prepare again.", drift=True)

    index_digest: str | None = None
    if domain == "worldbuilding":
        passages, index_digest = _worldbuilding_run_passages(
            resolved_source, root=root, artifact_id=artifact_id, digest=digest, text=text,
        )
    elif domain == "session_recap":
        passages = [
            (f"{artifact_id}:paragraph:{ordinal}", paragraph)
            for ordinal, paragraph in enumerate(split_recap_body_paragraphs(text), start=1)
        ]
    else:
        raise _source_span_error("This source domain has no supported exact passage reader.")

    verified: dict[str, VerifiedGraphReviewSpan] = {}
    for assertion in assertions:
        span_id, passage = _selected_passage(assertion.source_anchor, passages)
        if domain == "worldbuilding":
            anchor = assertion.source_anchor
            selected = normalize_selected_text(anchor.selected_text)
            normalized = normalize_selected_text(passage)
            first = normalized.find(selected)
            if (not anchor.source_span_ref_id or normalized.find(selected, first + 1) != -1):
                raise _source_span_error(
                    "Select one unique occurrence in an exact frozen source span, then prepare again."
                )
            try:
                read = read_admitted_worldbuilding_span(
                    root=source_root,
                    source_artifact_id=artifact_id,
                    source_span_ref_id=span_id,
                    graph_content_sha256=digest,
                    max_chars=max(len(text) + 1, 1024),
                    anchor_id=f"prepare:{assertion.assertion_id}",
                    graph_artifact=artifact,
                )
            except WorldGraphRetrievalError as exc:
                raise _source_span_error("The registered source passage cannot be opened. Prepare again.", drift=True) from exc
            if read.outcome != "enough" or read.content != passage:
                raise _source_span_error("The registered source passage changed. Prepare again.", drift=True)
        else:
            extracted = extract_span_from_revision_bound_text(
                text=text, span_id=span_id, digest=digest
            )
            if extracted is None or extracted[0] != passage:
                raise _source_span_error("The recap passage changed. Prepare again.", drift=True)
        verified[assertion.assertion_id] = VerifiedGraphReviewSpan(
            assertion_id=assertion.assertion_id,
            evidence_ref_id=graph_review_source_evidence_ref_id(artifact_id, assertion.assertion_id),
            source_artifact_id=artifact_id,
            source_revision_id=revision_id,
            source_domain=domain,
            source_span_ref_id=span_id,
            source_content_sha256=digest,
            span_content_sha256=hashlib.sha256(passage.encode("utf-8")).hexdigest(),
            span_index_sha256=index_digest,
            visibility_state=visibility,
        )
    return verified


def resolve_graph_review_source(
    request: GraphObjectAuthoringPrepareRequest | GraphObjectAuthoringCommitRequest,
    *,
    authored_world: str,
    resolved_source: Any | None = None,
    source_root: Path | None = None,
):
    run_id = (request.source_run_id or "").strip()
    recap_artifact_id = (request.recap_artifact_id or "").strip()
    selector = request.document_source
    count = bool(run_id) + bool(recap_artifact_id) + (selector is not None)
    if count != 1:
        raise GraphObjectAuthoringError(
            "Choose exactly one authoritative source selector: sourceRunId, recapArtifactId or documentSource.",
            code="source_selector_conflict" if count > 1 else "source_unresolved", status_code=422,
        )
    if selector is not None:
        from apps.live_control_server.config import repo_root
        from apps.live_control_server.services.graph_document_source import resolve_graph_document_source
        from apps.live_control_server.services.source_artifact_registry import SourceArtifactRegistryError
        from apps.live_control_server.services.workspace_document_registry import WorkspaceDocumentRegistryError
        if request.world_id != authored_world or request.campaign_id != authored_world or request.session_id:
            raise GraphObjectAuthoringError("Document source requires its explicit managed World and no session.",
                                            code="world_binding_required", status_code=409)
        try:
            return resolve_graph_document_source((source_root or repo_root()).resolve(), selector,
                world_id=authored_world, campaign_id=request.campaign_id)
        except (SourceArtifactRegistryError, WorkspaceDocumentRegistryError, OSError) as exc:
            raise GraphObjectAuthoringError("The exact document source is unavailable or changed.",
                code="source_inadmissible", status_code=getattr(exc, "status_code", 409)) from exc

    if resolved_source is not None:
        run_campaign = (getattr(resolved_source, "campaign_id", "") or "").strip()
        if run_campaign and run_campaign != request.campaign_id:
            raise GraphObjectAuthoringError(
                "resolved source belongs to a different campaign",
                code="source_inadmissible",
            )
        run_world = (getattr(resolved_source, "world_id", "") or "").strip()
        if run_world and run_world != authored_world:
            raise GraphObjectAuthoringError(
                "resolved source belongs to a different world",
                code="source_inadmissible",
            )
        return resolved_source
    if recap_artifact_id:
        from apps.live_control_server.config import repo_root
        from apps.live_control_server.services.recap_artifacts import (
            RecapArtifactRegistryError,
            resolve_recap_artifact_record,
        )
        from apps.live_control_server.services.source_artifact_registry import (
            SourceArtifactRegistryError,
            create_recap_source_artifact,
        )

        root = (source_root or repo_root()).resolve()
        try:
            record = resolve_recap_artifact_record(root, artifact_id=recap_artifact_id)
        except RecapArtifactRegistryError as exc:
            raise GraphObjectAuthoringError(
                str(exc),
                code="source_artifact_not_found",
                status_code=exc.status_code,
            ) from exc
        if record.campaign_id != request.campaign_id:
            raise GraphObjectAuthoringError(
                "recapArtifactId belongs to a different campaign",
                code="source_inadmissible",
            )
        if (request.session_id or "").strip() != record.session_id:
            raise GraphObjectAuthoringError(
                "recapArtifactId belongs to a different session",
                code="source_inadmissible",
            )
        if not record.source_sha256:
            raise GraphObjectAuthoringError(
                "recapArtifactId has no registered source digest",
                code="source_unresolved",
            )
        verified_native_world_id = (request.world_id or "").strip()
        if not verified_native_world_id or verified_native_world_id != request.world_id:
            raise GraphObjectAuthoringError(
                "recap source registration requires an explicit verified World",
                code="world_binding_required",
                status_code=422,
            )

        recap_path = Path(record.source_recap_path)
        if recap_path.is_absolute() or ".." in recap_path.parts:
            raise GraphObjectAuthoringError(
                "recapArtifactId resolved to an unsafe server-owned recap path",
                code="source_inadmissible",
            )
        resolved_path = (root / recap_path).resolve()
        if not resolved_path.is_relative_to(root) or not resolved_path.is_file():
            raise GraphObjectAuthoringError(
                "recapArtifactId resolved to a missing server-owned recap source",
                code="source_artifact_not_found",
                status_code=422,
            )
        try:
            artifact = create_recap_source_artifact(
                root,
                world_id=verified_native_world_id,
                campaign_id=record.campaign_id,
                session_id=record.session_id,
                recap_path=resolved_path,
                expected_content_sha256=record.source_sha256,
            )
        except SourceArtifactRegistryError as exc:
            code = "source_artifact_not_found" if exc.status_code == 404 else "source_inadmissible"
            raise GraphObjectAuthoringError(
                str(exc), code=code, status_code=exc.status_code
            ) from exc
        return SimpleNamespace(
            source_artifact_id=artifact.source_artifact_id,
            source_revision_id=f"sha256:{artifact.content_sha256}",
            campaign_id=record.campaign_id,
            session_id=record.session_id,
            world_id=verified_native_world_id,
            sealed_source_uri=artifact.uri,
            source_artifact=artifact,
        )

    from apps.live_control_server.services.promotable_ingest_run import (
        PromotableIngestRunError,
        resolve_promotable_ingest_run,
    )

    try:
        resolved = resolve_promotable_ingest_run(run_id)
    except PromotableIngestRunError as exc:
        code = "source_artifact_not_found" if exc.code in {"run_not_found", "not_found"} else "source_unresolved"
        raise GraphObjectAuthoringError(str(exc), code=code, status_code=exc.status_code) from exc
    run_campaign = (resolved.campaign_id or "").strip()
    if run_campaign != request.campaign_id:
        raise GraphObjectAuthoringError(
            "sourceRunId belongs to a different campaign",
            code="source_inadmissible",
        )
    run_world = (resolved.world_id or "").strip()
    if run_world and run_world != authored_world:
        raise GraphObjectAuthoringError(
            "sourceRunId belongs to a different world",
            code="source_inadmissible",
        )
    return resolved


def _buddy_source_artifact(resolved: Any):
    attached = getattr(resolved, "source_artifact", None)
    if attached is not None:
        return attached
    from apps.live_control_server.config import repo_root
    from apps.live_control_server.services.source_artifact_registry import (
        SourceArtifactRegistryError,
        get_source_artifact,
    )

    try:
        return get_source_artifact(str(resolved.source_artifact_id))
    except SourceArtifactRegistryError as exc:
        raise GraphObjectAuthoringError(
            str(exc),
            code="source_artifact_not_found",
            status_code=getattr(exc, "status_code", 404),
        ) from exc


def _scope_check_buddy_artifact(
    artifact: Any,
    *,
    authored_world: str,
    authored_campaign: str,
) -> None:
    art_campaign = (getattr(artifact, "campaign_id", "") or "").strip()
    if art_campaign and art_campaign != authored_campaign:
        raise GraphObjectAuthoringError(
            "source artifact belongs to a different campaign",
            code="source_inadmissible",
        )
    art_world = (getattr(artifact, "world_id", "") or "").strip()
    if art_world and art_world != authored_world:
        raise GraphObjectAuthoringError(
            "source artifact belongs to a different world",
            code="source_inadmissible",
        )


def _raise_source_admission(exc: Exception) -> None:
    from apps.live_control_server.ports.world_graph_source_admission import (
        WorldGraphSourceAdmissionError,
    )

    if not isinstance(exc, WorldGraphSourceAdmissionError):
        raise GraphObjectAuthoringError(
            str(exc),
            code="authority_unavailable",
            status_code=503,
        ) from exc
    mapped = {
        "source_not_admitted": "source_artifact_not_found",
        "source_identity_conflict": "source_identity_conflict",
        "source_identity_missing": "source_unresolved",
        "authority_unavailable": "authority_unavailable",
        "inexpressible": "source_inadmissible",
    }.get(exc.code, "source_inadmissible")
    status = 503 if mapped == "authority_unavailable" else 409
    if mapped in {"source_artifact_not_found", "source_unresolved"}:
        status = 422
    raise GraphObjectAuthoringError(str(exc), code=mapped, status_code=status) from exc


def prove_or_admit_graph_review_source(
    *,
    world_id: str,
    campaign_id: str,
    resolved_source: Any,
    expected_head_revision_id: str,
    source_admission: Any | None = None,
    publication_context: Any | None = None,
) -> tuple[str, str]:
    from apps.live_control_server.ports.world_graph_source_admission import (
        WorldGraphSourceAdmissionError,
        WorldGraphSourceAdmissionRequest,
    )
    from apps.live_control_server.ports.world_graph_source_admission_access import (
        get_world_graph_source_admission_authority,
    )

    artifact = _buddy_source_artifact(resolved_source)
    _scope_check_buddy_artifact(
        artifact,
        authored_world=(publication_context.binding["managed_world_id"]
                        if publication_context and publication_context.binding else world_id),
        authored_campaign=campaign_id,
    )
    from apps.live_control_server.services.source_artifact_registry import (
        load_source_input_bytes, SourceArtifactRegistryError,
    )
    try:
        source_body = load_source_input_bytes(artifact)
    except SourceArtifactRegistryError as exc:
        raise GraphObjectAuthoringError(str(exc), code="source_inadmissible",
                                        status_code=exc.status_code) from exc
    admission = source_admission or get_world_graph_source_admission_authority()
    request = WorldGraphSourceAdmissionRequest(
        world_id=world_id,
        campaign_id=(publication_context.campaign_scope if publication_context else campaign_id),
        source_artifact=(publication_context.transport_artifact(artifact) if publication_context else artifact),
        source_revision_token=str(getattr(resolved_source, "source_revision_id")),
        source_body=source_body,
        expected_head_revision_id=expected_head_revision_id,
        source_uri=getattr(resolved_source, "sealed_source_uri", None)
        or getattr(artifact, "uri", None),
    )
    try:
        admitted = admission.prove_or_admit(request)
    except WorldGraphSourceAdmissionError as exc:
        _raise_source_admission(exc)
        raise
    return admitted.source_artifact_id, admitted.source_revision_id


def prove_graph_review_source(
    *,
    world_id: str,
    source_artifact_id: str,
    source_revision_id: str,
    source_revision_token: str,
    source_admission: Any | None = None,
) -> tuple[str, str]:
    from apps.live_control_server.ports.world_graph_source_admission import (
        WorldGraphSourceAdmissionError,
    )
    from apps.live_control_server.ports.world_graph_source_admission_access import (
        get_world_graph_source_admission_authority,
    )

    admission = source_admission or get_world_graph_source_admission_authority()
    try:
        admitted = admission.prove(
            world_id=world_id,
            source_artifact_id=source_artifact_id,
            source_revision_id=source_revision_id,
            source_revision_token=source_revision_token,
        )
    except WorldGraphSourceAdmissionError as exc:
        _raise_source_admission(exc)
        raise
    return admitted.source_artifact_id, admitted.source_revision_id


@dataclass(frozen=True)
class GraphReviewPublicationContext:
    world_id: str
    campaign_scope: str | None
    binding: dict | None = None

    def transport_artifact(self, artifact):
        if self.binding is None:
            return artifact
        data = artifact.model_dump() if hasattr(artifact, 'model_dump') else vars(artifact).copy()
        data.update(world_id=self.world_id, campaign_id=self.campaign_scope)
        return SimpleNamespace(**data)


def resolve_publication_context(request, resolved, *, source_root):
    from apps.live_control_server.services.managed_world_graph_projection import (
        resolve_managed_world_binding, WorldGraphProjectionServiceError,
    )
    from apps.live_control_server.services.workspace_document_registry import (
        get_workspace_document, WorkspaceDocumentRegistryError,
    )

    artifact = _buddy_source_artifact(resolved)
    managed = authored_world_id(request)
    if getattr(artifact, 'source_domain', None) != 'worldbuilding':
        return GraphReviewPublicationContext(managed, request.campaign_id)
    document_id = getattr(artifact, 'workspace_document_id', None)
    document_revision = getattr(artifact, 'workspace_document_revision', None)
    digest = getattr(artifact, 'content_sha256', None)
    if (request.world_id != managed or request.campaign_id != managed
            or getattr(artifact, 'world_id', None) != managed
            or getattr(artifact, 'campaign_id', None) not in (None, '', managed)
            or not document_id or not document_revision
            or getattr(resolved, 'source_domain', None) != 'worldbuilding'
            or getattr(resolved, 'session_id', None)
            or getattr(resolved, 'source_revision_id', None) != f'sha256:{digest}'):
        raise GraphObjectAuthoringError('An exact registered managed-World Build source is required.',
                                        code='world_binding_required', status_code=409)
    try:
        document = get_workspace_document(source_root, document_id)
        binding = resolve_managed_world_binding(managed)
    except (WorkspaceDocumentRegistryError, WorldGraphProjectionServiceError) as exc:
        unavailable = exc.status_code >= 500
        raise GraphObjectAuthoringError('Registered World/source binding is unavailable.',
            code='authority_unavailable' if unavailable else 'world_binding_required',
            status_code=503 if unavailable else 409) from exc
    if (document.kind != 'worldbuilding_source' or document.status != 'active'
            or document.world_id != managed or binding.managed_world_id != managed):
        raise GraphObjectAuthoringError('Registered source ownership changed.',
                                        code='world_binding_changed', status_code=409)
    return GraphReviewPublicationContext(binding.native_world_id, None, {
        'managed_world_id': managed, 'native_world_id': binding.native_world_id,
        'binding_version': binding.binding_version, 'document_id': document_id,
        'document_revision': document_revision, 'source_artifact_id': artifact.source_artifact_id,
        'source_sha256': digest,
    })
