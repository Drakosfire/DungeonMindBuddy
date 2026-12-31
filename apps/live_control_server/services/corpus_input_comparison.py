"""Read-only input comparison for authorized worker scheduling, never dispatch."""

from dataclasses import dataclass
from uuid import NAMESPACE_URL, uuid5

from application_state.content import pages
from application_state.ingest import document_work, processing_operation
from graph_memory.extraction.corpus_reader import reader

from . import corpus_worker as worker
from .recap_ingest_context import recap_binding_token


@dataclass(frozen=True)
class InputComparison:
    work_id: int
    # None means the archive cannot establish equality.
    same_scope: bool | None
    same_requests: bool | None


class _RequestChanged(Exception):
    pass


def _requests(conn, work_id, attempt, manifest):
    rows = conn.execute(
        """SELECT request_sha256, receipt FROM ingest.document_publication_assessment
           WHERE work_id=%s AND receipt ? 'request' AND receipt ? 'response'""",
        (work_id,),
    ).fetchall()
    return {
        key: entry for key, entry in rows
        if key == worker.digest([worker.PROFILE, str(attempt), manifest, entry["request"]])
    }


def _compare(conn, work, saved, op, source):
    run = str(source["operation_id"])
    attempt = uuid5(NAMESPACE_URL, run + worker.PROFILE)
    key = worker.digest([worker.PROFILE, run, "sources"])
    row = conn.execute(
        """SELECT receipt FROM ingest.document_publication_assessment
           WHERE work_id=%s AND request_sha256=%s""",
        (source["work_id"], key),
    ).fetchone()
    unknown = InputComparison(work.work_id, None, None)
    if not row or not row[0] or source["attempt_id"] != attempt:
        return unknown
    original = row[0]
    archive = _requests(conn, source["work_id"], attempt, original)

    # Unlike a retry, a rebuild considers every eligible earlier page.
    active, prior, owners = worker._inputs(work, saved, op, snapshot=conn)
    manifest = worker.source_manifest(active, prior, owners)
    scope = worker._reuse_scope(active, prior, manifest)
    return compare_requests(work.work_id, active, prior, scope, attempt, original, archive)


def compare_requests(work_id, active, prior, scope, attempt, original, archive):
    if len(archive) != (2 if active.recap else 1):
        return InputComparison(work_id, None, None)
    archive = archive.copy()
    scopes = [entry.get("reuse_scope") for entry in archive.values()]
    same = all(s == scope for s in scopes) if all(isinstance(s, str) for s in scopes) else None

    def replay(request):
        key = worker.digest([worker.PROFILE, str(attempt), original, request])
        stored = archive.pop(key, None)
        if not stored or stored["request"] != request:
            raise _RequestChanged
        return stored["response"]

    try:
        reader.read(active, prior, respond=replay)
    except _RequestChanged:
        return InputComparison(work_id, same, False)
    except (ValueError, TypeError, AttributeError, KeyError, IndexError):
        # Old model payloads can be incompatible with current decoding or
        # admission. Never treat an unreadable answer as a confirmed match.
        return InputComparison(work_id, None, None)
    return InputComparison(work_id, same, not archive)


def compare_completed(*, binding, subject):
    """Internal advisory scan. Caller supplies verified binding and owner.

    Equality is not authorization to publish or reuse evidence. No graph writes,
    model calls, leases or operation transitions occur during this scan.
    """
    if not subject:
        raise ValueError("Expected processing owner")
    world = binding.managed_world_id
    token = recap_binding_token(binding)
    with pages.page_read_snapshot() as conn:
        jobs = conn.execute(
            f"""SELECT work.source_id, work.work_id,
                       coalesce(origin.publication_work_id, work.work_id)
                FROM ingest.document_revision_work work
                JOIN ingest.current_document_ingest_input input ON {document_work._CURRENT_INPUT}
                JOIN ingest.processing_operation op ON op.work_id=work.work_id
                LEFT JOIN ({processing_operation.PUBLICATION_ORIGINS}) origin ON origin.work_id=work.work_id
                JOIN workspace.world_native_binding b ON b.world_id=work.world_id
                WHERE work.world_id=%s AND b.native_world_id=%s AND b.binding_version=%s
                  AND b.status='active' AND op.subject=%s AND op.binding=%s AND op.profile=%s
                  AND op.state='finished' AND work.completed_at IS NOT NULL
                ORDER BY work.work_id""",
            (world, binding.native_world_id, binding.binding_version, subject, token, worker.PROFILE),
        ).fetchall()
        result = []
        for doc, job, origin in jobs:
            work = document_work._reader_work(conn, world, doc)
            op = processing_operation.get_operation(job, conn)
            source = processing_operation.get_operation(origin, conn)
            if not work or work.work_id != job or str(source["operation_id"]) != op["run_id"]:
                result.append(InputComparison(job, None, None))
                continue
            saved = pages.saved_page_in_transaction(conn, doc, world_id=world)
            result.append(_compare(conn, work, saved, op, source))
        return tuple(result)
