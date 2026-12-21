"""Exercise host authorization with the real bundled Pi process."""
import asyncio
from unittest.mock import AsyncMock, Mock

import pytest

from apps.live_control_server.services import pi_world_loop as pi


@pytest.fixture
def workers(monkeypatch):
    monkeypatch.setattr(pi, "_IDLE", pi.LifoQueue(maxsize=2))
    created = []
    original = pi._Worker

    def spawn():
        worker = original()
        created.append(worker)
        return worker

    monkeypatch.setattr(pi, "_Worker", spawn)
    yield created
    pi._shutdown()


def run(rounds, write, question="Who is there?"):
    dialogue = [{"role": "user", "content": "a\n🌎"}, {"role": "assistant", "content": "Réponse"}]
    return asyncio.run(pi.run_loop(dialogue=dialogue, question=question, rounds=rounds, write=write, trace=None))


def test_reuse_and_writer_handoff(workers):
    rounds = Mock(decide=AsyncMock(), current=object())
    rounds.apply.side_effect = lambda: setattr(rounds, "current", None)
    write = AsyncMock(return_value="committed")
    assert run(rounds, write) == "committed"
    assert run(None, write, "Only the writer.") == "committed"
    rounds.decide.assert_awaited_once()
    rounds.apply.assert_called_once()
    assert write.await_count == 2
    assert len(workers) == 1 and workers[0].sequence == 6


def test_worker_loss_after_decision_cannot_apply_or_write(workers):
    async def selected():
        workers[0].process.kill()
        workers[0].process.wait(timeout=3)

    rounds = Mock(decide=AsyncMock(side_effect=selected), current=object())
    write = AsyncMock()
    with pytest.raises((OSError, pi.PiUnavailable)):
        run(rounds, write)
    rounds.decide.assert_awaited_once()
    rounds.apply.assert_not_called()
    write.assert_not_called()
    assert pi._IDLE.empty()


@pytest.mark.parametrize("error", [asyncio.CancelledError(), RuntimeError("host refusal")])
def test_stop_preserves_host_failure(workers, error):
    rounds = Mock(decide=AsyncMock(), current=object())
    rounds.apply.side_effect = error
    write = AsyncMock()
    with pytest.raises(type(error)) as raised:
        run(rounds, write)
    assert raised.value is error
    assert pi._IDLE.empty() and workers[0].process.poll() is not None
    write.assert_not_called()


def test_dialogue_digest_mismatch_cannot_dispatch(workers, monkeypatch):
    monkeypatch.setattr(pi, "sha256", lambda _: Mock(hexdigest=lambda: "0" * 64))
    rounds = Mock(decide=AsyncMock(), current=object())
    write = AsyncMock()
    with pytest.raises(pi.PiUnavailable):
        run(rounds, write)
    rounds.decide.assert_not_called()
    write.assert_not_called()


def test_missing_bundle_and_oversize_do_not_fall_back(workers, monkeypatch, tmp_path):
    write = AsyncMock()
    with pytest.raises(pi.PiUnavailable, match="frame limit"):
        run(None, write, "x" * 1048576)
    assert not workers
    monkeypatch.setattr(pi, "_BUNDLE", tmp_path / "missing.mjs")
    with pytest.raises(pi.PiUnavailable, match="not installed"):
        run(None, write)
    write.assert_not_called()


def test_reassessment_consumes_only_the_host_continuation(workers):
    resume = AsyncMock(return_value="committed")
    write = AsyncMock(return_value=pi.RevisionReassessment(resume))
    assert run(None, write) == "committed"
    write.assert_awaited_once()
    resume.assert_awaited_once()
    assert workers[0].sequence == 4


@pytest.mark.parametrize("cancel", [True, False])
def test_reassessment_cancellation_or_repetition_ends_lease(workers, cancel):
    forbidden = AsyncMock()
    resume = AsyncMock(side_effect=asyncio.CancelledError() if cancel else None,
                       return_value=pi.RevisionReassessment(forbidden))
    with pytest.raises(asyncio.CancelledError if cancel else pi.PiUnavailable):
        run(None, AsyncMock(return_value=pi.RevisionReassessment(resume)))
    forbidden.assert_not_called()
    assert pi._IDLE.empty()


def test_worker_loss_before_reassessment_cannot_resume(workers):
    resume = AsyncMock()

    async def first():
        workers[0].process.kill()
        workers[0].process.wait(timeout=3)
        return pi.RevisionReassessment(resume)

    with pytest.raises((OSError, pi.PiUnavailable)):
        run(None, first)
    resume.assert_not_called()
    assert pi._IDLE.empty()


def test_prestart_reuses_idle_process_without_sending_frames(workers):
    pi.prestart_worker()
    pi.prestart_worker()
    assert len(workers) == 1 and workers[0].sequence == 0
    assert run(None, AsyncMock(return_value="committed")) == "committed"
    assert len(workers) == 1 and workers[0].sequence > 0


def test_prestart_replaces_dead_child_before_first_turn(workers):
    pi.prestart_worker()
    workers[0].close()
    assert run(None, AsyncMock(return_value="committed")) == "committed"
    assert len(workers) == 2 and workers[1].sequence > 0


def test_prestart_failure_leaves_normal_first_turn_retry(workers, monkeypatch, tmp_path):
    with monkeypatch.context() as missing:
        missing.setattr(pi, "_BUNDLE", tmp_path / "missing.mjs")
        pi.prestart_worker()
    assert pi._IDLE.empty()
    assert run(None, AsyncMock(return_value="committed")) == "committed"


def _world_turn(work):
    from types import SimpleNamespace

    adapter = SimpleNamespace(request=SimpleNamespace(message="Make a legend."))
    opening = SimpleNamespace(parent=SimpleNamespace(world_opening_version="v4"),
                              selection_event=object(), world_work=work,
                              world_menu=lambda: ("discuss", "read_source"))
    rounds = SimpleNamespace(current=opening, decide=AsyncMock(), apply=Mock(), close=AsyncMock())
    driver = Mock(prepare_rounds=Mock(return_value=rounds))
    rounds.apply.side_effect = lambda: setattr(rounds, "current", None)
    writer = AsyncMock(return_value="saved")

    def send():
        return asyncio.run(pi.run_conversation(driver, adapter=adapter, dialogue=(), write=writer, transport=None))

    return send, rounds, writer


@pytest.mark.parametrize("work", ["discuss", "read_source"])
def test_world_lost_terminal_keeps_only_completed_work(workers, monkeypatch, work):
    pi.prestart_worker()
    exchange = workers[0].exchange

    def lose_terminal(payload, expected, digest=None):
        event = exchange(payload, expected, digest)
        if event == "complete":
            raise pi.PiUnavailable("lost terminal")
        return event

    monkeypatch.setattr(workers[0], "exchange", lose_terminal)
    send, rounds, writer = _world_turn(work)
    if work == "discuss":
        assert send() == "saved"
        writer.assert_awaited_once()
    else:
        with pytest.raises(pi.PiUnavailable, match="lost terminal"):
            send()
        rounds.apply.assert_not_called()
        writer.assert_not_called()
    rounds.decide.assert_awaited_once()
    assert pi._IDLE.empty()
    follow_up, _, next_writer = _world_turn("discuss")
    assert follow_up() == "saved"
    next_writer.assert_awaited_once()
    assert len(workers) == 2


@pytest.mark.parametrize("corrupt", ["duplicate_opening", "wrong_handoff", "unbound_writer"])
def test_world_worker_must_advance_once_before_writer(workers, monkeypatch, corrupt):
    """Corrupt the actual second frame before the host can authorize another dispatch."""
    seen = []
    recv = pi.socket.socket.recv

    def replace_request(channel, *args):
        frame = recv(channel, *args)
        if workers and channel is workers[0].channel:
            seen.append(frame)
            if len(seen) == 2:
                assert b'"event":"write"' in frame
                if corrupt == "duplicate_opening":
                    return frame.replace(b'"write"', b'"world"')
                if corrupt == "wrong_handoff":
                    return frame.replace(b'"write"', b'"handoff"')
                return frame.replace(b'"digest":"', b'"digest":"f')
        return frame

    monkeypatch.setattr(pi.socket.socket, "recv", replace_request)
    send, rounds, writer = _world_turn("discuss")
    with pytest.raises(pi.PiUnavailable):
        send()
    rounds.decide.assert_awaited_once()
    rounds.apply.assert_not_called()
    writer.assert_not_called()
    assert pi._IDLE.empty()
