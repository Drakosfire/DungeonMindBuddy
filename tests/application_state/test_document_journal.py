"""Exercise the registered owner boundary without a classifier or an enabled menu."""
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


def bind(monkeypatch):
    # Install only for this transaction test. No opening offer in the product.
    spec = catalog.Capability(journal.EDIT, "Edit a document", None, "Edit", None, None,
        lambda turn: turn.saved_document.change if turn.saved_document else None, ("workspace",),
        atomic=catalog.AtomicEffect(journal.Edit, journal.commit, journal.read_receipts,
                                   journal.SavedDocument, "saved_document"))
    monkeypatch.setattr(catalog, "CAPABILITIES", {**catalog.CAPABILITIES, spec.key: spec})
    bindings = opening.bindings()
    binding = opening.Binding(spec, None, None, None, None, journal.undo)
    monkeypatch.setattr(opening, "bindings", lambda: (*bindings, binding))


def prepare(monkeypatch, scope, document, replacement, previous=None):
    principal = access.HostedOwnerGraphPrincipal(role="gm", auth_method="hosted_owner",
        managed_world_id=scope, dms_subject="gm", subject="hosted_dms:gm")

    def owner(subject, managed):
        assert (subject, managed) == ("gm", scope)

    monkeypatch.setattr(access, "_require_world_owner", owner)
    with unit_of_work() as conn:
        target = journal.Version.locked(conn, scope, document)
        working = content.get_working_copy_revision(conn, document)
    service = AgentConversationService()
    conversation = previous.conversation if previous else new(service, scope)
    pointer = service.get_world_pointer(scope)
    actor = actor_key(principal.subject)
    client = str(uuid4())
    text = "Correct the saved document."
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
    service.begin_turn(scope, conversation, ident, expected_revision=accepted.revision)
    with unit_of_work() as conn:
        conn.execute("""INSERT INTO agent.capability_claim
            (turn_id, capability, actor_key, origin_turn, grant_basis, opening)
            VALUES (%s,%s,%s,%s,'instruction',%s)""",
            (ident, journal.EDIT, actor, ident, Jsonb({"attempt": 1, "receipt": {}, "execution": {}})))
        turn = repository.get_turn(conn, scope, ident)
    command = journal.Edit(Dispatch(capability=journal.EDIT, turn_id=ident, attempt=turn.attempt),
                           principal, pointer.revision, target, working, replacement, None)
    result = TurnResult(world_id=scope, conversation_id=conversation, turn_id=ident, expected_revision=turn.revision,
                        assistant_text=journal.answer(target.title))
    transition = Transition(capability=journal.EDIT, actor_key=actor, previous_question=None, outcome="committed")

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
    bind(monkeypatch)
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
