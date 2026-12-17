"""Read verified recap passages without opening a new operation or publishing claims."""

from hashlib import sha256
import re
from urllib.parse import urlencode

from fastapi import HTTPException

from application_state.content import pages
from application_state.ingest import document_receipts as store
from apps.live_control_server import config
from apps.live_control_server.services import document_receipts as receipts
from apps.live_control_server.services.automatic_markdown_evidence import AutomaticEvidence
from apps.live_control_server.services.graph_run_registry import load_reviewable_extraction_data
from apps.live_control_server.services.native_recap_preparation import _reviewable_preview
from apps.live_control_server.services.recap_ingest_context import recap_binding_token


def _require(condition):
    if not condition:
        raise HTTPException(409, "This recap or its processing result has changed.")


def _current(world, document, subject, operation, revision, run_id):
    """Use the receipt's exact attempt and scope filters without repeating Graph support scans."""
    page = store.document(world, document)
    binding = receipts._binding(world)
    if not page or not binding or not page["session"] or not page["enrolled"]:
        raise HTTPException(404, "Recap unavailable.")
    campaign = page["campaign_id"]
    _require(page["revision"] == revision and page["page_campaign"] in {world, campaign, None})
    if not receipts._campaign_ok(binding, campaign):
        raise HTTPException(403, "Recap unavailable.")
    jobs, runs, rows = store.evidence(world, document, subject, binding, recap_binding_token(binding), operation)
    job = next((item for item in jobs if item["current"] and item["operation_id"] == operation), None)
    _require(job and job["page_revision"] == revision and job["content_sha256"] == page["content_sha256"]
             and job["campaign_id"] == campaign and job["session_number"] == page["session"])
    run = receipts._match(job, binding, {r["run_id"]: r for r in runs if r["run_id"] == run_id})
    _require(run and run["status"] == "reviewable" and run["source_domain"] == "recap"
             and run["launch"].get("automatic_recap") is True)
    decisions = [row for row in rows if row["work_id"] == job["work_id"] and row["run_id"] == run_id]
    receipt = receipts._work_receipt(job, run, decisions, page)
    _require(receipt["state"] == "reconciling" or (
        receipt["state"] in {"completed", "partial"} and receipt["attempt_state"] == "finished"
        and not receipt["refresh_pending"]
    ))
    return page, binding, receipt, decisions


def _disposition(row, provisional):
    if not row or row["state"] == "prepared":
        return "provisional" if provisional else "unknown"
    _, counts = receipts.publication([row], finished=True)
    if counts["held"]:
        return "held"
    if counts["rejected"]:
        return "rejected"
    if counts["created"] or counts["changed"] or counts["unchanged"]:
        return "published"
    return "unknown"


def _findings(data, decisions, provisional, finding_key):
    preview = _reviewable_preview(data)
    evidence = AutomaticEvidence(data) if finding_key is None else None
    journal = {(row["kind"], row["candidate_id"]): row for row in decisions}
    for kind, records, field in (
        ("node", preview.nodes, "node_id"), ("edge", preview.edges, "edge_id"),
        ("source_observation", preview.source_observations, "observation_id"),
    ):
        for record in records:
            identifier = getattr(record, field)
            label = record.title if kind == "source_observation" else record.label
            key = sha256(f"{data.run.run_id}:{kind}:{identifier}".encode()).hexdigest()
            if finding_key is not None:
                if key == finding_key:
                    yield dict(key=key, label=label)
                continue
            quote = start = end = None
            try:
                spans, _ = evidence.support(record)
            except ValueError:
                # A missing or ambiguous anchor must never become a guessed highlight.
                pass
            else:
                start, end = spans[0].start_byte, spans[0].end_byte
                quote = data.source_bytes[start:end].decode("utf-8")
            yield dict(key=key, kind=kind, label=label, quote=quote, start_byte=start, end_byte=end,
                       disposition=_disposition(journal.get((kind, identifier)), provisional))


def _history(world, page, label, subject, binding):
    if not label.strip() or len(label) > 200:
        return [], {}
    pattern = re.compile(r"(?<!\w)" + re.escape(label) + r"(?!\w)", re.IGNORECASE)
    rows = store.earlier_mentions(world, page["campaign_id"], page["session"], label,
                                  subject, recap_binding_token(binding))
    items, pins = [], {}
    for row in rows:
        text = row["markdown"]
        match = pattern.search(text)
        if not match or sha256(text.encode()).hexdigest() != row["content_sha256"]:
            continue
        pins[row["work_object_id"]] = row["object_revision"]
        query = urlencode(dict(world=world, documentId=str(row["work_object_id"]), campaign=world))
        items.append(dict(session=row["recap_session"], href=f"/build?{query}",
                          quote=text[max(0, match.start()-90):match.end()+90]))
    return items, pins


def read_findings(world, document, subject, operation, revision, run_id, finding_key):
    args = world, document, subject, operation, revision, run_id
    page, binding, receipt, decisions = _current(*args)
    data = load_reviewable_extraction_data(config.repo_root(), run_id)
    source = data.source_artifact
    launch = data.run.lineage["world_campaign_ingest_context"]
    _require(source.source_artifact_id == receipt["source_artifact_id"]
             and source.workspace_document_id == str(document) and source.workspace_document_revision == revision
             and source.content_sha256 == page["content_sha256"] == sha256(data.source_bytes).hexdigest()
             and source.source_domain == "recap" and source.world_id == binding.native_world_id
             and source.campaign_id == page["campaign_id"] == data.run.campaign_id == launch["campaign_id"]
             and source.session_id == data.run.session_id == f"session-{page['session']}"
             and launch["managed_world_id"] == world and launch["native_world_id"] == binding.native_world_id
             and launch["binding_version"] == binding.binding_version)
    result = dict(version=1, operation_id=operation, revision=revision, run_id=run_id,
                  source_artifact_id=source.source_artifact_id, content_sha256=source.content_sha256)
    pins = {}
    findings = _findings(data, decisions, receipt["refresh_pending"], finding_key)
    if finding_key is None:
        result["findings"] = list(findings)
    else:
        selected = next((item for item in findings if item["key"] == finding_key), None)
        if not selected:
            raise HTTPException(404, "Finding unavailable.")
        history, pins = _history(world, page, selected["label"], subject, binding)
        result.update(finding_key=finding_key, history=history)
    # Never transfer evidence between pages, attempts, subjects or World bindings.
    current_page, current_binding, latest, _ = _current(*args)
    _require((current_page, current_binding, latest["source_artifact_id"]) == (page, binding, source.source_artifact_id))
    if pins:
        active = pages.page_inventory(world_id=world, page_ids=set(pins), status="active")
        _require({item.page.work_object_id: item.page.object_revision for item in active} == pins)
    return result
