"""One occurrence per played encounter. Stable across GM corrections and stream resets."""

from uuid import UUID
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

Key = Annotated[str, Field(min_length=1, max_length=256, pattern=r"\S")]
Session = Annotated[int, Field(strict=True, ge=1, le=9999)]


class Closed(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Continuation(Closed):
    campaign: Key
    through: Session


class Position(Closed):
    native_world_id: Key
    binding_version: int = Field(strict=True, ge=1)
    graph_revision: Key
    campaign: Key = Field(max_length=128)
    session: Session
    relation: Literal["session", "during", "after", "start", "end"]
    event: Key | None = None
    location: Key | None = None
    prior: Continuation | None = None

    @model_validator(mode="after")
    def valid(self):
        if (self.relation in ("during", "after")) != bool(self.event):
            raise ValueError("Choose one occurrence for a relative position")
        if self.prior and self.prior.campaign == self.campaign:
            raise ValueError("A timeline cannot continue itself")
        return self


class Placement(Position):
    timeline: Key
    prior_timeline: Key | None = None
    witness: Key | None = None
    label: Key | None = None
    place: Key | None = None


class RunEncounterScope(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    run_id: UUID
    scene_id: str = Field(pattern=r"^scene:[A-Za-z0-9][A-Za-z0-9._:-]*$")

class Assign(Closed):
    run: RunEncounterScope | None = None
    expected_revision: int = Field(strict=True, ge=1)
    position: Position
