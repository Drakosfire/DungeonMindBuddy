"""Start at an admitted action. Exercise the real PostgreSQL Page, transition and Undo owners."""
from dataclasses import replace
from hashlib import sha256
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from psycopg.types.json import Jsonb

from application_state.agent_conversation import AgentConversationService, library, passage_action as action, repository
from application_state.agent_conversation import surface_action_catalog as catalog
from application_state.agent_conversation.conversation_objective import Dispatch, Transition, actor_key
from application_state.agent_conversation.revision_commit import SavedPassageLink, passage_location
from application_state.agent_conversation.revision_destination import paragraph_identity
from application_state.agent_conversation.types import ConversationBaseline, TurnProvenance, TurnResult, TurnSubmission, world_turn_key
from application_state.content import pages
from application_state.errors import ApplicationStateConflictError
from application_state.unit_of_work import unit_of_work
from apps.live_control_server.services import conversation_opening as opening, hosted_native_graph_access as access

from tests.application_state.test_agent_conversation_service import _submitted_intent
from tests.application_state.test_conversation_library import new
from tests.page_fixtures import create_page_fixture, save_page

OLD = "The courier carried a letter."
NEW = "The courier carried a copper bell."
BODY = "# City\n\n## Docks\n\n⛵ A skiff.\n\n## Road\n\n" + OLD + "\n\nFin."


@pytest.fixture
def edit(application_state_dsn, tmp_path, monkeypatch):
    # This PR tests the owner before offering the capability to Jev.
    spec = replace(catalog.PREPARE, key=action.KEY, verified_change=action.verified_change,
        atomic=catalog.AtomicEffect(action.Correct, action.commit, action.read_receipts, SavedPassageLink, "saved_passage"))
    monkeypatch.setattr(catalog, "CAPABILITIES", {**catalog.CAPABILITIES, spec.key: spec})
    bindings = opening.bindings()
    monkeypatch.setattr(opening, "bindings", lambda: (*bindings, replace(bindings[-1], capability=spec, undo=action.undo)))
    world = "passage-" + uuid4().hex
    principal = access.HostedOwnerGraphPrincipal(role="gm", auth_method="hosted_owner",
        managed_world_id=world, dms_subject="gm", subject="hosted_dms:gm")

    def owner(subject, scope):
        assert (subject, scope) == ("gm", world)

    monkeypatch.setattr(access, "_require_world_owner", owner)
    document = create_page_fixture(tmp_path, world_id=world, campaign_id=world,
        title="Test page", kind="worldbuilding_source", source_domain="worldbuilding",
        document_class="lore", authority_state="draft", visibility_state="internal").document_id

    def save(text):
        save_page(tmp_path, document, text)

    # Earlier Page history contains an authentic but unrelated reversal of the same words.
    save(BODY.replace(OLD, NEW))
    save(BODY)
    with pages.page_read_snapshot() as conn:
        page = pages.saved_prose_snapshot(conn, UUID(document), world_id=world)
    start = page.markdown.encode().index(OLD.encode())
    target = paragraph_identity(UUID(document), page, start, start + len(OLD), sha256(OLD.encode()).hexdigest())
    service = AgentConversationService()
    conversation = new(service, world)
    pointer = service.get_world_pointer(world)
    text = "Correct the courier account. It was a copper bell."
    client = str(uuid4())
    baseline = ConversationBaseline(expected_active_conversation_id=conversation,
        expected_pointer_revision=pointer.revision, observed_reply_id=None)
    actor = actor_key(principal.subject)
    admission = service.admit_conversation(world, actor, client, baseline, message=text)
    accepted = service.accept_turn(TurnSubmission(
        world_id=world, conversation_id=conversation, client_turn_id=client, idempotency_key=world_turn_key(world, client),
        conversation_baseline=baseline, expected_conversation_revision=admission.conversation.revision, user_text=text,
        provenance=TurnProvenance(world_id=world, surface_resolution="resolved", surface_id="workspace",
            surface_instance_id="home", primary_work={"resolution": "absent"}, selected_object={"resolution": "absent"}),
        submitted_intent_v1=_submitted_intent(world, text, client_thread_id=client,
            surface_id="workspace", surface_instance_id="home")))
    ident = accepted.turn_id
    service.begin_turn(world, conversation, ident, expected_revision=accepted.revision)
    with unit_of_work() as conn:
        conn.execute("""INSERT INTO agent.capability_claim
            (turn_id, capability, actor_key, origin_turn, grant_basis, opening)
            VALUES (%s,%s,%s,%s,'instruction',%s)""",
            (ident, spec.key, actor, ident, Jsonb({"attempt": 1, "receipt": {}, "execution": {}})))
        turn = repository.get_turn(conn, world, ident)
    command = action.Correct(Dispatch(capability=spec.key, turn_id=ident, attempt=turn.attempt),
                             pointer.revision, target, NEW, principal)
    result = TurnResult(world_id=world, conversation_id=conversation, turn_id=ident, expected_revision=turn.revision,
                        assistant_text=action.SAVED + NEW)
    transition = Transition(capability=spec.key, actor_key=actor, previous_question=None, outcome="committed")

    def commit(**changes):
        return service.complete_objective_turn(result, transition, subject=principal.subject, command=replace(command, **changes))

    def snapshot():
        with pages.page_read_snapshot() as conn:
            state = pages.saved_prose_snapshot(conn, target.document_id, world_id=world)
            jobs = conn.execute("SELECT count(*) FROM ingest.document_revision_work WHERE source_id=%s",
                                (target.document_id,)).fetchone()[0]
            receipts = conn.execute("SELECT count(*) FROM agent.passage_receipt WHERE turn_id=%s", (ident,)).fetchone()[0]
            return state.markdown, state.object_revision, jobs, receipts

    def undo(who=principal):
        return opening.undo_action(world, conversation, ident, who)

    def history():
        exact = library.read_saved_outcome(world, turn.idempotency_key, expected_conversation_id=conversation)
        link = exact["saved_passage"]
        assert library.read_active_messages(world, retry_lineage=True)["messages"][-1]["saved_passage"] == link
        assert library.read_saved_turns(world, conversation)["turns"][-1]["saved_passage"] == link
        return link

    return SimpleNamespace(commit=commit, undo=undo, save=save, history=history, snapshot=snapshot,
                           principal=principal, world=world, ident=ident, service=service, target=target)


def test_saved_change_replays_and_undo_preserves_other_sections(edit):
    _, revision, jobs, _ = edit.snapshot()
    edit.commit()
    expected = BODY.replace(OLD, NEW)
    assert edit.snapshot() == (expected, revision + 1, jobs + 1, 1)
    assert edit.history()["change"] == {"before": OLD, "after": NEW}
    with pytest.raises(ApplicationStateConflictError, match="original saved action"):
        edit.commit()
    assert edit.snapshot() == (expected, revision + 1, jobs + 1, 1)
    later = expected.replace("A skiff.", "Three ships.\n\nHeavy rain.")
    edit.save(later)
    location = passage_location(edit.service, edit.world, edit.ident)
    assert location["content_sha256"] == sha256(later.encode()).hexdigest()
    assert location["start_line"] == location["end_line"] == later.splitlines().index(NEW) + 1
    inverse = edit.undo()
    with pytest.raises(ApplicationStateConflictError):
        passage_location(edit.service, edit.world, edit.ident)
    restored = edit.snapshot()
    assert restored == (later.replace(NEW, OLD), revision + 3, jobs + 3, 2)
    assert edit.history()["change"] == {"before": OLD, "after": NEW, "undo": inverse.model_dump(mode="json")}
    assert edit.undo() == inverse and edit.snapshot() == restored


@pytest.mark.parametrize("problem", ["conflict", "duplicate", "revoked", "actor", "world", "dirty"])
def test_no_unsafe_restoration(edit, monkeypatch, problem):
    edit.commit()
    who = edit.principal
    if problem == "conflict":
        edit.save(BODY.replace(OLD, "The courier vanished."))
    elif problem == "duplicate":
        edit.save(BODY.replace(OLD, NEW) + "\n\n## Other\n\n" + NEW)
    elif problem == "revoked":
        def denied(*_):
            raise ApplicationStateConflictError("Lost World access")
        monkeypatch.setattr(access, "_require_world_owner", denied)
    elif problem == "actor":
        who = replace(who, subject="hosted_dms:other", dms_subject="other")
    elif problem == "world":
        who = replace(who, managed_world_id="other")
    else:
        state = pages.snapshot_page(str(edit.target.document_id), world_id=edit.world)
        pages.save_draft(str(edit.target.document_id), "Private draft", world_id=edit.world,
            expected_revision=state.page.object_revision, expected_working_copy_revision=state.working_copy_revision)
    before = edit.snapshot()
    with pytest.raises(ApplicationStateConflictError):
        edit.undo(who)
    assert edit.snapshot() == before
    assert "undo" not in edit.history()["change"]


@pytest.mark.parametrize("inverse", [False, True])
def test_receipt_failure_reverts_page_and_ingestion(edit, monkeypatch, inverse):
    if inverse:
        edit.commit()
    before = edit.snapshot()
    load = action._load

    def fail(*args, **kwargs):
        for key, saved, restored in load(*args, **kwargs):
            if (restored is not None) == inverse:
                raise ApplicationStateConflictError("Readback failed")
            yield key, saved, restored

    monkeypatch.setattr(action, "_load", fail)
    with pytest.raises(ApplicationStateConflictError, match="Readback failed"):
        (edit.undo if inverse else edit.commit)()
    assert edit.snapshot() == before


def test_different_command_cannot_reuse_the_accepted_reply(edit):
    before = edit.snapshot()
    with pytest.raises(ApplicationStateConflictError):
        edit.commit(replacement="Another revision.")
    assert edit.snapshot() == before


def test_undo_compares_the_before_image_with_page_history(edit):
    edit.commit()
    forged = "The courier carried a parcel."
    assert len(forged) == len(OLD)
    with unit_of_work() as conn:
        payload, = conn.execute("SELECT payload FROM agent.passage_receipt WHERE turn_id=%s",
                                (edit.ident,)).fetchone()
        payload["original"] = forged
        payload["before"]["paragraph_sha256"] = sha256(forged.encode()).hexdigest()
        action.Edit.model_validate(payload)  # Internally consistent, but never committed.
        conn.execute("UPDATE agent.passage_receipt SET payload=%s WHERE turn_id=%s", (Jsonb(payload), edit.ident))
    before = edit.snapshot()
    with pytest.raises(ApplicationStateConflictError, match="Page history"):
        edit.undo()
    assert edit.snapshot() == before


def test_undo_retry_rejects_an_inverse_without_a_restoring_revision(edit):
    from uuid import uuid5

    edit.commit()
    with unit_of_work() as conn:
        payload, = conn.execute("SELECT payload FROM agent.passage_receipt WHERE turn_id=%s",
                                (edit.ident,)).fetchone()
        saved = action.Edit.model_validate(payload)
        fake = action.Edit(turn_id=edit.ident, document_title=saved.document_title, before=saved.after,
            after=saved.before.model_copy(update=dict(work_revision_id=uuid4(),
                object_revision=saved.after.object_revision + 1, working_copy_revision=saved.after.working_copy_revision + 1)),
            original=NEW, replacement=OLD)
        conn.execute("INSERT INTO agent.passage_receipt (turn_id,inverse,operation_id,payload) VALUES (%s,true,%s,%s)",
            (edit.ident, uuid5(edit.ident, f"undo:{action.KEY}"), Jsonb(fake.model_dump(mode="json"))))
    before = edit.snapshot()
    with pytest.raises(ApplicationStateConflictError, match="Page history"):
        edit.undo()
    assert edit.snapshot() == before and NEW in before[0]


def test_undo_retry_cannot_use_an_older_real_reversal(edit):
    from uuid import uuid5
    from application_state.content.repository import get_work_revision, get_work_revision_by_n

    edit.commit()
    with unit_of_work() as conn:
        payload, = conn.execute("SELECT payload FROM agent.passage_receipt WHERE turn_id=%s",
                                (edit.ident,)).fetchone()
        saved = action.Edit.model_validate(payload)
        before = get_work_revision(conn, saved.before.work_revision_id)
        earlier = get_work_revision_by_n(conn, saved.after.document_id, before.revision_n - 1)
        assert earlier.markdown == BODY.replace(OLD, NEW)
        fake = action.Edit(turn_id=edit.ident, document_title=saved.document_title,
            before=saved.after.model_copy(update=dict(work_revision_id=earlier.work_revision_id)),
            after=saved.before.model_copy(update=dict(object_revision=saved.after.object_revision + 1,
                working_copy_revision=saved.after.working_copy_revision + 1)),
            original=NEW, replacement=OLD)
        conn.execute("INSERT INTO agent.passage_receipt (turn_id,inverse,operation_id,payload) VALUES (%s,true,%s,%s)",
            (edit.ident, uuid5(edit.ident, f"undo:{action.KEY}"), Jsonb(fake.model_dump(mode="json"))))
    before = edit.snapshot()
    with pytest.raises(ApplicationStateConflictError, match="Page history"):
        edit.undo()
    assert edit.snapshot() == before and NEW in before[0]


def test_two_undo_requests_return_one_restoring_revision(edit):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    edit.commit()
    _, revision, jobs, _ = edit.snapshot()
    ready = Barrier(2)

    def restore():
        ready.wait(timeout=10)
        return edit.undo()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [pool.submit(restore) for _ in range(2)]
        first, second = (r.result(timeout=20) for r in results)
    assert first == second
    assert edit.snapshot() == (BODY, revision + 1, jobs + 1, 2)
    assert edit.history()["change"]["undo"] == first.model_dump(mode="json")


@pytest.mark.parametrize("problem", ["revoked", "stale", "pointer", "preview"])
def test_refuse_before_commit(edit, monkeypatch, problem):
    if problem == "revoked":
        calls = []

        def owner(*_):
            calls.append(True)
            if len(calls) > 1:
                raise ApplicationStateConflictError("Revoked at save")

        monkeypatch.setattr(access, "_require_world_owner", owner)
    elif problem == "stale":
        edit.save(BODY.replace(OLD, "A new account."))
    elif problem == "pointer":
        new(edit.service, edit.world)
    else:
        with unit_of_work() as conn:
            conn.execute("UPDATE agent.capability_claim SET grant_basis='preview' WHERE turn_id=%s", (edit.ident,))
    original = edit.snapshot()
    with pytest.raises(ApplicationStateConflictError):
        edit.commit()
    assert edit.snapshot() == original


def test_runtime_append_only_grant_and_world_fence(edit, application_state_dsn):
    from pathlib import Path
    import psycopg

    grant = (Path(__file__).parents[2] / "deploy/production/grant-passage-receipt.sql").read_text()
    with psycopg.connect(application_state_dsn) as conn, conn.transaction(force_rollback=True):
        if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname='dmb_app_runtime'").fetchone():
            conn.execute("CREATE ROLE dmb_app_runtime")
        conn.execute("GRANT USAGE ON SCHEMA agent, workspace TO dmb_app_runtime")
        conn.execute("GRANT SELECT (turn_id, world_id) ON agent.turn TO dmb_app_runtime")
        conn.execute("GRANT SELECT (world_id, request, cleaned_at, receipt, phase_xid) "
                     "ON workspace.purge_operation TO dmb_app_runtime")
        conn.execute("GRANT EXECUTE ON FUNCTION workspace.check_world_write(text, boolean) TO dmb_app_runtime")
        conn.execute("REVOKE ALL ON agent.passage_receipt FROM dmb_app_runtime")
        with pytest.raises(psycopg.errors.RaiseException, match="read and append"), conn.transaction():
            conn.execute("GRANT UPDATE (payload) ON agent.passage_receipt TO dmb_app_runtime")
            conn.execute(grant)
        conn.execute(grant)
        conn.execute(grant)
        conn.execute("SET LOCAL ROLE dmb_app_runtime")
        append = """INSERT INTO agent.passage_receipt (turn_id, inverse, operation_id, payload)
                    VALUES (%s,false,%s,'{}') RETURNING turn_id"""
        with psycopg.connect(application_state_dsn) as other:
            other.execute("SELECT pg_advisory_xact_lock(hashtextextended('buddy-world:' || %s, 0))", (edit.world,))
            with pytest.raises(psycopg.errors.LockNotAvailable), conn.transaction():
                conn.execute(append, (edit.ident, edit.ident))
        assert conn.execute(append, (edit.ident, edit.ident)).fetchone() == (edit.ident,)
        for sql in ("UPDATE agent.passage_receipt SET payload=payload WHERE false",
                    "DELETE FROM agent.passage_receipt WHERE false", "TRUNCATE agent.passage_receipt"):
            with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                conn.execute(sql)
