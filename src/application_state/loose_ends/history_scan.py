"""Persist a historical scan and advance it one authorized model operation at a time."""

from uuid import UUID

from psycopg.errors import LockNotAvailable, ObjectNotInPrerequisiteState
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from application_state.content.types import sha256_utf8
from application_state.errors import ApplicationStateConflictError, ApplicationStateNotFoundError
from application_state.unit_of_work import checked_unit_of_work

from .history_scan_types import (
    DisplayedAccount, DisplayedComparison, ExactEvidence, Finding, HistoricalAnalysis,
    HistoricalLinkReview, HistoricalResult, HistoryScan, LinkDecision, Progress, RecapObservations,
    RecapPreview, ReviewedCampaign, ReviewedCandidate, ScanBoundary, ScanCoverage, StartHistoryScan,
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
        SELECT ordinal, reference, included_chars, included_sha256, extraction, reused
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
    return {number: line for number, line in enumerate(clipped.split("\n"), 1) if line.strip()}


def _indexed_observations(rows):
    return {
        f"{row['ordinal']}.{index}": (row, observation)
        for row in rows if row["extraction"] is not None
        for index, observation in enumerate(RecapObservations.model_validate(row["extraction"]).observations, 1)
    }


def _campaign_order(coverage):
    return {item.campaign.campaign_id: index for index, item in enumerate(coverage.campaigns)}


def _session(row, order):
    ref = row["reference"]
    return order[ref["campaign_id"]], ref["session"]


def _ground_findings(analysis, indexed, coverage, *, check_conflicts=True):
    order = _campaign_order(coverage)
    grounded = []
    for finding in analysis.findings:
        if any(key not in indexed for key in [*finding.onset, *finding.developments]):
            raise ApplicationStateConflictError("A finding used an unverified evidence reference. Resume to retry.")
        if set(finding.onset) & set(finding.developments):
            raise ApplicationStateConflictError("A finding reused its opening as outcome evidence. Resume to retry.")

        def position(pair):
            row, observation = pair
            return _session(row, order), row["ordinal"], min(observation.lines)

        onset, observation = min((indexed[key] for key in finding.onset), key=position)
        developments = [indexed[key] for key in finding.developments]
        kind = _PROVEN_STATUS.get(finding.status)
        supported = any(
            item.kind == kind and (
                _session(row, order) > _session(onset, order)
                or (row["ordinal"] == onset["ordinal"] and min(item.lines) >= min(observation.lines))
            ) for row, item in developments
        )
        has_comparison = isinstance(finding, ReviewedCandidate) and finding.comparison is not None
        missing_comparison = check_conflicts and finding.status == "conflict" and not developments and not has_comparison
        if (kind and not supported) or missing_comparison:
            finding = finding.model_copy(update={
                "status": "uncertain",
                "explanation": "Review the cited observations. The outcome remains uncertain at the selected cutoff.",
            })
        grounded.append(finding)
    return analysis.model_copy(update={"findings": grounded})


def exact_observation_lines(cur, world_id, indexed, keys, line_cache):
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
    return sorted(exact.items())


def _evidence_for(cur, world_id, rows, coverage, analysis) -> list[Finding]:
    indexed = _indexed_observations(rows)
    analysis = _ground_findings(analysis, indexed, coverage)
    order = _campaign_order(coverage)
    line_cache = {}

    def session(item):
        return order[item.campaign_id], item.session

    findings = []
    for candidate in analysis.findings:
        opening = exact_observation_lines(cur, world_id, indexed, candidate.onset, line_cache)
        start_key, start = opening[0]
        associated = dict(opening)
        later = {}
        for key, item in exact_observation_lines(cur, world_id, indexed, candidate.developments, line_cache):
            if session(item) > session(start) or (key[0] == start_key[0] and key[1] > start_key[1]):
                later[key] = item
            else:
                associated[key] = item
        comparison = None
        if candidate.comparison is not None:
            def account(claim):
                lines = exact_observation_lines(cur, world_id, indexed, [claim.observation], line_cache)
                return DisplayedAccount(claim=claim.claim, evidence=[line for _, line in lines])

            comparison = DisplayedComparison(
                first=account(candidate.comparison.first), second=account(candidate.comparison.second),
                relation=candidate.comparison.relation,
            )
        findings.append(Finding(
            title=candidate.title, status=candidate.status, explanation=candidate.explanation,
            evidence=list(associated.values()), later_evidence=list(later.values()), comparison=comparison,
        ))
    return findings


def _provisional(cur, world_id, rows) -> RecapPreview | None:
    for row in reversed(rows):
        extraction = RecapObservations.model_validate(row["extraction"]) if row["extraction"] is not None else None
        if extraction and extraction.observations:
            lead = extraction.observations[0]
            ref = RecapReference.model_validate(row["reference"])
            lines = _source_lines(cur, world_id, row)
            return RecapPreview(statement=lead.statement, evidence=[
                ExactEvidence(**ref.model_dump(), line=line, excerpt=lines[line]) for line in lead.lines
            ])
    return None


def _readback(cur, world_id, scan, rows) -> HistoryScan:
    _require_visible(cur, world_id, rows)
    coverage = ScanCoverage.model_validate(scan["coverage"])
    analysis = HistoricalResult.model_validate(scan["result"]) if scan["result"] is not None else None
    missing = [row for row in rows if row["extraction"] is None]
    return HistoryScan(
        scan_id=scan["scan_id"], question=scan["question"], scope=coverage, created_at=scan["created_at"],
        progress=Progress(read=len(rows) - len(missing), total=len(rows),
                          reused=sum(row["reused"] for row in rows),
                          preview=_provisional(cur, world_id, rows) if analysis is None else None,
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


def read_history_scan(world_id: str, scan_id: UUID, *, owner_subject: str | None) -> HistoryScan:
    with checked_unit_of_work() as conn, conn.cursor(row_factory=dict_row) as cur:
        _require_world(cur, world_id, owner_subject)
        return _readback(cur, world_id, _scan(cur, world_id, scan_id), _sources(cur, world_id, scan_id))


def _request_stamp(request: StartHistoryScan) -> str:
    return sha256_utf8(request.model_dump_json(exclude={"scan_id"}))


def _verify_start_replay(scan, stamp) -> None:
    if scan["request_sha256"] != stamp:
        raise ApplicationStateConflictError("This scan already has a different historical scope.")


def start_history_scan(world_id: str, request: StartHistoryScan, *, owner_subject: str | None, actor: str) -> HistoryScan:
    from apps.live_control_server.services.loose_end_history_model import extraction_recipe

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
        if request.review_digest != review.review_digest:
            raise ApplicationStateConflictError("The selected recaps changed. Check the saved recaps again before scanning.")
        recipe = extraction_recipe()
        cutoff = request.scope.cutoff
        boundary = next((recap for recap in recaps if cutoff and recap.document_id == cutoff.document_id), None)
        coverage = ScanCoverage(
            excluded_final_recaps=review.excluded_final_recaps,
            boundary=ScanBoundary(**RecapReference.model_validate(boundary.model_dump()).model_dump(),
                                  through=cutoff.through) if boundary and cutoff else None,
            campaigns=[ReviewedCampaign(campaign=item.campaign, gaps=item.gaps,
                unsequenced_sessions=item.unsequenced_sessions) for item in review.campaigns],
        )
        cur.execute("""
            INSERT INTO loose_ends.history_scan
              (world_id, scan_id, actor, question, request_sha256, extraction_recipe, coverage, result)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (world_id, scan_id) DO NOTHING
            """, (*key, actor, request.question, stamp, recipe, Jsonb(coverage.model_dump(mode="json")),
                  None if recaps else Jsonb({"findings": []})))
        if cur.rowcount:
            for ordinal, recap in enumerate(recaps, 1):
                ref = RecapReference.model_validate(recap.model_dump())
                digest = sha256_utf8(recap.included_text)
                cached = _cached_extraction(cur, (world_id, ref.work_revision_id, digest, recipe))
                cur.execute("""
                    INSERT INTO loose_ends.history_source (
                        world_id, scan_id, ordinal, reference, included_chars, included_sha256, extraction, reused
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """, (*key, ordinal, Jsonb(ref.model_dump(mode="json")), len(recap.included_text),
                          digest, Jsonb(cached) if cached is not None else None, cached is not None))
        scan = _scan(cur, *key)
        _verify_start_replay(scan, stamp)
        return _readback(cur, world_id, scan, _sources(cur, *key))


def _cached_extraction(cur, key):
    cur.execute("""
        SELECT extraction FROM loose_ends.recap_observations
        WHERE world_id = %s AND work_revision_id = %s AND included_sha256 = %s AND extraction_recipe = %s
        """, key)
    row = cur.fetchone()
    return row["extraction"] if row is not None else None


def extract_recap(cur, cache_key, *, read_lines, infer, authorize):
    """Share exact, recipe-bound recap observations across discovery and review."""
    from apps.live_control_server.services.loose_end_history_model import EXTRACTION

    cur.execute("SELECT pg_try_advisory_xact_lock(hashtextextended(%s, 0)) AS locked",
                ("loose-end-recap:" + ":".join(map(str, cache_key)),))
    if not cur.fetchone()["locked"]:
        raise ApplicationStateConflictError("This recap is being reviewed in another scan. Resume to check its progress.")
    cached = _cached_extraction(cur, cache_key)
    usage = None
    if cached is None:
        lines = read_lines()
        if lines:
            observations, usage = infer(RecapObservations, EXTRACTION,
                {"lines": [{"id": number, "text": text} for number, text in lines.items()]}, authorize=authorize)
            if any(line not in lines for item in observations.observations for line in item.lines):
                raise ApplicationStateConflictError("An observation used an unverified passage. Resume to retry.")
        else:
            observations = RecapObservations(observations=[])
        extraction = observations.model_dump(mode="json")
        authorize()
        cur.execute("""
            INSERT INTO loose_ends.recap_observations
              (world_id, work_revision_id, included_sha256, extraction_recipe, extraction)
            VALUES (%s, %s, %s, %s, %s)
            """, (*cache_key, Jsonb(extraction)))
    else:
        extraction = RecapObservations.model_validate(cached).model_dump(mode="json")
    return extraction, usage, cached is not None


def _extract(cur, world_id, scan, row, *, infer, authorize):
    from apps.live_control_server.services.loose_end_history_model import extraction_recipe

    recipe = scan["extraction_recipe"]
    if recipe != extraction_recipe():
        raise ApplicationStateConflictError("The historical analysis configuration changed. Start a fresh scan.")
    ref = RecapReference.model_validate(row["reference"])
    cache_key = (world_id, ref.work_revision_id, row["included_sha256"], recipe)
    extraction, usage, reused = extract_recap(
        cur, cache_key, read_lines=lambda: _source_lines(cur, world_id, row), infer=infer, authorize=authorize,
    )
    cur.execute("""
        UPDATE loose_ends.history_source SET extraction = %s, extraction_usage = %s, reused = %s
        WHERE world_id = %s AND scan_id = %s AND ordinal = %s
        """, (Jsonb(extraction), Jsonb(usage) if usage is not None else None, reused,
              world_id, scan["scan_id"], row["ordinal"]))


def _findings_to_review(analysis):
    return {
        number: finding for number, finding in enumerate(analysis.findings, 1)
        if len(set(finding.onset + finding.developments)) > 1
    }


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
        analysis = _ground_findings(
            analysis, indexed, ScanCoverage.model_validate(scan["coverage"]), check_conflicts=False,
        )
    else:
        analysis, usage = HistoricalAnalysis(findings=[]), {}
    draft = bool(_findings_to_review(analysis))
    result = analysis if draft else _reviewed_analysis(analysis, indexed, {})
    data = Jsonb(result.model_dump(mode="json", exclude_none=True))
    cur.execute("""
        UPDATE loose_ends.history_scan SET synthesis_draft = %s, result = %s, synthesis_usage = %s
        WHERE world_id = %s AND scan_id = %s
    """, (data if draft else None, None if draft else data, Jsonb(usage), world_id, scan["scan_id"]))


def _review_packet(cur, world_id, indexed, candidates):
    needed = dict.fromkeys(key for item in candidates.values() for key in item.onset + item.developments)
    line_cache = {}
    observations = []
    for key in needed:
        row, item = indexed[key]
        lines = exact_observation_lines(cur, world_id, indexed, [key], line_cache)
        observations.append({
            "id": key, "account": row["ordinal"], "kind": item.kind,
            "passages": [line.excerpt for _, line in lines],
        })
    return {
        "findings": [{"id": number, **item.model_dump(mode="json")} for number, item in candidates.items()],
        "observations": observations,
    }


def _reviewed_analysis(analysis, indexed, decisions):
    verified = {}
    for number, item in enumerate(analysis.findings, 1):
        decision = decisions.get(number)
        selection = item if decision is None or decision.supported else decision.repair
        if selection is None:
            continue
        comparison = decision.comparison if decision is not None else None
        finding = ReviewedCandidate(**selection.model_dump(), comparison=comparison)
        if comparison is not None:
            finding = finding.model_copy(update={
                "title": comparison.subject,
                "status": "conflict" if comparison.relation == "incompatible" else "uncertain",
                "explanation": comparison.explanation,
            })
        elif finding.status == "conflict":
            finding = finding.model_copy(update={
                "title": indexed[finding.onset[0]][1].statement,
                "status": "uncertain",
                "explanation": "The cited observations do not establish two incompatible accounts of the same fact.",
            })
        verified[number] = finding

    # Keep original leads visible when no connection can be recovered.
    covered = {key for item in verified.values() for key in item.onset + item.developments}
    findings = []
    for number, item in enumerate(analysis.findings, 1):
        if number in verified:
            findings.append(verified[number])
            continue
        for key in item.onset:
            _, observation = indexed[key]
            if key in covered or observation.kind not in {"commitment", "unsettled_event", "planned"}:
                continue
            findings.append(ReviewedCandidate(
                title=observation.statement,
                status="uncertain",
                explanation="This recap records the lead. Its connection to the other proposed passages is unverified.",
                onset=[key],
                developments=[],
            ))
            covered.add(key)
    return HistoricalResult(findings=findings)


def _bind_link_decisions(candidates, review):
    decisions = {decision.finding: decision for decision in review.decisions}
    if len(decisions) != len(review.decisions) or decisions.keys() != candidates.keys():
        raise ApplicationStateConflictError("An evidence check returned an invalid finding reference. Resume to retry.")
    for key, decision in decisions.items():
        repair = decision.repair
        original = candidates[key]
        if repair is not None and (
            decision.supported or len(set(repair.onset + repair.developments)) < 2
            or not set(repair.onset) <= set(original.onset)
            or not set(repair.developments) <= set(original.developments)
        ):
            # Reject this proposed connection. Other verified findings can still be saved,
            # and the original, individually evidenced leads can remain uncertain.
            decisions[key] = LinkDecision(finding=key, supported=False)
            continue
        comparison = decision.comparison
        if comparison is not None:
            selected = original if decision.supported else repair
            accounts = {comparison.first.observation, comparison.second.observation}
            if (selected is None or selected.status not in {"conflict", "uncertain"}
                    or len(accounts) != 2 or not accounts <= set(selected.onset + selected.developments)):
                decisions[key] = LinkDecision(finding=key, supported=False)
    return decisions


def _review_links(cur, world_id, scan, rows, *, infer, authorize):
    from apps.live_control_server.services.loose_end_history_model import REVIEW_LINKS

    analysis = HistoricalAnalysis.model_validate(scan["synthesis_draft"])
    candidates = _findings_to_review(analysis)
    indexed = _indexed_observations(rows)
    packet = _review_packet(cur, world_id, indexed, candidates)
    review, usage = infer(HistoricalLinkReview, REVIEW_LINKS, packet, authorize=authorize)
    decisions = _bind_link_decisions(candidates, review)
    verified = _reviewed_analysis(analysis, indexed, decisions)
    verified = _ground_findings(verified, indexed, ScanCoverage.model_validate(scan["coverage"]))
    cur.execute("""
        UPDATE loose_ends.history_scan SET synthesis_draft = NULL, result = %s, link_review_usage = %s
        WHERE world_id = %s AND scan_id = %s
    """, (Jsonb(verified.model_dump(mode="json", exclude_none=True)), Jsonb(usage), world_id, scan["scan_id"]))


def advance_history_scan(world_id: str, scan_id: UUID, *, owner_subject: str | None, authorize, infer) -> HistoryScan:
    key = world_id, scan_id
    try:
        with checked_unit_of_work() as conn, conn.cursor(row_factory=dict_row) as cur:
            _require_world(cur, world_id, owner_subject)
            scan = _scan(cur, *key, lock=True)
            rows = _sources(cur, *key)

            def admit():
                authorize()
                cur.execute("SELECT workspace.check_world_write(%s, false)", (world_id,))
                _require_visible(cur, world_id, rows)

            admit()
            next_source = next((row for row in rows if row["extraction"] is None), None)
            if scan["result"] is None:
                if next_source is not None:
                    _extract(cur, world_id, scan, next_source, infer=infer, authorize=admit)
                elif scan["synthesis_draft"] is not None:
                    _review_links(cur, world_id, scan, rows, infer=infer, authorize=admit)
                else:
                    _synthesize(cur, world_id, scan, rows, infer=infer, authorize=admit)
            admit()
            return _readback(cur, world_id, _scan(cur, *key), _sources(cur, *key))
    except (LockNotAvailable, ObjectNotInPrerequisiteState) as exc:
        raise ApplicationStateConflictError("The historical scan has a concurrent operation. Resume to read its progress.") from exc
