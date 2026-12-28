"""Read the saved lineup identified at Send, independently of session history."""

from pydantic import BaseModel, ConfigDict, Field

from application_state.content.playable_admission import admit_playable_revision
from application_state.errors import ApplicationStateConflictError as Conflict

from . import repository, scene_templates
from .access import guard
from .scene_roster import ExpectedEncounter
from .scene_template_types import PlanScenePin
from .service import _require_integrity


class LineupChanged(Conflict):
    """The authorized encounter no longer matches the revision at Send."""


class RosterTarget(BaseModel):
    """Tracker supplies the encounter directly. Adventure also pins the original card."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    world_id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,62}$")
    encounter: ExpectedEncounter
    card: PlanScenePin | None = None


class SavedLineup(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    target: RosterTarget
    title: str
    names: tuple[str, ...]


def _linked(conn, target):
    card = target.card
    admitted = admit_playable_revision(
        conn, card.document_id, card.revision_n, card.content_sha256,
        expected_world_id=target.world_id, require_current=True, require_clean=True,
    )
    if (admitted.work_object.kind != "plan"
            or admitted.work_revision.work_revision_id != card.work_revision_id):
        raise Conflict("Adventure changed since the question was sent")
    view = scene_templates.read_in_transaction(
        conn, world_id=target.world_id, document_id=card.document_id, scene_id=card.scene_id,
    )
    if view is None or not view.scene_present:
        raise Conflict("No saved encounter on this card")
    return view.encounter


def read_saved_lineup(conn, *, world_id: str, target: RosterTarget, authorize) -> SavedLineup:
    """Caller owns the transaction. No session-run scope, lookup by name or write."""
    def check_access():
        if target.world_id != world_id or authorize(world_id) is not None:
            raise Conflict("Encounter access changed")

    check_access()
    expected = target.encounter
    keys = dict(world_id=world_id, encounter_id=expected.encounter_id)
    guard(conn, **keys)
    record = (_linked(conn, target) if target.card is not None
              else repository.get_encounter(conn, **keys, for_share=True))
    if (record is None or record.world_id != world_id
            or record.encounter_id != expected.encounter_id or record.revision != expected.revision):
        raise LineupChanged("The saved encounter is unavailable or has changed")
    _require_integrity(record)
    check_access()
    return SavedLineup(target=target, title=record.draft.title,
                       names=tuple(row.name for row in record.draft.entities))
