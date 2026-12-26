"""Trusted native statement/source composition at one immutable read revision."""

from contextlib import nullcontext

from fastapi.encoders import jsonable_encoder
from dungeonmind.application.vnext import EntityReadService
from dungeonmind.domain.errors import PersistenceIntegrityError
from dungeonmind.contracts.vnext.publication import KnowledgePublicationReceipt, KnowledgePublicationReceiptV2
from dungeonmind.application.vnext.record_revision import record_revision_id
from application_state.agent_conversation.native_statement_input import (
    NativeStatementFrameV1,
)
from . import source_statements as statements


def authority(ref, kind):
    return {
        "authority_id": getattr(ref, kind + "_id"),
        "revision": getattr(ref, kind + "_revision"),
        "descriptor_sha256": ref.descriptor_sha256,
    }


def header(snapshot):
    return {**_identity(snapshot.revision), "graph_sha256": snapshot.graph_payload_sha256}


def _identity(r):
    return {
        "space_id": r.space_id,
        "revision_id": r.revision_id,
        "parent_revision_id": r.parent_revision_id,
        "domain_ref": authority(r.domain_contract_ref, "domain"),
        "profile_ref": authority(r.semantic_profile_ref, "profile"),
    }


def build_frame(selection, principal):
    if principal is None or principal.role not in {"gm", "player"}:
        raise ValueError("Authenticated native principal required")
    if getattr(principal, "managed_world_id", selection.managed_world_id) != selection.managed_world_id:
        raise ValueError("Native statement World differs from principal World")
    bound = statements.native.binding(selection.managed_world_id)
    repo = statements.native.repository()
    from .record_statement_read import open_subject

    with open_subject(
        repo, bound, principal, selection.managed_world_id, selection.revision_id,
        selection.campaign_id, selection.subject_id,
    ) as active:
        if active is not None:
            records, subject = active
            return _compose(selection, principal, repo, bound, subject, records.identity, records=records)

    space = bound["native_world_id"]
    try:
        pinned = statements._context(
            repo, space, selection.revision_id, selection.campaign_id, principal.role
        )
    except (PersistenceIntegrityError, PermissionError) as exc:
        raise ValueError("Selected immutable native revision is unavailable") from exc
    access = pinned[1]
    if (access.space_id, access.revision_id) != (space, selection.revision_id):
        raise ValueError("Native authority reference differs from selection")
    subject = EntityReadService().get_complete_entity(pinned[0], selection.subject_id)
    return _compose(selection, principal, repo, bound, subject, access.parsed.identity, pinned=pinned)


def _compose(selection, principal, repo, bound, subject, identity, *, records=None, pinned=None):
    space = bound["native_world_id"]
    h = _identity(identity)
    if (
        (h["space_id"], h["revision_id"]) != (space, selection.revision_id)
        or h["domain_ref"] != selection.domain_ref
        or h["profile_ref"] != selection.profile_ref
    ):
        raise ValueError("Native authority reference differs from selection")
    if not subject.found or not subject.assertions:
        raise ValueError("Selected native subject is unavailable in this scope")
    if statements.native.binding(selection.managed_world_id) != bound:
        raise ValueError("Native binding changed during context composition")
    if records is None:
        read = statements._subject_bundles(
            repo, space, selection.revision_id, selection.campaign_id,
            selection.subject_id, principal, pinned, subject,
        )
    else:
        read = statements._collect_subject(
            space, selection.revision_id, selection.campaign_id,
            selection.subject_id, subject, records.selected_bundle,
        )
    gaps = list(read["gap_codes"])
    supports = []
    for bundle in read["statements"]:
        try:
            supports.append(build_support(repo, space, selection.revision_id, bundle, pinned, records=records))
        except (PersistenceIntegrityError, PermissionError) as exc:
            raise ValueError("Native statement publication proof unavailable") from exc
        except statements.StatementUnavailableError:
            gaps.append("statement_correspondence_unavailable")
    if statements.native.binding(selection.managed_world_id) != bound:
        raise ValueError("Native binding changed during context composition")
    return NativeStatementFrameV1.model_validate(
        jsonable_encoder(
            {
                "managed_world_id": selection.managed_world_id,
                "native_world_id": space,
                "binding_version": bound["binding_version"],
                "campaign_id": selection.campaign_id,
                "role": principal.role,
                "revision_id": selection.revision_id,
                "domain_ref": h["domain_ref"],
                "profile_ref": h["profile_ref"],
                "subject_id": selection.subject_id,
                "status": "partial"
                if gaps
                else "complete"
                if supports
                else "no_visible_statements",
                "gap_codes": sorted(set(gaps)),
                "supports": supports,
            }
        )
    )


def _publication_links(repo, space, revision_id, child, require_records):
    links = statements.native.retained_lineage(repo, space, revision_id, child)
    if links is not None:
        for link in links:
            row = _identity(link)
            digest = link.record_header_sha256
            if link.graph_payload_sha256 is not None and digest is None:
                row["graph_sha256"] = link.graph_payload_sha256
            elif (link.graph_payload_sha256 is None and digest
                  and record_revision_id(digest) == link.revision_id):
                row["record_header_sha256"] = digest
            else:
                raise ValueError("Native correspondence header proof differs")
            yield row
        return
    if require_records:
        raise ValueError("Missing record statement lineage")
    cursor = revision_id
    while cursor is not None:
        node = repo.get_revision(space, cursor)
        if node is None:
            raise ValueError("Native correspondence ancestry unavailable")
        row = header(node)
        yield row
        if cursor == child:
            break
        cursor = row["parent_revision_id"]


def publication_path(repo, space, revision_id, child, require_records=False):
    """Verify every link between an admitted selection and its required ancestor."""
    rows, seen, cursor = [], set(), revision_id
    for row in _publication_links(repo, space, revision_id, child, require_records):
        if (cursor is None or cursor in seen or row["space_id"] != space
                or row["revision_id"] != cursor):
            raise ValueError("Native correspondence ancestry differs or cycles")
        seen.add(cursor)
        rows.append(row)
        cursor = row["parent_revision_id"]
    if not rows or rows[-1]["revision_id"] != child:
        raise ValueError("Read revision is not descended from publication")
    return rows


def _ancestry(repo, space, revision_id, receipt, *, require_records=False):
    rows = publication_path(repo, space, revision_id, receipt["published_revision_id"], require_records)
    published = rows[-1]
    if "record_header_sha256" in published:
        proof = KnowledgePublicationReceiptV2.model_validate(receipt)
        matches = published["record_header_sha256"] == proof.header_sha256
    else:
        proof = KnowledgePublicationReceipt.model_validate(receipt)
        matches = published.get("graph_sha256") == proof.graph_payload_sha256
    if (proof.space_id != space or published["parent_revision_id"] != proof.expected_parent_revision_id
            or not matches):
        raise ValueError("Native original receipt/header differs")
    return rows


def build_support(repo, space, revision_id, bundle, pinned, *, with_body_size=False, measure_detail=nullcontext,
                  open_passage=statements._open_statement_passage, records=None):
    """One original publication/source proof, shared by both read owners."""
    original_passage = None

    def verify_original(access, key):
        nonlocal original_passage
        passage = open_passage(access, key)
        if original_passage is not None and original_passage != passage:
            raise ValueError("Original statement passage changed during verification")
        original_passage = passage
        return passage

    with measure_detail("native_graph_statement_lineage"):
        original = statements._recover(
            repo, space, bundle["payload"], open_passage=verify_original,
            correspondence=(revision_id, bundle["statement_id"]), records=records,
        )
        if (
            original is None
            or original["bundle"]["statement_id"] != bundle["statement_id"]
            or original["bundle"]["assertion_ids"] != bundle["assertion_ids"]
        ):
            raise ValueError("Original qualified statement publication unavailable")
        ancestry = _ancestry(repo, space, revision_id, original["receipt"], require_records=records is not None)
    payload = bundle["payload"]
    with measure_detail("native_graph_source_open"):
        evidence_id = payload["proof"]["evidence_ref_id"]
        if records is None:
            opened = open_passage(pinned[1], evidence_id)
            epoch = pinned[1].source_view.epoch
        else:
            opened = records.passages.get(evidence_id)
            epoch = records.epoch
        if opened is None:
            raise statements.StatementUnavailableError("statement_source_unavailable", "Exact source passage unavailable")
    clause = payload["clause"]
    if (
        opened != original_passage
        or opened.pin.evidence_ref_id != payload["proof"]["evidence_ref_id"]
        or opened.pin.content_sha256 != clause["source_sha256"]
        or repo.open_native_source_view(space).epoch != epoch
    ):
        raise ValueError("Source changed during statement correspondence")
    support = {
        "statement_id": bundle["statement_id"],
        "payload": payload,
        "semantic_digest": bundle["semantic_digest"],
        "assertion_ids": bundle["assertion_ids"],
        "publication_receipt": original["receipt"],
        "result_mappings": original["bindings"],
        "ancestry": ancestry,
        "source_artifact_id": opened.pin.source_artifact_id,
        "source_revision_id": opened.pin.source_revision_id,
        "source_body_sha256": opened.pin.content_sha256,
        "clause_start_byte": clause["start_byte"],
        "clause_end_byte": clause["end_byte"],
        "clause_sha256": clause["clause_sha256"],
        "clause_text": payload["quote"],
    }

    return (support, opened.source_body_size) if with_body_size else support
