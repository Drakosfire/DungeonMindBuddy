"""Stored answer presentation only; exact source reads retain admission ownership."""

from hashlib import sha256

from pydantic import ValidationError
from application_state.errors import ApplicationStateIntegrityError
from .rules_authority_reads import validate_base_composition_summary
from . import types as t
from .native_completion import SurfaceNativeCompletionV1

_NATIVE = {
    "dmb_surface_native_completion_v1": SurfaceNativeCompletionV1,
    **{
        f"dmb_surface_evidence_completion_v{n}": getattr(
            t, f"SurfaceEvidenceCompletionV{n}"
        )
        for n in range(3, 8)
    },
}
_FAMILIES = (
    "native_source_citations",
    "native_body_citations",
    "native_clause_citations",
    "native_assertion_citations",
)
_SEGMENTS = {
    "source_passage_claim",
    "native_assertion_claim",
    "saved_source_claim",
    "proposal",
    "limitation",
    "discussion",
    "draft_reference_claim",
    "related_page_claim",
    "session_summary",
    "session_record_claim",
}


def details_required(reason):
    return {"status": "details_required", "reason": reason}


def project(row):
    """No receipt/execution reconstruction, current page lookup or source IO."""
    if row["status"] != "completed" or not row["assistant_text"]:
        return None
    marker = row["answer_composition_kind"]
    if marker != "base":
        return details_required(
            "mixed_rules" if marker == "rules_mixed_v1" else "invalid_presentation"
        )
    try:
        validate_base_composition_summary(row["rules_summary"])
    except (ApplicationStateIntegrityError, KeyError, TypeError):
        return details_required("invalid_presentation")
    raw = row["completion"]
    codec = _NATIVE.get(raw.get("schema")) if isinstance(raw, dict) else None
    if codec is None:
        return details_required("unsupported_completion")
    try:
        completion = codec.model_validate(raw)
    except (ValidationError, ValueError, TypeError, AttributeError, KeyError):
        return details_required("invalid_presentation")
    return _present(row, completion)


def delivery_preview(turn):
    """Reuse the already validated base Turn. Never load a source or a current page."""
    completion = getattr(turn, "completion", None)
    if (not isinstance(completion, SurfaceNativeCompletionV1)
            or not (any(getattr(completion, name, ()) for name in _FAMILIES)
                    or completion.saved_source_citations
                    or any(s.kind in {"session_summary", "related_page_claim", "session_record_claim"} for s in completion.answer_segments))):
        return None
    context = getattr(turn.graph_context_receipt, "work_context", None)
    preview = _present({
        "surface_id": turn.provenance.surface_id, "world_id": turn.world_id,
        "assistant_text": turn.assistant_text, "citation_source_basis": getattr(context, "source_basis", None),
    }, completion)
    return preview if preview["status"] == "ready" else None


def _present(row, completion):
    try:
        if (
            completion.surface_id != row["surface_id"]
            or "\n".join(s.text for s in completion.answer_segments)
            != row["assistant_text"]
        ):
            return details_required("invalid_presentation")
        if (
            any(s.kind not in _SEGMENTS for s in completion.answer_segments)
            or getattr(completion, "source_citations", ())
            or getattr(completion, "citation_map", None)
        ):
            return details_required("unsupported_sources")
        saved = getattr(completion, "saved_source_citations", ())
        basis = None
        if saved:
            from .types import BuildSourceContextBasisV1

            basis = BuildSourceContextBasisV1.model_validate(
                row["citation_source_basis"]
            )
            if (
                completion.surface_id != "build"
                or basis.world_id != row["world_id"]
                or any(
                    s.kind == "saved_source_claim"
                    and s.content_sha256 != basis.content_sha256
                    for s in completion.answer_segments
                )
            ):
                return details_required("invalid_presentation")
        if completion.surface_id != "plan" and any(s.kind == "session_summary" for s in completion.answer_segments):
            return details_required("unsupported_sources")
        if any(s.kind == "session_record_claim" and s.world_id != row["world_id"]
               for s in completion.answer_segments):
            return details_required("invalid_presentation")
        related = [s for s in completion.answer_segments if s.kind == "related_page_claim"]
        if any(s.page.world_id != row["world_id"] for s in related):
            return details_required("invalid_presentation")
        families = {
            name: [
                c.model_dump(mode="json", by_alias=True)
                for c in getattr(completion, name, ())
            ]
            for name in _FAMILIES
        }
        if any(
            c.get("managed_world_id", row["world_id"]) != row["world_id"]
            for citations in families.values()
            for c in citations
        ):
            return details_required("invalid_presentation")
        return {
            "schema": "dmb_saved_native_citation_preview_v1",
            "status": "ready",
            "surface_id": completion.surface_id,
            "answer_segments": [
                dict(kind=s.kind, text=s.text, world_id=s.world_id, read_id=str(s.read_event_id),
                     title=s.title, source=s.source, ended_at=s.ended_at, record_sha256=s.support.record_sha256,
                     quote_sha256=sha256(s.support.quote.encode()).hexdigest())
                if s.kind == "session_record_claim" else
                s.model_dump(mode="json", by_alias=True) if s.kind in {"session_summary", "related_page_claim"} else {
                    "kind": s.kind,
                    "text": s.text,
                    **(
                        {"content_sha256": s.content_sha256}
                        if s.kind == "saved_source_claim"
                        else {}
                    ),
                }
                for s in completion.answer_segments
            ],
            **families,
            "saved_source_citations": [c.model_dump(mode="json") for c in saved],
            "source_basis": basis.model_dump(mode="json", by_alias=True)
            if basis
            else None,
        }
    except (ValidationError, ValueError, TypeError, AttributeError, KeyError):
        return details_required("invalid_presentation")
