"""Convert a checked reader witness into exact native source intervals."""

from hashlib import sha256

from dungeonmind.contracts.vnext.native_source import NativeTextEvidenceSpanRequestV1

from apps.live_control_server.models.extract_promote import ExactRunReviewAssertion
from apps.live_control_server.services.extract_promote import project_candidate_record_evidence
from graph_memory.anchor_quotes import find_anchor_quote_matches
from graph_memory.candidate_graph_preview import CandidateEdge, CandidateNode, CandidateSourceObservation


def project_automatic_candidate_support(data, record: CandidateNode | CandidateEdge | CandidateSourceObservation):
    """Use the same saved-span verifier as native reviewed publication for one record."""
    if isinstance(record, CandidateEdge):
        identifier, kind, label = record.edge_id, "relationship", record.label
    elif isinstance(record, CandidateSourceObservation):
        identifier, kind, label = record.observation_id, "source_observation", record.title
    else:
        identifier, kind, label = record.node_id, "object", record.label
    assertion = project_candidate_record_evidence(
        assertion_id=identifier, kind=kind, label=label, summary="", evidence_refs=record.evidence_refs,
        source_prose=data.source_bytes.decode("utf-8"), source_artifact_id=data.source_artifact.source_artifact_id,
        span_index=data.span_index,
    )
    return exact_candidate_support(data.source_bytes, assertion)


def exact_candidate_support(
    source_bytes: bytes,
    assertion: ExactRunReviewAssertion,
) -> tuple[NativeTextEvidenceSpanRequestV1, ...]:
    """Locate each quote inside its verified block and hash the original bytes."""
    lines = source_bytes.decode("utf-8").splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line.encode("utf-8")))

    intervals = set()
    for witness in assertion.evidence:
        first, last = witness.start_line, witness.end_line
        if first is None or last is None or not 1 <= first <= last <= len(lines):
            raise ValueError("Candidate support is outside the saved source")
        if witness.invalid_anchor_quotes or not witness.anchor_quotes:
            raise ValueError("Candidate support requires verified anchor quotes")
        block_start = offsets[first - 1]
        block = source_bytes[block_start:offsets[last]].decode("utf-8")
        for quote in witness.anchor_quotes:
            matches = find_anchor_quote_matches(block, [quote])
            if len(matches) != 1:
                raise ValueError("Candidate support does not identify one passage in its saved source block")
            match = matches[0]
            start = block_start + len(block[:match.char_start].encode("utf-8"))
            end = block_start + len(block[:match.char_end].encode("utf-8"))
            intervals.add((start, end))

    if not intervals:
        raise ValueError("Candidate support is missing")
    return tuple(
        NativeTextEvidenceSpanRequestV1(
            client_ref=f"support:{start}:{end}", evidence_role="support",
            start_byte=start, end_byte=end, expected_slice_sha256=sha256(source_bytes[start:end]).hexdigest(),
        )
        for start, end in sorted(intervals)
    )
