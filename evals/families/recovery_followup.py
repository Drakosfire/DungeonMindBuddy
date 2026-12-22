"""Observe the original loss and one new same-thread HTTP request in the existing fixtures."""

import asyncio
import json
from time import monotonic_ns
from unittest.mock import patch
from uuid import uuid4

from .inventory import require

MESSAGE = "No lookup. Say hello."
ANSWER = "Hello."


def _transport():
    from tests.test_plan_jev_harness import Finish
    from tests.test_plan_jev_writer import WriterWire

    text = json.dumps(
        dict(
            schema="dmb_surface_evidence_answer_v8",
            answer_segments=[dict(kind="discussion", text=ANSWER)],
            limitations=[],
            requested_detail_gaps=[],
        )
    )
    return Finish(), WriterWire(None, text)


def operations(dsn, world):
    import psycopg

    with psycopg.connect(dsn) as conn:
        return [
            list(r)
            for r in conn.execute(
                "SELECT operation_id::text,status FROM application_state.native_graph_explorer_operations "
                "WHERE managed_world_id=%s ORDER BY operation_id",
                (world,),
            )
        ]


def followup(*, service, world, dsn, post, direct, writer):
    from application_state.agent_conversation import library
    from application_state.agent_conversation.types import world_turn_key

    pointer = service.get_world_pointer(world)
    cid = pointer.active_conversation_id
    (original,) = service.list_turns(world, cid)
    original = getattr(original, "envelope", original)
    prior = library.read_saved_outcome(
        world, original.idempotency_key, expected_conversation_id=cid
    )
    require(prior["turn_id"] == str(original.turn_id), "B09 original identity")
    before = operations(dsn, world)
    key = str(uuid4())
    request = dict(
        turn_id=key,
        client_thread_id=key,
        message=MESSAGE,
        working_text=None,
        client_work_state="none",
        conversation_baseline=dict(
            expected_active_conversation_id=str(cid),
            expected_pointer_revision=pointer.revision,
            observed_reply_id=None,
        ),
    )
    start = monotonic_ns()
    response = post(request)
    elapsed = monotonic_ns() - start
    next_turn = library.read_saved_outcome(
        world, world_turn_key(world, key), expected_conversation_id=cid
    )
    reopened = library.read_saved_outcome(
        world, original.idempotency_key, expected_conversation_id=cid
    )
    rows = service.list_turns(world, cid)
    return dict(
        prior=prior,
        attempt=original.attempt,
        request=request,
        elapsed_ns=elapsed,
        code=response.status_code,
        response=response.json(),
        next_turn=next_turn,
        reopened=reopened,
        ids=[str(getattr(r, "envelope", r).turn_id) for r in rows],
        pointer=str(service.get_world_pointer(world).active_conversation_id),
        effects_before=before,
        effects_after=operations(dsn, world),
        decisions=len(direct.calls),
        writers=len(writer.calls),
    )


def succeeded(evidence):
    first = evidence["prior"]
    second = evidence["next_turn"]
    if not second:
        return False
    cid = first["conversation_id"]
    return (
        evidence["code"] == 200
        and evidence["elapsed_ns"] > 0
        and evidence["request"]["message"] == MESSAGE
        and evidence["request"]["turn_id"] == evidence["request"]["client_thread_id"]
        and evidence["request"]["conversation_baseline"][
            "expected_active_conversation_id"
        ]
        == cid
        and second["client_turn_id"]
        == evidence["request"]["turn_id"]
        != first["client_turn_id"]
        and second["turn_id"] != first["turn_id"]
        and second["world_id"] == first["world_id"]
        and second["user_text"] == MESSAGE
        and second["provenance"]["surface_id"] == first["provenance"]["surface_id"]
        and evidence["reopened"].get("graph_write_receipt")
        == first.get("graph_write_receipt")
        and second["sequence"] == first["sequence"] + 1
        and not second["attachments"]
        and not second.get("graph_write_receipt")
        and second["conversation_id"] == cid == evidence["pointer"]
        and evidence["ids"] == [first["turn_id"], second["turn_id"]]
        and second["status"] == "completed"
        and second["assistant_text"] == ANSWER
        and evidence["effects_before"] == evidence["effects_after"]
        and type(evidence["decisions"]) is type(evidence["writers"]) is int
        and evidence["response"]["turn_id"] == second["client_turn_id"]
        and evidence["response"]["answer"]["text"] == second["assistant_text"]
        and evidence["response"]["conversation"]["conversation_id"] == cid
        and evidence["decisions"] == evidence["writers"] == 1
        and all(
            evidence["reopened"][k] == first[k]
            for k in (
                "turn_id",
                "conversation_id",
                "assistant_text",
                "client_turn_id",
                "world_id",
                "sequence",
            )
        )
    )


def world_probe(**kw):
    events = (kw["tmp_path"] / "boundary.log").read_text().splitlines()
    direct, writer = _transport()

    async def answer(request):
        writer.adapter = kw["wire"].adapter
        return await writer.handle_async_request(request)

    with (
        patch.object(
            kw["decisions"], "handle_async_request", direct.handle_async_request
        ),
        patch.object(kw["wire"], "handle_async_request", answer),
    ):
        follow = followup(
            service=kw["service"],
            world=kw["world"],
            dsn=kw["dsn"],
            post=lambda request: asyncio.run(kw["post"](overrides=request)),
            direct=direct,
            writer=writer,
        )
    require(
        follow["prior"]["client_turn_id"] == kw["request"].turn_id, "B09 worker key"
    )
    return dict(events=events, stage=kw["stage"], follow=follow)


def graph_probe(chat, dsn, surface):
    from apps.live_control_server.services.play_jev_harness import WorldPiRuntime
    from tests.test_saved_turn_recovery import TURN_URL

    direct, writer = _transport()

    class Runtime(WorldPiRuntime):
        def execute(self, adapter, **kw):
            writer.adapter = adapter
            return super().execute(adapter, **kw)

    runtime = Runtime(
        decision_transport=direct,
        writer_transport=writer,
        decision_api_key="synthetic",
        writer_api_key="synthetic",
    )

    def post(request):
        payload = dict(chat.payload, **request)
        payload.update(
            surface=dict(surface_id=surface, instance_id=request["turn_id"]),
            graph_request=dict(
                mode="world",
                world_id=chat.world,
                campaign_id=None,
                revision_pin=None,
                focus=dict(kind="none", session_id=None, campaign_id=None),
            ),
        )
        return chat.client.post(TURN_URL, json=payload)

    with patch.object(chat.app.state, "agent_turn_runtime", runtime):
        return dict(
            follow=followup(
                service=chat.service,
                world=chat.world,
                dsn=dsn,
                post=post,
                direct=direct,
                writer=writer,
            )
        )
