"""The verified difference shown in history. Never an execution request."""
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from .collaboration import Closed


MarkerScene = Annotated[str, Field(pattern=r"^scene:[a-z0-9][a-z0-9._-]{0,127}$")]


class InverseReceipt(Closed):
    operation_id: UUID
    receipt: str = Field(min_length=1)


class VerifiedChange(Closed):
    """Display only. Neither side grants authority to repeat or reverse an operation."""
    before: str | None
    after: str = Field(min_length=1)
    undo: InverseReceipt | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def require_difference(self):
        if not self.after.strip() or self.before == self.after:
            raise ValueError("Expected a visible change")
        return self


class SavedLooseEnd(Closed):
    turn_id: UUID
    effect_id: UUID
    action: Literal["pin", "track"]
    title: str
    playable_id: UUID | None
    scene_id: MarkerScene | None
    change: VerifiedChange

    @model_validator(mode="after")
    def require_target(self):
        if (self.effect_id != self.turn_id or not self.title.strip()
                or (self.action == "pin") != (self.playable_id is not None and self.scene_id is not None)
                or (self.playable_id is None) != (self.scene_id is None)):
            raise ValueError("The Loose Ends effect must match its turn and selected target")
        return self


class DocumentReversal(Closed):
    turn_id: UUID
    original: UUID
    document_id: UUID
    inverse: InverseReceipt
    change: VerifiedChange


class SavedDocument(Closed):
    plan_scene_id: MarkerScene | None = Field(default=None, exclude_if=lambda value: value is None)
    turn_id: UUID
    document_id: UUID
    title: str
    work_revision_id: UUID
    change: VerifiedChange


class PreparedRoster(Closed):
    """Display coordinates of the historical result, never a preparation command."""

    turn_id: UUID
    document_id: UUID
    scene_id: str = Field(pattern=r"^scene:[a-zA-Z0-9][a-zA-Z0-9._:-]*$")
    encounter_id: UUID
    revision: int = Field(strict=True, gt=0)
    roster_count: int = Field(strict=True, ge=1, le=100)
    outcome: Literal["created", "updated", "reused"]

    @property
    def change(self) -> VerifiedChange:
        noun = "combatant" if self.roster_count == 1 else "combatants"
        return VerifiedChange(before=None, after=f"Combat {self.outcome} with {self.roster_count} {noun}.")


class SavedDraftEdit(Closed):
    """The original answer owns the numbered editor. The instruction owns Undo."""
    kind: Literal["chat_draft"]
    turn_id: UUID
    producer_turn_id: UUID
    draft_number: int = Field(strict=True, gt=0, le=2147483647)
    revision: int = Field(strict=True, gt=0)
    change: VerifiedChange

    @model_validator(mode="after")
    def require_edit(self):
        if self.producer_turn_id == self.turn_id or not self.change.before:
            raise ValueError("Draft edit needs a previous answer and version")
        return self


class SavedPlayEdit(Closed):
    """Historical field coordinates only. The journal keeps the inverse text."""
    kind: Literal["play_field"]
    turn_id: UUID
    run_id: UUID
    field: Literal["scene_note", "closing_reflections"]
    scene_id: MarkerScene | None
    run_revision: int = Field(strict=True, gt=0)
    review_revision: int = Field(strict=True, ge=0)
    change: VerifiedChange

    @model_validator(mode="after")
    def validate_field(self):
        if ((self.field == "scene_note") != (self.scene_id is not None)
                or not self.change.before or (self.field == "closing_reflections" and self.review_revision < 2)):
            raise ValueError("Expected a saved Play field change")
        return self


class SavedCombatEdit(Closed):
    """Historical coordinates. The private receipt retains the original prose."""
    kind: Literal["combat_note"]
    turn_id: UUID
    encounter_id: UUID
    participant_id: str = Field(min_length=1, max_length=128)
    field: Literal["notes"]
    revision: int = Field(strict=True, ge=2)
    change: VerifiedChange

    @model_validator(mode="after")
    def require_edit(self):
        if not self.change.before:
            raise ValueError("Expected an existing Combat participant")
        return self
