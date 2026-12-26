"""Persist a historical scan and advance it one authorized model operation at a time."""

from uuid import UUID

from psycopg.errors import LockNotAvailable, ObjectNotInPrerequisiteState
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from application_state.content.types import sha256_utf8
from application_state.errors import ApplicationStateConflictError, ApplicationStateNotFoundError
from application_state.unit_of_work import checked_unit_of_work

from .history_scan_types import (
    ExactEvidence, Finding, HistoricalAnalysis, HistoryScan, Progress, RecapObservations, ReviewedCampaign,
    ScanCoverage, StartHistoryScan,
)
from .history_scope import RecapReference, _AUTHORIZED, review_history_scope
from .service import _require_world

_OLD_REVISION = """
    FROM content.work_object page
    JOIN content.page_metadata metadata USING (work_object_id)
    JOIN content.work_revision revision
      ON revision.work_object_id = page.work_object_id AND revision.world_id = page.world_id
"""
_PROVEN_STATUS = {"partial": "progress", "fulfilled": "fulfilled", "cancelled": "cancelled"}


def _scan(cur, world_id: str, scan_id: UUID, *, lock=False):
    query = "SELECT * FROM loose_ends.history_scan WHERE world_id = %s AND scan_id = %s"
    cur.execute(query + (" FOR UPDATE NOWAIT" if lock else ""), (world_id, scan_id))
    row = cur.fetchone()
    if row is None:
        raise ApplicationStateNotFoundError("Historical scan not found.")
    return row


def _sources(cur, world_id, scan_id):
    cur.execute("""
        SELECT ordinal, reference, included_chars, included_sha256, extraction
        FROM loose_ends.history_source WHERE world_id = %s AND scan_id = %s ORDER BY ordinal
        """, (world_id, scan_id))
    return cur.fetchall()


def _require_visible(cur, world_id, rows) -> None:
    if not rows:
        return
    refs = [RecapReference.model_validate(row["reference"]) for row in rows]
    cur.execute(
        "SELECT count(*)" + _OLD_REVISION + """
        JOIN unnest(%s::uuid[], %s::uuid[], %s::text[], %s::int[]) AS allowed(document, revision_id, campaign, session)
          ON allowed.document = page.work_object_id AND allowed.revision_id = revision.work_revision_id
         AND allowed.campaign = metadata.recap_campaign_id AND allowed.session = metadata.recap_session
        """ + _AUTHORIZED,
        ([ref.document_id for ref in refs], [ref.work_revision_id for ref in refs],
         [ref.campaign_id for ref in refs], [ref.session for ref in refs], world_id),
    )
    if cur.fetchone()["count"] != len(refs):
        raise ApplicationStateConflictError("An included recap is no longer available in this World. Review the scope again.")


def _source_lines(cur, world_id, row) -> dict[int, str]:
    ref = RecapReference.model_validate(row["reference"])
    cur.execute(
        "SELECT revision.markdown, revision.content_sha256" + _OLD_REVISION + _AUTHORIZED + """
          AND revision.work_revision_id = %s AND page.work_object_id = %s
          AND metadata.recap_campaign_id = %s AND metadata.recap_session = %s
        """, (world_id, ref.work_revision_id, ref.document_id, ref.campaign_id, ref.session),
    )
    revision = cur.fetchone()
    if revision is None or sha256_utf8(revision["markdown"]) != revision["content_sha256"]:
        raise ApplicationStateConflictError("The saved recap could not be reopened.")
    clipped = revision["markdown"][:row["included_chars"]]
    if sha256_utf8(clipped) != row["included_sha256"] or len(clipped) != row["included_chars"]:
        raise ApplicationStateConflictError("The saved passage cutoff could not be verified.")
    return {number: line.strip() for number, line in enumerate(clipped.splitlines(), 1) if line.strip()}


def _indexed_observations(rows):
    return {
        f"{row['ordinal']}.{index}": (row, observation)
        for row in rows if row["extraction"] is not None
        for index, observation in enumerate(RecapObservations.model_validate(row["extraction"]).observations, 1)
    }


def _check_findings(analysis, indexed) -> None:
    for finding in analysis.findings:
        if any(key not in indexed for key in [*finding.onset, *finding.developments]):
            raise ApplicationStateConflictError("A finding used an unverified evidence reference. Resume to retry.")
        if set(finding.onset) & set(finding.developments):
            raise ApplicationStateConflictError("A finding reused its opening as outcome evidence. Resume to retry.")
        kind = _PROVEN_STATUS.get(finding.status)
        if kind and not any(indexed[key][1].kind == kind for key in finding.developments):
            raise ApplicationStateConflictError("A historical outcome lacked supporting developments. Resume to retry.")
        if finding.status == "conflict" and not finding.developments:
            raise ApplicationStateConflictError("A historical conflict lacked another account. Resume to retry.")


def _evidence_for(cur, world_id, rows, coverage, analysis) -> list[Finding]:
    indexed = _indexed_observations(rows)
    _check_findings(analysis, indexed)
    order = {summary.campaign.campaign_id: index for index, summary in enumerate(coverage.campaigns)}
    line_cache = {}

    def evidence(keys):
        exact = {}
        for key in keys:
            row, observation = indexed[key]
            ordinal = row["ordinal"]
            if ordinal not in line_cache:
                line_cache[ordinal] = _source_lines(cur, world_id, row)
            ref = RecapReference.model_validate(row["reference"])
            for line in observation.lines:
                paragraph = line_cache[ordinal].get(line)
                if paragraph is None:
                    raise ApplicationStateConflictError("A cited passage could not be reopened.")
                exact[(ordinal, line)] = ExactEvidence(**ref.model_dump(), line=line, excerpt=paragraph)
        return [(key, exact[key]) for key in sorted(exact)]

    def session(item):
        return order[item.campaign_id], item.session

    findings = []
    for candidate in analysis.findings:
        opening = evidence(candidate.onset)
        start_key, start = opening[0]
        associated = dict(opening)
        later = {}
        for key, item in evidence(candidate.developments):
            if session(item) > session(start) or (key[0] == start_key[0] and key[1] > start_key[1]):
                later[key] = item
            else:
                associated[key] = item
        findings.append(Finding(
            title=candidate.title, status=candidate.status, explanation=candidate.explanation,
            evidence=list(associated.values()), later_evidence=list(later.values()),
        ))
    return findings


def _readback(cur, world_id, scan, rows) -> HistoryScan:
    _require_visible(cur, world_id, rows)
    coverage = ScanCoverage.model_validate(scan["coverage"])
    analysis = HistoricalAnalysis.model_validate(scan["result"]) if scan["result"] is not None else None
    missing = [row for row in rows if row["extraction"] is None]
    return HistoryScan(
        scan_id=scan["scan_id"], question=scan["question"], scope=coverage, created_at=scan["created_at"],
        progress=Progress(read=len(rows) - len(missing), total=len(rows),
                          next_source=RecapReference.model_validate(missing[0]["reference"]) if missing else None),
        findings=_evidence_for(cur, world_id, rows, coverage, analysis) if analysis else None,
    )


def latest_history_scan(world_id: str, *, owner_subject: str | None) -> HistoryScan | None:
    with checked_unit_of_work() as conn, conn.cursor(row_factory=dict_row) as cur:
        _require_world(cur, world_id, owner_subject)
        cur.execute("""
            SELECT * FROM loose_ends.history_scan WHERE world_id = %s ORDER BY created_at DESC, scan_id LIMIT 1
            """, (world_id,))
        scan = cur.fetchone()
        return _readback(cur, world_id, scan, _sources(cur, world_id, scan["scan_id"])) if scan else None


def _request_stamp(request: StartHistoryScan) -> str:
    return sha256_utf8(request.model_dump_json(exclude={"scan_id"}))


def _verify_start_replay(scan, stamp) -> None:
    if scan["request_sha256"] != stamp:
        raise ApplicationStateConflictError("This scan already has a different historical scope.")


def start_history_scan(world_id: str, request: StartHistoryScan, *, owner_subject: str | None, actor: str) -> HistoryScan:
    key = (world_id, request.scan_id)
    stamp = _request_stamp(request)
    with checked_unit_of_work() as conn, conn.cursor(row_factory=dict_row) as cur:
        _require_world(cur, world_id, owner_subject, lock=True)
        cur.execute("SELECT * FROM loose_ends.history_scan WHERE world_id = %s AND scan_id = %s", key)
        existing = cur.fetchone()
        if existing is not None:
            _verify_start_replay(existing, stamp)
            return _readback(cur, world_id, existing, _sources(cur, *key))

        review = review_history_scope(world_id, request.scope, owner_subject=owner_subject)
        recaps = [recap for campaign in review.campaigns for recap in campaign.recaps]
        if request.expected_revisions != [recap.work_revision_id for recap in recaps]:
            raise ApplicationStateConflictError("The saved recap revisions changed. Review coverage again.")
        coverage = ScanCoverage(
            excluded_final_recaps=review.excluded_final_recaps,
            campaigns=[ReviewedCampaign(campaign=item.campaign, gaps=item.gaps,
                unsequenced_sessions=item.unsequenced_sessions) for item in review.campaigns],
        )
        cur.execute("""
            INSERT INTO loose_ends.history_scan (world_id, scan_id, actor, question, request_sha256, coverage, result)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (world_id, scan_id) DO NOTHING
            """, (*key, actor, request.question, stamp, Jsonb(coverage.model_dump(mode="json")),
                  None if recaps else Jsonb({"findings": []})))
        if cur.rowcount:
            for ordinal, recap in enumerate(recaps, 1):
                ref = RecapReference.model_validate(recap.model_dump())
                cur.execute("""
                    INSERT INTO loose_ends.history_source
                      (world_id, scan_id, ordinal, reference, included_chars, included_sha256)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """, (*key, ordinal, Jsonb(ref.model_dump(mode="json")), len(recap.included_text),
                          sha256_utf8(recap.included_text)))
        scan = _scan(cur, *key)
        _verify_start_replay(scan, stamp)
        return _readback(cur, world_id, scan, _sources(cur, *key))


def _extract(cur, world_id, scan_id, row, *, infer, authorize):
    from apps.live_control_server.services.loose_end_history_model import EXTRACTION

    lines = _source_lines(cur, world_id, row)
    if lines:
        observations, usage = infer(RecapObservations, EXTRACTION,
            {"lines": [{"id": number, "text": text} for number, text in lines.items()]}, authorize=authorize)
        if any(line not in lines for item in observations.observations for line in item.lines):
            raise ApplicationStateConflictError("An observation used an unverified passage. Resume to retry.")
    else:
        observations, usage = RecapObservations(observations=[]), {}
    cur.execute("""
        UPDATE loose_ends.history_source SET extraction = %s, extraction_usage = %s
        WHERE world_id = %s AND scan_id = %s AND ordinal = %s
        """, (Jsonb(observations.model_dump(mode="json")), Jsonb(usage), world_id, scan_id, row["ordinal"]))


def _synthesize(cur, world_id, scan, rows, *, infer, authorize):
    from apps.live_control_server.services.loose_end_history_model import SYNTHESIS

    indexed = _indexed_observations(rows)
    if indexed:
        order = {item["campaign"]["campaign_id"]: index for index, item in enumerate(scan["coverage"]["campaigns"], 1)}
        packet = {"question": scan["question"], "observations": [
            {"id": key, "campaign_order": order[row["reference"]["campaign_id"]],
             "session": row["reference"]["session"], "kind": observation.kind, "statement": observation.statement}
            for key, (row, observation) in indexed.items()
        ]}
        analysis, usage = infer(HistoricalAnalysis, SYNTHESIS, packet, authorize=authorize)
        _check_findings(analysis, indexed)
    else:
        analysis, usage = HistoricalAnalysis(findings=[]), {}
    cur.execute("""
        UPDATE loose_ends.history_scan SET result = %s, synthesis_usage = %s WHERE world_id = %s AND scan_id = %s
        """, (Jsonb(analysis.model_dump(mode="json")), Jsonb(usage), world_id, scan["scan_id"]))


def advance_history_scan(world_id: str, scan_id: UUID, *, owner_subject: str | None, authorize, infer) -> HistoryScan:
    key = world_id, scan_id
    try:
        with checked_unit_of_work() as conn, conn.cursor(row_factory=dict_row) as cur:
            _require_world(cur, world_id, owner_subject)
            scan = _scan(cur, *key, lock=True)
            rows = _sources(cur, *key)

            def admit():
                authorize()
                _require_visible(cur, world_id, rows)

            admit()
            next_source = next((row for row in rows if row["extraction"] is None), None)
            if scan["result"] is None:
                if next_source is not None:
                    _extract(cur, *key, next_source, infer=infer, authorize=admit)
                else:
                    _synthesize(cur, world_id, scan, rows, infer=infer, authorize=admit)
            admit()
            return _readback(cur, world_id, _scan(cur, *key), _sources(cur, *key))
    except (LockNotAvailable, ObjectNotInPrerequisiteState) as exc:
        raise ApplicationStateConflictError("The historical scan has a concurrent operation. Resume to read its progress.") from exc
