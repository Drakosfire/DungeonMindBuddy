"""Read-only inventory of authorized Core references. Never opens or searches prose."""

from itertools import batched

from . import native_corpus_source as corpus


_SOURCES_PER_BATCH = 32


def _geometry(bounds):
    """Count unique bytes in the union, even for overlapping and nested windows."""
    end = covered = 0
    for start, stop in sorted(bounds):
        covered += max(0, stop - max(start, end))
        end = max(end, stop)
    return covered


def _source_refs(access, item):
    pair = item.source_artifact.source_artifact_id, item.source_revision.source_revision_id
    refs = []
    for ref in item.evidence_ref_ids:
        evidence = access.parsed.get_evidence(ref)
        if evidence is None or evidence.source_span_ref_id is None:
            refs.append((ref, None))
            continue
        if (evidence.source_artifact_id, evidence.source_revision_id) != pair:
            raise ValueError("Catalog reference belongs to another source")
        refs.append((ref, (*pair, evidence.source_span_ref_id)))
    return refs


def _source(access, item, refs, records, *, passage_ids=None):
    artifact, revision = item.source_artifact, item.source_revision
    pair = artifact.source_artifact_id, revision.source_revision_id
    unresolved = 0
    size = None
    spans = []
    whole = oversized = 0
    declarations = []
    substantive_start = None
    for ref, key in refs:
        record = records.get(key)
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
            if passage_ids is not None and width <= corpus.recap_coverage_limit(size):
                passage_ids.setdefault((proof.start_byte, proof.end_byte), ref)

    start = substantive_start or 0
    covered = _geometry((max(a, start), b) for a, b in spans if b > start)
    return dict(
        excluded_prefix_bytes=start,
        uncovered_bytes=None if size is None else size - start - covered,
        **_identity(item),
        body_bytes=size, whole_refs=whole, oversized_refs=oversized, unresolved_refs=unresolved,
        passage_refs=len(spans), covered_bytes=_geometry(spans),
        declared_complete=all(declarations) if declarations else None,
    )


def _identity(item):
    artifact, revision = item.source_artifact, item.source_revision
    return dict(
        artifact_id=artifact.source_artifact_id, revision_id=revision.source_revision_id, sha256=revision.content_sha256,
        classification=artifact.source_classification, authority=artifact.authority,
        origin=item.origin.model_dump(mode="json") if item.origin else None,
    )


def _catalog(access, *, pairs=None):
    """Use Core's visibility filter first. Counts describe geometry, never query success."""
    if pairs is None:
        catalog = corpus.list_admitted_native_text_sources(access)
    else:
        # Narrow the query, never the proof for a selected revision. Derive
        # every reference from the pinned membership, not a caller's subset.
        refs = tuple(
            ref for ref, evidence in access.parsed.evidence_by_id.items()
            if (evidence.source_artifact_id, evidence.source_revision_id) in pairs
        )
        catalog = corpus.list_admitted_native_text_sources(access, evidence_ref_ids=refs)
    if (catalog.space_id, catalog.revision_id, catalog.source_authority_epoch) != (
        access.space_id, access.revision_id, access.source_view.epoch
    ):
        raise ValueError("Source inventory differs from the authorized snapshot")
    return catalog


def membership(access):
    """Use the same admitted snapshot without opening spans or computing geometry."""
    catalog = _catalog(access)
    return dict(catalog_complete=catalog.complete, sources=[_identity(item) for item in catalog.sources])


def _batches(access, sources):
    for batch in batched(sources, _SOURCES_PER_BATCH):
        refs_by_source = [_source_refs(access, item) for item in batch]
        keys = tuple(dict.fromkeys(
            key for refs in refs_by_source for _, key in refs if key is not None
        ))
        records = {}
        if keys:
            # Buddy's projection evaluates each exact origin independently.
            metadata = access.source_view.get_native_span_metadata(keys)
            records = dict(zip(keys, metadata, strict=True))
        for item, refs in zip(batch, refs_by_source, strict=True):
            yield item, refs, records


def inventory(access):
    catalog = _catalog(access)
    sources = [_source(access, item, refs, records)
               for item, refs, records in _batches(access, catalog.sources)]
    return dict(
        space_id=catalog.space_id, revision_id=catalog.revision_id,
        epoch=catalog.source_authority_epoch, catalog_complete=catalog.complete,
        sources=sources,
    )


def admitted_supports(access, sources):
    """Only verified proper intervals. Partial support never implies full coverage."""
    from .native_world_source_admission import ORIGIN_NAMESPACE
    if not callable(getattr(access.source_view, "get_native_span_metadata", None)):
        return {}
    result = {}
    for item, refs, records in _batches(access, sources):
        if (item.source_artifact.source_classification != "dungeonbuddy.source:worldbuilding"
                or item.origin and item.origin.namespace == ORIGIN_NAMESPACE):
            raise ValueError("Ordinary support cannot substitute for a registered Page or recap")
        ranges = {}
        metadata = _source(access, item, refs, records, passage_ids=ranges)
        if not ranges:
            continue
        size = metadata["body_bytes"]
        complete = not metadata["unresolved_refs"] and _geometry(ranges) == size
        key = metadata["artifact_id"], metadata["revision_id"]
        result[key] = (item, tuple(ranges[extent] for extent in sorted(ranges)), size, complete)
    return result


def current_page_passages(prepared, *, selected_source=None, offered_pairs=None):
    """Return only proper Core ranges for current ordinary Build revisions.

    Missing or stale origins have no eligible ranges. A coverage gap must
    never turn into permission to open the complete document.
    """
    access = prepared.access
    pairs = offered_pairs
    if selected_source is not None:
        if pairs is not None:
            raise ValueError("Page selection and offer scopes are mutually exclusive")
        pairs = {(selected_source.source_artifact.source_artifact_id,
                  selected_source.source_revision.source_revision_id)}
    catalog = _catalog(access, pairs=pairs)
    # Offer eligibility never establishes complete coverage of the World.
    return _page_passages_from_catalog(
        prepared, catalog.sources, selected_source=selected_source,
        complete=pairs is None and catalog.complete,
    )


def _page_passages_from_catalog(prepared, sources, *, selected_source=None, complete=False):
    """Verify passages for metadata qualified in the caller's Core source scope."""
    authority = prepared.authority
    access = prepared.access
    selected, complete = current_page_sources(prepared, sources, complete=complete)
    if selected_source is not None:
        selected = tuple(item for item in selected if item == selected_source)
        complete = len(selected) == 1
        if not complete:
            selected = ()
    result = {}
    for item, refs, records in _batches(access, selected):
        ranges = {}
        metadata = _source(access, item, refs, records, passage_ids=ranges)
        size = metadata["body_bytes"]
        if not ranges or metadata["unresolved_refs"] or _geometry(ranges) != size:
            complete = False
            continue
        key = metadata["artifact_id"], metadata["revision_id"]
        result[key] = (item, tuple(ranges[extent] for extent in sorted(ranges)), size)
    if prepared.resolve_identity(authority.managed_world_id) != prepared.binding:
        raise ValueError("Page search binding changed")
    corpus.check_record_source_release(prepared)
    return result, complete


def current_page_sources(prepared, items, *, complete=False):
    """Intersect a fresh selection or the entire Core inventory with committed revisions."""
    from application_state.ingest.document_coverage import saved_coordinates
    from ...services.document_coverage import current_page_refs
    from .native_world_source_admission import ORIGIN_NAMESPACE

    authority = prepared.authority
    admitted = [item for item in items if item.origin and item.origin.namespace == ORIGIN_NAMESPACE]
    if not admitted and not complete:
        return (), False
    pages, _ = saved_coordinates(authority.managed_world_id, authority.native_world_id, catalog=True)
    ordinary = [page for page in pages if page["session"] is None and page["document_class"] != "recap"]
    metadata_catalog = dict(catalog_complete=complete, sources=[_identity(item) for item in admitted])
    indices = current_page_refs(ordinary, (), metadata_catalog, require_complete=False)
    complete = complete and len(indices) == len(ordinary)
    return tuple(admitted[index] for group in indices.values() for index in group), complete


def pinned_page_source(prepared, basis):
    """Bind a Build fact request to one current, authorized Core producer."""
    from application_state.agent_conversation.types import BuildSourceContextBasisV1, WorldQuestionIntentV1
    from application_state.ingest.document_coverage import saved_coordinates
    from ...services.document_coverage import current_page_refs
    from .build_recap_origin import verified_links

    authority = prepared.authority
    if type(basis) not in (BuildSourceContextBasisV1, WorldQuestionIntentV1) or basis.world_id != authority.managed_world_id:
        raise ValueError("Saved Page scope differs from the authorized World")
    if not prepared.record_catalog:
        return None
    pages, links = saved_coordinates(basis.world_id, authority.native_world_id, catalog=True)
    if type(basis) is WorldQuestionIntentV1:
        if basis.surface_id != "build" or basis.origin_work is None or basis.origin_work.work.kind != "build":
            raise ValueError("Focused World search requires the original Build Page")
        work = basis.origin_work.work
        # World sends pin revision and digest. Visibility comes from the current
        # registry and the authorized Core catalog, never from the client.
        identity = work.object_id, work.expected_revision, work.expected_content_sha256
        visibility = None
    else:
        identity = basis.document_id, basis.registry_revision, basis.content_sha256
        visibility = basis.visibility
    exact = [page for page in pages if (
        page["document_id"], page["revision"], page["sha256"]
    ) == identity and page["visibility_state"] in ("internal", "player_safe")
        and (visibility is None or visibility == page["visibility_state"])]
    if len(exact) != 1:
        return None
    admitted = prepared.admitted_source_metadata
    refs = current_page_refs(
        exact, verified_links(basis.world_id, authority.native_world_id, links),
        {"sources": [_identity(item) for item in admitted]}, require_complete=False,
    ).get(identity[0], ())
    # Do not combine duplicate publications to increase the readable allowance.
    if not refs:
        return None
    return min((admitted[i] for i in refs), key=lambda item: (
        item.source_artifact.source_artifact_id, item.source_revision.source_revision_id))
