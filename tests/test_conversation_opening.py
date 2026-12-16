"""One pending objective across all opening producers."""
import asyncio
from types import SimpleNamespace
from uuid import uuid4

import pytest

from application_state.agent_conversation.connect_objective import Continuation
from apps.live_control_server.services import conversation_opening as opening


@pytest.mark.parametrize("claimed", (True, False))
@pytest.mark.parametrize("outcome", ("resolve", "new", "error", "cancel"))
def test_preparation_never_sends_a_redundant_opening(monkeypatch, claimed, outcome):
    steps = []
    adapter = SimpleNamespace(fence=claimed or None)
    answer = Continuation(question_turn=uuid4(), turn_id=uuid4(), change="select", participant="mira")
    wire = object()

    def claim(prepared):
        assert prepared is wire and adapter.fence is None
        steps.append("claim")
        adapter.fence = True

    async def authorize(prepared):
        assert prepared is wire and adapter.fence
        steps.append("authorize")
        return True

    async def record(event):
        steps.append(event.outcome)
        return True

    async def decide(request):
        try:
            assert await client.authorize_wire(wire)
        except asyncio.CancelledError:
            assert await client.record_wire(SimpleNamespace(request=wire, outcome="known_not_sent"))
            raise
        await client.record_wire(SimpleNamespace(request=wire, outcome="sending"))
        return request

    async def resolve(owner, calls, transport):
        assert owner is adapter and adapter.fence
        steps.append("classify")
        if outcome == "cancel":
            raise asyncio.CancelledError
        if outcome == "error":
            raise ValueError("invalid scoped decision")
        return answer if outcome == "resolve" else None

    monkeypatch.setattr(opening, "resolve_question", resolve)
    client = opening.PendingOpening(opening.Opening(adapter, [], claim), None, authorize, record)
    client.client = SimpleNamespace(decide=decide)

    async def run():
        if outcome in {"error", "cancel"}:
            with pytest.raises(ValueError if outcome == "error" else asyncio.CancelledError):
                await client.decide("new opening")
        elif outcome == "new":
            assert await client.decide("new opening") == "new opening"
            assert await client.decide("source") == "source"
        else:
            assert await client.decide("unused opening") is answer
        assert not asyncio.all_tasks() - {asyncio.current_task()}

    asyncio.run(run())
    assert steps == ([] if claimed else ["claim"]) + ["classify"] + (
        ["authorize", "sending"] * 2 if outcome == "new" else []
    )


def test_preparation_error_propagates_without_a_continuation():
    async def failed(request):
        raise RuntimeError("SDK preparation failed")

    client = opening.PendingOpening(opening.Opening(SimpleNamespace(fence=None), []), None, None, None)
    client.client = SimpleNamespace(decide=failed)
    with pytest.raises(RuntimeError, match="SDK preparation failed"):
        asyncio.run(client.decide("unused"))
