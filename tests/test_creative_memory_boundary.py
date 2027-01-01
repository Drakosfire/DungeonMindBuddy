"""Separate conversation restoration from intentional recall across chats."""

import asyncio
import json
from uuid import uuid4

from application_state.agent_conversation.types import ConversationCommand, ReopenCommand
from application_state.world_catalog.service import create_world
from apps.live_control_server.services import pi_world_loop
from tests.test_plan_jev_harness import _world_discussion


def test_cold_conversation_boundary(application_state_dsn, monkeypatch, tmp_path, request):
    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AUTH_MODE", "local_operator")
    create_world(name="Managed")
    exchanges = [
        ("Give me two ideas for the festival.", "One, a bronze kite. Two, a singing lantern."),
        ("Keep the second. Drop the kite. Who made it is still open.", "A singing lantern, maker unknown."),
        ("Correction, it hums instead of singing.", "The lantern hums. Its maker remains open."),
    ]
    probe = "Give me the next festival beat."

    workers = []
    original_init = pi_world_loop._Worker.__init__

    def observe_worker(worker):
        original_init(worker)
        workers.append(worker.process)

    monkeypatch.setattr(pi_world_loop._Worker, "__init__", observe_worker)

    def send(question, reply, surface, switch=None):
        pi_world_loop._shutdown()
        assert all(proc.poll() is not None for proc in workers)
        count = len(workers)

        def inspect(service, world, capture_pointer, post, wire, decisions, **_):
            if switch:
                pointer = service.get_world_pointer(world)
                args = dict(world_id=world, command_id=uuid4(),
                            expected_pointer_revision=pointer.revision,
                            expected_active_conversation_id=pointer.active_conversation_id)
                if switch == "new":
                    service.new_conversation(ConversationCommand(**args))
                else:
                    service.reopen_conversation(ReopenCommand(**args, conversation_id=switch))
            result = asyncio.run(post(stream=True, overrides=dict(conversation_baseline=capture_pointer())))
            assert result.status_code == 200
            active = service.get_world_pointer(world).active_conversation_id
            rows = service.list_turns(world, active)
            assert (rows[-1].user_text, rows[-1].assistant_text) == (question, reply)
            domain, action = [json.loads(item.content) for item in decisions.provider_requests]
            writer, = wire.calls
            assert len(workers) > count
            if switch == "new":
                for payload in (domain, action, json.loads(writer.content)):
                    for pair in exchanges:
                        for text in pair:
                            assert text not in json.dumps(payload, ensure_ascii=False)
            messages = json.loads(writer.content)["input"]
            assert json.loads(messages[2]["content"])["user_question"] == question
            pairs = domain["state"].get("completed_exchanges", [])
            assert pairs == action["state"].get("completed_exchanges", [])
            history = json.loads(messages[0]["content"])["dialogue_reference"]
            assert history == [dict(role=role, content=pair[key]) for pair in pairs
                               for role, key in (("user", "earlier_request"), ("assistant", "earlier_reply"))]
            return active, [(p["earlier_request"], p["earlier_reply"]) for p in pairs]

        with monkeypatch.context() as patch:
            return _world_discussion(application_state_dsn, patch, tmp_path, surface, "direct", request,
                                     retry_probe=inspect, message_override=question,
                                     writer_segments=[dict(kind="discussion", text=reply)])

    for index, (question, reply) in enumerate(exchanges):
        original, history = send(question, reply, "build")
        assert history == exchanges[:index]
    other, fresh = send(probe, "A crowd gathers.", "workspace", "new")
    assert other != original and not fresh
    reopened, restored = send(probe, "The market opens.", "workspace", original)
    assert reopened == original and restored == exchanges
