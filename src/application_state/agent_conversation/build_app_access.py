"""The ordinary Build World access check for pending App operations."""

from dataclasses import dataclass
from typing import Callable

from .build_related_pages import PagePointer, PageReference


@dataclass(frozen=True, slots=True)
class PendingBuildWorldAccess:
    world_id: str
    authorize_world: Callable[[str], None]

    def __post_init__(self):
        if not isinstance(self.world_id, str) or not self.world_id or not callable(self.authorize_world):
            raise ValueError('Pending Build requires its actual live World authorization owner')

    def __call__(self, _conn, turn, pages):
        if turn.world_id != self.world_id or self.authorize_world(self.world_id) is not None:
            return False
        if pages is None:
            return True
        if type(pages) not in (tuple, list) or any(type(page) not in (PagePointer, PageReference) for page in pages):
            return False
        return all(page.world_id == self.world_id for page in pages)
