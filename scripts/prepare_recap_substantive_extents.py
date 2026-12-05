"""Backfill exact recap byte extents through the existing Core evidence publisher."""

from __future__ import annotations

import argparse
from datetime import UTC, datetime
from hashlib import sha256
import json
from itertools import chain

from dungeonmind.application.vnext import (
    list_admitted_native_text_sources,
    open_admitted_native_text,
    publish_native_source_evidence_extension,
)
from dungeonmind.contracts.vnext.native_source import (
    MAX_NATIVE_TEXT_BYTES,
    MAX_NATIVE_TEXT_PASSAGE_BATCH_SPANS,
    MAX_NATIVE_TEXT_SPANS,
    NativeSourceEvidenceExtensionV1,
    NativeTextEvidenceSpanRequestV1,
)
from dungeonmind.domain.canonical import canonical_sha256

from apps.live_control_server.integrations.dungeonmind import native_registry_source as native
from apps.live_control_server.integrations.dungeonmind.native_corpus_source import (
    _recap_annotations,
    _recap_passage_planning,
    is_recap_artifact,
    is_registered_recap,
)
from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import (
    ADJACENT_RECAP_PASSAGE,
    SECTION_TAIL_RECAP_PASSAGE,
    SUBSTANTIVE_EXTENT,
    _recap_adjacent_spans,
    _recap_passage_spans,
    recap_coverage_limit,
    recap_extent_annotation,
    recap_publication_sections,
)


def inspect_recaps(access):
    catalog = list_admitted_native_text_sources(access)
    if not catalog.complete:
        raise ValueError("Current native source catalogue is incomplete")
    for source in catalog.sources:
        if not is_recap_artifact(source.source_artifact):
            continue
        if not is_registered_recap(source):
            raise ValueError("Recap source lacks its exact registered origin")
        digest = source.source_revision.content_sha256
        extent = None
        for ref in source.evidence_ref_ids:
            for annotation in _recap_annotations(access, ref):
                if annotation.get("context_type") != SUBSTANTIVE_EXTENT:
                    continue
                body_bytes = annotation.get("body_bytes")
                start = annotation.get("substantive_start_byte")
                if (annotation.get("body_sha256") != digest or type(body_bytes) is not int
                        or type(start) is not int or not 0 <= start <= body_bytes <= MAX_NATIVE_TEXT_BYTES
                        or body_bytes == 0):
                    raise ValueError("Published recap extent differs from the exact source")
                if extent is not None and extent != (body_bytes, start):
                    raise ValueError("Conflicting extent proofs for the same recap revision")
                extent = body_bytes, start
        yield source, extent


def _bounded_replacements(body, candidates, registered, searchable, limit, slots):
    oversized = tuple((start, end) for start, end in searchable if end - start > limit)
    replacements = []
    unresolved = 0
    for span in candidates:
        start, end = span.start_byte, span.end_byte
        planning = "planned" if span.domain_metadata[0].payload["planned"] else "outside_planning_section"
        section_tail = span.domain_metadata[0].payload["context_type"] == SECTION_TAIL_RECAP_PASSAGE
        if (start, end) in searchable:
            unresolved += int(searchable[start, end] != planning)
            continue
        if (start, end) in registered:
            if section_tail:
                continue
            # Core cannot register the same interval twice. Keep the old proof
            # and publish a distinct extent containing the same prose.
            content = body[start:end].rstrip(b"\r\n")
            end = start + len(content)
            if searchable.get((start, end)) == planning:
                continue
            if (start, end) in registered:
                unresolved += 1
                continue
            span = span.model_copy(update={
                "client_ref": f"recap-passage-v1:{start}:{end}",
                "end_byte": end,
                "expected_slice_sha256": sha256(content).hexdigest(),
            })
        elif not any(low <= start < end <= high for low, high in oversized):
            # A prior bounded publisher may already prove both contiguous children.
            if not section_tail or not any(
                low == start and start < mid < end and child_planning == planning
                and searchable.get((mid, end)) == planning
                for (low, mid), child_planning in searchable.items()
            ):
                continue
        if len(replacements) < slots:
            replacements.append(span.model_dump(mode="json"))
    return replacements, unresolved


def _plan_source(access, source, recorded_extent, *, published_passages=None, adjacent_passages=False):
    artifact = source.source_artifact.source_artifact_id
    revision = source.source_revision.source_revision_id
    digest = source.source_revision.content_sha256
    evidence = [access.parsed.get_evidence(ref) for ref in source.evidence_ref_ids]
    keys = [(artifact, revision, ref.source_span_ref_id) for ref in evidence]
    records = access.source_view.get_native_span_metadata(keys)
    intervals = set()
    prefix_ends = set()
    anchor = None
    for ref, record in zip(evidence, records, strict=True):
        if (record is None or record.revision.content_sha256 != digest
                or (record.artifact.source_artifact_id, record.revision.source_revision_id) != (artifact, revision)
                or record.proof.evidence_ref_id != ref.evidence_ref_id
                or record.proof.span_id != ref.source_span_ref_id):
            raise ValueError("Cannot bind a registered recap span to its exact source")
        if anchor is None:
            anchor = record
        elif (record.admission_id, record.body_size) != (anchor.admission_id, anchor.body_size):
            raise ValueError("Recap proofs differ on the original admission")
        if record.proof.start_byte == 0:
            prefix_ends.add(record.proof.end_byte)
        intervals.add((record.proof.start_byte, record.proof.end_byte))
    if anchor is None:
        raise ValueError("No current evidence can reopen the recap for publication")
    # The publication owner opens the immutable source even when the current
    # Graph carries only proper passages. Turn retrieval never uses this command.
    opened = open_admitted_native_text(access, anchor.proof.evidence_ref_id)
    if (opened.status != "available" or opened.body_sha256 != digest
            or (opened.source_artifact_id, opened.source_revision_id) != (artifact, revision)):
        raise ValueError("Cannot open the admitted publication source")
    body = opened.body_text.encode()
    if len(body) != anchor.body_size:
        raise ValueError("Admitted publication bytes differ from their proof")
    start, sections = recap_publication_sections(opened.body_text, len(body))
    extent = len(body), start
    identity = {"admission_id": anchor.admission_id, "artifact": artifact, "revision": revision, "digest": digest}
    if recorded_extent is not None:
        if recorded_extent != extent:
            raise ValueError("Published recap extent differs from the authenticated source geometry")
        if published_passages is not None:
            searchable = {
                (record.proof.start_byte, record.proof.end_byte): _recap_passage_planning(access, record.proof)
                for record in records if record.proof.evidence_ref_id in published_passages
            }
            indexed = len(published_passages) + sum(
                any(tag.get("context_type") == ADJACENT_RECAP_PASSAGE
                    for tag in _recap_annotations(access, ref))
                for ref in source.evidence_ref_ids if ref not in published_passages
            )
            slots = min(MAX_NATIVE_TEXT_SPANS, MAX_NATIVE_TEXT_PASSAGE_BATCH_SPANS - indexed)
            if adjacent_passages:
                if slots <= 0:
                    return extent, None, 0
                primary = tuple(_recap_passage_spans(opened.body_text, body, sections, start))
                replacements = []
                for span in _recap_adjacent_spans(body, primary):
                    payload = span.domain_metadata[0].payload
                    parent = (payload["parent_start_byte"], payload["parent_end_byte"])
                    planning = "planned" if payload["planned"] else "outside_planning_section"
                    interval = (span.start_byte, span.end_byte)
                    if searchable.get(parent) != planning or interval in intervals:
                        continue
                    intervals.add(interval)
                    replacements.append(span.model_dump(mode="json"))
                    if len(replacements) == slots:
                        break
                return extent, identity | {"spans": replacements} if replacements else None, 0
            section_tails = []
            primary = _recap_passage_spans(opened.body_text, body, sections, start, section_tails=section_tails)
            replacements, unresolved = _bounded_replacements(
                body, chain(primary, section_tails),
                intervals, searchable, recap_coverage_limit(len(body) - start), slots,
            )
            item = identity | {"spans": replacements} if replacements else None
            return extent, item, unresolved
        return extent, None, 0
    if published_passages is not None:
        raise ValueError("Bounded passage preparation requires verified recap extents first")
    end = 0
    for char in opened.body_text:
        end += len(char.encode())
        if end < len(body) and end not in prefix_ends:
            break
    else:
        raise ValueError("No unused proper UTF-8 prefix can carry the recap extent")
    span = NativeTextEvidenceSpanRequestV1(
        client_ref=SUBSTANTIVE_EXTENT,
        evidence_role="context",
        start_byte=0,
        end_byte=end,
        expected_slice_sha256=sha256(body[:end]).hexdigest(),
        domain_metadata=[recap_extent_annotation(digest, len(body), start)],
    )
    return extent, identity | {"span": span.model_dump(mode="json")}, 0


def _extent_identity(source, extent):
    revision = source.source_revision
    return revision.source_artifact_id, revision.source_revision_id, revision.content_sha256, extent


def prepare(read_repo, managed_world, binding, *, bounded_passages=False, adjacent_passages=False):
    if bounded_passages and adjacent_passages:
        raise ValueError("Passage preparation modes are mutually exclusive")
    space = binding["native_world_id"]
    basis, access = native.access_context(read_repo, space)
    items, expected = [], []
    published_count = 0
    unresolved_count = 0
    for source, recorded_extent in inspect_recaps(access):
        tagged = None
        if bounded_passages or adjacent_passages:
            tagged = {ref for ref in source.evidence_ref_ids
                      if any(tag.get("context_type") in ("recap_passage", SECTION_TAIL_RECAP_PASSAGE)
                             for tag in _recap_annotations(access, ref))}
            published_count += len(tagged)
        extent, item, unresolved = _plan_source(
            access, source, recorded_extent, published_passages=tagged, adjacent_passages=adjacent_passages,
        )
        unresolved_count += unresolved
        expected.append(_extent_identity(source, extent))
        if item is not None:
            items.append(item)
    native.verify_current_source_basis(read_repo, space, basis)
    plan = {"world": managed_world, "binding": binding, "basis": basis,
            "recaps": len(expected), "expected_extents": expected, "items": items}
    if bounded_passages or adjacent_passages:
        plan["published_passages"] = published_count
        plan["unresolved_registered_passages"] = unresolved_count
    return plan


def apply(plan, read_repo, write_repo):
    basis = plan["basis"].copy()
    space = basis["space_id"]
    domain, profile = native.descriptors(read_repo, space, basis["revision_id"])
    for item in plan["items"]:
        if native.binding(plan["world"]) != plan["binding"]:
            raise ValueError("World binding changed during recap extent preparation")
        native.verify_current_source_basis(read_repo, space, basis)
        passages = "spans" in item
        publication = "buddy-bounded-recap-passages-v1" if passages else "buddy-recap-extent-v1"
        result = publish_native_source_evidence_extension(
            repository=write_repo, domain_contract=domain, semantic_profile=profile,
            audience_labels=(native.GM_LABEL, native.PLAYER_LABEL),
            request=NativeSourceEvidenceExtensionV1(
                space_id=space,
                extension_id=f"{publication}:{canonical_sha256(item)}",
                original_admission_id=item["admission_id"],
                source_artifact_id=item["artifact"],
                source_revision_id=item["revision"],
                expected_body_sha256=item["digest"],
                expected_parent_revision_id=basis["revision_id"],
                expected_source_authority_epoch=basis["source_epoch"],
                created_at=datetime.now(UTC),
                spans=item["spans"] if passages else [item["span"]],
            ),
        )
        basis.update(revision_id=result.publication_receipt.published_revision_id,
                     source_epoch=result.source_authority_epoch)
    native.verify_current_source_basis(read_repo, space, basis)
    checked_basis, access = native.access_context(read_repo, space)
    observed = [_extent_identity(source, extent) for source, extent in inspect_recaps(access)]
    if (checked_basis["revision_id"] != basis["revision_id"] or checked_basis["source_epoch"] != basis["source_epoch"]
            or observed != plan["expected_extents"]):
        raise ValueError("Current Graph lacks the verified recap extent coverage from the plan")
    return checked_basis


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--world", required=True)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--bounded-passages", action="store_true",
                        help="prepare bounded replacements for oversized or untagged registered passages")
    modes.add_argument("--adjacent-passages", action="store_true",
                       help="prepare adjacent windows for published primary passages")
    parser.add_argument("--apply", metavar="PLAN_SHA256")
    args = parser.parse_args()
    binding = native.binding(args.world)
    read_repo = native.read_repository()
    plan = prepare(read_repo, args.world, binding, bounded_passages=args.bounded_passages,
                   adjacent_passages=args.adjacent_passages)
    digest = canonical_sha256(plan)
    receipt = {
        "world": args.world,
        "graph_revision": plan["basis"]["revision_id"],
        "source_epoch": plan["basis"]["source_epoch"],
        "plan_sha256": digest,
        "recaps": plan["recaps"],
    }
    if args.adjacent_passages:
        receipt.update(recap_revisions_to_publish=len(plan["items"]),
                       primary_passages=plan["published_passages"],
                       missing_adjacent_passages=sum(len(item["spans"]) for item in plan["items"]))
    elif args.bounded_passages:
        additions = sum(len(item["spans"]) for item in plan["items"])
        receipt.update(recap_revisions_to_publish=len(plan["items"]), missing_passages=additions,
                       published_passages=plan["published_passages"],
                       planned_published_passages=plan["published_passages"] + additions,
                       unresolved_registered_passages=plan["unresolved_registered_passages"])
    else:
        receipt["missing_extents"] = len(plan["items"])
    if args.apply is not None:
        if args.apply != digest:
            raise ValueError("Recap extent plan changed")
        basis = apply(plan, read_repo, native.repository())
        receipt.update(published=len(plan["items"]), result_graph_revision=basis["revision_id"],
                       result_source_epoch=basis["source_epoch"])
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
