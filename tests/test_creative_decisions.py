"""Exercise the host binding without interpreting a GM utterance in tests or runtime."""

from types import SimpleNamespace
from uuid import uuid4

import pytest

from application_state.agent_conversation import creative_decisions as memory
from application_state.agent_conversation.dialogue_projection import completed_pair
from application_state.agent_conversation.native_statement_input import digest

SCOPE = memory.Scope(
    world="harbor", actor="a" * 64, campaign="spring", branch="main", audience="gm"
)
CHOICE = memory.Choice(
    adopted="Singing lantern", rejected=("Bronze kite",), unresolved=("Maker",)
)


def exchange(number, question, reply, *, chat, scope=SCOPE):
    turn = SimpleNamespace(
        world_id=scope.world,
        conversation_id=chat,
        turn_id=uuid4(),
        sequence=number,
        revision=2,
        status="completed",
        user_text=question,
        assistant_text=reply,
    )
    return memory.bind_source(
        turn, scope=scope, origin_actor=scope.actor, admitted_pair=completed_pair(turn)
    )


def recall(current, **kwargs):
    proof = dict(
        selected=digest(current), scope=SCOPE, authorized_sources=current.sources
    )
    return memory.writer_reference(current, **(proof | kwargs))


@pytest.fixture
def adopted():
    chat = uuid4()
    old = exchange(1, "Pick a colour", "Red", chat=chat)
    proposal = exchange(
        2, "Two decorations?", "One, a bronze kite. Two, a singing lantern.", chat=chat
    )
    decision = exchange(
        3, "Keep the second, no kite. Who made it is open.", "Right.", chat=chat
    )
    selection = memory.Adoption.model_validate_json(
        '{"offer_exchange":1,"choice":{"adopted":"Singing lantern","rejected":["Bronze kite"],"unresolved":["Maker"]}}'
    )
    result = memory.adopt((old, proposal), decision, selection)
    assert result.sources == (proposal, decision) and result.choice == CHOICE
    return memory.Decision.model_validate_json(result.model_dump_json())


def test_cold_projection_correction_and_withdrawal(adopted):
    assert recall(adopted) == dict(
        kind="gm_creative_choice",
        adopted="Singing lantern",
        rejected=["Bronze kite"],
        unresolved=["Maker"],
    )
    other = uuid4()
    correction = exchange(1, "Actually, it hums.", "Got it.", chat=other)
    updated = memory.revise(
        adopted,
        expected=digest(adopted),
        gm=correction,
        change=memory.Revision(
            operation="correct",
            replacement=CHOICE.model_copy(update={"adopted": "Humming lantern"}),
        ),
    )
    current = memory.Decision.model_validate_json(updated.model_dump_json())
    assert current.sources == (*adopted.sources, correction)
    assert recall(current) == dict(
        kind="gm_creative_choice",
        adopted="Humming lantern",
        rejected=["Bronze kite"],
        unresolved=["Maker"],
    )
    assert recall(current, selected=digest(adopted)) is None
    assert recall(current, authorized_sources=(correction,)) is None
    drop = memory.Revision(operation="withdraw", replacement=None)
    instruction = exchange(2, "Drop that.", "Done.", chat=other)
    with pytest.raises(ValueError):
        memory.revise(current, expected=digest(adopted), gm=instruction, change=drop)
    withdrawn = memory.revise(
        current, expected=digest(current), gm=instruction, change=drop
    )
    assert recall(withdrawn) is None
    with pytest.raises(ValueError):
        memory.revise(
            withdrawn,
            expected=digest(withdrawn),
            gm=instruction,
            change=memory.Revision(operation="correct", replacement=CHOICE),
        )


@pytest.mark.parametrize(
    "key,value",
    [
        ("world", "port"),
        ("actor", "b" * 64),
        ("campaign", None),
        ("campaign", "fall"),
        ("branch", "what-if"),
    ],
)
def test_no_scope_expansion(adopted, key, value):
    other = SCOPE.model_copy(update={key: value})
    assert recall(adopted, scope=other) is None
    with pytest.raises(ValueError):
        memory.revise(
            adopted,
            expected=digest(adopted),
            gm=exchange(4, "Drop it", "OK", chat=uuid4(), scope=other),
            change=memory.Revision(operation="withdraw", replacement=None),
        )


def test_exclude_stale_deleted_or_ambiguous_sources(adopted):
    offer, gm = adopted.sources
    for missing in ((), (offer,), (gm,), (gm, offer)):
        assert recall(adopted, authorized_sources=missing) is None
    for changes in (dict(revision=3), dict(pair_sha256="b" * 64), dict(turn=uuid4())):
        assert (
            recall(adopted, authorized_sources=(offer.model_copy(update=changes), gm))
            is None
        )
    for offers in (
        (),
        (gm,),
        (offer, offer),
        (offer.model_copy(update={"conversation": uuid4()}),),
    ):
        with pytest.raises(ValueError):
            memory.adopt(offers, gm, memory.Adoption(offer_exchange=0, choice=CHOICE))


def test_check_actual_exchange_before_binding():
    turn = SimpleNamespace(
        world_id=SCOPE.world,
        conversation_id=uuid4(),
        turn_id=uuid4(),
        sequence=1,
        revision=1,
        status="completed",
        user_text="Ideas?",
        assistant_text="A",
    )
    pair = completed_pair(turn)
    for actor in (None, "", "b" * 64):
        with pytest.raises(ValueError):
            memory.bind_source(
                turn, scope=SCOPE, origin_actor=actor, admitted_pair=pair
            )
    for changes in (
        dict(world_id="across"),
        dict(status="interrupted"),
        dict(user_text="Changed"),
        dict(assistant_text="B"),
    ):
        with pytest.raises(ValueError):
            memory.bind_source(
                SimpleNamespace(**(vars(turn) | changes)),
                scope=SCOPE,
                origin_actor=SCOPE.actor,
                admitted_pair=pair,
            )


def test_model_cannot_choose_authority_or_conflicting_state():
    for value in (True, -1, "0"):
        with pytest.raises(ValueError):
            memory.Adoption(offer_exchange=value, choice=CHOICE)
    with pytest.raises(ValueError):
        memory.Adoption(offer_exchange=0, choice=CHOICE, world="elsewhere")
    with pytest.raises(ValueError):
        memory.Choice(adopted="Bell", rejected=("Bell",), unresolved=())
    with pytest.raises(ValueError):
        memory.Revision(operation="withdraw", replacement=CHOICE)
    with pytest.raises(ValueError):
        memory.Revision(operation="correct", replacement=None)


def test_only_card_changes_in_admitted_pair():
    def offer(color):
        return SimpleNamespace(model_dump=lambda *, mode: dict(color=color))

    turn = SimpleNamespace(
        world_id=SCOPE.world,
        conversation_id=uuid4(),
        turn_id=uuid4(),
        sequence=1,
        revision=1,
        status="completed",
        user_text="Which?",
        assistant_text="This one.",
        completion=SimpleNamespace(collaboration=offer("red")),
    )
    pair = completed_pair(turn)
    turn.completion.collaboration = offer("blue")
    with pytest.raises(ValueError, match="changed"):
        memory.bind_source(
            turn, scope=SCOPE, origin_actor=SCOPE.actor, admitted_pair=pair
        )


def test_exchange_order_across_conversations(adopted):
    offer, gm = adopted.sources
    earlier = exchange(1, "First?", "Red", chat=offer.conversation)
    with pytest.raises(ValueError, match="Unknown"):
        memory.adopt((offer,), gm, memory.Adoption(offer_exchange=1, choice=CHOICE))
    with pytest.raises(ValueError, match="preceding"):
        memory.adopt(
            (offer, earlier), gm, memory.Adoption(offer_exchange=0, choice=CHOICE)
        )
    change = memory.Revision(operation="correct", replacement=CHOICE)
    current = memory.revise(
        adopted,
        expected=digest(adopted),
        gm=exchange(1, "Again", "OK", chat=uuid4()),
        change=change,
    )
    with pytest.raises(ValueError, match="Out-of-order"):
        memory.revise(current, expected=digest(current), gm=earlier, change=change)


def test_pick_after_a_first_constraint_stays_on_one_offer(adopted):
    offer, gm = adopted.sources
    constraint = memory.Decision(
        sources=(offer, gm),
        choice=memory.Constraint(rejected=CHOICE.rejected, unresolved=CHOICE.unresolved),
    )
    restored = memory.Decision.model_validate_json(constraint.model_dump_json())
    assert recall(restored) == dict(
        kind="gm_creative_constraint", rejected=["Bronze kite"], unresolved=["Maker"]
    )
    assert recall(adopted)["adopted"] == "Singing lantern"
    pick = memory.Choice(
        adopted="Copper lantern", rejected=("Bronze kite", "Bell"), unresolved=("Maker",)
    )
    assert memory.pick_after_constraint(adopted, offer, pick) is None
    assert memory.pick_after_constraint(restored, gm, pick) is None
    change = memory.pick_after_constraint(restored, offer, pick)
    assert change.replacement.rejected == ("Bronze kite", "Bell")
    assert change.replacement.unresolved == ("Maker",)
    later = exchange(4, "Copper lantern.", "Yes.", chat=offer.conversation)
    advanced = memory.revise(restored, expected=digest(restored), gm=later, change=change)
    assert advanced.sources == (offer, gm, later)
    assert memory.pick_after_constraint(advanced, offer, pick) is None
    with pytest.raises(ValueError, match="Contradictory"):
        memory.pick_after_constraint(
            restored, offer, memory.Choice(adopted="Bronze kite", rejected=(), unresolved=())
        )


def test_initial_exclusion_cannot_be_replaced_by_an_adoption(adopted):
    offer, gm = adopted.sources
    excluded = memory.Decision(
        sources=(offer, gm), choice=memory.Exclusion(scene="Market", avoid="Bells")
    )
    assert recall(excluded) == dict(kind="gm_scene_exclusion", scene="Market", avoid="Bells")
    assert memory.pick_after_constraint(excluded, offer, CHOICE) is None
    with pytest.raises(ValueError):
        memory.Decision(sources=(offer, gm), choice=None)
