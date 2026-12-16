"""The verified difference shown in history. Never an execution request."""
from uuid import UUID

from pydantic import Field, model_validator

from .collaboration import Closed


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
