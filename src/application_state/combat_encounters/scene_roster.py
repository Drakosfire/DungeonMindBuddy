"""Resolve explicit Adventure roster selections without granting write authority."""

from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass
from uuid import UUID
from typing import Literal
from hashlib import sha256

from pydantic import BaseModel, ConfigDict, Field, model_validator

from application_state.combat_encounters import adoption, scene_templates
from application_state.combat_encounters.scene_template_types import (
    PlanScenePin,
    SceneTemplateBinding,
)
from application_state.combat_encounters.service import _world_id
from application_state.combat_encounters.types import SavedCombatMechanicsSnapshot
from application_state.content.playable_admission import admit_playable_revision
from application_state.errors import ApplicationStateConflictError
from application_state.world_mechanics.types import MechanicsLocator
from apps.live_control_server.services import combat_mechanics
from apps.live_control_server.services.plan_playable_body_target import (
    PlayableBodyTargetError,
    PlayableTarget,
    selected_playable_source_for_read,
)


class EditedActorRemovalConflict(ApplicationStateConflictError):
    """The requested count cannot keep all manually edited actors."""


class _Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ExpectedEncounter(_Frozen):
    encounter_id: UUID
    revision: int = Field(strict=True, gt=0)


class SceneRosterRow(_Frozen):
    """Half-open Unicode offsets in the saved canonical playable body."""

    draft_id: UUID
    locator: MechanicsLocator
    count: int = Field(strict=True, ge=1, le=100)
    start: int = Field(strict=True, ge=0, lt=8000)
    end: int = Field(strict=True, gt=0, le=8000)
    quote: str = Field(min_length=1, max_length=8000)


class PrepareSceneRosterRequest(_Frozen):
    operation_id: UUID
    pin: PlanScenePin
    body_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    title: str = Field(min_length=1, max_length=160)
    expected: ExpectedEncounter | None
    rows: tuple[SceneRosterRow, ...] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def check_rows(self):
        if (
            not self.title.strip()
            or self.title != self.title.strip()
            or sum(row.count for row in self.rows) > 100
        ):
            raise ValueError("Require a title and at most 100 combatants")
        if len({r.locator.statblock_id for r in self.rows}) != len(self.rows):
            raise ValueError("Specify each saved statblock once")
        end = 0
        for row in sorted(self.rows, key=lambda item: item.start):
            if (
                row.start < end
                or row.end - row.start != len(row.quote)
                or not row.quote.strip()
            ):
                raise ValueError("Use separate exact card passages for roster rows")
            end = row.end
        return self


def roster_body(markdown: str, scene_id: str) -> str:
    """Read just the committed card, with one terminal LF and no edge blank lines."""
    raw = selected_playable_source_for_read(markdown, PlayableTarget("scene", scene_id))
    return raw.strip("\n") + "\n"


def verify_card(conn, world_id, request):
    """Hold the document lock through the caller's transaction."""
    pin = request.pin
    admitted = admit_playable_revision(
        conn,
        pin.document_id,
        pin.revision_n,
        pin.content_sha256,
        expected_world_id=world_id,
        require_current=True,
        require_clean=True,
    )
    revision = admitted.work_revision
    if (
        admitted.work_object.kind != "plan"
        or revision.work_revision_id != pin.work_revision_id
    ):
        raise ApplicationStateConflictError(
            "Reopen the saved Adventure before preparing combat"
        )
    if pin.scene_id not in scene_templates._scene_ids(revision.markdown):
        raise ApplicationStateConflictError(
            "The selected card is no longer in this Adventure"
        )
    try:
        body = roster_body(revision.markdown, pin.scene_id)
    except PlayableBodyTargetError as exc:
        raise ApplicationStateConflictError(
            "Cannot verify the saved card body"
        ) from exc
    if request.body_sha256 != sha256(body.encode()).hexdigest() or any(
        body[row.start : row.end] != row.quote for row in request.rows
    ):
        raise ApplicationStateConflictError(
            "Roster passages do not match the saved card"
        )


@dataclass(frozen=True)
class ResolvedRow:
    name: str
    count: int
    ac: int
    hp: int
    snapshot: SavedCombatMechanicsSnapshot
    origin: MechanicsLocator


@contextmanager
def verified_sources(
    *, world_id: str, request: PrepareSceneRosterRequest, authorize: Callable[[], None]
):
    """Fetch exact resources before APP locks. Hold their draft guard through commit."""
    _world_id(world_id)
    authorize()
    drafts, resolved = [], []
    for row in request.rows:
        draft, origin, snapshot = combat_mechanics.prepare_saved_override(
            world_id=world_id,
            draft_id=row.draft_id,
            locator=row.locator,
        )
        if (
            draft.threat_kind != "creature"
            or snapshot.managed_world_id != world_id
            or (snapshot.draft_id != row.draft_id or snapshot.locator != row.locator)
        ):
            raise ApplicationStateConflictError(
                "Choose a saved creature from this World"
            )
        name = snapshot.resource["definition"]["identity"]["name"]
        ac, hp = adoption.numeric_defaults(snapshot)
        if not name.strip() or ac is None or hp is None or hp < 1:
            raise ApplicationStateConflictError(
                "Saved creature needs a name, numeric AC and positive HP"
            )
        drafts.append(draft)
        resolved.append(ResolvedRow(name, row.count, ac, hp, snapshot, origin))
    with combat_mechanics.accepted_drafts_guard(drafts):
        authorize()
        yield tuple(resolved)


class PrepareSceneRosterResult(_Frozen):
    binding: SceneTemplateBinding
    encounter_id: UUID
    revision: int = Field(gt=0)
    roster_count: int = Field(ge=1, le=100)
    outcome: Literal["created", "updated", "reused"]


def prepare_scene_roster(
    *, world_id: str, request: PrepareSceneRosterRequest, authorize: Callable[[], None]
) -> PrepareSceneRosterResult:
    """Commit a server-selected roster, or replay its original receipt."""
    from .scene_roster_store import prepare

    checked = PrepareSceneRosterRequest.model_validate(
        request.model_dump(mode="python")
    )
    return prepare(_world_id(world_id), checked, authorize)
