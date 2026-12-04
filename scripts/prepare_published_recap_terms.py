"""Prepare the retained published recap spans before switching Buddy's term reader."""

from __future__ import annotations

import argparse
import json
import re
from unicodedata import unidata_version

from dungeonmind.application.vnext import (
    list_admitted_native_text_sources,
    open_admitted_native_span,
    search_admitted_native_spans,
)
from dungeonmind.contracts.vnext.native_source import (
    MAX_NATIVE_TEXT_PASSAGE_BATCH_SPANS,
    MAX_NATIVE_TEXT_PASSAGE_BYTES,
    NativeTextSpanPin,
)
from dungeonmind.domain.canonical import canonical_sha256

from apps.live_control_server.integrations.dungeonmind import native_registry_source as native
from apps.live_control_server.integrations.dungeonmind.native_corpus_source import (
    _recap_annotations,
    is_registered_recap,
)


def published_pins(access):
    catalog = list_admitted_native_text_sources(access)
    if not catalog.complete:
        raise ValueError("Current native source catalog is incomplete")
    for source in catalog.sources:
        if not is_registered_recap(source):
            continue
        refs = [
            access.parsed.get_evidence(ref) for ref in source.evidence_ref_ids
            if any(annotation.get("context_type") == "recap_passage"
                   for annotation in _recap_annotations(access, ref))
        ]
        if not refs:
            continue
        artifact = source.source_artifact.source_artifact_id
        revision = source.source_revision.source_revision_id
        digest = source.source_revision.content_sha256
        keys = [(artifact, revision, evidence.source_span_ref_id) for evidence in refs]
        if len(keys) > MAX_NATIVE_TEXT_PASSAGE_BATCH_SPANS or len(set(keys)) != len(keys):
            raise ValueError("Published recap exceeds the preparation batch or repeats a span")
        rows = access.source_view.get_native_span_metadata(keys)
        pins = []
        for evidence, record in zip(refs, rows, strict=True):
            if record is None or record.revision.content_sha256 != digest:
                raise ValueError("Published recap proof is unavailable")
            proof = record.proof
            width = proof.end_byte - proof.start_byte
            if (
                proof.evidence_ref_id != evidence.evidence_ref_id
                or proof.end_byte > record.body_size
                or not 0 < width < record.body_size
                or width > MAX_NATIVE_TEXT_PASSAGE_BYTES
            ):
                raise ValueError("Published recap proof differs from the bounded passage")
            pins.append(NativeTextSpanPin(
                evidence_ref_id=proof.evidence_ref_id,
                source_artifact_id=artifact,
                source_revision_id=revision,
                span_id=proof.span_id,
                content_sha256=digest,
                start_byte=proof.start_byte,
                end_byte=proof.end_byte,
                slice_sha256=proof.slice_sha256,
            ))
        yield tuple(pins)


def verify_current(repo, space, basis):
    head = repo.get_head(space)
    if (
        head is None
        or head.head_revision_id != basis["revision_id"]
        or repo.open_native_source_view(space).epoch != basis["source_epoch"]
    ):
        raise ValueError("WorldGraph head or source authority changed during preparation")


def verify_nomination(access, pins):
    # Exercise the exact read and a literal nomination in the same authority and role.
    for pin in pins:
        passage = open_admitted_native_span(access, pin)
        if passage is None:
            raise ValueError("Prepared recap passage did not reopen")
        term = next((word for word in re.findall(r"\w+", passage.text) if len(word) <= 64), None)
        if term is None:
            continue
        result = search_admitted_native_spans(access, (pin.evidence_ref_id,), (term,))
        if not result.complete or tuple(match.pin for match in result.matches) != (pin,):
            raise ValueError("Prepared recap term did not nominate its exact passage")
        return True
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--world", required=True)
    parser.add_argument("--apply", metavar="PLAN_SHA256")
    args = parser.parse_args()
    space = native.binding(args.world)["native_world_id"]
    read_repo = native.read_repository()
    basis, access = native.access_context(read_repo, space)
    batches = tuple(published_pins(access))
    plan = {
        "basis": basis,
        "unicode_version": unidata_version,
        "pins": [[pin.model_dump(mode="json") for pin in pins] for pins in batches],
    }
    digest = canonical_sha256(plan)
    receipt = {
        "space": space,
        "graph_revision": basis["revision_id"],
        "source_epoch": basis["source_epoch"],
        "unicode_version": unidata_version,
        "plan_sha256": digest,
        "sources": len(batches),
        "passages": sum(len(pins) for pins in batches),
    }
    if args.apply is not None:
        if args.apply != digest:
            raise ValueError("Retained recap preparation plan changed")
        repo = native.repository()
        prepared = nominated = 0
        for pins in batches:
            verify_current(read_repo, space, basis)
            prepared += repo.prepare_native_span_terms(space_id=space, pins=pins)
            nominated += verify_nomination(access, pins)
        verify_current(read_repo, space, basis)
        receipt.update(prepared=prepared, sources_with_exact_nomination=nominated)
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
