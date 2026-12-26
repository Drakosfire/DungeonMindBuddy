"""Private Adventure tracking contracts."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StringConstraints

Status = Literal["open", "parked", "dismissed", "closed", "merged"]
DecisionAction = Literal["track", "set_aside", "dismiss", "close", "reopen"]
Surface = Literal["prep", "run"]
SCENE_PATTERN = r"^scene:[a-z0-9][a-z0-9._-]{0,127}$"
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300, pattern=r"^[^\x00]*$")]
Title = Annotated[ShortText, Field(min_length=1)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=6000, pattern=r"^[^\x00]*$")]
Reason = Annotated[Note, Field(min_length=1)]
Excerpt = Annotated[str, StringConstraints(min_length=1, max_length=12000, pattern=r"^[^\x00]*\S[^\x00]*$")]
Version = Annotated[int, Field(strict=True, ge=1)]


class LedgerInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SceneContext(LedgerInput):
    surface: Surface
    work_id: UUID
    scene_id: Annotated[str, StringConstraints(pattern=SCENE_PATTERN)]
    source_revision: StrictInt | UUID
    source_digest: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")] | None = None


class ThreadText(LedgerInput):
    title: Title
    description: Note = ""
    actors: ShortText = ""
    scope_label: ShortText = ""


class Create(ThreadText):
    action: Literal["create"]
    thread_id: UUID


class Edit(ThreadText):
    action: Literal["edit"]
    thread_id: UUID
    version: Version


class Decide(LedgerInput):
    action: DecisionAction
    thread_id: UUID
    version: Version
    reason: Note = ""


class AttachEvidence(LedgerInput):
    action: Literal["attach_evidence"]
    thread_id: UUID
    version: Version
    source_label: Title
    excerpt: Excerpt


class Split(LedgerInput):
    action: Literal["split"]
    thread_id: UUID
    version: Version
    remaining: ThreadText
    new_thread_id: UUID
    separated: ThreadText
    reason: Note = ""


class Merge(LedgerInput):
    action: Literal["merge"]
    thread_id: UUID
    version: Version
    source_id: UUID
    source_version: Version
    reason: Reason


Command = Annotated[Create | Edit | Decide | AttachEvidence | Split | Merge, Field(discriminator="action")]


class Thread(ThreadText):
    thread_id: UUID
    status: Status
    version: int
    updated_at: datetime


class Decision(BaseModel):
    version: int
    action: str
    actor: str
    previous_status: Status | None
    status: Status
    reason: str
    related_thread_id: UUID | None
    decided_at: datetime


class ManualEvidence(BaseModel):
    evidence_id: UUID
    source_label: str
    excerpt: str


class Detail(BaseModel):
    thread: Thread
    history: list[Decision]
    manual_evidence: list[ManualEvidence]
