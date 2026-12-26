"""Keep automated recap observations and GM decisions independently durable."""

from collections import defaultdict
from uuid import uuid5, NAMESPACE_URL

from psycopg.errors import LockNotAvailable, ObjectNotInPrerequisiteState
from psycopg.rows import dict_row

from application_state.content.pages import page_read_snapshot
from application_state.content.types import sha256_utf8
from application_state.errors import ApplicationStateConflictError, ApplicationStateNotFoundError
from application_state.unit_of_work import checked_unit_of_work

from . import service
from .history_scan_types import ExactEvidence
from .history_scope import RecapReference, _AUTHORIZED, _IDENTITIES, _RECAPS
from .recap_review_types import Decision, Dismiss, Inbox, Link, RecapReview, ReviewDecision, Setting, Suggestion

CURRENT = """
    JOIN ingest.document_revision_work work ON work.work_id = queue.work_id
       AND work.world_id = queue.world_id AND work.source_id = queue.source_id
    JOIN ingest.current_document_ingest_input input ON input.world_id = work.world_id
       AND input.source_id = work.source_id AND input.revision_id = work.revision_id
       AND input.context_sha256 = work.context_sha256 AND input.reader_version = work.reader_version
       AND input.content_sha256 = work.content_sha256
"""
_ENROLLED = """
    JOIN loose_ends.recap_setting setting ON setting.world_id = queue.world_id
    JOIN workspace.managed_world world ON world.world_id = queue.world_id
    WHERE setting.enabled AND setting.owner_subject IS NOT DISTINCT FROM world.owner_subject
"""


def pending():
    with checked_unit_of_work() as conn:
        return conn.execute("""
            SELECT queue.work_id, queue.world_id FROM loose_ends.recap_review queue
        """ + CURRENT + _ENROLLED + """
            AND queue.finished_at IS NULL AND queue.attempts < 3 AND queue.available_at <= now()
            ORDER BY queue.available_at, queue.work_id LIMIT 32
        """).fetchall()


def current_source(cur, world_id, work_id, *, lock=False):
    # A page can be retired or reclassified independently of its saved revision.
    cur.execute(
        "SELECT " + _IDENTITIES + ", revision.markdown, revision.content_sha256, queue.*, queue.available_at <= now() AS due" +
        _RECAPS + """
        JOIN loose_ends.recap_review queue ON queue.world_id = page.world_id AND queue.source_id = page.work_object_id
        """ + CURRENT + _AUTHORIZED + """
          AND queue.work_id = %s AND revision.work_revision_id = work.revision_id
        """ + (" FOR UPDATE OF queue, page NOWAIT" if lock else ""), (world_id, work_id),
    )
    row = cur.fetchone()
    if row is not None and sha256_utf8(row["markdown"]) != row["content_sha256"]:
        raise ApplicationStateConflictError("The saved recap could not be verified.")
    return row


def require_enrolled(cur, world_id, *, lock=False):
    cur.execute("""
        SELECT 1 FROM loose_ends.recap_setting setting
        JOIN workspace.managed_world world USING (world_id)
        WHERE setting.world_id = %s AND setting.enabled
          AND setting.owner_subject IS NOT DISTINCT FROM world.owner_subject
    """ + (" FOR SHARE OF setting, world" if lock else ""), (world_id,))
    if cur.fetchone() is None:
        raise ApplicationStateConflictError("Automatic recap review is paused.")


def update_setting(world_id: str, setting: Setting, *, actor: str, owner_subject: str | None) -> Inbox:
    try:
        with checked_unit_of_work() as conn, conn.cursor(row_factory=dict_row) as cur:
            service._require_world(cur, world_id, owner_subject, lock=True)
            cur.execute("""
                INSERT INTO loose_ends.recap_setting (world_id, enabled, owner_subject)
                SELECT world_id, %s, owner_subject FROM workspace.managed_world WHERE world_id = %s
                ON CONFLICT (world_id) DO UPDATE SET enabled = excluded.enabled, owner_subject = excluded.owner_subject
                WHERE (recap_setting.enabled, recap_setting.owner_subject)
                    IS DISTINCT FROM (excluded.enabled, excluded.owner_subject)
            """, (setting.enabled, world_id))
    except (LockNotAvailable, ObjectNotInPrerequisiteState) as exc:
        raise ApplicationStateConflictError("This World is being changed. Reopen it before saving.") from exc
    return read_inbox(world_id, owner_subject=owner_subject)


def _decisions(cur, world_id):
    cur.execute("""
        SELECT decision.*, queue.source_id, revision.revision_n
        FROM loose_ends.recap_decision decision
        JOIN loose_ends.recap_review queue USING (work_id, world_id)
        JOIN ingest.document_revision_work work USING (work_id, world_id, source_id)
        JOIN content.work_revision revision ON revision.work_revision_id = work.revision_id
        WHERE decision.world_id = %s
        ORDER BY decision.decided_at DESC, decision.slot
    """, (world_id,))
    return cur.fetchall()


def _evidence(cur, world_id, source, items):
    # Quotes and source names are rebuilt from exact accessible revisions.
    result = []
    for item in items:
        original = source
        if _evidence_key(source) != anchor_key(item):
            original = current_evidence_source(cur, world_id, item)
        if original is None:
            continue
        lines = original["markdown"].split("\n")
        line = item["line"]
        if line <= len(lines) and lines[line - 1].strip():
            result.append(ExactEvidence(
                **RecapReference.model_validate(original).model_dump(), line=line, excerpt=lines[line - 1],
            ))
    return result


def _evidence_key(source):
    return str(source["work_revision_id"]), source["campaign_id"], source["session"]


def anchor_key(item):
    return item["revision"], item["campaign"], item["session"]


def current_evidence_source(cur, world_id, item):
    cur.execute(
        "SELECT " + _IDENTITIES + ", revision.markdown, revision.content_sha256" + _RECAPS +
        _AUTHORIZED + """
          AND revision.work_revision_id = %s AND metadata.recap_campaign_id = %s AND metadata.recap_session = %s
        """, (world_id, *anchor_key(item)),
    )
    row = cur.fetchone()
    return row if row is not None and sha256_utf8(row["markdown"]) == row["content_sha256"] else None


def read_inbox(world_id: str, *, owner_subject: str | None) -> Inbox:
    with page_read_snapshot() as conn, conn.cursor(row_factory=dict_row) as cur:
        service._require_world(cur, world_id, owner_subject)
        cur.execute("""
            SELECT setting.enabled FROM loose_ends.recap_setting setting
            JOIN workspace.managed_world world USING (world_id)
            WHERE setting.world_id = %s AND setting.owner_subject IS NOT DISTINCT FROM world.owner_subject
        """, (world_id,))
        setting = cur.fetchone()
        decisions = defaultdict(list)
        for row in _decisions(cur, world_id):
            decisions[row["source_id"]].append(row)
        cur.execute("""
            SELECT DISTINCT ON (queue.source_id) queue.work_id, queue.source_id,
                EXISTS (
                    SELECT 1 FROM loose_ends.recap_review previous
                    JOIN ingest.document_revision_work old_work ON old_work.work_id = previous.work_id
                    WHERE previous.world_id = queue.world_id AND previous.source_id = queue.source_id
                      AND old_work.revision_id <> work.revision_id AND previous.finished_at IS NOT NULL
                ) AS revised
            FROM loose_ends.recap_review queue
        """ + CURRENT + """
            WHERE queue.world_id = %s
            ORDER BY queue.source_id, queue.work_id DESC
        """, (world_id,))
        current = sorted(cur.fetchall(), key=lambda row: row["work_id"], reverse=True)
        recaps = []
        for entry in current:
            source = current_source(cur, world_id, entry["work_id"])
            if source is None:
                continue
            previous = decisions[entry["source_id"]]
            present = {row["slot"]: row for row in previous
                       if row["work_id"] == entry["work_id"] and row["result_version"] == source["result_version"]}
            proposals = []
            for slot, item in enumerate(source["suggestions"] or [], 1):
                evidence = _evidence(cur, world_id, source, item["evidence"])
                proposals.append(Suggestion(
                    slot=slot, kind=item["kind"],
                    title=item["title"] if len(evidence) == len(item["evidence"]) else "Supporting evidence changed",
                    explanation=item["explanation"] if len(evidence) == len(item["evidence"]) else "",
                    needs_refresh=len(evidence) != len(item["evidence"]),
                    thread_id=item["thread_id"], evidence=evidence,
                    review=ReviewDecision.model_validate(present[slot]) if slot in present else None,
                ))
            prior = [{"revision_n": row["revision_n"], "title": row["title"],
                      "review": ReviewDecision.model_validate(row)}
                     for row in previous
                     if row["work_id"] != entry["work_id"] or row["result_version"] != source["result_version"]]
            state = "ready" if source["finished_at"] else "failed" if source["attempts"] >= 3 else "pending"
            recaps.append(RecapReview(
                work_id=entry["work_id"], result_version=source["result_version"],
                source=RecapReference.model_validate(source),
                state=state, suggestions=proposals, previous_reviews=prior, revised=entry["revised"],
            ))
        return Inbox(enabled=bool(setting and setting["enabled"]), recaps=recaps)


def _required_current(cur, world_id, work_id):
    current = current_source(cur, world_id, work_id, lock=True)
    if current is None:
        raise ApplicationStateConflictError("This recap changed. Refresh the review to see the saved version.")
    return current


def retry(world_id: str, work_id: int, *, actor: str, owner_subject: str | None) -> Inbox:
    try:
        with checked_unit_of_work() as conn, conn.cursor(row_factory=dict_row) as cur:
            service._require_world(cur, world_id, owner_subject, lock=True)
            require_enrolled(cur, world_id)
            source = _required_current(cur, world_id, work_id)
            changed_evidence = source["finished_at"] is not None and any(
                len(_evidence(cur, world_id, source, item["evidence"])) != len(item["evidence"])
                for item in source["suggestions"]
            )
            if changed_evidence:
                cur.execute("""
                    UPDATE loose_ends.recap_review SET attempts = 0, available_at = now(),
                        finished_at = NULL, result_version = result_version + 1, suggestions = NULL, usage = NULL
                    WHERE world_id = %s AND work_id = %s
                """, (world_id, work_id))
            elif source["finished_at"] is None and source["attempts"] >= 3:
                cur.execute("""
                    UPDATE loose_ends.recap_review SET attempts = 0, available_at = now()
                    WHERE world_id = %s AND work_id = %s
                """, (world_id, work_id))
    except (LockNotAvailable, ObjectNotInPrerequisiteState) as exc:
        raise ApplicationStateConflictError("Recap review is busy. Refresh it and try again.") from exc
    return read_inbox(world_id, owner_subject=owner_subject)


def review(
    world_id: str, work_id: int, result_version: int, slot: int, command: Decision, *,
    actor: str, owner_subject: str | None,
) -> Inbox:
    try:
        with checked_unit_of_work() as conn, conn.cursor(row_factory=dict_row) as cur:
            service._require_world(cur, world_id, owner_subject, lock=True)
            source = _required_current(cur, world_id, work_id)
            if source["result_version"] != result_version:
                raise ApplicationStateConflictError("The review changed. Refresh it before saving.")
            suggestions = source["suggestions"] or []
            if not 1 <= slot <= len(suggestions):
                raise ApplicationStateNotFoundError("Recap suggestion not found.")
            suggestion = suggestions[slot - 1]
            if not isinstance(command, Dismiss) and len(_evidence(cur, world_id, source, suggestion["evidence"])) != len(
                suggestion["evidence"]
            ):
                raise ApplicationStateConflictError("Supporting recap evidence changed. Review the saved versions first.")
            cur.execute("SELECT 1 FROM loose_ends.recap_decision WHERE work_id = %s AND result_version = %s AND slot = %s",
                        (work_id, result_version, slot))
            if cur.fetchone() is not None:
                raise ApplicationStateConflictError("This suggestion already has a GM decision.")
            thread_id = None
            if not isinstance(command, Dismiss):
                reason = _review_note(source, suggestion, command.reason)
                if isinstance(command, Link):
                    thread = service._thread(cur, world_id, command.thread_id, lock=True)
                    service._require_version(thread, command.version)
                    service._change(cur, world_id, thread, actor, "recap_review", reason=reason)
                    thread_id = thread.thread_id
                else:
                    thread_id = uuid5(NAMESPACE_URL, f"buddy-recap:{world_id}:{work_id}:{result_version}:{slot}")
                    service._insert(cur, world_id, thread_id, command, actor, reason=reason)
            cur.execute("""
                INSERT INTO loose_ends.recap_decision
                    (world_id, work_id, result_version, slot, title, fingerprint, actor, action, thread_id, reason)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (world_id, work_id, result_version, slot, suggestion["title"], suggestion["fingerprint"],
                  actor, command.action, thread_id, command.reason))
    except (LockNotAvailable, ObjectNotInPrerequisiteState) as exc:
        raise ApplicationStateConflictError("Recap review is busy. Refresh it and try again.") from exc
    return read_inbox(world_id, owner_subject=owner_subject)


def _review_note(source, suggestion, gm_note):
    origin = f"Recap review · {source['title']} · session {source['session']} · version {source['revision_n']}"
    return f"{origin}\n{gm_note or suggestion['explanation']}"
