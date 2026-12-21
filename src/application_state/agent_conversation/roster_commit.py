"""One Adventure roster and its answer share the claimed World turn transaction."""
from dataclasses import dataclass
from typing import TYPE_CHECKING

from psycopg.rows import dict_row

from application_state.errors import ApplicationStateConflictError, ApplicationStateIntegrityError
from .action_change import PreparedRoster

if TYPE_CHECKING:
    from .conversation_objective import Dispatch
    from .types import SavedSceneReply
    from application_state.combat_encounters.scene_roster import PrepareSceneRosterRequest

KEY = "prepare_combat"
ANSWER = "Combat is ready on this Adventure card."


@dataclass(frozen=True)
class Prepare:
    dispatch: "Dispatch"
    request: "PrepareSceneRosterRequest"
    pointer_revision: int
    saved_scene: "SavedSceneReply | None" = None


def _read(conn, world, conversation, answers):
    """Use the receipt's version even if a later turn or manual edit changed the roster."""
    with conn.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(
            """SELECT r.operation_id AS turn_id, s.document_id, s.scene_id, r.encounter_id,
                      r.revision, r.roster_count, r.outcome,
                      jsonb_array_length(v.payload #> '{draft,entities}') AS saved_count,
                      COALESCE(origin.opening #>> '{execution,policy,action,intent,origin_work,work,object_id}',
                               origin.opening #>> '{execution,policy,action,intent,pending_scene,document_id}') AS document,
                      COALESCE(origin.opening #>> '{execution,policy,action,intent,origin_work,playable_target,id}',
                               origin.opening #>> '{execution,policy,action,intent,pending_scene,scene_id}') AS scene
               FROM agent.turn t
               JOIN agent.capability_claim c USING(turn_id)
               JOIN agent.objective_transition a ON a.turn_id=t.turn_id AND a.capability=c.capability
                    AND a.actor_key=c.actor_key AND a.outcome='committed'
               JOIN agent.capability_claim origin ON origin.turn_id=c.origin_turn
                    AND origin.capability=c.capability AND origin.actor_key=c.actor_key
               JOIN agent.turn o ON o.turn_id=origin.turn_id AND o.world_id=t.world_id
                    AND o.conversation_id=t.conversation_id AND o.surface_id='plan'
               JOIN combat.scene_roster_receipt r ON r.operation_id=t.turn_id
               JOIN combat.scene_template s ON s.encounter_id=r.encounter_id AND s.world_id=t.world_id
               JOIN combat.scene_template_version v ON v.encounter_id=r.encounter_id AND v.revision=r.revision
                    AND v.payload->>'world_id'=t.world_id AND v.payload->>'revision'=r.revision::text
                    AND v.payload->>'encounter_id'=r.encounter_id::text
               WHERE t.world_id=%s AND t.conversation_id=%s AND t.turn_id=ANY(%s)
                 AND c.capability=%s AND c.grant_basis='instruction'""",
            (world, conversation, list(answers), KEY),
        ).fetchall()
    receipts = {}
    for row in rows:
        if (row.pop("saved_count") != row["roster_count"]
                or row.pop("document") != str(row["document_id"]) or row.pop("scene") != row["scene_id"]
                or answers[row["turn_id"]] != ANSWER):
            raise ApplicationStateIntegrityError("Combat preparation differs from its original turn")
        receipts[row["turn_id"]] = PreparedRoster.model_validate(row)
    return receipts


def _commit(conn, turn, command, subject, answer):
    from application_state.combat_encounters.scene_roster_store import prepare_in_transaction
    from application_state.content.repository import get_work_object
    from .conversation_objective import actor_key
    from .repository import get_world_state
    from .types import DiscussionOriginWorkV1, PendingSceneSave, SavedSceneReply

    request = command.request
    pin = request.pin
    # The shared completion already holds the conversation and turn locks.
    pointer = get_world_state(conn, turn.world_id)
    if (request.operation_id != turn.turn_id or answer != ANSWER or not pointer
            or pointer.active_conversation_id != turn.conversation_id
            or pointer.revision != command.pointer_revision):
        raise ApplicationStateConflictError("Combat preparation lost its original conversation")
    row = conn.execute(
        """SELECT origin.opening #> '{execution,policy,action,intent}',
                  c.origin_turn, c.answer_to, c.opening->'continuation', q.pending
           FROM agent.capability_claim c
           JOIN agent.capability_claim origin ON origin.turn_id=c.origin_turn AND origin.capability=c.capability
             AND origin.actor_key=c.actor_key
           JOIN agent.turn o ON o.turn_id=origin.turn_id
           LEFT JOIN agent.objective_transition q ON q.turn_id=c.answer_to
             AND q.actor_key=c.actor_key AND q.capability=c.capability AND q.outcome='question'
           WHERE c.turn_id=%s AND c.capability=%s AND c.actor_key=%s
             AND o.world_id=%s AND o.conversation_id=%s AND o.surface_id='plan'""",
        (turn.turn_id, KEY, actor_key(subject), turn.world_id, turn.conversation_id),
    ).fetchone()
    if not row or not row[0]:
        raise ApplicationStateConflictError("Combat preparation has no original Adventure card")
    saved_scene = command.saved_scene
    if row[1] != turn.turn_id:
        from .roster_question import PendingRoster, SheetReply

        pending = PendingRoster.model_validate(row[4])
        decision = SheetReply.model_validate(row[3])
        if (pending.origin_turn != row[1] or pending.question_turn != row[2]
                or pending.saved_scene != saved_scene or pending.advance(turn.turn_id, decision) != request):
            raise ApplicationStateConflictError("Combat preparation differs from the selected sheets")
    if row[0].get("pending_scene") is not None:
        target = PendingSceneSave.model_validate(row[0]["pending_scene"])
        prior = row[0].get("origin_work")
        if (not target.compatible(DiscussionOriginWorkV1.model_validate(prior) if prior else None)
                or not isinstance(saved_scene, SavedSceneReply)
                or saved_scene.target != target or not saved_scene.matches(pin)):
            raise ApplicationStateConflictError("The card save differs from the original request")
        origin = saved_scene.origin()
    else:
        if saved_scene or not row[0].get("origin_work"):
            raise ApplicationStateConflictError("Unexpected card save")
        origin = DiscussionOriginWorkV1.model_validate(row[0]["origin_work"])
    origin.validate_origin("plan")
    work, target = origin.work, origin.playable_target
    if (not origin.scene_saved or target is None or target.kind != "scene" or target.id != pin.scene_id
            or work.object_id != str(pin.document_id) or work.expected_revision_n != pin.revision_n
            or work.expected_content_sha256 != pin.content_sha256):
        raise ApplicationStateConflictError("Combat preparation belongs to a different Adventure card")
    # The domain verifies the current clean revision and exact source spans,
    # retaining the document lock through the turn's commit.
    # A real replay already has a completed turn. Never adopt a standalone receipt.
    result = prepare_in_transaction(conn, world_id=turn.world_id, request=request, allow_replay=False)
    document = get_work_object(conn, pin.document_id)
    if document is None or document.object_revision != work.expected_revision:
        raise ApplicationStateConflictError("The original Adventure changed")
    return PreparedRoster(turn_id=turn.turn_id, document_id=pin.document_id, scene_id=pin.scene_id,
                          encounter_id=result.encounter_id, revision=result.revision,
                          roster_count=result.roster_count, outcome=result.outcome)


def verified_change(turn):
    result = getattr(turn, "prepared_roster", None)
    return result.change if result else None


class SheetsUnavailable(ApplicationStateConflictError):
    """The exact saved sources failed before any turn or roster write."""


def complete(service, turn, *, subject, admission, request, authorize, saved_scene=None):
    from contextlib import ExitStack
    from application_state.errors import ApplicationStateError
    from apps.live_control_server.integrations.dungeonmind_statblocks.errors import StatblockIntegrationError
    from application_state.combat_encounters.scene_roster_store import guarded_roster
    from .conversation_objective import Dispatch, Transition, actor_key
    from .service import ConversationAdmission
    from .types import TurnResult, world_turn_key

    def recheck():
        if authorize() is not None:
            raise ApplicationStateConflictError("Combat preparation lost its World access")

    actor = actor_key(subject)
    if (not isinstance(admission, ConversationAdmission) or admission.actor != actor
            or admission.world_id != turn.world_id
            or admission.conversation.conversation_id != turn.conversation_id
            or world_turn_key(turn.world_id, admission.client_turn_id) != turn.idempotency_key
            or request.operation_id != turn.turn_id):
        raise ApplicationStateConflictError("Different combat preparation request")
    dispatch = Dispatch(capability=KEY, turn_id=turn.turn_id, attempt=turn.attempt)
    result = TurnResult(world_id=turn.world_id, conversation_id=turn.conversation_id,
                        turn_id=turn.turn_id, expected_revision=turn.revision, assistant_text=ANSWER)
    transition = Transition(capability=KEY, actor_key=actor, previous_question=admission.question_turn,
                            outcome="committed")
    with ExitStack() as stack:
        try:
            checked = stack.enter_context(guarded_roster(world_id=turn.world_id, request=request, authorize=recheck))
        except (ApplicationStateError, StatblockIntegrationError, ValueError, OSError, KeyError) as exc:
            raise SheetsUnavailable("Could not verify the saved roster sources") from exc
        # Keep the guard through commit. Never turn an uncertain commit into a no-change answer.
        return service.complete_objective_turn(result, transition, subject=subject,
            command=Prepare(dispatch, checked, admission.pointer_revision, saved_scene))
