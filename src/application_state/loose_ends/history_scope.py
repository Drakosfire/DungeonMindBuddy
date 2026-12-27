"""Read a GM's ordered range of committed recap passages at one App snapshot."""

from collections import Counter
import json
from typing import Annotated
from uuid import UUID

from psycopg.rows import dict_row
from pydantic import BaseModel, Field, StringConstraints, model_validator

from application_state.content.pages import page_read_snapshot
from application_state.content.types import sha256_utf8
from application_state.errors import (
    ApplicationStateConflictError, ApplicationStateIntegrityError, ApplicationStateValidationError,
)

from .service import _require_world
from .types import LedgerInput

CampaignId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")]
SessionNumber = Annotated[int, Field(ge=1, le=2147483647, strict=True)]
Passage = Annotated[str, StringConstraints(pattern=r"^[^\x00]*\S[^\x00]*$")]

_RECAPS = """
    FROM content.work_object page
    JOIN content.page_metadata metadata USING (work_object_id)
    JOIN content.work_revision revision
      ON revision.work_revision_id = page.current_revision_id
     AND revision.work_object_id = page.work_object_id
     AND revision.world_id = page.world_id
"""
_AUTHORIZED = """
    WHERE page.world_id = %s AND page.kind = 'worldbuilding_source' AND page.status = 'active'
      AND metadata.document_class = 'recap'
      AND metadata.recap_campaign_id IS NOT NULL AND metadata.recap_session IS NOT NULL
      AND (page.campaign_id IS NULL OR page.campaign_id IN (page.world_id, metadata.recap_campaign_id))
      AND metadata.visibility_state IN ('internal', 'player_safe')
      AND metadata.authority_state IN ('draft', 'reviewed', 'canonical')
"""
_IDENTITIES = """
    page.work_object_id AS document_id, page.title, revision.work_revision_id, revision.revision_n,
    metadata.recap_campaign_id AS campaign_id, metadata.recap_session AS session
"""


class CampaignRange(LedgerInput):
    campaign_id: CampaignId
    first_session: SessionNumber
    last_session: SessionNumber

    @model_validator(mode="after")
    def ordered_sessions(self):
        if self.last_session < self.first_session:
            raise ValueError("The last session must follow or equal the first session.")
        return self


class PassageCutoff(LedgerInput):
    document_id: UUID
    work_revision_id: UUID
    through: Passage


class HistoryScope(LedgerInput):
    campaigns: Annotated[list[CampaignRange], Field(min_length=1)]
    cutoff: PassageCutoff | None = None

    @model_validator(mode="after")
    def distinct_campaigns(self):
        if len({item.campaign_id for item in self.campaigns}) != len(self.campaigns):
            raise ValueError("Choose one ordered range for each campaign.")
        return self


class RecapReference(BaseModel):
    document_id: UUID
    title: str
    work_revision_id: UUID
    revision_n: int
    campaign_id: str
    session: int


class CampaignScanReference(BaseModel):
    scan_id: UUID
    complete: bool


class CatalogRecap(RecapReference):
    scanned: bool
    saved_scan: CampaignScanReference | None = None


class ScopedRecap(RecapReference):
    included_text: str
    clipped: bool = False


class MissingRange(BaseModel):
    first_session: int
    last_session: int


class Coverage(BaseModel):
    campaign: CampaignRange
    gaps: list[MissingRange]
    unsequenced_sessions: list[int]
    recaps: list[ScopedRecap]


class ScopeReview(BaseModel):
    campaigns: list[Coverage]
    excluded_final_recaps: int
    review_digest: str


def list_scope_recaps(world_id: str, *, owner_subject: str | None) -> list[CatalogRecap]:
    with page_read_snapshot() as conn, conn.cursor(row_factory=dict_row) as cur:
        _require_world(cur, world_id, owner_subject)
        cur.execute("SELECT " + _IDENTITIES + """, EXISTS (
            SELECT 1 FROM loose_ends.recap_observations observed
            WHERE observed.world_id = page.world_id
              AND observed.work_revision_id = revision.work_revision_id
              AND observed.included_sha256 = revision.content_sha256
        ) AS scanned
        """ + _RECAPS + _AUTHORIZED + " ORDER BY campaign_id, session, document_id", (world_id,))
        recaps = cur.fetchall()
        if not recaps:
            return []
        cur.execute("""
            SELECT DISTINCT ON (campaign_id)
              coverage #>> '{campaigns,0,campaign,campaign_id}' AS campaign_id,
              scan.scan_id, result IS NOT NULL AS complete
            FROM loose_ends.history_scan scan
            JOIN LATERAL (
                SELECT max((source.reference ->> 'session')::int) AS final_session, count(*) AS recap_count
                FROM loose_ends.history_source source
                WHERE source.world_id = scan.world_id AND source.scan_id = scan.scan_id
            ) admitted ON admitted.final_session IS NOT NULL
            WHERE scan.world_id = %s AND question = '' AND coverage ->> 'boundary' IS NULL
              AND jsonb_array_length(coverage -> 'campaigns') = 1
              AND coverage #>> '{campaigns,0,campaign,first_session}' = '1'
            ORDER BY campaign_id, admitted.final_session DESC, admitted.recap_count DESC,
                     scan.created_at DESC, scan.scan_id DESC
            """, (world_id,))
        saved = {row["campaign_id"]: CampaignScanReference.model_validate(row) for row in cur.fetchall()}
        return [CatalogRecap.model_validate(row | {"saved_scan": saved.get(row["campaign_id"])}) for row in recaps]


def _read_scope(cur, world_id: str, scope: HistoryScope):
    ranges = scope.campaigns
    cur.execute(
        "SELECT " + _IDENTITIES + _RECAPS +
        """
        JOIN unnest(%s::text[], %s::int[], %s::int[]) WITH ORDINALITY
          AS selected(campaign_id, first_session, last_session, position)
          ON selected.campaign_id = metadata.recap_campaign_id
         AND metadata.recap_session BETWEEN selected.first_session AND selected.last_session
        """ + _AUTHORIZED + " ORDER BY selected.position, session, document_id",
        ([item.campaign_id for item in ranges], [item.first_session for item in ranges],
         [item.last_session for item in ranges], world_id),
    )
    return cur.fetchall()


def _missing(ranges: CampaignRange, sessions: Counter[int]) -> list[MissingRange]:
    gaps = []
    first = ranges.first_session
    for session in sorted(sessions):
        if first < session:
            gaps.append(MissingRange(first_session=first, last_session=session - 1))
        first = session + 1
    if first <= ranges.last_session:
        gaps.append(MissingRange(first_session=first, last_session=ranges.last_session))
    return gaps


def _verified_markdown(row) -> str:
    markdown = row["markdown"]
    if sha256_utf8(markdown) != row["content_sha256"]:
        raise ApplicationStateIntegrityError("A saved recap failed its revision check.")
    return markdown


def _clip(markdown: str, cutoff: PassageCutoff) -> str:
    at = markdown.find(cutoff.through)
    if at < 0:
        raise ApplicationStateValidationError("Enter an exact passage from the selected saved recap.")
    if markdown.find(cutoff.through, at + 1) >= 0:
        raise ApplicationStateValidationError("This passage occurs more than once. Enter a longer exact passage.")
    return markdown[:at + len(cutoff.through)]


def review_history_scope(world_id: str, scope: HistoryScope, *, owner_subject: str | None) -> ScopeReview:
    cutoff = scope.cutoff
    final = scope.campaigns[-1]
    with page_read_snapshot() as conn, conn.cursor(row_factory=dict_row) as cur:
        _require_world(cur, world_id, owner_subject)
        rows = _read_scope(cur, world_id, scope)
        terminal = [row for row in rows if row["campaign_id"] == final.campaign_id and row["session"] == final.last_session]
        if cutoff and not any(
            row["document_id"] == cutoff.document_id and row["work_revision_id"] == cutoff.work_revision_id
            for row in terminal
        ):
            raise ApplicationStateConflictError("Choose a current saved recap at the final session of the scope.")

        omitted = {row["document_id"] for row in terminal if cutoff and row["document_id"] != cutoff.document_id}
        admitted = [row for row in rows if row["document_id"] not in omitted]
        cur.execute("""
            SELECT work_revision_id, markdown, content_sha256 FROM content.work_revision
            WHERE world_id = %s AND work_revision_id = ANY(%s::uuid[])
            """, (world_id, [row["work_revision_id"] for row in admitted]))
        revisions = {row["work_revision_id"]: row for row in cur.fetchall()}

    selected: dict[str, list[ScopedRecap]] = {item.campaign_id: [] for item in scope.campaigns}
    for row in admitted:
        recap = RecapReference.model_validate(row)
        revision = revisions.get(recap.work_revision_id)
        if revision is None:
            raise ApplicationStateIntegrityError("A selected recap revision is unavailable.")
        markdown = _verified_markdown(revision)
        included = _clip(markdown, cutoff) if cutoff and cutoff.document_id == recap.document_id else markdown
        selected[recap.campaign_id].append(ScopedRecap(
            **recap.model_dump(), included_text=included, clipped=len(included) < len(markdown),
        ))

    coverage = []
    for campaign in scope.campaigns:
        recaps = selected[campaign.campaign_id]
        sessions = Counter(item.session for item in recaps)
        coverage.append(Coverage(
            campaign=campaign, gaps=_missing(campaign, sessions), recaps=recaps,
            unsequenced_sessions=[session for session, count in sessions.items() if count > 1],
        ))
    digest = sha256_utf8(json.dumps({
        "scope": scope.model_dump(mode="json"),
        "coverage": [item.model_dump(mode="json") for item in coverage],
        "excluded_final_recaps": len(omitted),
    }, sort_keys=True, ensure_ascii=False, separators=(",", ":")))
    return ScopeReview(campaigns=coverage, excluded_final_recaps=len(omitted), review_digest=digest)
