"""Project exact document work and Build launches. No scheduling, recovery writes or Graph mutation."""
from threading import Lock
from types import SimpleNamespace
from uuid import UUID

from fastapi import HTTPException
from dungeonmind.application.vnext import EvidenceReadService
from dungeonmind.infrastructure.postgres.record_assertion import open_record_assertions_if_active

from apps.live_control_server.integrations.dungeonmind import native_registry_source as native
from apps.live_control_server.integrations.dungeonmind.native_document_support import project_current_document_sources

from application_state.errors import ApplicationStateValidationError
from application_state.ingest import document_receipts as store
from application_state.ingest.document_support_work import document_origin_is_current
from apps.live_control_server.services import (
    automatic_markdown_reader as markdown,
    automatic_recap_reader as recap,
    build_recap_launch,
    build_worldbuilding_launch,
    recap_ingest_context as context,
)
from apps.live_control_server.services.document_readiness import _validate_worldbuilding_class
from apps.live_control_server.services.managed_world_graph_projection import (
    WorldGraphProjectionServiceError, resolve_managed_world_binding,
)


_legacy_support_read = Lock()


def publication(rows, finished):
    """One decision per journal key. A verified commit may contain multiple assertions."""
    counts = dict(created=0, changed=0, unchanged=0, held=0, rejected=0, unknown=0)
    for row in rows:
        result = row["result"] or {}
        if row["state"] == "published":
            if row["reason"] == "existing_identity":
                disposition = "unchanged"
            elif result.get("verification", {}).get("exact_child_read_back") is not True:
                disposition = "unknown"
            elif result.get("object_results"):
                disposition = "created"
            elif result.get("assertion_results"):
                disposition = "changed"
            else:
                disposition = "unknown"
        else:
            disposition = {"deferred": "held", "rejected": "rejected"}.get(row["state"], "unknown")
        counts[disposition] += 1
    if rows and all(row["state"] == "rejected" and row["reason"] in {
        "source_too_large", "unsupported_visibility", "unsupported_source",
    } for row in rows):
        return "failed", counts
    if counts["held"] or counts["unknown"] or counts["rejected"]:
        if counts["created"] or counts["changed"]:
            return "partial", counts
        if counts["unknown"]:
            return "unknown", counts
        return ("held" if counts["held"] else "rejected"), counts
    if not finished or not rows:
        return "unknown", counts
    return ("published" if counts["created"] or counts["changed"] else "no_change"), counts


def _work_receipt(job, run, rows, page):
    operation = job["operation_id"]
    request = run["launch"]["request"] if run else {}
    revision = job["page_revision"] or request.get("expected_revision")
    raw = job["state"]
    extraction = run["status"] if run else "unknown"
    finished = bool(job["completed_at"] and extraction == "reviewable")
    outcome, counts = publication(rows, finished)
    if finished and not rows and raw == "finished" and run.get("source_domain") == "corpus":
        outcome = "no_change"
    if extraction == "superseded":
        state = "superseded"
    elif outcome == "failed" or raw == "failed" or (not operation and job["completed_at"] and extraction == "failed"):
        state = "failed"
    elif not operation and extraction == "failed":
        # Legacy workers retain failed attempts while another pass can still run.
        state = "reconciling"
    elif raw == "unknown":
        state = "unknown"
    elif job["leased"] and not job["completed_at"] and raw != "queued":
        state = "reconciling" if raw == "publishing" or extraction == "reviewable" else "processing"
    elif outcome in ("partial", "held", "rejected"):
        state = "partial"
    elif finished:
        state = "unknown" if outcome == "unknown" else "completed"
    elif raw == "finished" or job["completed_at"]:
        state = "unknown"
    elif raw == "queued" or (not operation and not run):
        state = "queued"
    else:
        state = "interrupted"

    support = "unknown"
    if counts["created"] or counts["changed"]:
        if revision:
            allowed = page["content_sha256"] == job["content_sha256"] and document_origin_is_current(
                f"registry-revision:{job.get('publication_revision') or revision}", page["support_floor"],
            )
            support = "source_eligible" if allowed else "unsupported"
    return dict(
        source="requested" if operation else "automatic", revision=revision,
        content_sha256=job["content_sha256"], session=job["session_number"] or request.get("session"),
        campaign_id=job["campaign_id"], state=state, operation_id=operation,
        publication_origin_run_id=run["run_id"] if (
            run and run.get("source_domain") == "corpus" and job.get("publication_work_id")
            and run["run_id"] != str(operation)
        ) else None,
        progress=dict(version=1, scheduled_at=job["scheduled_at"], completed_at=job["completed_at"])
        if operation else None,
        profile=job["profile"] or (run and run["profile_id"]), reader_version=job["reader_version"],
        attempt_id=job["attempt_id"] or request.get("request_id"), attempt_state=raw,
        source_artifact_id=run["source_artifact_id"] if run else None,
        run_id=run["run_id"] if run else None, extraction=extraction, publication=outcome,
        refresh_pending=bool(not job["completed_at"] and state in {"partial", "interrupted", "reconciling", "queued", "processing"}),
        counts=counts, support=support, updated_at=job["updated_at"] or job["completed_at"]
        or (run and run["updated_at"]) or job["scheduled_at"],
    )


def _receipt_assertion_ids(rows):
    return tuple(sorted({
        item["durable_assertion_id"] for row in rows if row["state"] == "published" and row["result"]
        for item in row["result"].get("assertion_results", [])
    }))


def _visible_assertions(ids, results):
    visible = set()
    for key, result in zip(ids, results, strict=True):
        if (result.requested_assertion_id != key or result.completeness.status != "complete"
                or (result.assertion is not None and result.assertion.assertion_id != key)
                or result.available != (result.assertion is not None)):
            raise ValueError("Receipt support result was incomplete")
        if result.available:
            visible.add(key)
    return visible


def _record_support(repo, binding, pin, ids):
    from .native_graph_record_assertion import _project

    with open_record_assertions_if_active(
        repo.record_database, space_id=pin.native_world_id, revision_id=pin.revision_id,
        assertion_ids=ids,
        authorize=lambda _, space, revision, selected: (
            (space, revision, selected) == (pin.native_world_id, pin.revision_id, ids)
            and _binding(binding.managed_world_id) == binding
        ),
        project=lambda revision: _project(pin, SimpleNamespace(role="gm"), revision),
        source_projection=project_current_document_sources,
    ) as batch:
        if batch is None:
            return None
        access = batch.support
        if (access.space_id, access.revision_id) != (pin.native_world_id, pin.revision_id):
            raise ValueError("Receipt support pin changed")
        return _visible_assertions(ids, batch.results), access.source_view.epoch


def _snapshot_support(repo, pin, ids):
    # A retained snapshot still needs a full payload read. Bound overlap when
    # multiple tabs poll or a browser retries an abandoned request.
    if not _legacy_support_read.acquire(blocking=False):
        raise RuntimeError("Snapshot support read already active")
    try:
        read, access, _, _ = native.read_context(
            repo, pin.native_world_id, pin.revision_id, pin.campaign_id, scope_mode=pin.scope_mode,
        )
        results = EvidenceReadService().get_assertions_evidence(read, ids)
        return _visible_assertions(ids, results), access.source_view.epoch
    finally:
        _legacy_support_read.release()


def _current_support(binding, receipt, ids):
    """Compare the receipt's exact committed assertions with the current GM read."""
    if not ids:
        return "source_eligible"
    campaign = receipt["campaign_id"]
    if not receipt["session"] and campaign == binding.managed_world_id:
        campaign = None
    space = binding.native_world_id
    try:
        repo = native.read_repository()
        head = repo.get_head(space)
        pin = SimpleNamespace(native_world_id=space, revision_id=head.head_revision_id,
                              campaign_id=campaign, scope_mode="campaign" if campaign else "world")
        selected = _record_support(repo, binding, pin, ids) if type(repo) is native.GraphReadRepository else None
        if selected is None:
            selected = _snapshot_support(repo, pin, ids)
        visible, epoch = selected
        if repo.get_head(space) != head or repo.open_native_source_view(space).epoch != epoch:
            return "unknown"
    except Exception:
        # No current readback is preferable to discarding verified historical results.
        return "unknown"
    return "supported" if len(visible) == len(ids) else "partial" if visible else "not_visible"


def _attempts(job, binding):
    work = SimpleNamespace(**job)
    if job["reader_version"] == "buddy-document-recap-v1":
        for number in range(1, recap.MAX_RECAP_READER_ATTEMPTS + 1):
            yield recap.recap_reader_request_id(work, binding.binding_version, number), build_recap_launch
    else:
        for number in range(1, markdown.MAX_READER_ATTEMPTS + 1):
            yield markdown.markdown_reader_request_id(work, number), build_worldbuilding_launch


def _match(job, binding, runs):
    from .corpus_worker import PROFILE
    if job["profile"] == PROFILE and job["run_id"] and (
        job["run_id"] == str(job["operation_id"]) or job.get("publication_work_id")
    ):
        return dict(source_domain="corpus", launch={"request": {}}, status="reviewable", run_id=job["run_id"],
                    source_artifact_id=None, updated_at=job["updated_at"])
    # The last *attempt* owns the result, even if a previous attempt succeeded.
    match = None
    for key, service in _attempts(job, binding):
        if job["operation_id"] and key != job["attempt_id"]:
            continue
        run = runs.get(service._identity(key, automatic=True))
        if run and (not job["run_id"] or run["run_id"] == job["run_id"]):
            request = run["launch"]["request"]
            if (request.get("request_id") == str(key)
                    and request.get("expected_content_sha256") == job["content_sha256"]
                    and (not job["page_revision"] or request.get("expected_revision") == job["page_revision"])
                    and (not job["session_number"] or request.get("session") == job["session_number"])):
                match = run
    return match


def _manual(run):
    launch = run["launch"]
    request = launch["request"]
    service = build_recap_launch if run["source_domain"] == "recap" else build_worldbuilding_launch
    if service._identity(UUID(request["request_id"])) != run["run_id"]:
        return None
    # A legacy manual extraction does not own an automatic publication journal.
    state = {"reviewable": "reviewable", "failed": "failed", "superseded": "superseded"}.get(run["status"], "unknown")
    return dict(source="manual", state=state, run_id=run["run_id"], operation_id=None,
                source_artifact_id=run["source_artifact_id"],
                attempt_id=request["request_id"], revision=request["expected_revision"],
                content_sha256=request["expected_content_sha256"], session=request.get("session"),
                campaign_id=request.get("campaign_id"), profile=run["profile_id"], updated_at=run["updated_at"],
                extraction=run["status"], publication="unknown", counts=None, support="unknown")


def _binding(world):
    try:
        return resolve_managed_world_binding(world)
    except WorldGraphProjectionServiceError as exc:
        if exc.code == "native_graph_binding_missing":
            return None
        raise HTTPException(409, "Check the selected World.") from exc


def _campaign_ok(binding, campaign):
    try:
        return binding == context.resolve_verified_recap_campaign(
            managed_world_id=binding.managed_world_id, campaign_id=campaign,
        )
    except context.RecapIngestContextError:
        return False


def read_receipts(world, document_id, subject, reference=None, *, defer_support=False):
    page = store.document(world, document_id)
    if not page:
        raise HTTPException(404, "Page unavailable.")
    binding = _binding(world)
    blockers = []
    if not page["eligible_input"]:
        blockers.append("content")
    if not binding:
        blockers.append("world")
    if not page["session"]:
        try:
            _validate_worldbuilding_class(page["classification"])
        except ApplicationStateValidationError:
            blockers.append("classification")
    elif (not binding or page["page_campaign"] not in {None, world, page["campaign_id"]}
          or not _campaign_ok(binding, page["campaign_id"])):
        blockers.append("campaign")

    current_rows = []
    history = []
    current = None
    checked = set()
    if binding:
        jobs, launches, decisions = store.evidence(
            world, document_id, subject, binding, context.recap_binding_token(binding), reference,
        )
        runs = {run["run_id"]: run for run in launches}
        for job in jobs:
            run = _match(job, binding, runs)
            rows = [row for row in decisions if run and row["work_id"] == (job.get("publication_work_id") or job["work_id"])
                    and row["run_id"] == run["run_id"]]
            receipt = _work_receipt(job, run, rows, page)
            if receipt["session"]:
                checked.add(receipt["campaign_id"])
            if job["current"] and receipt["revision"] in (None, page["revision"]):
                current = receipt
                if receipt["support"] == "source_eligible":
                    current_rows = rows
            elif run or job["operation_id"]:
                history.append(receipt)
        for run in launches if not reference else ():
            receipt = _manual(run)
            if receipt:
                if receipt["session"]:
                    checked.add(receipt["campaign_id"])
                history.append(receipt)

    if current and current["support"] == "source_eligible" and "campaign" not in blockers:
        ids = _receipt_assertion_ids(current_rows)
        if defer_support and ids:
            current["support"] = "unknown"
            current["graph_check_pending"] = True
        else:
            current["support"] = _current_support(binding, current, ids)
    # Recheck scope after reading every source. Removed targets disclose no receipts.
    denied = {key for key in checked if not _campaign_ok(binding, key)}
    if current and current["session"] and current["campaign_id"] in denied:
        current = None
        if "campaign" not in blockers:
            blockers.append("campaign")
    history = [item for item in history if not item["session"] or item["campaign_id"] not in denied]
    history.sort(key=lambda item: item["updated_at"], reverse=True)
    if page != store.document(world, document_id) or binding != _binding(world):
        raise HTTPException(409, "Check the selected page.")
    if reference:
        if not current and not history:
            raise HTTPException(404, "Operation unavailable.")
        return dict(world_id=world, document_id=document_id, current_revision=bool(current),
                    receipt=current or history[0])
    if not current and page["enrolled"] and page["ready_input"] and not blockers:
        blockers.append("access")
    if current:
        state = current["state"]
    elif blockers:
        state = "setup"
    elif any(item["revision"] == page["revision"] for item in history):
        state = "history_only"
    elif history:
        state = "newer"
    else:
        state = "ready" if page["enrolled"] else "not_processed"
    eligible = page["enrolled"] and not blockers and not current
    public = {key: page[key] for key in ("revision", "content_sha256", "classification", "session", "enrolled")}
    public["campaign_id"] = None if "campaign" in blockers else page["campaign_id"]
    return dict(world_id=world, document_id=document_id, **public, current=current, history=history,
                blockers=blockers, state=state, eligible=eligible,
                actions=(["process"] if eligible else []) + (["inspect"] if current or history else []))
