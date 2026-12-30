"""First Adventure save from a bound Build revision in the World turn transaction."""
from typing import Literal
from uuid import UUID, uuid5

from pydantic import Field

from application_state.content import repository, service
from application_state.content.types import WorkObject, sha256_utf8
from application_state.errors import ApplicationStateConflictError as Conflict
from .action_change import MarkerScene
from .collaboration import Closed
from .document_receipt import PlanVersion, Version


class NewAdventure(Closed):
    world_id: str
    title: str = Field(min_length=1, max_length=240)
    source: Version
    selector: Literal["named", "previous"]
    observed: UUID | None


class Created(Closed):
    turn_id: UUID
    conversation_id: UUID
    actor_key: str
    before: None
    after: PlanVersion
    source: Version
    plan_scene_id: MarkerScene
    inverse: Literal[False]


class Archive(Closed):
    turn_id: UUID
    before: PlanVersion
    discarded_revision: int = Field(strict=True, gt=0)
    inverse: Literal[True] = True


def document_id(turn, source):
    # The immutable allocation binds the exact originating revision even after later edits.
    return uuid5(turn, f"create:world-plan:{source.document_id}:{source.work_revision_id}")


def beat_id(turn):
    return f"beat:{uuid5(turn, 'spine').hex}"


def check_cards(turn, markdown):
    from apps.live_control_server.services.plan_scene_location import outline

    cards = outline(markdown)
    if (len(cards) < 2 or cards[0].identity != beat_id(turn)
            or any(c.parent != beat_id(turn) or c.identity != f"scene:{uuid5(turn, f'scene:{i}').hex}"
                   for i, c in enumerate(cards[1:]))):
        raise Conflict("Adventure has unbound cards")
    return cards[1].identity


def exists(conn, target):
    return any(title.strip().casefold() == target.title.strip().casefold()
               for _, title, _ in repository.list_world_plan_options(conn, world_id=target.world_id))


def resolve_outline(conn, turn, actor, observed, *, previous):
    from .document_destination import _resolve
    return _resolve(conn, turn, actor, observed, selector="previous" if previous else None,
                    undo=False, outline=True)


def create(conn, turn, actor, target, markdown):

    if (target.title != target.title.strip() or any(ord(c) < 32 for c in target.title)
            or target.world_id != turn.world_id or exists(conn, target)
            or resolve_outline(conn, turn, actor, target.observed, previous=target.selector == "previous")[:2] != (target.selector, target.source)):
        raise Conflict("Adventure destination or source changed")
    scene = check_cards(turn.turn_id, markdown)
    ident = document_id(turn.turn_id, target.source)
    now = repository.now_utc()
    repository.insert_work_object(conn, WorkObject(
        kind="plan", work_object_id=ident, world_id=turn.world_id, title=target.title, status="active",
        campaign_id=None, target_session=None, target_relpath=None, current_revision_id=None,
        object_revision=1, created_at=now, updated_at=now))
    service.commit_plan_in_connection(conn, str(ident), markdown, expected_revision=1, expected_world_id=turn.world_id)
    saved = PlanVersion.locked(conn, turn.world_id, ident)
    if sum(t.casefold() == target.title.casefold() for _, t, _ in repository.list_world_plan_options(
            conn, world_id=turn.world_id)) != 1:
        raise Conflict("Adventure title now ambiguous")
    if saved.content_sha256 != sha256_utf8(markdown) or saved.title != target.title:
        raise Conflict("Adventure differs from requested cards")
    return Created(turn_id=turn.turn_id, actor_key=actor, conversation_id=turn.conversation_id, before=None,
                   after=saved, source=target.source, plan_scene_id=scene, inverse=False)


def archive(conn, turn, current):
    obj = repository.lock_work_object(conn, current.document_id)
    if (not obj or obj.current_revision_id != current.work_revision_id
            or obj.kind != "plan" or obj.status != "active" or obj.world_id != current.world_id):
        raise Conflict("Adventure changed")
    if conn.execute("""SELECT 1 FROM play.run WHERE playable_work_object_id=%s
            UNION ALL SELECT 1 FROM combat.scene_template WHERE document_id=%s LIMIT 1""",
            (current.document_id, current.document_id)).fetchone():
        raise Conflict("Adventure already used in play or encounter preparation")
    version = current.object_revision + 1
    result = repository.update_work_object(conn, obj.model_copy(update={
        "status": "discarded", "object_revision": version, "updated_at": repository.now_utc()}),
        expected_object_revision=current.object_revision)
    if not result or result.status != "discarded":
        raise Conflict("Could not archive Adventure")
    return Archive(turn_id=turn, before=current, discarded_revision=version)
