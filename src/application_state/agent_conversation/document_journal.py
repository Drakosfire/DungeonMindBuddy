"""Document edits under the World turn transaction and its single Undo.

Reuse the append-only Page receipt table. The capability claim selects the
reader, so historical paragraph receipts keep their original wire format.
"""
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import UUID, uuid5

from psycopg.rows import tuple_row
from psycopg.types.json import Jsonb

from application_state.content import pages, repository
from application_state.content.types import sha256_utf8
from application_state.errors import ApplicationStateConflictError as Conflict

from .action_change import InverseReceipt, SavedDocument, SavedDraftEdit, SavedPlayEdit, SavedCombatEdit, VerifiedChange
from . import document_creation as creation
from . import adventure_creation, plan_document_edit, scene_document, draft_journal, field_journal
from .document_receipt import Change, PlanVersion, Version, prove_restored, verify_undo

if TYPE_CHECKING:
    from .draft_command import DraftEdit
    from .document_patch import Patch
    from application_state.play.authored_field import FieldVersion
    from application_state.combat_encounters.authored_field import NoteVersion
    from .conversation_drafts import DraftVersion
    from .document_caret import InlineInsert, OpenPageReplacement, OpenPageInsertion
    from .document_destination import LiteralAppend
    from .conversation_objective import Dispatch

WRITE = "write_document"
EDIT = "edit_document"


@dataclass(frozen=True)
class Write:
    """The Page owner supplies an already resolved, layout-checked edit."""
    dispatch: "Dispatch"
    principal: object
    pointer_revision: int
    target: "Version | PlanVersion | adventure_creation.NewAdventure | creation.NewPage | DraftVersion | FieldVersion | NoteVersion"
    working_copy_revision: int | None
    markdown: str
    presentation: pages.PagePresentation | None
    selector: str | None = None
    observed: UUID | None = None
    campaign_token: str | None = None
    literal: "LiteralAppend | None" = None
    card: scene_document.Insert | scene_document.Move | scene_document.FieldEdit | None = None
    caret: "InlineInsert | OpenPageReplacement | OpenPageInsertion | None" = None
    draft: "DraftEdit | None" = None
    play: "Patch | None" = None
    combat: "Patch | None" = None


def verified_change(turn):
    link = getattr(turn, "saved_document", None)
    return link.change if link and link.change.before is None else None


def verified_edit(turn):
    link = getattr(turn, "saved_document", None)
    return link.change if link and link.change.before is not None else None


def answer(title, *, created=False):
    verb = "Created" if created else "Updated"
    return f"{verb} “{title}”."


def _link(saved, inverse=None):
    before, after = saved.before, saved.after
    return SavedDocument(
        plan_scene_id=getattr(saved, "plan_scene_id", None),
        turn_id=saved.turn_id, document_id=after.document_id, title=after.title,
        work_revision_id=after.work_revision_id,
        change=VerifiedChange(before=f"{before.title} · revision {before.revision_n}" if before else None,
                              after=f"{after.title} · revision {after.revision_n}", undo=inverse),
    )


def _store(conn, change, operation):
    conn.execute("""INSERT INTO agent.passage_receipt (turn_id, inverse, operation_id, payload)
                    VALUES (%s, %s, %s, %s)""",
                 (change.turn_id, change.inverse, operation, Jsonb(change.model_dump(mode="json"))))


def _require_edit(change):
    if not change.before or change.before.content_sha256 == change.after.content_sha256:
        raise Conflict("Missing document edit")
    prove_restored(change, change.after, [])
    # An edit cannot change title, class, visibility, authority or session.
    if not change.before.model_copy(update={
        "content_sha256": change.after.content_sha256,
        "presentation_sha256": change.after.presentation_sha256,
    }).equivalent(change.after):
        raise Conflict("Document properties changed during edit")


def _records(conn, world, conversation, *, turns=None, document=None, include_drafts=False, include_fields=False):
    """Bind each immutable forward/inverse pair to a committed instruction."""
    if (turns is None) == (document is None):
        raise ValueError("Select turns or one document")
    scope = "t.turn_id=ANY(%s)" if turns is not None else "s.payload#>>'{after,document_id}'=%s"
    with conn.cursor(row_factory=tuple_row) as cur:
        rows = cur.execute(f"""
            SELECT c.capability, t.turn_id, c.actor_key, t.assistant_text, s.payload, u.operation_id, u.payload
            FROM agent.turn t
            JOIN agent.capability_claim c USING (turn_id)
            JOIN agent.objective_transition a ON a.turn_id=t.turn_id AND a.capability=c.capability
                AND a.actor_key=c.actor_key AND a.outcome='committed'
            JOIN agent.passage_receipt s ON s.turn_id=t.turn_id AND NOT s.inverse
            LEFT JOIN agent.passage_receipt u ON u.turn_id=t.turn_id AND u.inverse
            WHERE t.world_id=%s AND t.conversation_id=%s AND c.capability IN (%s,%s)
              AND c.grant_basis='instruction' AND {scope}""",
            (world, conversation, WRITE, EDIT, list(turns) if turns is not None else str(document))).fetchall()
    for capability, turn, actor, text, payload, key, reversal in rows:
        if {"run_id", "encounter_id"}.intersection(payload.get("after", {}).get("address", {})):
            if not include_fields or capability != EDIT:
                raise Conflict("Authored field is not a page or chat draft")
            saved, undo = field_journal.verified_pair(world, conversation, turn, actor, payload, key, reversal)
            yield saved, undo, text
            continue
        if "address" in payload.get("after", {}):
            if not include_drafts or capability != EDIT:
                raise Conflict("Chat draft is not a page")
            saved, undo = draft_journal.verified_pair(conn, world, conversation, turn, actor, payload, key, reversal)
            yield saved, undo, text
            continue
        model = scene_document.SceneChange if "plan_scene_id" in payload else Change
        factory = creation
        if "source" in payload and payload.get("before") is None:
            model = adventure_creation.Created
            factory = adventure_creation
        saved = model.model_validate(payload)
        if isinstance(saved, adventure_creation.Created):
            if (saved.source.world_id != world or saved.after.world_id != world or saved.turn_id != turn
                    or saved.conversation_id != conversation or saved.actor_key != actor
                    or saved.plan_scene_id != f"scene:{uuid5(turn, 'scene:0').hex}"):
                raise Conflict("Adventure receipt does not match the original request")
        if (saved.before is None) != (capability == WRITE):
            raise Conflict("Document action differs from its receipt")
        if saved.before is None:
            prove_restored(saved, saved.after, [])
            if isinstance(saved, adventure_creation.Created):
                saved.source.history(conn)
                original, _ = saved.after.history(conn)
                if adventure_creation.check_cards(turn, original.markdown) != saved.plan_scene_id:
                    raise Conflict("Invalid Adventure link")
                expected = adventure_creation.document_id(turn, saved.source)
            else:
                expected = creation.document_id(turn)
            if saved.after.document_id != expected:
                raise Conflict("Wrong first-save allocation")
        else:
            _require_edit(saved)
        if (saved.turn_id != turn or saved.actor_key != actor or saved.conversation_id != conversation
                or saved.after.world_id != world):
            raise Conflict("Document receipt belongs to another instruction")
        undo = None
        if key is not None and saved.before is None:
            undo = factory.Archive.model_validate(reversal)
            if isinstance(saved, adventure_creation.Created):
                undo.before.history(conn)
                if undo.before != saved.after:
                    raise Conflict("Changed Adventure cannot be archived")
            if (key != uuid5(turn, f"undo:{WRITE}") or undo.turn_id != turn
                    or not undo.before.equivalent(saved.after)
                    or undo.discarded_revision != undo.before.object_revision + 1):
                raise Conflict("Document archive differs from its instruction")
        elif key is not None:
            undo = model.model_validate(reversal)
            if getattr(undo, "plan_scene_id", None) != getattr(saved, "plan_scene_id", None):
                raise Conflict("Adventure reversal refers to a different card")
            if (key != uuid5(turn, f"undo:{EDIT}") or not undo.inverse or undo.turn_id != turn
                    or undo.actor_key != actor or undo.conversation_id != conversation
                    or not undo.before or undo.before.object_revision < saved.after.object_revision
                    or not undo.before.equivalent(saved.after) or not undo.after.equivalent(saved.before)):
                raise Conflict("Document reversal differs from its instruction")
            _require_edit(undo.model_copy(update={"inverse": False}))
        yield saved, undo, text


def _inverse(undo):
    key = WRITE if isinstance(undo, (creation.Archive, adventure_creation.Archive)) else EDIT
    return InverseReceipt(operation_id=uuid5(undo.turn_id, f"undo:{key}"),
                          receipt=(f"discarded:{undo.before.document_id}:{undo.discarded_revision}"
                                   if isinstance(undo, (creation.Archive, adventure_creation.Archive)) else str(undo.after.work_revision_id)))


def read_receipts(conn, world, conversation, answers):
    """AtomicEffect supplies the pending answer during commit and saved answers on reload."""
    links = {}
    for saved, undo, _ in _records(conn, world, conversation, turns=answers, include_drafts=True, include_fields=True):
        if isinstance(saved, field_journal.CHANGES):
            if answers[saved.turn_id] != field_journal.answer(saved.after.address):
                raise Conflict("Authored field differs from the saved answer")
            links[saved.turn_id] = field_journal.link(saved, undo)
            continue
        if isinstance(saved, draft_journal.DraftChange):
            if answers[saved.turn_id] != draft_journal.answer(saved):
                raise Conflict("Draft differs from the saved answer")
            links[saved.turn_id] = draft_journal.link(saved, undo)
            continue
        if answers[saved.turn_id] != answer(saved.after.title, created=saved.before is None):
            raise Conflict("Document differs from the saved answer")
        links[saved.turn_id] = _link(saved, _inverse(undo) if undo else None)
    return links


def _write(conn, before, markdown, layout, working_revision):
    pages.commit_page_in_transaction(
        conn, str(before.document_id), markdown, world_id=before.world_id,
        expected_revision=before.object_revision, expected_working_copy_revision=working_revision,
        page_presentation=layout, layout_writer_profile=before.layout_writer_profile,
    )
    after = Version.locked(conn, before.world_id, before.document_id)
    if (after.content_sha256 != sha256_utf8(markdown)
            or after.presentation_sha256 != (layout.fingerprint() if layout else None)):
        raise Conflict("Page writer changed the requested content")
    return after


def commit(conn, turn, command, subject, reply):
    """Called only by commit_atomic after the live instruction and attempt checks."""
    from .conversation_objective import actor_key
    from .passage_action import _authorize
    from .repository import get_world_state

    actor = actor_key(subject)
    target = command.target
    from .conversation_drafts import DraftVersion
    from application_state.play.authored_field import FieldVersion
    from application_state.combat_encounters.authored_field import NoteVersion
    if isinstance(target, (FieldVersion, NoteVersion)):
        from .field_command import commit as commit_field
        return commit_field(conn, turn, command, actor, reply)
    if command.play is not None or command.combat is not None:
        raise Conflict("Expected an authored field target")
    if isinstance(target, DraftVersion):
        from .draft_command import commit as commit_draft
        return commit_draft(conn, turn, command, actor, reply)
    if command.draft is not None:
        raise Conflict("Chat draft cannot edit a page")
    creating = isinstance(target, (creation.NewPage, adventure_creation.NewAdventure))
    from .document_question import verify_selection
    location = verify_selection(conn, turn, command, actor)
    pointer = get_world_state(conn, turn.world_id)
    if (not pointer or pointer.active_conversation_id != turn.conversation_id
            or pointer.revision != command.pointer_revision or target.world_id != turn.world_id
            or command.dispatch.capability != (WRITE if creating else EDIT) or reply != answer(target.title, created=creating)):
        raise Conflict("Document lost its original conversation or reply")
    conn.execute("SET LOCAL lock_timeout = '500ms'")
    if command.caret is not None and (not isinstance(target, Version) or command.selector != command.caret.selector
            or command.literal is not None or command.presentation is not None):
        raise Conflict("Incompatible Build editor target")
    if isinstance(target, PlanVersion):
        if (command.campaign_token or command.literal or command.presentation is not None
                or command.card is None):
            raise Conflict("Invalid Adventure edit")
        _authorize(command.principal, turn.world_id, actor)
        try:
            scene, markdown = scene_document.resolve(conn, turn, actor, command.observed,
                                                      command.selector, target, command.card)
        except ValueError as exc:
            raise Conflict("Adventure placement changed") from exc
        if markdown != command.markdown:
            raise Conflict("Card differs from resolved placement")
        _authorize(command.principal, turn.world_id, actor)
        change = plan_document_edit.apply(conn, target, working_copy_revision=command.working_copy_revision,
            markdown=markdown, presentation=None, turn_id=turn.turn_id, conversation_id=turn.conversation_id,
            actor_key=actor)
        saved = scene_document.SceneChange(**change.model_dump(), plan_scene_id=scene)
        _require_edit(saved)
        _store(conn, saved, turn.turn_id)
        return _link(saved)
    if command.card is not None:
        raise Conflict("Card edit requires an Adventure")
    if creating:
        if command.working_copy_revision is not None or command.presentation is not None:
            raise Conflict("New document cannot carry an editor revision")
        _authorize(command.principal, turn.world_id, actor)
        if isinstance(target, adventure_creation.NewAdventure):
            saved = adventure_creation.create(conn, turn, actor, target, command.markdown)
            _authorize(command.principal, turn.world_id, actor)
            _store(conn, saved, turn.turn_id)
            return _link(saved)
        after = creation.create(conn, target, turn.turn_id, command.markdown)
        _authorize(command.principal, turn.world_id, actor)
    else:
        from .document_destination import campaign, locate
        if command.caret is not None:
            _authorize(command.principal, turn.world_id, actor)
            located = Version.locked(conn, turn.world_id, target.document_id)
            source, _ = located.history(conn)
            if (located != target or command.caret.apply(turn, located, command.pointer_revision,
                                                       source.markdown) != command.markdown):
                raise Conflict("Build editor target changed")
        elif location is not None:
            _authorize(command.principal, turn.world_id, actor)
            location.locked(conn, turn.world_id)
        elif locate(conn, turn, actor, command.observed, selector=command.selector,
                    literal=command.literal) != (command.selector, target):
            raise Conflict("The selected document has changed")
        if campaign(conn, target) != command.campaign_token:
            raise Conflict("The selected document has changed")
        _authorize(command.principal, turn.world_id, actor)
        source, layout = target.history(conn)
        if ((layout is None) != (command.presentation is None)
                or pages.presentation.leading_yaml(source.markdown) != pages.presentation.leading_yaml(command.markdown)):
            raise Conflict("Document edit changed protected layout or front matter")
        after = _write(conn, target, command.markdown, command.presentation, command.working_copy_revision)
    saved = Change(turn_id=turn.turn_id, conversation_id=turn.conversation_id, actor_key=actor,
                   before=None if creating else target, after=after, inverse=False)
    if creating:
        prove_restored(saved, after, [])
    else:
        _require_edit(saved)
    _store(conn, saved, turn.turn_id)
    return _link(saved)


def _intervening(conn, saved, through):
    """The same proof is required on first Undo and on a later acknowledgment retry."""
    later = []
    for edit, inverse, reply in _records(conn, saved.after.world_id, saved.conversation_id,
                                          document=saved.after.document_id):
        if saved.after.revision_n < edit.after.revision_n <= through.revision_n:
            if reply != answer(edit.after.title):
                raise Conflict("Unverified intervening document edit")
            later.append(edit)
            if inverse:
                later.append(inverse)
    return sorted(later, key=lambda item: item.after.revision_n)


def undo(conn, world, turn, root, principal, key):
    """Serialize duplicate clicks on the original completed turn, then lock the Page."""
    from .passage_action import _authorize

    if turn != root:
        raise Conflict("Wrong document operation")
    row = conn.execute("""SELECT conversation_id FROM agent.turn
        WHERE turn_id=%s AND world_id=%s AND status='completed' FOR UPDATE""", (turn, world)).fetchone()
    if not row:
        raise Conflict("Missing document turn")
    conversation, = row
    record = next(_records(conn, world, conversation, turns=[turn], include_drafts=True, include_fields=True), None)
    if not record:
        raise Conflict("Missing document receipt")
    saved, prior, text = record
    capability = WRITE if saved.before is None else EDIT
    if key != uuid5(turn, f"undo:{capability}"):
        raise Conflict("Wrong document inverse")
    if isinstance(saved, field_journal.CHANGES):
        if text != field_journal.answer(saved.after.address):
            raise Conflict("Missing Authored field answer")
        return field_journal.undo_edit(conn, saved, prior, principal, key)
    if isinstance(saved, draft_journal.DraftChange):
        if text != draft_journal.answer(saved):
            raise Conflict("Missing draft answer")
        return draft_journal.undo_edit(conn, saved, prior, principal, key)
    if text != answer(saved.after.title, created=saved.before is None):
        raise Conflict("Missing document answer")
    _authorize(principal, world, saved.actor_key)
    doc = saved.after.document_id
    if prior:
        chain = _intervening(conn, saved, prior.before)
        prove_restored(saved, prior.before, chain)
        for change in chain:
            change.after.history(conn)
        saved.after.history(conn)
        prior.before.history(conn)
        if saved.before is not None:
            saved.before.history(conn)
            prior.after.history(conn)
        return _inverse(prior)
    if isinstance(saved, scene_document.SceneChange):
        current = PlanVersion.locked(conn, world, doc)
        chain = tuple(_intervening(conn, saved, current))
        _authorize(principal, world, saved.actor_key)
        inverse = plan_document_edit.reverse(conn, saved, chain)
        _store(conn, inverse, key)
        return _inverse(inverse)
    current = type(saved.after).locked(conn, world, doc)
    original = verify_undo(conn, saved, _intervening(conn, saved, current))
    _authorize(principal, world, saved.actor_key)
    if original is None:
        factory = adventure_creation if isinstance(saved, adventure_creation.Created) else creation
        if factory is adventure_creation and current != saved.after:
            raise Conflict("Changed Adventure cannot be archived")
        archived = factory.archive(conn, turn, current)
        _store(conn, archived, key)
        return _inverse(archived)
    revision, layout = original
    from .document_destination import campaign
    campaign(conn, current)
    restored = _write(conn, current, revision.markdown, layout, repository.get_working_copy_revision(conn, doc))
    if not restored.equivalent(saved.before):
        raise Conflict("Document did not return to its original state")
    inverse = saved.model_copy(update={"before": current, "after": restored, "inverse": True})
    _store(conn, inverse, key)
    return _inverse(inverse)
