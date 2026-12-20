"""Claim-fenced durable append intents; no producer IO or mechanics ownership."""
from contextlib import closing
from datetime import UTC,datetime
from uuid import UUID
from psycopg.types.json import Jsonb
from application_state.cli import assert_connection_at_head
from application_state.unit_of_work import checked_unit_of_work, unit_of_work
from application_state.errors import ApplicationStateConflictError,ApplicationStateIntegrityError
from application_state.pdf_statblock_review import (
    LockedPdfInventory, require_writable_reviews,
)
from .types import PDF_REVIEW_PROVENANCE, RevisionOperation, RevisionOperationSummary


def _load(row):
    if row is None:return None
    try:return RevisionOperation.model_validate(row[0])
    except ValueError as exc:raise ApplicationStateIntegrityError('Stored revision operation is invalid') from exc


def _read(conn,operation_id):
    return _load(conn.execute('SELECT payload FROM mechanics_revision.operation WHERE operation_id=%s',(operation_id,)).fetchone())


def read(*,world_id,draft_id,operation_id):
    with checked_unit_of_work() as conn:record=_read(conn,operation_id)
    if record and (record.world_id!=world_id or record.draft_id!=UUID(str(draft_id))):
        raise ApplicationStateConflictError('Revision operation belongs to a different work item')
    return record


_SUMMARY_SQL="(payload - ARRAY['request_body','input_digest','request_digest','updated_at','schema']) || jsonb_build_object('schema','dmb_mechanics_revision_summary_v1','change_summary',payload#>'{request_body,change_summary}')"


def _summary(row):
    if row is None:return None
    try:return RevisionOperationSummary.model_validate(row[0])
    except ValueError as exc:raise ApplicationStateIntegrityError('Stored revision summary is invalid') from exc


def _operation_rows(conn, world_id, draft_id, limit, offset):
    return conn.execute(
        f"SELECT {_SUMMARY_SQL} FROM mechanics_revision.operation "
        "WHERE world_id=%s AND draft_id=%s ORDER BY created_at,operation_id LIMIT %s OFFSET %s",
        (world_id, draft_id, limit, offset),
    ).fetchall()


def list_operations(*, world_id, draft_id, limit=50, offset=0):
    if not 1 <= limit <= 100 or offset < 0:
        raise ValueError("Invalid revision page")
    with checked_unit_of_work() as conn:
        return [_summary(row) for row in _operation_rows(conn, world_id, draft_id, limit, offset)]


def history_page(*, world_id, draft_id, limit, offset):
    """Read history and any outstanding save from the same database snapshot."""
    if not 1 <= limit <= 100 or offset < 0:
        raise ValueError("Invalid revision page")
    with unit_of_work() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        assert_connection_at_head(conn)
        rows = _operation_rows(conn, world_id, draft_id, limit + 1, offset)
        pending = _unresolved(conn, world_id, draft_id)
    return [_summary(row) for row in rows[:limit]], pending, len(rows) > limit


def locked_pdf_operations(scope: LockedPdfInventory):
    """Include prior and unresolved intents even when the draft is unavailable."""
    matches = []
    with scope.conn.cursor() as cursor, closing(cursor.stream(
        "SELECT payload FROM mechanics_revision.operation WHERE world_id=%s ORDER BY operation_id",
        (scope.world_id,),
    )) as rows:
        for row in rows:
            record = _load(row)
            review = record.request_body["accepted_through"].get(PDF_REVIEW_PROVENANCE)
            if review is not None and scope.matches_regions(review["regions"]):
                matches.append((str(record.operation_id), record.request_digest))
    return matches


def claim(record: RevisionOperation, *, authorize=None, pdf_artwork=None):
    if record.state!='prepared':raise ValueError('Only a new intent may be claimed')
    record=RevisionOperation.model_validate(record.model_dump(mode='json',by_alias=True))
    with checked_unit_of_work() as conn:
        conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))',('mechanics-revision-key:'+str(record.operation_id),))
        if conn.execute('SELECT 1 FROM mechanics_revision.cancellation WHERE operation_id=%s',(record.operation_id,)).fetchone():
            raise ApplicationStateConflictError('This Save was canceled before dispatch; create a new operation for further edits')
        conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))',('mechanics-revision:'+record.base.statblock_id,))
        if conn.execute('SELECT 1 FROM mechanics_revision.purge WHERE statblock_id=%s OR draft_id=%s',
                        (record.base.statblock_id, record.draft_id)).fetchone():
            raise ApplicationStateConflictError('This statblock is being deleted or has been deleted')
        old=_read(conn,record.operation_id)
        if old:
            if any(getattr(old,key)!=getattr(record,key) for key in ('world_id','draft_id','origin','origin_acceptance_operation_id','base','input_digest','request_body','request_digest','definition_digest')):
                raise ApplicationStateConflictError('Revision operation key has a different intent')
            return old,False
        if conn.execute("SELECT 1 FROM mechanics_revision.operation WHERE statblock_id=%s AND state IN ('prepared','outcome_unknown') LIMIT 1",(record.base.statblock_id,)).fetchone():
            raise ApplicationStateConflictError('An unresolved Save must be recovered before a new revision')
        if authorize is not None:authorize()
        portrait = record.request_body["accepted_through"].get("buddy_portrait_asset_id")
        if portrait:
            from application_state.media_deletion import guard_asset

            guard_asset(conn, UUID(str(portrait)))
        review = record.request_body["accepted_through"].get(PDF_REVIEW_PROVENANCE)
        if review is not None:
            require_writable_reviews(conn, record.world_id, review["regions"])
            if pdf_artwork:
                from .pdf_portraits import retain_locked

                retain_locked(conn, statblock_id=record.base.statblock_id, world_id=record.world_id,
                              draft_id=record.draft_id, review_id=UUID(review["review_id"]), artwork=pdf_artwork)
        conn.execute('INSERT INTO mechanics_revision.operation(operation_id,world_id,draft_id,statblock_id,state,created_at,payload) '
            'VALUES(%s,%s,%s,%s,%s,%s,%s)',(record.operation_id,record.world_id,record.draft_id,record.base.statblock_id,
            record.state,record.created_at,Jsonb(record.model_dump(mode='json',by_alias=True))))
        return record,True


def settle(record,*,state,result=None,refusal_code=None):
    with checked_unit_of_work() as conn:
        row=conn.execute('SELECT payload FROM mechanics_revision.operation WHERE operation_id=%s FOR UPDATE',(record.operation_id,)).fetchone()
        current=_load(row)
        if current is None or current.request_digest!=record.request_digest or current.world_id!=record.world_id or current.draft_id!=record.draft_id:
            raise ApplicationStateConflictError('Revision operation changed')
        if current.state in {'committed','refused'}:
            if current.state!=state or current.result!=result or current.refusal_code!=refusal_code:
                raise ApplicationStateConflictError('Revision already has a different terminal outcome')
            return current
        if state not in {'outcome_unknown','committed','refused'} or (current.state=='prepared' and state!='outcome_unknown'):
            raise ValueError('Invalid revision transition')
        changed=current.model_dump(mode='json',by_alias=True)|dict(state=state,result=result.model_dump(mode='json') if result else None,
            refusal_code=refusal_code,updated_at=datetime.now(UTC).isoformat())
        updated=RevisionOperation.model_validate(changed)
        conn.execute('UPDATE mechanics_revision.operation SET state=%s,payload=%s WHERE operation_id=%s',
            (state,Jsonb(updated.model_dump(mode='json',by_alias=True)),record.operation_id))
        return updated


def find_revision(*,world_id,draft_id,revision_id):
    with checked_unit_of_work() as conn:
        rows=conn.execute("SELECT payload FROM mechanics_revision.operation WHERE world_id=%s AND draft_id=%s "
            "AND state='committed' AND payload#>>'{result,revision_id}'=%s LIMIT 2",(world_id,draft_id,revision_id)).fetchall()
    if len(rows)>1:raise ApplicationStateIntegrityError('Saved revision has ambiguous provenance')
    return _load(rows[0]) if rows else None


def _unresolved(conn, world_id, draft_id):
    return _summary(conn.execute(
        f"SELECT {_SUMMARY_SQL} FROM mechanics_revision.operation WHERE world_id=%s AND draft_id=%s "
        "AND state IN ('prepared','outcome_unknown') LIMIT 1", (world_id, draft_id),
    ).fetchone())


def unresolved(*, world_id, draft_id):
    with checked_unit_of_work() as conn:
        return _unresolved(conn, world_id, draft_id)


def cancel_if_absent(*,world_id,draft_id,operation_id,authorize=None):
    """A missing read alone cannot fence a still-running preflight/claim."""
    with checked_unit_of_work() as conn:
        conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))',('mechanics-revision-key:'+str(operation_id),))
        record=_read(conn,operation_id)
        if record:
            if record.world_id!=world_id or record.draft_id!=UUID(str(draft_id)):
                raise ApplicationStateConflictError('Revision operation belongs to another work item')
            return record
        previous=conn.execute('SELECT world_id,draft_id FROM mechanics_revision.cancellation WHERE operation_id=%s',(operation_id,)).fetchone()
        if previous and previous!=(world_id,UUID(str(draft_id))):
            raise ApplicationStateConflictError('Canceled Save belongs to another work item')
        if authorize is not None:authorize()
        conn.execute('INSERT INTO mechanics_revision.cancellation(operation_id,world_id,draft_id) VALUES(%s,%s,%s) '
            'ON CONFLICT(operation_id) DO NOTHING',(operation_id,world_id,draft_id))
        return None


def world_purge_history(conn, *, world_id: str, targets: dict[UUID, str]) -> dict[UUID, list[RevisionOperationSummary]]:
    """One snapshot of revision metadata and competing ownership, without definitions or image bytes."""
    rows = conn.execute(f"""
        SELECT world_id, draft_id, statblock_id, {_SUMMARY_SQL} AS summary
          FROM mechanics_revision.operation
         WHERE world_id=%(world)s OR statblock_id=ANY(%(ids)s) OR draft_id=ANY(%(drafts)s)
        UNION ALL
        SELECT world_id, draft_id, statblock_id, NULL
          FROM mechanics_revision.pdf_portrait
         WHERE world_id=%(world)s OR statblock_id=ANY(%(ids)s) OR draft_id=ANY(%(drafts)s)
        UNION ALL
        SELECT NULL, NULL, NULL, NULL WHERE EXISTS (
            SELECT FROM mechanics_revision.purge
             WHERE statblock_id=ANY(%(ids)s) OR draft_id=ANY(%(drafts)s)
                OR (world_id=%(world)s AND NOT complete)
        ) OR EXISTS (
            SELECT FROM world_mechanics.association
             WHERE world_id<>%(world)s AND payload #>> '{{proof,locator,statblock_id}}'=ANY(%(ids)s)
        )
    """, {"world": world_id, "ids": list(targets.values()), "drafts": list(targets)})
    history = {key: [] for key in targets}
    for owner, draft, statblock, summary in rows:
        if owner != world_id or targets.get(draft) != statblock:
            raise ApplicationStateConflictError("Statblock history is shared, detached or being removed.")
        if summary is not None:
            history[draft].append(_summary((summary,)))
    return history
