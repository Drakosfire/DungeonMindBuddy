"""Exercise document transaction invariants below the mounted conversation tests."""
from dataclasses import replace
from types import SimpleNamespace
from uuid import uuid4

import psycopg
import pytest
from psycopg.types.json import Jsonb

from application_state.agent_conversation import AgentConversationService, library, repository
from application_state.agent_conversation import document_journal as journal, surface_action_catalog as catalog
from application_state.agent_conversation.conversation_objective import Dispatch, Transition, actor_key
from application_state.agent_conversation.types import ConversationBaseline, TurnProvenance, TurnResult, TurnSubmission, world_turn_key
from application_state.content import pages, repository as content
from application_state.errors import ApplicationStateConflictError as Conflict
from application_state.unit_of_work import unit_of_work
from apps.live_control_server.services import conversation_opening as opening, hosted_native_graph_access as access

from tests.application_state.test_agent_conversation_service import _submitted_intent
from tests.application_state.test_authored_pages_postgres import world  # noqa: F401
from tests.application_state.test_conversation_library import new


def test_registered_document_owner():
    assert any(b.capability is catalog.DOCUMENT for b in opening.bindings())
    assert catalog.CAPABILITIES[journal.WRITE] is catalog.DOCUMENT


def prepare(monkeypatch, scope, document, replacement, previous=None, *, reply=None, draft_text=None):
    principal = access.HostedOwnerGraphPrincipal(role="gm", auth_method="hosted_owner",
        managed_world_id=scope, dms_subject="gm", subject="hosted_dms:gm")

    def owner(subject, managed):
        assert (subject, managed) == ("gm", scope)

    monkeypatch.setattr(access, "_require_world_owner", owner)
    creating = isinstance(document, journal.creation.NewPage)
    operation = journal.WRITE if creating else journal.EDIT
    if draft_text:
        target, working, token = document, None, None
    elif creating:
        target, working = document, None
    else:
        with unit_of_work() as conn:
            target = journal.Version.locked(conn, scope, document)
            working = content.get_working_copy_revision(conn, document)
            from application_state.agent_conversation.document_destination import campaign
            token = campaign(conn, target)
    service = AgentConversationService()
    conversation = previous.conversation if previous else new(service, scope)
    pointer = service.get_world_pointer(scope)
    actor = actor_key(principal.subject)
    client = str(uuid4())
    text = draft_text or ("Create the document." if creating else f"Correct the saved document “{target.title}”.")
    baseline = ConversationBaseline(expected_active_conversation_id=conversation,
        expected_pointer_revision=pointer.revision, observed_reply_id=previous.turn if previous else None)
    admission = service.admit_conversation(scope, actor, client, baseline, message=text)
    accepted = service.accept_turn(TurnSubmission(
        world_id=scope, conversation_id=conversation, client_turn_id=client, idempotency_key=world_turn_key(scope, client),
        conversation_baseline=baseline, expected_conversation_revision=admission.conversation.revision, user_text=text,
        provenance=TurnProvenance(world_id=scope, surface_resolution="resolved", surface_id="workspace",
            surface_instance_id="home", primary_work={"resolution": "absent"}, selected_object={"resolution": "absent"}),
        submitted_intent_v1=_submitted_intent(scope, text, client_thread_id=client,
            surface_id="workspace", surface_instance_id="home")))
    ident = accepted.turn_id
    if creating:
        document = journal.creation.document_id(ident)
    service.begin_turn(scope, conversation, ident, expected_revision=accepted.revision)
    with unit_of_work() as conn:
        conn.execute("""INSERT INTO agent.capability_claim
            (turn_id, capability, actor_key, origin_turn, grant_basis, opening)
            VALUES (%s,%s,%s,%s,'instruction',%s)""",
            (ident, operation, actor, ident, Jsonb({"attempt": 1, "receipt": {}, "execution": {}})))
        turn = repository.get_turn(conn, scope, ident)
    command = journal.Write(Dispatch(capability=operation, turn_id=ident, attempt=turn.attempt),
                           principal, pointer.revision, target, working, replacement, None, None if creating else "named",
                           campaign_token=None if creating else token)
    result = TurnResult(world_id=scope, conversation_id=conversation, turn_id=ident, expected_revision=turn.revision,
                        assistant_text=reply or journal.answer(target.title, created=creating))
    transition = Transition(capability=operation, actor_key=actor, previous_question=None, outcome="committed")

    def commit(**updates):
        return service.complete_objective_turn(result, transition, subject=principal.subject,
                                               command=replace(command, **updates))

    def undo(who=principal):
        return opening.undo_action(scope, conversation, ident, who)

    def history():
        exact = library.read_saved_outcome(scope, turn.idempotency_key, expected_conversation_id=conversation)
        link = exact["saved_document"]
        assert library.read_active_messages(scope, retry_lineage=True)["messages"][-1]["saved_document"] == link
        assert library.read_saved_turns(scope, conversation)["turns"][-1]["saved_document"] == link
        return link

    def current():
        return pages.snapshot_page(str(document), world_id=scope)

    return SimpleNamespace(commit=commit, undo=undo, history=history, current=current,
                           principal=principal, original=target, turn=ident, conversation=conversation)


@pytest.fixture
def edit(world, monkeypatch):
    page = pages.create_page(world_id=world, title="Account", metadata=pages.PageMetadata(document_class="lore"))
    ident = page.page.work_object_id
    pages.commit_page(str(ident), "Before", world_id=world, expected_revision=1, expected_working_copy_revision=None)
    return prepare(monkeypatch, world, ident, "After")


def test_edit_reloads_and_repeated_inverse_is_one_revision(edit):
    edit.commit()
    saved = edit.history()
    assert saved["document_id"] == str(edit.original.document_id)
    assert saved["work_revision_id"] == str(edit.current().committed_revision.work_revision_id)
    assert edit.current().markdown == "After"
    receipt = edit.undo()
    assert edit.history()["change"]["undo"] == receipt.model_dump(mode="json")
    assert edit.undo() == receipt
    assert edit.current().markdown == "Before"
    assert edit.current().committed_revision.revision_n == 3


@pytest.mark.parametrize("failure", ["actor", "dirty", "metadata", "revoked", "receipt"])
def test_failed_inverse_preserves_the_edit(edit, monkeypatch, failure):
    edit.commit()
    target = edit.original
    principal = edit.principal
    if failure == "actor":
        principal = replace(principal, subject="hosted_dms:other", dms_subject="other")
    if failure == "dirty":
        pages.save_draft(str(target.document_id), "Unsaved", world_id=target.world_id,
                         expected_revision=edit.current().page.object_revision,
                         expected_working_copy_revision=edit.current().working_copy_revision)
    if failure == "metadata":
        pages.update_page(str(target.document_id), world_id=target.world_id, title="Changed",
                          expected_revision=edit.current().page.object_revision)
    if failure in {"revoked", "receipt"}:
        def deny(*args):
            raise Conflict("unavailable")
        if failure == "revoked":
            monkeypatch.setattr(access, "_require_world_owner", deny)
        else:
            monkeypatch.setattr(journal, "_store", deny)
    before = edit.current()
    with pytest.raises(Conflict):
        edit.undo(principal)
    assert edit.current() == before
    assert "undo" not in edit.history()["change"]


def test_no_partial_edit_on_receipt_failure(edit, monkeypatch):
    def fail(*args):
        raise Conflict("receipt unavailable")
    monkeypatch.setattr(journal, "_store", fail)
    with pytest.raises(Conflict, match="receipt unavailable"):
        edit.commit()
    assert edit.current().markdown == "Before"
    assert edit.current().committed_revision.revision_n == 1


@pytest.mark.parametrize("failure", ["changed", "wrong_world", "wrong_pointer", "front_matter"])
def test_reject_stale_or_unbound_edits(edit, failure):
    kwargs = {}
    target = edit.original
    if failure == "changed":
        pages.update_page(str(target.document_id), world_id=target.world_id, title="Later edit",
                          expected_revision=target.object_revision)
    if failure == "wrong_world":
        kwargs["target"] = target.model_copy(update={"world_id": "other"})
    if failure == "wrong_pointer":
        kwargs["pointer_revision"] = 0
    if failure == "front_matter":
        kwargs["markdown"] = "---\nvisibility: public\n---\nAfter"
    before = edit.current()
    with pytest.raises(Conflict):
        edit.commit(**kwargs)
    assert edit.current() == before


def test_same_title_replay_does_not_rebind_after_another_edit(edit):
    edit.commit()
    receipt = edit.undo()
    state = edit.current()
    pages.commit_page(str(edit.original.document_id), "New user text", world_id=edit.original.world_id,
                      expected_revision=state.page.object_revision,
                      expected_working_copy_revision=state.working_copy_revision)
    assert edit.undo() == receipt
    assert edit.current().markdown == "New user text"


def test_pointer_cannot_advance_during_page_write(edit, monkeypatch):
    write = journal._write

    def check_lock(*args):
        with pytest.raises(psycopg.errors.LockNotAvailable):
            with unit_of_work() as peer:
                peer.execute("SELECT 1 FROM agent.world_state WHERE world_id=%s FOR UPDATE NOWAIT",
                             (edit.original.world_id,))
        return write(*args)

    monkeypatch.setattr(journal, "_write", check_lock)
    edit.commit()


def test_two_changes_reverse_only_in_order_and_replay_after_reload(edit, monkeypatch):
    edit.commit()
    later = prepare(monkeypatch, edit.original.world_id, edit.original.document_id, "Last", previous=edit)
    later.commit()
    with pytest.raises(Conflict):
        edit.undo()
    assert edit.current().markdown == "Last"
    second = later.undo()
    assert edit.current().markdown == "After"
    first = edit.undo()
    assert first == edit.undo()
    assert second == later.undo()
    assert edit.current().markdown == "Before"
    assert edit.current().committed_revision.revision_n == 5
    history = library.read_saved_turns(edit.original.world_id, edit.conversation)["turns"]
    assert [row["saved_document"]["change"]["undo"] for row in history] == [
        first.model_dump(mode="json"), second.model_dump(mode="json"),
    ]


@pytest.fixture
def creation(world, monkeypatch):
    target = journal.creation.NewPage(world_id=world, title="New account", document_class="lore")
    return prepare(monkeypatch, world, target, "First version")


def test_create_edit_restore_and_archive(creation, monkeypatch):
    creation.commit()
    link = creation.history()
    assert link["change"]["before"] is None
    assert creation.current().markdown == "First version"
    assert creation.current().require_processing_intent
    assert creation.current().metadata == pages.PageMetadata(document_class="lore")
    scope = creation.original.world_id
    key = journal.creation.document_id(creation.turn)
    assert str(key) == link["document_id"]
    correction = prepare(monkeypatch, scope, key, "Corrected", previous=creation)
    correction.commit()
    with pytest.raises(Conflict):
        creation.undo()
    assert creation.current().markdown == "Corrected"
    correction.undo()
    assert creation.current().markdown == "First version"
    first = creation.undo()
    assert creation.undo() == first
    assert not pages.list_pages(world_id=scope)
    archived, = pages.list_pages(world_id=scope, status="discarded")
    assert archived.page.work_object_id == key
    assert archived.page.object_revision == 5
    saved = library.read_saved_turns(scope, creation.conversation)["turns"]
    assert saved[0]["saved_document"]["change"]["undo"] == first.model_dump(mode="json")
    assert correction.undo().receipt == str(archived.page.current_revision_id)


def test_first_save_rolls_back_with_receipt(creation, monkeypatch):
    def fail(*args):
        raise Conflict("receipt failure")
    monkeypatch.setattr(journal, "_store", fail)
    with pytest.raises(Conflict, match="receipt failure"):
        creation.commit()
    assert not pages.list_pages(world_id=creation.original.world_id, status=None)
    with unit_of_work() as conn:
        assert not conn.execute("SELECT 1 FROM content.first_save_allocation WHERE document_id=%s",
                                (journal.creation.document_id(creation.turn),)).fetchone()


def test_duplicate_title_cannot_silently_allocate(creation):
    scope = creation.original.world_id
    existing = pages.create_page(world_id=scope, title="NEW ACCOUNT")
    with pytest.raises(Conflict, match="choices changed"):
        creation.commit()
    assert pages.list_pages(world_id=scope)[0].page == existing.page
    assert len(pages.list_pages(world_id=scope)) == 1


def test_archive_failure_preserves_page(creation, monkeypatch):
    creation.commit()
    def fail(*args):
        raise Conflict("archive receipt failed")
    monkeypatch.setattr(journal, "_store", fail)
    with pytest.raises(Conflict, match="archive receipt failed"):
        creation.undo()
    assert creation.current().markdown == "First version"
    assert "undo" not in creation.history()["change"]


def test_creation_can_be_explicitly_blank(creation):
    creation.commit(markdown="")
    assert creation.current().markdown == ""
    assert creation.history()["change"]["before"] is None
    creation.undo()


@pytest.fixture
def recap(world, monkeypatch):
    from apps.live_control_server.services import recap_ingest_context as context

    with unit_of_work() as conn:
        native, version = conn.execute("""UPDATE workspace.world_native_binding SET
            status='active', validated_at='2026-12-23', validated_head_revision_id='head',
            initialization_revision_id='init' WHERE world_id=%s RETURNING native_world_id,binding_version""",
            (world,)).fetchone()
    binding = SimpleNamespace(native_world_id=native, managed_world_id=world, binding_version=version)

    def member(*, managed_world_id, campaign_id):
        assert (managed_world_id, campaign_id) == (world, "campaign")
        return binding

    monkeypatch.setattr(context, "resolve_verified_recap_campaign", member)
    return journal.creation.NewPage(world_id=world, title="Session record", document_class="recap",
        recap_campaign_id="campaign", recap_session=32, binding_token=context.recap_binding_token(binding))


def test_recap_duplicate_session_requires_exact_choice(recap, monkeypatch):
    first = prepare(monkeypatch, recap.world_id, recap, "Account")
    first.commit()
    page = first.current()
    assert page.metadata == recap.metadata()
    key = page.page.work_object_id
    other = recap.model_copy(update={"title": "Other title"})
    second = prepare(monkeypatch, recap.world_id, other, "Separate account", previous=first)
    for ids in (frozenset(), frozenset({uuid4()}), frozenset({key, uuid4()})):
        with pytest.raises(Conflict):
            second.commit(target=other.model_copy(update={"acknowledged": ids}))
    with pytest.raises(Conflict, match="retained choice"):
        second.commit(target=other.model_copy(update={"acknowledged": frozenset({key})}))
    assert first.current().markdown == "Account"
    first.undo()


@pytest.mark.parametrize("change", ["token", "inactive", "version"])
def test_stale_campaign_allocates_nothing(recap, monkeypatch, change):
    if change == "token":
        recap = recap.model_copy(update={"binding_token": "0" * 64})
    else:
        with unit_of_work() as conn:
            conn.execute("""UPDATE workspace.world_native_binding SET
                status=%s, binding_version=binding_version+%s WHERE world_id=%s""",
                ("inactive" if change == "inactive" else "active", int(change == "version"), recap.world_id))
    attempt = prepare(monkeypatch, recap.world_id, recap, "Account")
    with pytest.raises(Conflict, match="binding changed"):
        attempt.commit()
    assert not pages.list_pages(world_id=recap.world_id, status=None)


def test_creation_cannot_smuggle_front_matter(creation):
    with pytest.raises(Conflict, match="front matter"):
        creation.commit(markdown="---\nauthority: canonical\n---\nBody")
    assert not pages.list_pages(world_id=creation.original.world_id, status=None)


def test_explicit_processing_prevents_archive(creation):
    creation.commit()
    key = creation.current().page.work_object_id
    with unit_of_work() as conn:
        assert not conn.execute("SELECT 1 FROM ingest.document_revision_work WHERE source_id=%s", (key,)).fetchone()
        conn.execute("""UPDATE content.page_metadata m SET ready_object_revision=w.object_revision,
            ready_context_sha256=i.target_sha256 FROM ingest.document_processing_target i
            JOIN content.work_object w ON w.work_object_id=i.source_id
            WHERE m.work_object_id=%s AND i.source_id=m.work_object_id""", (key,))
        conn.execute("SELECT ingest.schedule_document_revision(%s)", (key,))
        assert conn.execute("SELECT 1 FROM ingest.document_revision_work WHERE source_id=%s", (key,)).fetchone()
    with pytest.raises(Conflict, match="unprocessed"):
        creation.undo()
    assert creation.current().markdown == "First version"


@pytest.mark.parametrize("legacy_class", [None, "lore"])
def test_session_binding_precedes_legacy_class(recap, monkeypatch, legacy_class):
    legacy = pages.create_page(world_id=recap.world_id, title="Old account",
        metadata=recap.metadata().model_copy(update={"document_class": legacy_class}))
    attempt = prepare(monkeypatch, recap.world_id, recap, "New account")
    with pytest.raises(Conflict, match="choices changed"):
        attempt.commit()
    only, = pages.list_pages(world_id=recap.world_id)
    assert only.page.work_object_id == legacy.page.work_object_id


def test_existing_automatic_processing_follows_current_revision(edit):
    def active_revision():
        with unit_of_work() as conn:
            return conn.execute("""SELECT revision_id,require_processing_intent
                FROM ingest.current_document_ingest_input WHERE source_id=%s""",
                (edit.original.document_id,)).fetchone()

    assert active_revision() == (edit.original.work_revision_id, False)
    edit.commit()
    assert active_revision() == (edit.current().committed_revision.work_revision_id, False)
    edit.undo()
    assert active_revision() == (edit.current().committed_revision.work_revision_id, False)
    assert active_revision()[0] != edit.original.work_revision_id


def test_numbered_draft_history_and_undo(world, monkeypatch):
    from application_state.agent_conversation import conversation_drafts as drafts, draft_document_edit
    from tests.application_state.test_conversation_drafts import _finish_draft

    service = AgentConversationService()
    conversation = new(service, world)
    scope = _finish_draft(service, world, conversation, "Producer", service.get_active_conversation(world).revision)
    with unit_of_work() as conn:
        drafts.create_drafts(conn, **scope, passages=["Sibling", "Original"])
    address = drafts.DraftAddress(**scope, draft_number=2)
    page = pages.create_page(world_id=world, title="Account", metadata=pages.PageMetadata(document_class="lore"))
    ident = page.page.work_object_id
    pages.commit_page(str(ident), "Before", world_id=world, expected_revision=1, expected_working_copy_revision=None)

    # Supply a committed draft change below the future placement adapter.
    def commit(conn, turn, command, subject, reply):
        before, _ = address.read(conn)
        saved = draft_document_edit.apply(conn, before, markdown=command.markdown,
            turn_id=turn.turn_id, conversation_id=turn.conversation_id, actor_key=actor_key(subject))
        journal._store(conn, saved, turn.turn_id)
        return journal.draft_journal.link(saved, None)

    monkeypatch.setitem(vars(catalog.EDIT_DOCUMENT.atomic), "commit", commit)
    first = prepare(monkeypatch, world, ident, "Inserted", previous=SimpleNamespace(
        turn=scope["turn_id"], conversation=conversation), reply="Updated chat draft 2.")
    first.commit()
    link = first.history()
    assert link["kind"] == "chat_draft" and link["producer_turn_id"] == str(scope["turn_id"])
    assert link["draft_number"] == 2 and link["revision"] == 3 and "document_id" not in link
    second = prepare(monkeypatch, world, ident, "Moved", previous=first, reply="Updated chat draft 2.")
    second.commit()
    with pytest.raises(Conflict):
        first.undo()
    with pytest.raises(Conflict):
        second.undo(replace(second.principal, subject="hosted_dms:other", dms_subject="other"))
    with monkeypatch.context() as patch:
        def fail(*args):
            raise Conflict("No receipt")
        patch.setattr(journal, "_store", fail)
        with pytest.raises(Conflict, match="No receipt"):
            second.undo()
    assert service.open_conversation_draft(**scope, draft_number=2) == dict(revision=4, markdown="Moved")
    undone = second.undo()
    assert second.history()["change"]["undo"] == undone.model_dump(mode="json")
    assert service.open_conversation_draft(**scope, draft_number=2)["markdown"] == "Inserted"
    original = first.undo()
    assert original == first.undo() and undone == second.undo()
    assert service.open_conversation_draft(**scope, draft_number=2) == dict(revision=6, markdown="Original")
    assert first.current().markdown == "Before"


@pytest.mark.parametrize("scene", [True, False])
def test_play_field_history_and_duplicate_undo(world, monkeypatch, scene):
    from application_state.agent_conversation import field_journal
    from application_state.content import service as plans
    from application_state.play.authored_field import PlayField
    from application_state.play.service import create_world_play_run
    from application_state.play.session_review import commit_review, ReviewCommand
    from tests.application_state.session_encounter_helpers import session_request
    from tests.application_state.play_runtime_helpers import V2_SOURCE_MARKDOWN

    plan = plans.create_world_plan(title="Adventure", world_id=world)
    plan, rev = plans.commit_plan(str(plan.work_object_id), V2_SOURCE_MARKDOWN,
        expected_revision=plan.object_revision, expected_world_id=world)
    run = uuid4()
    request = session_request(world_id=world, playable_artifact_id=plan.work_object_id,
        expected_playable_revision=rev.revision_n, expected_playable_content_sha256=rev.content_sha256)
    create_world_play_run(world_id=world, run_id=run, request=request)
    if not scene:
        commit_review(world_id=world, run_id=str(run), command_id=str(uuid4()), request=ReviewCommand(
            action="end", expected_revision=0, expected_run_revision=1,
            expected_content_sha256=rev.content_sha256, final_thoughts="Private reflections"))
    address = PlayField(world_id=world, run_id=run, field="scene_note" if scene else "closing_reflections",
                        scene_id="scene:gate" if scene else None)

    def current():
        with unit_of_work() as conn:
            return address.read(conn)

    from application_state.agent_conversation.document_patch import Patch

    args = dict(reply=field_journal.answer(address), draft_text="Change this field.")
    if scene:
        from application_state.play.authored_field import replace_field
        with unit_of_work() as conn:
            replace_field(conn, address.read(conn)[0], text="Private scene", command_id=uuid4())
    original = current()
    prefix = "Private scene" if scene else "Private reflections"
    assert original[1] == prefix
    patch = Patch(title="Scene notes" if scene else "Closing reflections", target="named",
                  original="", operation="append", replacement="Private insertion")
    inserted = prefix + "\nPrivate insertion"
    first = prepare(monkeypatch, world, original[0], inserted, **args)
    with pytest.raises(Conflict):
        first.commit(selector="play", play=patch, markdown="Different text")
    with pytest.raises(Conflict):
        first.commit(selector="play", play=patch, target=original[0].model_copy(
            update={"review_revision": original[0].review_revision + 1}))
    assert current() == original
    first.commit(selector="play", play=patch)
    link = first.history()
    assert link["kind"] == "play_field" and link["run_id"] == str(run)
    assert link["scene_id"] == address.scene_id and link["field"] == address.field
    assert "Private" not in str(link) and "document_id" not in link
    correction = Patch(title=patch.title, target="previous", operation="replace",
                       original="Private insertion", replacement="Private correction")
    corrected = prefix + "\nPrivate correction"
    second = prepare(monkeypatch, world, current()[0], corrected, previous=first, **args)
    with pytest.raises(Conflict):
        second.commit(selector="previous_play", play=correction, observed=uuid4())
    second.commit(selector="previous_play", play=correction, observed=first.turn)
    with pytest.raises(Conflict):
        first.undo()
    with pytest.raises(Conflict):
        second.undo(replace(second.principal, subject="hosted_dms:other", dms_subject="other"))
    with monkeypatch.context() as patch:
        def fail(*args):
            raise Conflict("No receipt")
        patch.setattr(journal, "_store", fail)
        with pytest.raises(Conflict, match="No receipt"):
            second.undo()
    assert current()[1] == corrected
    undone = second.undo()
    assert second.history()["change"]["undo"] == undone.model_dump(mode="json")
    assert current()[1] == inserted
    restored = first.undo()
    final = current()
    assert final[0].equivalent(original[0]) and final[1] == original[1]
    assert first.undo() == restored and second.undo() == undone
    assert current() == final


@pytest.mark.parametrize("manual", [False, True])
def test_combat_note_history_and_duplicate_undo(world, monkeypatch, manual):
    from application_state.agent_conversation import field_journal
    from application_state.agent_conversation.document_patch import Patch
    from tests.test_live_combat_encounters import _prepared_note

    _, address = _prepared_note(manual, world)

    def current():
        with unit_of_work() as conn:
            return address.read(conn)

    original, text = current()
    args = dict(reply=field_journal.answer(address), draft_text="Update the guard's notes.")
    patch = Patch(title="Participant notes", target="named", operation="append",
                  original="", replacement="Private insertion")
    inserted = text + "\nPrivate insertion"
    first = prepare(monkeypatch, world, original, inserted, **args)
    for damage in (dict(markdown="Wrong"), dict(play=patch), dict(selector="play")):
        with pytest.raises(Conflict):
            first.commit(**dict(dict(selector="combat", combat=patch), **damage))
    assert current() == (original, text)
    first.commit(selector="combat", combat=patch)
    link = first.history()
    assert link["kind"] == "combat_note" and link["field"] == "notes"
    assert link["encounter_id"] == str(address.encounter_id) and link["participant_id"] == "west"
    assert link["revision"] == original.revision + 1 and "Private" not in str(link)
    correction = Patch(title=patch.title, target="previous", operation="replace",
                       original="Private insertion", replacement="Private correction")
    corrected = text + "\nPrivate correction"
    second = prepare(monkeypatch, world, current()[0], corrected, previous=first, **args)
    with pytest.raises(Conflict):
        second.commit(selector="previous_combat", combat=correction, observed=uuid4())
    second.commit(selector="previous_combat", combat=correction, observed=first.turn)
    with pytest.raises(Conflict):
        first.undo()
    with pytest.raises(Conflict):
        second.undo(replace(second.principal, subject="hosted_dms:other", dms_subject="other"))
    with monkeypatch.context() as context:
        def fail(*args):
            raise Conflict("No receipt")
        context.setattr(journal, "_store", fail)
        with pytest.raises(Conflict, match="No receipt"):
            second.undo()
    assert current()[1] == corrected
    undone = second.undo()
    assert second.history()["change"]["undo"] == undone.model_dump(mode="json")
    assert current()[1] == inserted
    restored = first.undo()
    final = current()
    assert final[0].equivalent(original) and final[1] == text
    assert first.undo() == restored and second.undo() == undone
    assert current() == final
