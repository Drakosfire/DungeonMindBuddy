"""Read-only inventory of authorized Core references. Never opens or searches prose."""

from . import native_corpus_source as corpus


def _geometry(bounds):
    """Count unique bytes in the union, even for overlapping and nested windows."""
    end = covered = 0
    for start, stop in sorted(bounds):
        covered += max(0, stop - max(start, end))
        end = max(end, stop)
    return covered


def _source(access, item):
    artifact, revision = item.source_artifact, item.source_revision
    pair = artifact.source_artifact_id, revision.source_revision_id
    keys = []
    refs = []
    unresolved = 0
    for ref in item.evidence_ref_ids:
        evidence = access.parsed.get_evidence(ref)
        if evidence is None or evidence.source_span_ref_id is None:
            unresolved += 1
            continue
        if (evidence.source_artifact_id, evidence.source_revision_id) != pair:
            raise ValueError("Catalog reference belongs to another source")
        keys.append((*pair, evidence.source_span_ref_id))
        refs.append(ref)

    size = None
    spans = []
    whole = oversized = 0
    declarations = []
    substantive_start = None
    records = access.source_view.get_native_span_metadata(tuple(keys)) if keys else ()
    for key, ref, record in zip(keys, refs, records, strict=True):
        if record is None:
            unresolved += 1
            continue
        proof = record.proof
        if (record.artifact.source_artifact_id != pair[0]
                or record.revision.source_revision_id != pair[1]
                or record.revision.content_sha256 != revision.content_sha256
                or proof.evidence_ref_id != ref or proof.span_id != key[2]
                or proof.source_revision_id != pair[1]
                or size is not None and size != record.body_size
                or not 0 <= proof.start_byte < proof.end_byte <= record.body_size):
            raise ValueError("Inconsistent Core source span proof")
        size = record.body_size
        width = proof.end_byte - proof.start_byte
        if width == size:
            whole += 1
            for tag in corpus._recap_annotations(access, ref):
                if tag.get("context_type") == "recap_passage_coverage":
                    declarations.append(tag.get("complete") is True)
                if tag.get("context_type") == corpus.SUBSTANTIVE_EXTENT:
                    start = tag.get("substantive_start_byte")
                    if (type(start) is not int or not 0 <= start <= size or tag.get("body_bytes") != size
                            or tag.get("body_sha256") != revision.content_sha256
                            or substantive_start is not None and substantive_start != start):
                        raise ValueError("Invalid substantive extent")
                    substantive_start = start
        elif width > corpus.MAX_NATIVE_TEXT_PASSAGE_BYTES:
            oversized += 1
        else:
            spans.append((proof.start_byte, proof.end_byte))

    start = substantive_start or 0
    covered = _geometry((max(a, start), b) for a, b in spans if b > start)
    return dict(
        excluded_prefix_bytes=start,
        uncovered_bytes=None if size is None else size - start - covered,
        artifact_id=pair[0], revision_id=pair[1], sha256=revision.content_sha256,
        classification=artifact.source_classification, authority=artifact.authority,
        origin=item.origin.model_dump(mode="json") if item.origin else None,
        body_bytes=size, whole_refs=whole, oversized_refs=oversized, unresolved_refs=unresolved,
        passage_refs=len(spans), covered_bytes=_geometry(spans),
        declared_complete=all(declarations) if declarations else None,
    )


def inventory(access):
    """Use Core's visibility filter first. Counts describe geometry, never query success."""
    catalog = corpus.list_admitted_native_text_sources(access)
    if (catalog.space_id, catalog.revision_id, catalog.source_authority_epoch) != (
        access.space_id, access.revision_id, access.source_view.epoch
    ):
        raise ValueError("Source inventory differs from the authorized snapshot")
    return dict(
        space_id=catalog.space_id, revision_id=catalog.revision_id,
        epoch=catalog.source_authority_epoch, catalog_complete=catalog.complete,
        sources=[_source(access, item) for item in catalog.sources],
    )
