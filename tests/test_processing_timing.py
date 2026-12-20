from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

from graph_memory.extraction import processing_timing as timing


def operation():
    return dict(operation_id=uuid4(), page_revision=9, subject="private")


def test_attempt_clock_privacy_and_isolation(monkeypatch):
    ticks = iter([0, 1, 4, 7, 10, 15, 18])
    monkeypatch.setattr(timing, "perf_counter_ns", lambda: next(ticks))
    events = []
    with timing.collect_processing(events.append), timing.worker_attempt(operation()):
        with timing.span("extraction"):
            with timing.span("reader", reader_pass="private") as metrics:
                metrics.update(usage=dict(input_tokens=42, output_tokens="private"),
                               parsed="private", elapsed_ms=float("nan"), cost_usd=0)
            with ThreadPoolExecutor(max_workers=1) as executor:
                executor.submit(unrelated_work).result()
    unrelated_work()
    assert "private" not in repr(events)
    assert [(e["stage"], e["start_ns"], e["end_ns"]) for e in events] == [
        ("reader", 7, 10), ("extraction", 4, 15), ("worker", 1, 18),
    ]
    reader = events[0]
    assert reader["input_tokens"] == 42 and reader["cost_usd"] == 0
    assert reader["first_token_ms"] is reader["provider_ms"] is reader["output_tokens"] is None


def unrelated_work():
    with timing.worker_attempt(operation()), timing.span("worker") as disabled:
        assert disabled is None


def test_failed_collector_cannot_change_worker_outcome():
    def broken(_):
        raise OSError("no space")

    with timing.collect_processing(broken):
        with timing.worker_attempt(operation()):
            pass
        with pytest.raises(ValueError, match="original"), timing.worker_attempt(operation()):
            raise ValueError("original")
    unrelated_work()


@pytest.mark.parametrize("cached", [None, 0, 4])
def test_cached_tokens(cached):
    events = []
    with timing.collect_processing(events.append), timing.worker_attempt(operation()):
        with timing.span("reader", reader_pass="actor_pass") as metrics:
            metrics["usage"] = {} if cached is None else {"cached_tokens": cached}
    assert events[0]["cached_tokens"] == cached


def test_reader_wakes_from_request_thread_and_drains_busy_arrivals(monkeypatch):
    import asyncio
    from threading import Event
    from types import SimpleNamespace
    from apps.live_control_server.services import automatic_markdown_reader as reader

    async def scenario():
        wake = reader.ReaderWake()
        stop = asyncio.Event()
        started, release, done = Event(), Event(), Event()
        seen = []

        def run(_, work):
            seen.append(work.work_id)
            if work.work_id == 1:
                started.set()
                release.wait(3)
            else:
                done.set()

        def send(key, completed=False):
            wake.notify(SimpleNamespace(work_id=key, completed=completed))

        monkeypatch.setattr(reader, "pending_document_work", lambda **kwargs: [])
        monkeypatch.setattr(reader, "read_markdown_import", run)
        task = asyncio.create_task(reader.run_markdown_import_reader(None, stop, wake=wake))
        try:
            await asyncio.to_thread(send, 1)
            assert await asyncio.to_thread(started.wait, 2)
            send(2)
            send(2)
            send(3, True)
            await asyncio.sleep(0)
            release.set()
            assert await asyncio.to_thread(done.wait, 2)
        finally:
            stop.set()
            release.set()
            await asyncio.wait_for(task, 2)
        assert seen == [1, 2]

    asyncio.run(scenario())


def test_periodic_scan_survives_missing_hint(monkeypatch):
    import asyncio
    from types import SimpleNamespace
    from apps.live_control_server.services import automatic_markdown_reader as reader

    async def scenario():
        stop = asyncio.Event()
        loop = asyncio.get_running_loop()
        work = SimpleNamespace(work_id=4)
        batches = iter([[], [work], [work]])
        seen = []

        def run(_, item):
            seen.append(item)
            loop.call_soon_threadsafe(stop.set)

        monkeypatch.setattr(reader, "pending_document_work", lambda **kwargs: next(batches, []))
        monkeypatch.setattr(reader, "read_markdown_import", run)
        await asyncio.wait_for(reader.run_markdown_import_reader(None, stop, poll_seconds=.01), 2)
        assert seen == [work]

    asyncio.run(scenario())
