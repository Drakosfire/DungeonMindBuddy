"""Publish searchable subranges of a committed plain Page without Graph processing."""

from dataclasses import dataclass
from hashlib import sha256
from itertools import batched
from pathlib import Path
from typing import Callable

from dungeonmind.contracts.vnext.native_source import (
    MAX_NATIVE_TEXT_PASSAGE_BYTES, MAX_NATIVE_TEXT_SPANS, NativeTextEvidenceSpanRequestV1,
)
from dungeonmind.infrastructure.postgres.record_head import read_record_head_if_active

from application_state.agent_conversation.native_source_catalog import recap_coverage_limit
from ..integrations.dungeonmind import native_registry_source as native
from ..integrations.dungeonmind import native_world_source_admission as owner
from ..integrations.dungeonmind.document_passages import passage_ranges
from .automatic_record_document import register_intervals


@dataclass(frozen=True)
class PagePassages:
    admission: owner.NativeWorldSourceAdmissionStatus
    evidence: frozenset[str]
    complete: bool


def support_spans(body: bytes):
    limit = min(MAX_NATIVE_TEXT_PASSAGE_BYTES, recap_coverage_limit(len(body)))
    if not limit:
        return
    for start, end in passage_ranges(body, 0, len(body), limit, preserve_words=True):
        yield NativeTextEvidenceSpanRequestV1(
            client_ref=f"page-passage-v1:{start}:{end}", evidence_role="support",
            start_byte=start, end_byte=end,
            expected_slice_sha256=sha256(body[start:end]).hexdigest(),
        )


def publish_page_passages(
    root: Path, document_id: str, *, world_id: str, revision: int, digest: str,
    campaign: str | None, authorize_world: Callable[[str], None],
) -> PagePassages:
    """Reconcile one revision. Never promote its World or replace the original receipt."""
    authorize_world(world_id)
    snapshot, body, _, key, binding = owner._load_exact_snapshot(
        root, document_id, revision, digest, expected_campaign_id=campaign,
    )
    if (snapshot.record.world_id != world_id or snapshot.record.document_class == "recap"
            or snapshot.record.recap_session is not None):
        raise ValueError("Expected an ordinary Page in the authorized World")

    def check_world(selected):
        if selected != world_id:
            raise ValueError("Page changed World")
        authorize_world(selected)
        owner._require_source_binding(root, selected, binding)

    admission = owner.admit_native_world_source(
        root, document_id, expected_revision=revision, expected_body_sha256=digest,
        expected_campaign_id=campaign, authorize_world=check_world,
    )
    space = binding.native_world_id
    if (admission.state != "admitted" or admission.space_id != space
            or admission.admission_id != key or admission.body_sha256 != digest):
        raise ValueError("Page admission differs from saved revision")

    def allowed():
        check_world(world_id)
        return True

    repo = native.repository()

    def refresh():
        head = read_record_head_if_active(
            repo.record_database, space_id=space, expected_revision_id=None,
            authorize=lambda _, selected, rev: selected == space and rev is None and allowed(),
        )
        if head is None:
            raise ValueError("Page evidence requires Core record storage")
        return head

    evidence = set()
    covered = 0
    with owner.saved_source_write_fence(root, snapshot, binding, allowed):
        for batch in batched(support_spans(body), MAX_NATIVE_TEXT_SPANS):
            _, refs = register_intervals(
                repo, admission, batch, refresh(), allowed=allowed, refresh=refresh,
            )
            evidence.update(refs)
            for span in batch:
                if span.start_byte != covered:
                    raise ValueError("Noncontiguous Page evidence")
                covered = span.end_byte
    return PagePassages(admission, frozenset(evidence), covered == len(body) and bool(evidence))
