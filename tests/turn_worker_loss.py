"""Process-loss checks for the isolated APP and synthetic transport fixtures."""
import asyncio
import json
import multiprocessing
import os
import signal
import sys

import psycopg
import pytest


def kill_worker_at(send, after_start=None):
    """A missing fault point or an ordinary worker exception must fail the test."""
    if sys.platform != "linux":
        pytest.skip("The hosted worker qualification runs on Linux")
    child = multiprocessing.get_context("fork").Process(target=send)
    child.start()
    try:
        if after_start:
            after_start(child)
        child.join(30)
        assert child.exitcode == -signal.SIGKILL, child.exitcode
    finally:
        if child.is_alive():
            child.kill()
            child.join()
        child.close()


def qualify_loss(*, stage, dsn, world, request, post, recover, check_reads, tmp_path,
                 monkeypatch, decisions, wire, service, native_graph_reads):
    from application_state.agent_conversation import library
    from apps.live_control_server.services.plan_jev_writer import PlanJevWriter

    ledger = tmp_path / "boundary.log"
    supervisor = os.getpid()

    def record(name):
        with ledger.open("a") as log:
            print(name, file=log)
        if name == stage and os.getpid() != supervisor:
            os.kill(os.getpid(), signal.SIGKILL)

    def instrument(transport, name):
        dispatch = transport.handle_async_request

        async def counted(req):
            if name == "decision":
                questions = json.loads(req.content)["questions"]
                record("domain" if set(questions) == {"domain"} else
                       "selection" if any(k.startswith("candidate_") for k in questions) else "opening")
            else:
                record(name)
            return await dispatch(req)

        monkeypatch.setattr(transport, "handle_async_request", counted)

    instrument(decisions, "decision")
    instrument(wire, "writer")
    query = native_graph_reads.prepare_query

    def counted_query(*args, **kwargs):
        record("query")
        return query(*args, **kwargs)

    monkeypatch.setattr(native_graph_reads, "prepare_query", counted_query)

    search = native_graph_reads.SearchReadService.search_entities

    def after_read(*args, **kwargs):
        result = search(*args, **kwargs)
        record("retrieval")
        return result

    monkeypatch.setattr(native_graph_reads.SearchReadService, "search_entities", after_read)

    def execute():
        authorize = PlanJevWriter.authorize
        complete = service._complete_turn

        def authorized(writer, prepared):
            result = authorize(writer, prepared)
            assert result
            record("handoff")
            return result

        def committed(*args, **kwargs):
            result = complete(*args, **kwargs)
            record("commit")
            return result

        PlanJevWriter.authorize = authorized
        service._complete_turn = committed
        asyncio.run(post(stream=True))

    kill_worker_at(execute)
    before = ledger.read_text().splitlines()
    assert before[-1] == stage
    status = library.read_turn_status(world, request.turn_id)
    turn_id = status["turn_id"]
    conversation = status["conversation_id"]
    if stage != "commit":
        assert status["status"] == "running"
        with psycopg.connect(dsn) as conn:
            assert conn.execute(
                "UPDATE agent.turn SET claim_expires_at=clock_timestamp()-interval '1 second' "
                "WHERE turn_id=%s AND status='running'", (turn_id,),
            ).rowcount == 1
        status = library.read_turn_status(world, request.turn_id)
        check_reads(status, "unconfirmed")
        identity = dict(conversation_id=str(conversation), turn_id=str(turn_id), revision=status["revision"])
        response = asyncio.run(post(continuation=identity, stream=True))
        frames = [json.loads(line[5:]) for line in response.text.splitlines() if line.startswith("data:")]
        assert response.status_code == 200 and frames
        if stage == "handoff":
            assert status.get("continuation") and frames[-1]["kind"] == "result", response.text[:400]
        else:
            assert not status.get("continuation")
            assert frames[-1]["kind"] == "error" and frames[-1]["status"] == 409
            assert frames[-1]["detail"]["code"] == "turn_continuation_unavailable"
    expected = "unconfirmed" if stage in ("retrieval", "writer") else "completed"
    for _ in range(2):
        row = asyncio.run(recover(conversation)).json()["saved_turn"]
        assert row["turn_id"] == str(turn_id) and row["status"] == expected
        assert bool(row["assistant_text"]) == (expected == "completed")
    turn, = service.list_turns(world, conversation)
    assert turn.turn_id == turn_id
    calls = ledger.read_text().splitlines()
    assert turn.attempt == 1, turn.attempt
    if stage == "handoff":
        assert turn.revision > status["revision"]
    assert calls.count("query") == calls.count("retrieval") == 1, calls
    assert calls.count("writer") == int(stage != "retrieval")
    assert calls[:2] == ["domain", "opening"] and calls.count("domain") == 1, calls
    assert calls.count("opening") == 1, calls
    assert calls.count("selection") == int(stage != "retrieval"), calls
