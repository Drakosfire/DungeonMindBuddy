"""Publish only into a disposable Core clone, then qualify its read-only view."""

from application_state.agent_conversation.native_reads import score_native_body_search
from apps.live_control_server.integrations.dungeonmind import (
    native_corpus_source as corpus,
)
from apps.live_control_server.integrations.dungeonmind.native_world_source_admission import (
    admit_native_world_source,
    workspace_admission_id,
    ORIGIN_NAMESPACE,
)
from evals.buddy_benchmark.cohort_capture import CORE_DSN, require_read_only_core
from . import fixture


def _bind(app, core, record):
    if (app["system_identifier"], app["oid"]) == (
        core["system_identifier"],
        core["oid"],
    ):
        raise ValueError("App and Core must be distinct")
    fixture.verify(app, record)
    return fixture._database(core, CORE_DSN)


def publish(app, core, record, root):
    """Run once during isolated setup. Retain receipts outside the browser."""
    _bind(app, core, record)
    receipts = {}
    for title, pin in record["sources"].items():
        status = admit_native_world_source(
            root,
            pin["document_id"],
            expected_revision=pin["revision"],
            expected_body_sha256=pin["sha256"],
            expected_campaign_id=None,
        )
        if status.state != "admitted" or status.world_id != record["world"]:
            raise ValueError("Source admission failed")
        receipts[title] = status.model_dump(mode="json")
    return receipts


def _check_search(capture):
    if (
        capture.unavailable_source_count
        or capture.published_recaps
        or capture.published_recaps_incomplete
        or len(capture.members) != len(fixture.SOURCES)
    ):
        raise ValueError("Incomplete or unexpected source inventory")
    catalogs, matches = score_native_body_search(
        capture, capture.authority, "brass wheel"
    )
    hits = {
        m.catalog_sha256 for m in matches if {"brass", "wheel"} <= set(m.matched_terms)
    }
    if len(hits) != len(fixture.SOURCES) or hits != {
        c.catalog_sha256 for c in catalogs
    }:
        raise ValueError("Expected both native search matches")
    return {c.source.revision.source_revision_id: c.catalog_sha256 for c in catalogs}


def fixture_capture(prepared, references):
    """Inspect only explicitly seeded receipts, outside conversation discovery."""
    from application_state.agent_conversation.native_corpus import NativeCorpusCapture

    refs = tuple(references)
    inventory = prepared.admitted_source_metadata
    requested = set(refs)
    matches = [requested.intersection(item.evidence_ref_ids) for item in inventory]
    if (len(requested) != len(refs) or len(inventory) != len(refs)
            or any(len(match) != 1 for match in matches)
            or set().union(*matches) != requested):
        raise ValueError("Native admission differs from fixture inventory")
    bodies = {}
    members = []
    for ref in refs:
        opened = corpus.open_native_corpus_member(prepared, ref)
        if opened is None:
            raise ValueError("Native fixture source unavailable")
        member, text = opened
        pair = member.artifact.source_artifact_id, member.revision.source_revision_id
        if member.evidence_ref_id != ref or pair in bodies:
            raise ValueError("Native admission differs from fixture receipt")
        members.append(member)
        bodies[pair] = text
    return NativeCorpusCapture(prepared.authority, tuple(members), bodies, 0)


def verify(app, core, record, receipts, principal):
    """Require exact native search hits and independently reopened passage bytes."""
    require_read_only_core(_bind(app, core, record))
    world = record["world"]
    prepared = corpus.prepare_native_source_context(
        managed_world_id=world, principal=principal
    )
    capture = fixture_capture(prepared, (row["evidence_ref_id"] for row in receipts.values()))
    catalogs = _check_search(capture)
    by_id = {m.evidence_ref_id: m for m in capture.members}
    if set(receipts) != set(fixture.SOURCES):
        raise ValueError("Wrong admission inventory")
    for title, row in receipts.items():
        member = by_id.pop(row["evidence_ref_id"], None)
        pin = record["sources"][title]
        entry = prepared.direct_source_index.get(
            (row["source_artifact_id"], row["source_revision_id"], pin["sha256"])
        )
        if (
            not member
            or not entry
            or not entry.origin
            or entry.origin.namespace != ORIGIN_NAMESPACE
            or entry.origin.object_id != pin["document_id"]
            or entry.origin.revision_id != f"registry-revision:{pin['revision']}"
            or row["admission_id"]
            != workspace_admission_id(
                prepared.binding,
                world,
                pin["document_id"],
                pin["revision"],
                pin["sha256"],
            )
            or member.presentation_name != title
            or row["span_start_byte"] != member.access_start_byte
            or row["span_end_byte"] != member.access_end_byte
            or row["state"] != "admitted"
            or row["world_id"] != world
            or row["space_id"] != prepared.authority.native_world_id
            or row["document_id"] != pin["document_id"]
            or row["loaded_revision"] != pin["revision"]
            or row["body_sha256"] != pin["sha256"]
            or member.revision.content_sha256 != pin["sha256"]
            or member.artifact.source_artifact_id != row["source_artifact_id"]
            or member.revision.source_revision_id != row["source_revision_id"]
            or row["source_revision_id"] not in catalogs
        ):
            raise ValueError("Native admission differs from the saved source")
        text = corpus.read_native_corpus_member(
            authority=prepared.authority,
            member=member,
            principal=principal,
            prepared=prepared,
        )
        if text != fixture.SOURCES[title]:
            raise ValueError("Reopened source differs")
    return dict(authority=prepared.authority.model_dump(mode="json"), catalogs=catalogs)
