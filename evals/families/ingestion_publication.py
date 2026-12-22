"""Private B08 readback. A journal decision alone cannot establish source support."""

import json
from dataclasses import asdict
from hashlib import sha256

from .ingestion_pages import WORLD, reopen, verify
from .inventory import require


def support_status(source, ref, opened):
    """Verify a reference against a specific saved page using UTF-8 byte offsets."""
    if opened["status"] == "unavailable":
        return "unavailable"
    require(
        opened["status"] == "available" and opened["evidence_ref_id"] == ref,
        "B08 evidence identity",
    )
    if opened["origin"] != [
        source["document"],
        f"registry-revision:{source['revision']}",
    ]:
        return "other_revision"
    if not opened["current"]:
        return "restricted"
    raw = source["text"].encode()
    lo, hi = opened["span_start_byte"], opened["span_end_byte"]
    if not (type(lo) is type(hi) is int and 0 <= lo < hi <= len(raw)):
        return "bad_span"
    if (
        opened["body_text"] != source["text"]
        or opened["body_sha256"] != source["digest"]
        or opened["span_sha256"] != sha256(raw[lo:hi]).hexdigest()
    ):
        return "byte_mismatch"
    try:
        raw[lo:hi].decode()
    except UnicodeDecodeError:
        return "bad_span"
    return "exact"


def _open(access, space, origins, ref):
    from dungeonmind.application.vnext import open_admitted_native_text
    from apps.live_control_server.integrations.dungeonmind.native_document_support import (
        document_support_restrictions,
    )

    result = open_admitted_native_text(access, ref)
    opened = result.model_dump(mode="json")
    if result.status == "available":
        origin = origins.get(result.source_revision_id)
        opened.update(origin=None, current=False)
        if origin is not None:
            (restriction,) = document_support_restrictions(
                space, [(origin, result.body_sha256)]
            )
            opened.update(
                origin=[origin.object_id, origin.revision_id],
                current=restriction is not False,
            )
    return opened


def classify(source, candidate, assertions, opened):
    if candidate["state"] != "published":
        return candidate["state"]
    payload = candidate["payload"]
    results = (payload.get("result") or {}).get("assertion_results") or []
    if not results:
        return (
            "identity_only"
            if payload.get("reason") == "existing_identity"
            else "no_assertions"
        )
    for item in results:
        key = item["durable_assertion_id"]
        refs = assertions[key]
        if refs is None:
            return "missing_assertion"
        if not refs:
            return "no_references"
        for ref in refs:
            status = support_status(source, ref, opened[ref])
            if status != "exact":
                return status
    return "exact"


def verify_binding(binding, token):
    from types import SimpleNamespace
    from apps.live_control_server.services.recap_ingest_context import (
        recap_binding_token,
    )

    require(
        binding["managed_world_id"] == WORLD
        and recap_binding_token(SimpleNamespace(**binding)) == token,
        "B08 World rebound",
    )


def check_journal(expected, ordinals, journal):
    rejected = [("edge", f"reader-rejected-edge:{n}") for n in ordinals]
    keys = expected + rejected
    require(
        len(set(keys)) == len(keys) and set(keys) == journal.keys(),
        "B08 journal coverage",
    )
    for key in rejected:
        item = journal[key]
        require(
            item.state == "rejected"
            and item.payload.get("reason") == "unknown_candidate_endpoint",
            "B08 reader rejection",
        )


def collect(root, row, record):
    """Read the completed product job, retained extraction, journal and Core independently."""
    from application_state.ingest.document_publication import (
        read_publication_candidates,
    )
    from application_state.ingest.processing_operation import lookup
    from apps.live_control_server.services import (
        automatic_markdown_publication as publication,
    )
    from apps.live_control_server.integrations.dungeonmind.native_document_support import (
        ORIGIN_NAMESPACE,
    )
    from uuid import UUID

    saved = record["source"]
    doc = saved["document"]
    source = reopen(root, doc)
    verify(row, doc, saved["revision"], source)
    op = lookup(WORLD, UUID(doc), UUID(record["request_id"]))
    require(
        op
        and op["current_revision"]
        and op["work_id"] == record["work_id"]
        and str(op["operation_id"]) == record["operation_id"]
        and op["content_sha256"] == row["digest"]
        and op["page_revision"] == saved["revision"]
        and op["campaign_id"] == row["campaign"]
        and op["profile"] == record["profile"]
        and op["binding"] == record["binding"],
        "B08 operation drift",
    )
    binding = publication.native.binding(WORLD)
    verify_binding(binding, record["binding"])
    space = binding["native_world_id"]
    journal = read_publication_candidates(
        op["work_id"], binding_version=binding["binding_version"]
    )
    report = dict(
        operation=op,
        source=source,
        binding=binding,
        candidates=[],
        assertions={},
        evidence={},
    )
    if op["state"] != "finished":
        report["unsettled"] = [asdict(c) for c in journal.values()]
        if op["state"] != "publishing":
            return report
    data = publication.load_reviewable_extraction_data(root, op["run_id"])
    artifact = data.source_artifact
    verify_revision(source, artifact)
    require(
        data.run.run_id == op["run_id"]
        and artifact.world_id == WORLD
        and artifact.campaign_id == row["campaign"]
        and artifact.content_sha256 == row["digest"]
        and data.source_bytes == row["text"].encode(),
        "B08 extraction source drift",
    )
    usage = data.run.components["pass_telemetry"]
    raw_usage = publication.get_component_bytes(
        run_id=data.run.run_id, kind=usage.kind, content_sha256=usage.sha256
    )
    require(sha256(raw_usage).hexdigest() == usage.sha256, "B08 usage digest")
    report["extraction"] = dict(
        revision=artifact.workspace_document_revision,
        usage=json.loads(raw_usage),
        run=data.run.run_id,
        campaign=data.run.campaign_id,
        session=data.run.session_id,
        artifact=artifact.source_artifact_id,
        document=json.loads(data.candidate_bytes),
        digest=sha256(data.candidate_bytes).hexdigest(),
    )
    if op["state"] != "finished":
        return report
    preview = publication._reviewable_preview(data)
    expected = (
        [("node", x.node_id) for x in preview.nodes]
        + [("edge", x.edge_id) for x in preview.edges]
        + [
            ("source_observation", x.observation_id)
            for x in preview.source_observations
        ]
    )
    ref = data.run.components.get("consolidation_diagnostics")
    diagnostics = {}
    if ref is not None:
        raw = publication.get_component_bytes(
            run_id=data.run.run_id, kind=ref.kind, content_sha256=ref.sha256
        )
        require(sha256(raw).hexdigest() == ref.sha256, "B08 consolidation digest")
        diagnostics = json.loads(raw)
    report["reader_rejections"] = diagnostics.get("rejected_world_edge_endpoints", [])
    check_journal(
        expected, [item["ordinal"] for item in report["reader_rejections"]], journal
    )
    report["preview"] = expected
    repo = publication.native.repository()
    _, access = publication.native.access_context(repo, space)
    admissions = repo.list_native_origin_admissions(
        space_id=space,
        namespace=ORIGIN_NAMESPACE,
        object_id=doc,
        through_epoch=repo.open_native_source_view(space).epoch,
        after_epoch=0,
    )
    origins = {}
    for item in admissions:
        require(
            item.origin.object_id == doc
            and item.origin.namespace == ORIGIN_NAMESPACE
            and item.source_revision_id not in origins,
            "B08 origin ambiguity",
        )
        origins[item.source_revision_id] = item.origin
    for key, candidate in sorted(journal.items()):
        require(
            candidate.run_id == op["run_id"]
            and candidate.work_id == op["work_id"]
            and candidate.binding_version == binding["binding_version"]
            and key == (candidate.kind, candidate.candidate_id),
            "B08 unexpected journal row",
        )
        if candidate.state == "published":
            require(candidate.payload["binding"] == binding, "B08 graph binding")
            for result in (candidate.payload.get("result") or {}).get(
                "assertion_results"
            ) or []:
                aid = result["durable_assertion_id"]
                if aid in report["assertions"]:
                    continue
                assertion = access.parsed.get_assertion(aid)
                refs = (
                    None
                    if assertion is None
                    else sorted(assertion.metadata.evidence_ref_ids)
                )
                report["assertions"][aid] = refs
                for ref in refs or []:
                    if ref not in report["evidence"]:
                        report["evidence"][ref] = _open(access, space, origins, ref)
        packet = asdict(candidate)
        status = classify(source, packet, report["assertions"], report["evidence"])
        report["candidates"].append(dict(journal=packet, support=status))
    return report


def verify_revision(source, artifact):
    require(
        artifact.workspace_document_id == source["document"]
        and artifact.workspace_document_revision == source["revision"],
        "B08 extraction revision",
    )
