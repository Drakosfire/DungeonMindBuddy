"""Model selections use local evidence IDs. Public evidence comes from saved text."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from .history_scope import CampaignRange, HistoryScope, MissingRange, RecapReference
from .types import LedgerInput, Note, Title

OccurrenceKind = Literal[
    "commitment", "unsettled_event", "planned", "skipped", "progress", "fulfilled", "cancelled",
    "contradiction", "related_event",
]
HistoricalStatus = Literal["open", "partial", "fulfilled", "cancelled", "conflict", "uncertain"]
Text = Annotated[str, Field(min_length=1)]
LineId = Annotated[int, Field(ge=1, strict=True)]


class StartHistoryScan(LedgerInput):
    scan_id: UUID
    scope: HistoryScope
    review_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    question: Note = ""


class Occurrence(LedgerInput):
    kind: OccurrenceKind
    statement: Text
    lines: Annotated[list[LineId], Field(min_length=1)]


class RecapObservations(LedgerInput):
    observations: list[Occurrence]


class Candidate(LedgerInput):
    title: Text
    status: HistoricalStatus
    explanation: Text
    onset: Annotated[list[Text], Field(min_length=1)]
    developments: list[Text]


class HistoricalAnalysis(LedgerInput):
    findings: list[Candidate]


AccountRelation = Literal["incompatible", "unresolved", "compatible"]


class AccountClaim(LedgerInput):
    observation: Text
    claim: Text


class AccountComparison(LedgerInput):
    subject: Title
    first: AccountClaim
    second: AccountClaim
    relation: AccountRelation
    explanation: Text


class ReviewedCandidate(Candidate):
    comparison: AccountComparison | None = None


class HistoricalResult(LedgerInput):
    findings: list[ReviewedCandidate]


class LinkDecision(LedgerInput):
    finding: Annotated[int, Field(strict=True, ge=1)]
    supported: bool
    repair: Candidate | None = None
    comparison: AccountComparison | None = None


class HistoricalLinkReview(LedgerInput):
    decisions: list[LinkDecision]


class ReviewedCampaign(BaseModel):
    campaign: CampaignRange
    gaps: list[MissingRange]
    unsequenced_sessions: list[int]


class ScanBoundary(RecapReference):
    through: str


class ScanCoverage(BaseModel):
    campaigns: list[ReviewedCampaign]
    excluded_final_recaps: int
    boundary: ScanBoundary | None


class ExactEvidence(RecapReference):
    line: int
    excerpt: str


class DisplayedAccount(BaseModel):
    claim: str
    evidence: list[ExactEvidence]


class DisplayedComparison(BaseModel):
    first: DisplayedAccount
    second: DisplayedAccount
    relation: AccountRelation


class Finding(BaseModel):
    title: str
    status: HistoricalStatus
    explanation: str
    evidence: list[ExactEvidence]
    later_evidence: list[ExactEvidence]
    comparison: DisplayedComparison | None = None


class RecapPreview(BaseModel):
    statement: str
    evidence: list[ExactEvidence]


class Progress(BaseModel):
    read: int
    total: int
    reused: int
    preview: RecapPreview | None
    next_source: RecapReference | None


class HistoryScan(BaseModel):
    scan_id: UUID
    question: str
    scope: ScanCoverage
    progress: Progress
    findings: list[Finding] | None
    created_at: datetime
