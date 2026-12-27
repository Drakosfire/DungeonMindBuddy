"""Revision-bound evidence suggestions and explicit GM reviews."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from .history_scan_types import ExactEvidence
from .history_scope import RecapReference
from .types import LedgerInput, Note, Reason, ThreadText, Title, Version

SuggestionKind = Literal["new", "changed", "partial", "resolved", "conflict"]


class Proposal(LedgerInput):
    kind: SuggestionKind
    title: Title
    explanation: Reason
    thread: int | None
    observations: Annotated[list[int], Field(min_length=1)]
    earlier: list[int]
    previous_outcome: Annotated[int, Field(strict=True, ge=1)] | None = None
    qualifications: list[int] = Field(default_factory=list)


class OrdinaryProposal(Proposal):
    kind: Literal["new", "changed", "resolved", "conflict"]


class PartialProposal(Proposal):
    kind: Literal["partial"]


class RecapAnalysis(LedgerInput):
    proposals: list[OrdinaryProposal]
    partial_outcomes: list[PartialProposal] = Field(default_factory=list)


class PartialDecision(LedgerInput):
    proposal: Annotated[int, Field(strict=True, ge=1)]
    outcome: Literal["partial", "no_delivery", "unverified"]
    title: Title
    explanation: Reason
    observations: Annotated[list[int], Field(min_length=1)]
    qualifications: list[int] = Field(default_factory=list)


class PartialOutcomeReview(LedgerInput):
    decisions: list[PartialDecision]


class ReviewDecision(BaseModel):
    action: Literal["track", "link", "dismiss"]
    thread_id: UUID | None
    reason: str
    decided_at: datetime


class Suggestion(BaseModel):
    slot: int
    kind: SuggestionKind
    title: Title
    explanation: Note
    needs_refresh: bool
    thread_id: UUID | None
    evidence: list[ExactEvidence]
    review: ReviewDecision | None


class PreviousReview(BaseModel):
    revision_n: int
    title: str
    review: ReviewDecision


class RecapReview(BaseModel):
    work_id: int
    result_version: int
    source: RecapReference
    state: Literal["pending", "failed", "ready"]
    revised: bool
    suggestions: list[Suggestion]
    previous_reviews: list[PreviousReview]


class Inbox(BaseModel):
    enabled: bool
    recaps: list[RecapReview]


class Setting(LedgerInput):
    enabled: bool


class Track(ThreadText):
    action: Literal["track"]
    reason: Note = ""


class Link(LedgerInput):
    action: Literal["link"]
    thread_id: UUID
    version: Version
    reason: Note = ""


class Dismiss(LedgerInput):
    action: Literal["dismiss"]
    reason: Reason


Decision = Annotated[Track | Link | Dismiss, Field(discriminator="action")]
