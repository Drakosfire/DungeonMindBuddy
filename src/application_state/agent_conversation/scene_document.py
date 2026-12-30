"""Named Adventure and previous card binding within edit_document."""
from dataclasses import dataclass
from uuid import UUID, uuid5

from application_state.content import repository
from application_state.errors import ApplicationStateConflictError as Conflict
from .action_change import MarkerScene
from .adventure_creation import Created
from .document_receipt import PlanChange, PlanVersion
from .revision_destination import mentioned_pages


class SceneChange(PlanChange):
    plan_scene_id: MarkerScene


@dataclass(frozen=True)
class Insert:
    beat: str
    title: str
    prose: str


@dataclass(frozen=True)
class Move:
    sibling: str


@dataclass(frozen=True)
class FieldEdit:
    scene: str
    title: bool
    value: str


def named_plans(conn, turn):
    titles = {UUID(key): title for key, title, _ in
              repository.list_world_plan_options(conn, world_id=turn.world_id)}
    return mentioned_pages(turn.user_text, titles)


def previous(conn, turn, actor, observed):
    from .document_destination import _resolve

    saved = _resolve(conn, turn, actor, observed, selector="previous", undo=False, prior_change=True)
    if not isinstance(saved, (SceneChange, Created)):
        raise Conflict("No current Adventure card")
    return saved


def insertion(conn, saved):
    """Recover only an exact host-created card from immutable before/after revisions."""
    from apps.live_control_server.services.plan_scene_location import SceneInsertion, outline

    identity = uuid5(saved.turn_id, "adventure-card")
    if saved.plan_scene_id != f"scene:{identity.hex}":
        raise Conflict("Previous change is not a card insertion")
    original = saved.before.history(conn)[0].markdown
    current = saved.after.history(conn)[0].markdown
    card = next((c for c in outline(current) if c.identity == saved.plan_scene_id), None)
    if not card or not card.parent:
        raise Conflict("Missing previous card")
    lines = current[card.start:card.end].replace("\r\n", "\n").split("\n")
    if len(lines) < 4:
        raise Conflict("Missing card title or prose")
    result = SceneInsertion(original, card.parent, identity,
                            lines[1].removeprefix("### "), "\n".join(lines[3:]))
    if result.scene != card.identity or result.render() != current:
        raise Conflict("Previous change is not a card insertion")
    return result


def resolve(conn, turn, actor, observed, selector, target, edit):
    from apps.live_control_server.services.plan_scene_location import SceneInsertion

    if isinstance(edit, FieldEdit):
        from apps.live_control_server.services.plan_scene_location import replace_field

        if selector == "previous":
            saved = previous(conn, turn, actor, observed)
            if saved.after != target or (not isinstance(saved, Created) and saved.plan_scene_id != edit.scene):
                raise Conflict("Previous card changed")
        elif selector != "named" or named_plans(conn, turn) != {target.document_id}:
            raise Conflict("Adventure title changed")
        if selector == "named":
            # A title contained only in proposed content cannot name its destination.
            titles = {target.document_id: target.title}
            content = edit.value.strip().casefold()
            instruction = turn.user_text.casefold()
            if mentioned_pages(content, titles):
                # Whichever occurrence supplied the replacement, a distinct
                # whole title must remain elsewhere in the original request.
                index = instruction.find(content)
                if index < 0:
                    raise Conflict("Missing independent Adventure destination")
                while index >= 0:
                    rest = instruction[:index] + " " + instruction[index + len(content):]
                    if not mentioned_pages(rest, titles):
                        raise Conflict("Missing independent Adventure destination")
                    index = instruction.find(content, index + 1)
        if PlanVersion.locked(conn, turn.world_id, target.document_id) != target:
            raise Conflict("Adventure changed")
        source, layout = target.history(conn)
        if layout is not None:
            raise Conflict("Card edit requires layout-aware placement")
        if selector == "previous" and isinstance(saved, Created):
            from apps.live_control_server.services.plan_scene_location import outline
            # Check literal referents only. The typed choice still supplies the target.
            titles = {c.identity: c.title for c in outline(source.markdown) if c.parent}
            named = mentioned_pages(turn.user_text, titles)
            if named and named != {edit.scene}:
                raise Conflict("Requested card differs from selected position")
        return edit.scene, replace_field(source.markdown, edit.scene, title=edit.title, value=edit.value)
    if selector in ("named", "previous") and isinstance(edit, Insert):
        if selector == "previous":
            saved = previous(conn, turn, actor, observed)
            if not isinstance(saved, Created) or saved.after != target:
                raise Conflict("Expected the Adventure just created")
        elif named_plans(conn, turn) != {target.document_id}:
            raise Conflict("Adventure title changed")
        current = PlanVersion.locked(conn, turn.world_id, target.document_id)
        if current != target:
            raise Conflict("Adventure changed")
        source, layout = current.history(conn)
        if layout is not None:
            raise Conflict("Card insertion needs a retained layout")
        op = SceneInsertion(source.markdown, edit.beat, uuid5(turn.turn_id, "adventure-card"),
                            edit.title, edit.prose)
        return op.scene, op.render()
    if selector == "previous" and isinstance(edit, Move):
        saved = previous(conn, turn, actor, observed)
        if saved.after != target:
            raise Conflict("Previous Adventure changed")
        op = insertion(conn, saved)
        return op.scene, op.render(before=edit.sibling)
    raise Conflict("Missing Adventure operation")
