"""Exercise private decision lifetime on real App turns with fresh connections."""

from uuid import uuid4

import psycopg
import pytest

from application_state.agent_conversation import (
    AgentConversationService,
    creative_store as store,
)
from application_state.agent_conversation.creative_decisions import (
    Scope,
    Choice,
    Adoption,
    Revision,
    adopt,
)
from application_state.agent_conversation.dialogue_projection import completed_pair
from application_state.agent_conversation.creative_library import entries
from application_state.agent_conversation.native_statement_input import digest
from application_state.agent_conversation.types import (
    ConversationBaseline,
    ConversationDeleteCommand,
    TurnSubmission,
    TurnResult,
    world_turn_key,
)
from tests.application_state.test_agent_conversation_service import (
    _submitted_intent,
    _provenance,
)
from tests.application_state.test_conversation_trash import new, command

WORLD = "world-one"
GM = Scope(world=WORLD, actor="a" * 64, campaign="spring", branch="main", audience="gm")


def allow(scope, turn):
    assert scope == GM
    return completed_pair(turn)


def send(dsn, service, chat, question, reply):
    client = str(uuid4())
    admission = service.admit_conversation(
        WORLD,
        GM.actor,
        client,
        ConversationBaseline(
            expected_active_conversation_id=chat,
            expected_pointer_revision=service.get_world_pointer(WORLD).revision,
        ),
    )
    submission = TurnSubmission(
        world_id=WORLD,
        conversation_id=chat,
        idempotency_key=world_turn_key(WORLD, client),
        expected_conversation_revision=admission.conversation.revision,
        user_text=question,
        provenance=_provenance(),
        submitted_intent_v1=_submitted_intent(WORLD, question),
    )
    with pytest.raises(ValueError, match="Wrong GM"):
        service._accept_turn(
            submission,
            creative_origin=(admission, GM.model_copy(update={"actor": "b" * 64})),
        )
    turn = service._accept_turn(submission, creative_origin=(admission, GM))
    assert service._accept_turn(submission, creative_origin=(admission, GM)) == turn
    with psycopg.connect(dsn) as conn:
        with pytest.raises(psycopg.errors.ForeignKeyViolation), conn.transaction():
            conn.execute(
                "UPDATE agent.creative_origin SET world_id='other' WHERE turn_id=%s",
                (turn.turn_id,),
            )
    running = service.begin_turn(
        WORLD, chat, turn.turn_id, expected_revision=turn.revision
    )
    service.complete_turn(
        TurnResult(
            world_id=WORLD,
            conversation_id=chat,
            turn_id=turn.turn_id,
            expected_revision=running.revision,
            assistant_text=reply,
        )
    )
    with psycopg.connect(dsn) as conn:
        return store.source(conn, GM, turn.turn_id, allow)


@pytest.mark.parametrize("withdraw", [False, True])
def test_cold_decision(application_state_dsn, withdraw):
    dsn = application_state_dsn
    service = AgentConversationService()
    chat = new(service)
    offer = send(dsn, service, chat, "Decorations?", "A kite or a lantern.")
    gm = send(dsn, service, chat, "Second. No kite. Who made it is open.", "Agreed.")
    choice = Choice(adopted="lantern", rejected=("kite",), unresolved=("maker",))
    original = adopt((offer,), gm, Adoption(offer_exchange=0, choice=choice))
    with psycopg.connect(dsn) as conn:
        from application_state.world_catalog.purge_content import _STAMP

        def stamp():
            return sorted(conn.execute(_STAMP, {"world": WORLD}).fetchall())

        before = stamp()
        store.save(conn, GM, original, allow)
        assert before != stamp()
    other = new(service)
    correction = send(
        dsn, service, other, "Forget it" if withdraw else "Make it silver", "Understood"
    )
    with psycopg.connect(dsn) as conn:
        [item] = entries(conn, GM, allow)
        assert item.choice == choice
        assert item.adoption_id == gm.turn
        assert item.revision_sha256 == digest(original)
        assert item.adopted_at == item.revised_at
        assert [o.turn for o in item.origins] == [offer.turn, gm.turn]
        assert "Decorations?" not in item.model_dump_json()
        assert store.current(conn, GM, gm.turn, allow) == original
        for key, value in (
            ("world", "other"),
            ("actor", "b" * 64),
            ("campaign", None),
            ("branch", "alternative"),
        ):
            assert not entries(conn, GM.model_copy(update={key: value}), allow)
            assert (
                store.current(conn, GM.model_copy(update={key: value}), gm.turn, allow)
                is None
            )
        assert store.current(conn, GM, gm.turn, lambda *_: None) is None
        change = Revision(
            operation="withdraw" if withdraw else "correct",
            replacement=None
            if withdraw
            else choice.model_copy(update={"adopted": "silver lantern"}),
        )
        with pytest.raises(ValueError, match="Stale"):
            store.change(
                conn,
                GM,
                gm.turn,
                allow,
                expected="0" * 64,
                turn_id=correction.turn,
                revision=change,
            )
        updated = store.change(
            conn,
            GM,
            gm.turn,
            allow,
            expected=digest(original),
            turn_id=correction.turn,
            revision=change,
        )
    with psycopg.connect(dsn) as conn:
        assert store.current(conn, GM, gm.turn, allow) == (
            None if withdraw else updated
        )
        if withdraw:
            assert not entries(conn, GM, allow)
        else:
            [revised] = entries(conn, GM, allow)
            assert revised.choice == updated.choice
            assert revised.adopted_at == item.adopted_at
            assert revised.revised_at >= revised.adopted_at
            assert revised.revision_sha256 == digest(updated)
            assert revised.origins[-1].conversation == other
            assert not entries(
                conn, GM, lambda s, t: None if t.turn_id == offer.turn else allow(s, t)
            )
    service.set_conversation_trash(command(service, other), restore=False)
    with psycopg.connect(dsn) as conn:
        assert not entries(conn, GM, allow)
        assert store.current(conn, GM, gm.turn, allow) is None
    service.delete_conversation(
        ConversationDeleteCommand(**command(service, other).model_dump())
    )
    with psycopg.connect(dsn) as conn:
        assert not entries(conn, GM, allow)
        assert store.current(conn, GM, gm.turn, allow) is None
        assert conn.execute(
            "SELECT superseded FROM agent.creative_revision"
        ).fetchall() == [(True,)]
    service.set_conversation_trash(command(service, chat), restore=False)
    service.delete_conversation(
        ConversationDeleteCommand(**command(service, chat).model_dump())
    )
    with psycopg.connect(dsn) as conn:
        assert not conn.execute("SELECT 1 FROM agent.creative_revision").fetchall()
        assert not conn.execute("SELECT 1 FROM agent.creative_origin").fetchall()


def test_no_backfill_of_an_unpinned_accepted_turn(application_state_dsn):
    service = AgentConversationService()
    chat = new(service)
    client = str(uuid4())
    turn = service.accept_turn(
        TurnSubmission(
            world_id=WORLD,
            conversation_id=chat,
            idempotency_key=world_turn_key(WORLD, client),
            expected_conversation_revision=service.get_conversation(
                WORLD, chat
            ).revision,
            user_text="Older question",
            provenance=_provenance(),
            submitted_intent_v1=_submitted_intent(WORLD, "Older question"),
        )
    )
    later = service.admit_conversation(
        WORLD,
        GM.actor,
        client,
        ConversationBaseline(
            expected_active_conversation_id=chat,
            expected_pointer_revision=service.get_world_pointer(WORLD).revision,
        ),
    )
    with psycopg.connect(application_state_dsn) as conn:
        with pytest.raises(ValueError, match="original Send"):
            store._pin_origin(conn, later, GM, turn.turn_id)
        assert not conn.execute("SELECT 1 FROM agent.creative_origin").fetchall()


def test_library_rechecks_earlier_heads(application_state_dsn):
    from application_state.agent_conversation.creative_decisions import Exclusion

    dsn = application_state_dsn
    service = AgentConversationService()
    chat = new(service)
    with psycopg.connect(dsn, autocommit=True) as conn:
        decisions = []
        for idea in ("kite", "silver lantern"):
            offer = send(dsn, service, chat, "Decorations?", idea)
            gm = send(dsn, service, chat, "Use that", "Agreed")
            choice = Choice(adopted=idea, rejected=(), unresolved=())
            decision = adopt((offer,), gm, Adoption(offer_exchange=0, choice=choice))
            store.save(conn, GM, decision, allow)
            decisions.append(decision)
        avoid = send(dsn, service, chat, "No lantern at the market", "Understood")
        exclusion = Exclusion(scene="market square", avoid="lantern")
        head = store.change(
            conn,
            GM,
            gm.turn,
            allow,
            expected=digest(decision),
            turn_id=avoid.turn,
            revision=Revision(operation="exclude", replacement=exclusion),
        )
        older = decisions[0]
        assert [e.choice for e in entries(conn, GM, allow)] == [exclusion, older.choice]
        forget = send(dsn, service, chat, "Forget that exclusion", "Done")

        def revoke_during_read(scope, turn):
            if turn.turn_id == older.sources[0].turn:
                with psycopg.connect(dsn) as concurrent:
                    store.change(
                        concurrent,
                        GM,
                        gm.turn,
                        allow,
                        expected=digest(head),
                        turn_id=forget.turn,
                        revision=Revision(operation="withdraw", replacement=None),
                    )
            return allow(scope, turn)

        assert [e.choice for e in entries(conn, GM, revoke_during_read)] == [
            older.choice
        ]


def test_private_gm_edits(application_state_dsn):
    from application_state.agent_conversation.creative_management import Edit, apply
    from application_state.agent_conversation.creative_decisions import Exclusion

    dsn = application_state_dsn
    service = AgentConversationService()
    chat = new(service)
    offer = send(dsn, service, chat, "Festival?", "Kite or lantern")
    gm = send(dsn, service, chat, "Kite", "Agreed")
    choice = Choice(adopted="kite", rejected=(), unresolved=())
    original = adopt((offer,), gm, Adoption(offer_exchange=0, choice=choice))
    with psycopg.connect(dsn) as conn:
        store.save(conn, GM, original, allow)

    def edit(previous, op, replacement=None, scope=GM, authorize=allow):
        with psycopg.connect(dsn) as conn:
            return apply(
                conn,
                scope,
                gm.turn,
                authorize,
                Edit(expected=digest(previous), operation=op, replacement=replacement),
            )

    with pytest.raises(ValueError, match="No GM edit"):
        edit(original, "undo")
    first = edit(
        original, "correct", Choice(adopted="red kite", rejected=(), unresolved=())
    )
    last = edit(first, "supersede", Exclusion(scene="harbor festival", avoid="kites"))
    with psycopg.connect(dsn) as conn:
        [entry] = entries(conn, GM, allow)
        assert entry.choice == last.choice and entry.can_undo
    with pytest.raises(ValueError, match="stale"):
        edit(last, "undo", authorize=lambda *_: None)
    with pytest.raises(ValueError, match="stale"):
        edit(last, "forget", scope=GM.model_copy(update={"actor": "b" * 64}))
    restored = edit(last, "undo")
    assert restored.choice == first.choice and digest(restored) != digest(first)
    with pytest.raises(ValueError, match="stale"):
        edit(first, "forget")
    reset = edit(restored, "undo")
    assert reset.choice == choice
    with psycopg.connect(dsn) as conn:
        [entry] = entries(conn, GM, allow)
        assert not entry.can_undo
    forgotten = edit(reset, "forget")
    with pytest.raises(ValueError, match="stale"):
        edit(forgotten, "undo")
    with psycopg.connect(dsn) as conn:
        assert not entries(conn, GM, allow)
        assert store.current(conn, GM, gm.turn, allow) is None


def test_gm_edits_upgrade_preserves_choice_and_graph_cache(
    application_state_database, application_state_dsn, monkeypatch
):
    from alembic import command
    from application_state import cli
    from application_state.errors import ApplicationStateMigrationError
    from tests.application_state.database_fixture import empty_app_state

    with empty_app_state(application_state_database) as dsn:
        assert dsn == application_state_dsn
        command.upgrade(cli.alembic_config(), "20270102_0310")
        with pytest.raises(ApplicationStateMigrationError):
            cli.assert_at_head(dsn=dsn)
        # Seed using the predecessor's schema expectation, before gm_edits exists.
        with monkeypatch.context() as predecessor:
            predecessor.setattr(cli, "_alembic_head", lambda: "20270102_0310")
            service = AgentConversationService()
            chat = new(service)
            offer = send(dsn, service, chat, "Decorations?", "A kite or a lantern.")
            gm = send(dsn, service, chat, "Second.", "Agreed.")
            choice = Choice(adopted="lantern", rejected=(), unresolved=())
            original = adopt((offer,), gm, Adoption(offer_exchange=0, choice=choice))
            with psycopg.connect(dsn) as conn:
                store.save(conn, GM, original, allow)
                cache = conn.execute("SELECT 'workspace.graph_display_cache'::regclass::oid").fetchone()
        command.upgrade(cli.alembic_config(), "20270102_0311")
        with psycopg.connect(dsn) as conn:
            assert conn.execute("SELECT 'workspace.graph_display_cache'::regclass::oid").fetchone() == cache
            assert conn.execute(
                "SELECT gm_edits FROM agent.creative_revision WHERE turn_id=%s", (gm.turn,)
            ).fetchone() == ([],)
            assert store.current(conn, GM, gm.turn, allow) == original
