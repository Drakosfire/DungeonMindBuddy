"""Check the saved HTTP outcome against a sheet chosen before dispatch."""

from uuid import uuid4
from tests.application_state.test_conversation_roster_commit import (  # noqa: F401
    selected,
    scene_case,
    revision_case,
    prepared,
    world_chat,
)
import pytest
from tests.application_state.test_conversation_roster_commit import (
    read,
    WORLD,
    roster_commit,
    test_shared_roster_dispatch as dispatch,
)
from tests.test_saved_turn_recovery import _outcome
from application_state.combat_encounters.scene_roster import verified_sources
from application_state.unit_of_work import unit_of_work
from evals.think_with_me.handoff import verify


@pytest.mark.parametrize("case", ["ready", "saving", "saving_choice"])
def test_saved_http(selected, world_chat, monkeypatch, case, revision_case):  # noqa: F811
    from application_state.world_mechanics.types import MechanicsLocator

    manual = selected.selection.rows[0]
    base = manual.model_copy(
        update=dict(
            locator=MechanicsLocator.model_validate(revision_case.request["base"])
        )
    )
    assert manual.locator != base.locator
    accepted = selected.selection.model_copy(update=dict(rows=(base,)))
    with verified_sources(
        world_id=WORLD, request=accepted, authorize=lambda: None
    ) as rows:
        original = [
            dict(snapshot=row.snapshot.model_dump(mode="json"), count=row.count)
            for row in rows
        ]
    with verified_sources(
        world_id=WORLD, request=selected.selection, authorize=lambda: None
    ) as rows:
        intended = [
            dict(snapshot=row.snapshot.model_dump(mode="json"), count=row.count)
            for row in rows
        ]
    # Only the simulated clarification menu explicitly offers the manual revision.
    choice = case == "saving_choice"
    expected, rejected = (intended, original) if choice else (original, intended)
    before = read(selected).json()
    assert before is None
    seen = []
    complete = roster_commit.complete

    def observe(*args, **kwargs):
        admission = kwargs["admission"]
        seen.append(
            (
                kwargs["request"],
                admission.client_turn_id,
                admission.conversation.conversation_id,
            )
        )
        return complete(*args, **kwargs)

    monkeypatch.setattr(roster_commit, "complete", observe)
    dispatch(world_chat, selected, monkeypatch, case)
    ((request, client_id, conversation_id),) = seen
    outcome = _outcome(world_chat.client, WORLD, str(client_id))
    assert outcome.status_code == 200
    saved = outcome.json()["saved_turn"]
    assert saved["status"] == "completed"
    assert saved["client_turn_id"] == str(client_id)
    with unit_of_work(selected.dsn) as conn:
        receipt = conn.execute(
            "SELECT to_jsonb(r) FROM combat.scene_roster_receipt r WHERE operation_id=%s",
            (request.operation_id,),
        ).fetchone()[0]
    packet = dict(
        world=WORLD,
        pin=selected.selection.pin.model_dump(mode="json"),
        markdown=selected.rev.markdown,
        command=request.model_dump(mode="json"),
        intended=expected,
        before=before,
        after=read(selected).json(),
        receipt=receipt,
        client_turn_id=str(client_id),
        conversation_id=str(conversation_id),
        saved=saved,
    )
    for change in (
        dict(status="interrupted"),
        dict(client_turn_id=str(uuid4())),
        dict(conversation_id=str(uuid4())),
    ):
        with pytest.raises(ValueError, match="Unconfirmed preparation turn"):
            verify(dict(packet, saved=dict(saved, **change)))
    assert request.rows[0].locator == (manual if choice else base).locator
    with pytest.raises(ValueError, match="Wrong selection"):
        verify(dict(packet, intended=rejected))
    with pytest.raises(ValueError, match="Wrong saved turn"):
        verify(dict(packet, saved=dict(saved, turn_id=str(uuid4()))))
    actors = packet["after"]["encounter"]["draft"]["entities"]
    assert [(actor["ac"], actor["hp"]) for actor in actors] == [
        (20, 28) if choice else (15, 68)
    ] * 2
    assert verify(packet) == dict(total=2, managed=2, outcome="created")
