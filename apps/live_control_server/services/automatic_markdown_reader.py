"""Execute the existing Worldbuilding reader for current saved Markdown imports."""

import asyncio
import logging
import re
from collections import Counter
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

from application_state.ingest.document_publication import read_publication_candidates
from application_state.ingest.document_work import (
    DocumentRevisionWork,
    claim_markdown_import_work,
    complete_document_work,
    current_markdown_reader_input,
    current_markdown_reader_work,
    pending_document_work,
)
from apps.live_control_server.models.build_worldbuilding_launch import BuildWorldbuildingLaunchRequest
from apps.live_control_server.services.build_worldbuilding_launch import (
    execute_reserved_build_worldbuilding,
    recover_build_worldbuilding_launch,
    reserve_build_worldbuilding,
)
from apps.live_control_server.services.automatic_recap_reader import (
    MAX_RECAP_READER_ATTEMPTS, read_saved_recap_run, recap_reader_can_retry, recover_recap_reader_run,
)
from apps.live_control_server.services.graph_run_registry import (
    GraphRunRegistryError,
    update_extraction_run_status,
)
from apps.live_control_server.services.tagged_document_context import graph_reference_hrefs, has_authored_prose
from graph_memory.extraction.worldbuilding_extraction_profile import (
    WORLDBUILDING_PROFILE_ID,
    WORLDBUILDING_PROFILE_VERSION,
)
from graph_memory.ingestion.extraction_run import ExtractionRunStatus


MAX_READER_ATTEMPTS = 3
from .memory_watch import observe_memory

_LOG = logging.getLogger(__name__)
_RETRYABLE_FAILURES = {"interrupted_reader", "model", "extraction", "incomplete"}
_INTERRUPTED_STAGES = {
    ExtractionRunStatus.PREPARED, ExtractionRunStatus.EXTRACTED, ExtractionRunStatus.VALIDATED,
}


def markdown_reader_request_id(work: DocumentRevisionWork, attempt: int) -> UUID:
    return uuid5(NAMESPACE_URL, f"dungeonbuddy:markdown-reader:{work.revision_id}:{work.work_id}:{attempt}")


def _recover(work: DocumentRevisionWork, attempt: int):
    try:
        return recover_build_worldbuilding_launch(
            request_id=markdown_reader_request_id(work, attempt), document_id=work.source_id,
            managed_world_id=work.world_id, automatic=True,
        )
    except GraphRunRegistryError as exc:
        if exc.status_code != 404:
            raise
        return None


def _eligible(work: DocumentRevisionWork, markdown: str) -> bool:
    if work.markdown_import:
        return next(graph_reference_hrefs(markdown), None) is None
    return work.authored_markdown and has_authored_prose(markdown)


def current_markdown_reader_status(world_id: str, document_id: UUID, *, root: Path | None = None):
    """Describe the reader only while its saved revision owns the document."""
    reader_input = current_markdown_reader_input(world_id, document_id)
    if reader_input is None:
        return {"state": "none"}
    work, saved, _ = reader_input
    revision = saved.revision
    if work.is_recap:
        if root is None:
            from apps.live_control_server.config import repo_root
            root = repo_root()
        from apps.live_control_server.services.managed_world_graph_projection import resolve_managed_world_binding

        binding = resolve_managed_world_binding(world_id)
        binding_version = binding.binding_version
        recover = lambda attempt: recover_recap_reader_run(root, work, binding_version, attempt)
        attempts = MAX_RECAP_READER_ATTEMPTS
    else:
        if saved.metadata.recap_session is not None or not _eligible(work, revision.markdown):
            return {"state": "none"}
        recover = lambda attempt: _recover(work, attempt)
        attempts = MAX_READER_ATTEMPTS
    state = "failed"
    run_id = None
    run_document_revision = None
    publication = None
    for attempt in range(1, attempts + 1):
        run = recover(attempt)
        if run is None or run.status in {*_INTERRUPTED_STAGES, ExtractionRunStatus.DRAFT}:
            state = "pending"
            break
        if run.status == ExtractionRunStatus.REVIEWABLE:
            if work.is_recap:
                decisions = read_publication_candidates(work.work_id, binding_version=binding_version)
                current = [row for row in decisions.values() if row.run_id == run.run_id]
                counts = Counter()
                for row in current:
                    reason = row.payload.get("reason")
                    if not isinstance(reason, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", reason):
                        reason = "unspecified"
                    counts[row.kind, row.state, reason] += 1
                publication = {
                    "run_id": run.run_id,
                    "decisions": [
                        {"kind": kind, "state": state, "reason": reason, "count": count}
                        for (kind, state, reason), count in sorted(counts.items())
                    ],
                }
                if not work.completed:
                    state = "held" if (
                        any(row.state == "deferred" and row.payload.get("pin") for row in current)
                        and not any(row.state == "prepared" for row in current)
                    ) else "pending"
                    break
            state, run_id = "complete", run.run_id
            run_document_revision = run.lineage["build_launch"]["request"]["expected_revision"]
            break
        retry = recap_reader_can_retry(run) if work.is_recap else (
            run.status == ExtractionRunStatus.FAILED and run.lineage.get("failure_kind") in _RETRYABLE_FAILURES
        )
        if not retry:
            break
    latest = current_markdown_reader_work(world_id, document_id)
    if latest is None or latest.work_id != work.work_id:
        return {"state": "none"}
    if work.is_recap:
        current_binding = resolve_managed_world_binding(world_id)
        if (current_binding.native_world_id, current_binding.binding_version) != (
            binding.native_world_id, binding_version,
        ):
            return {"state": "none"}
    return {
        "state": state, "run_id": run_id, "run_document_revision": run_document_revision,
        "document_revision": saved.page.object_revision, "source_content_sha256": work.content_sha256,
        **({"publication": publication} if publication is not None else {}),
    }


def _current(work: DocumentRevisionWork) -> bool:
    return pending_document_work(
        automatic_reader_only=True, after_work_id=work.work_id - 1, through_work_id=work.work_id,
    ) == [work]


def _process_reserved(root, work, saved, operation):
    """Only the winner of queued -> reading may enter the extraction path.

    Every later lease holder may recover retained output and resume the
    publication journal. Missing output cannot prove the provider never ran.
    """
    from graph_memory.extraction.processing_timing import span
    from application_state.ingest import processing_operation as operations
    from apps.live_control_server.services.automatic_markdown_publication import (
        publish_markdown_run, publish_recap_run,
    )
    from apps.live_control_server.services.automatic_recap_reader import recap_reader_request_id
    from apps.live_control_server.services.managed_world_graph_projection import resolve_managed_world_binding
    from apps.live_control_server.services.recap_ingest_context import (
        recap_binding_token, resolve_verified_recap_campaign,
    )

    def current():
        if operation["subject"] is not None:
            from apps.live_control_server.services.hosted_native_graph_access import _owned_world
            _owned_world(operation["subject"], work.world_id)
        if work.is_recap:
            target = resolve_verified_recap_campaign(
                managed_world_id=work.world_id, campaign_id=work.campaign_id,
            )
        elif operation["binding"]:
            target = resolve_managed_world_binding(work.world_id)
        if operation["binding"] and recap_binding_token(target) != operation["binding"]:
            return False
        return _current(work)

    from apps.live_control_server.services.document_readiness import processing_profile
    from application_state.ingest.document_publication import read_publication_assessment
    from . import corpus_worker
    if operation["profile"] == corpus_worker.PROFILE:
        return corpus_worker.process(root,work,saved,operation,current)
    if operation["profile"] != processing_profile(work.is_recap):
        return False
    digest = operation["assessment_digest"]
    if digest and read_publication_assessment(work.work_id, digest) is None:
        operations.transition(work.work_id, "unknown")
        return False
    if operation["state"] in {"failed", "finished"} or not current():
        return False
    if work.is_recap:
        binding_version = resolve_managed_world_binding(work.world_id).binding_version
        attempt = recap_reader_request_id(work, binding_version, 1)
        run = recover_recap_reader_run(root, work, binding_version, 1)
    else:
        attempt = markdown_reader_request_id(work, 1)
        run = _recover(work, 1)
    if operation["state"] == "queued" and run is None:
        if not operations.begin(work.work_id, attempt):
            return False
        try:
            if work.is_recap:
                with span("extraction"):
                    run = read_saved_recap_run(root, work, saved, is_current=current)
            else:
                body = BuildWorldbuildingLaunchRequest(
                    request_id=attempt, document_id=work.source_id,
                    managed_world_id=work.world_id, expected_revision=saved.page.object_revision,
                    expected_content_sha256=work.content_sha256,
                    profile_id=WORLDBUILDING_PROFILE_ID, profile_version=WORLDBUILDING_PROFILE_VERSION,
                )
                run, _ = reserve_build_worldbuilding(root, body, automatic=True)
                if run.status == ExtractionRunStatus.DRAFT and current():
                    run = execute_reserved_build_worldbuilding(root, body, run)
        except Exception:
            operations.transition(work.work_id, "unknown")
            raise
    if run is None or run.status != ExtractionRunStatus.REVIEWABLE:
        failed = run is not None and run.status == ExtractionRunStatus.FAILED
        operations.transition(work.work_id, "failed" if failed else "unknown", getattr(run, "run_id", None))
        return False

    operations.transition(work.work_id, "publishing", run.run_id)
    if work.is_recap:
        with span("publication"):
            done = publish_recap_run(root, work, run, saved, is_current=current, settle_holds=True)
    else:
        done = publish_markdown_run(root, work, run, saved.page.object_revision, is_current=current, settle_holds=True)
    if not done or not current():
        return False
    with span("settlement"):
        return complete_document_work(work, lambda conn, _: operations.transition(
            work.work_id, "finished", run.run_id, conn,
        ))


def read_markdown_import(root: Path, work: DocumentRevisionWork) -> bool:
    """Run at most one attempt for current work and fence completion to its revision."""
    with claim_markdown_import_work(work) as claimed:
        if not claimed:
            return False
        current = current_markdown_reader_input(work.world_id, work.source_id, pending=work)
        if current is None:
            return False
        _, saved, operation = current
        if operation is not None:
            from graph_memory.extraction.processing_timing import worker_attempt
            with worker_attempt(operation):
                return _process_reserved(root, work, saved, operation)
        if saved.require_processing_intent:
            return False
        revision = saved.revision
        if work.is_recap:
            from apps.live_control_server.services.automatic_markdown_publication import publish_recap_run

            def is_current():
                return _current(work)

            run = read_saved_recap_run(root, work, saved, is_current=is_current)
            if run is None:
                return False
            if run.status == ExtractionRunStatus.REVIEWABLE and not publish_recap_run(
                root, work, run, saved, is_current=is_current,
            ):
                return False
            return complete_document_work(work, lambda *_: None)
        if saved.metadata.recap_session is not None or not _eligible(work, revision.markdown):
            return complete_document_work(work, lambda *_: None)

        for attempt in range(1, MAX_READER_ATTEMPTS + 1):
            body = BuildWorldbuildingLaunchRequest(
                request_id=markdown_reader_request_id(work, attempt), document_id=work.source_id,
                managed_world_id=work.world_id, expected_revision=saved.page.object_revision,
                expected_content_sha256=work.content_sha256,
                profile_id=WORLDBUILDING_PROFILE_ID, profile_version=WORLDBUILDING_PROFILE_VERSION,
            )
            run = _recover(work, attempt)
            if run is None:
                run, _ = reserve_build_worldbuilding(root, body, automatic=True)
            stored = BuildWorldbuildingLaunchRequest.model_validate(run.lineage["build_launch"]["request"])
            if stored.model_copy(update={"expected_revision": body.expected_revision}) != body:
                raise GraphRunRegistryError("Automatic reader reservation changed job identity", status_code=409)
            if run.status == ExtractionRunStatus.FAILED and run.lineage.get("failure_kind") in _RETRYABLE_FAILURES:
                continue
            if run.status in _INTERRUPTED_STAGES:
                # This process holds the worker lease, so the previous owner is
                # gone. Keep its evidence history and retry on the next pass.
                update_extraction_run_status(
                    root, run.run_id, status=ExtractionRunStatus.FAILED, expected_revision=run.revision,
                    lineage={**run.lineage, "failure_kind": "interrupted_reader"},
                )
                return False
            if run.status == ExtractionRunStatus.DRAFT:
                if not _current(work):
                    return False
                # Reopen the exact persisted launch if title metadata changed
                # while this same immutable content revision remained current.
                run = execute_reserved_build_worldbuilding(root, stored, run)
                if run.status == ExtractionRunStatus.FAILED and run.lineage.get("failure_kind") in _RETRYABLE_FAILURES:
                    return False
            break
        if run.status == ExtractionRunStatus.REVIEWABLE:
            from apps.live_control_server.services.automatic_markdown_publication import publish_markdown_run

            if not publish_markdown_run(root, work, run, saved.page.object_revision, is_current=lambda: _current(work)):
                return False
        return complete_document_work(work, lambda *_: None)


class ReaderWake:
    """Best effort, application-local hints. The database remains the queue."""

    def __init__(self):
        self.loop = asyncio.get_running_loop()
        self.ready = asyncio.Event()
        self.pending = {}

    def notify(self, work: DocumentRevisionWork) -> None:
        # FastAPI runs the synchronous POST in a thread pool.
        try:
            self.loop.call_soon_threadsafe(self._offer, work)
        except RuntimeError:
            # The application shut down after commit. Startup scans persisted work.
            pass

    def _offer(self, work):
        if not work.completed and len(self.pending) < 128:
            self.pending[work.work_id] = work
            self.ready.set()

    async def drain_until(self, root, stop, seconds):
        deadline = self.loop.time() + seconds
        while not stop.is_set() and (remaining := deadline - self.loop.time()) > 0:
            if not self.pending:
                self.ready.clear()
                listeners = [asyncio.create_task(event.wait()) for event in (stop, self.ready)]
                try:
                    await asyncio.wait(listeners, timeout=remaining, return_when=asyncio.FIRST_COMPLETED)
                finally:
                    for listener in listeners:
                        listener.cancel()
                    await asyncio.gather(*listeners, return_exceptions=True)
                continue
            work = self.pending.pop(next(iter(self.pending)))
            await _try_read(root, work)


async def _try_read(root, work):
    try:
        with observe_memory("markdown_import"):
            await asyncio.to_thread(read_markdown_import, root, work)
    except Exception as exc:
        _LOG.warning("Markdown reader work %s deferred (%s)", work.work_id, type(exc).__name__)


async def run_markdown_import_reader(
    root: Path, stop: asyncio.Event, *, poll_seconds: float = 30, wake: ReaderWake | None = None,
) -> None:
    """Drain a finite snapshot, then accept explicit requests until the next scan."""
    wake = wake or ReaderWake()
    while not stop.is_set():
        cursor = 0
        try:
            tail = await asyncio.to_thread(
                pending_document_work, automatic_reader_only=True, newest_first=True, limit=1,
            )
            through = tail[0].work_id if tail else 0
            while cursor < through and not stop.is_set():
                batch = await asyncio.to_thread(
                    pending_document_work, automatic_reader_only=True,
                    after_work_id=cursor, through_work_id=through,
                )
                if not batch:
                    break
                for work in batch:
                    if stop.is_set():
                        return
                    cursor = work.work_id
                    wake.pending.pop(cursor, None)
                    await _try_read(root, work)
            if not stop.is_set():
                from . import corpus_repair_worker
                await asyncio.to_thread(corpus_repair_worker.scan, root)
        except Exception as exc:
            _LOG.warning("Markdown reader queue unavailable (%s)", type(exc).__name__)
        await wake.drain_until(root, stop, poll_seconds)
