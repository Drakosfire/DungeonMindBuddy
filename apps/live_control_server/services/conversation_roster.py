"""Read one original Adventure card for a preparation decision. No write authority."""
from types import SimpleNamespace

from application_state.agent_conversation.types import DiscussionOriginWorkV1
from application_state.combat_encounters import scene_templates
from application_state.combat_encounters.scene_roster import ExpectedEncounter, PlanScenePin, roster_body
from application_state.content.playable_admission import admit_playable_revision
from application_state.errors import ApplicationStateConflictError
from application_state.unit_of_work import checked_unit_of_work
from apps.live_control_server.config import artifact_data_root, repo_root

from .play_run_edition_structure import parse_playable_structure
from .roster_selection import select_roster
from .statblock_saved_revision import iter_saved_mechanics


def _card(world_id, origin):
    if not isinstance(origin, DiscussionOriginWorkV1):
        raise ValueError("Missing Adventure origin")
    origin.validate_origin("plan")
    target = origin.playable_target
    if target is None or target.kind != "scene":
        raise ValueError("No focused Adventure scene")
    work = origin.work
    # Release document locks before accessing mechanics or either provider.
    with checked_unit_of_work() as conn:
        conn.execute("SET LOCAL lock_timeout = '250ms'")
        admitted = admit_playable_revision(conn, work.object_id, work.expected_revision_n,
            work.expected_content_sha256, expected_world_id=world_id, require_current=True, require_clean=True)
        obj = admitted.work_object
        revision = admitted.work_revision
        if obj.kind != "plan" or obj.object_revision != work.expected_revision:
            raise ApplicationStateConflictError("Adventure revision changed")
    title = parse_playable_structure(revision.markdown).scene_labels().get(target.id)
    if not title or not title.strip():
        raise ApplicationStateConflictError("The original card is unavailable")
    pin = PlanScenePin(document_id=obj.work_object_id, scene_id=target.id, revision_n=revision.revision_n,
                       work_revision_id=revision.work_revision_id, content_sha256=revision.content_sha256)
    return pin, title.strip(), roster_body(revision.markdown, pin.scene_id)


async def select_card_roster(action, *, world_id, origin, operation_id, authorize, saved_scene=None):
    """Caller supplies the admitted origin and checks current GM access, including before dispatch."""
    def check():
        if authorize(world_id) is not None:
            raise ApplicationStateConflictError("Adventure access changed")

    def renew():
        action.renew()
        check()

    check()
    pin, title, body = _card(world_id, origin)
    if saved_scene and not saved_scene.matches(pin):
        raise ApplicationStateConflictError("Adventure save receipt changed")
    check()
    with checked_unit_of_work() as conn:
        conn.execute("SET LOCAL lock_timeout = '250ms'")
        scene = scene_templates.read_in_transaction(conn, world_id=world_id, document_id=pin.document_id,
                                                    scene_id=pin.scene_id)
    expected = None
    if scene is not None:
        if (not scene.scene_present or scene.binding.world_id != world_id
                or scene.binding.origin.document_id != pin.document_id or scene.binding.origin.scene_id != pin.scene_id
                or scene.encounter.encounter_id != scene.binding.encounter_id or scene.encounter.world_id != world_id):
            raise ApplicationStateConflictError("The linked card is unavailable")
        expected = ExpectedEncounter(encounter_id=scene.encounter.encounter_id, revision=scene.encounter.revision)
    check()
    mechanics = iter_saved_mechanics(artifact_data_root(default=repo_root()), world_id=world_id)
    scoped = SimpleNamespace(calls=action.calls, transport=action.transport, trace=action.trace,
                             observe=action.observe, renew=renew)
    result = await select_roster(scoped, operation_id=operation_id, pin=pin, body=body, title=title,
                                 expected=expected, mechanics=mechanics)
    check()
    return result
