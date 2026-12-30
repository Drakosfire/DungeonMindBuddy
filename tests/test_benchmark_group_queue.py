from threading import Event

import pytest

from evals.families.queue import run_groups


def test_slow_arc_does_not_delay_grading_or_the_next_conversation():
    graded, launched = Event(), Event()
    keys = ("arc", "first", "last")

    def capture(key):
        if key == "arc":
            assert graded.wait(5) and launched.wait(5)
        if key == "last":
            launched.set()
        return key + "-saved"

    def grade(key, evidence):
        assert evidence == key + "-saved"
        if key == "first":
            graded.set()
        return key != "first"

    result = run_groups(keys, execute=capture, grade=grade, workers=2, readers=1)
    assert tuple(result) == keys
    assert [g.result for c, g in result.values()] == [True, False, True]
    for c, g in result.values():
        assert c.start_ns <= c.end_ns <= g.start_ns <= g.end_ns


@pytest.mark.parametrize(
    "keys,workers,readers",
    [
        ("B01", 1, 1),
        ([], 1, 1),
        (["a", "a"], 2, 1),
        ([" "], 1, 1),
        (["a"], True, 1),
        (["a"], 0, 1),
        (["a"], 1, 0),
    ],
)
def test_invalid_schedule_stops_before_submission(keys, workers, readers):
    with pytest.raises(ValueError):
        run_groups(
            keys,
            execute=pytest.fail,
            grade=pytest.fail,
            workers=workers,
            readers=readers,
        )


def test_capture_exception_does_not_retry_or_admit_more_groups():
    calls = []

    def capture(key):
        calls.append(key)
        raise RuntimeError("unbound receipt")

    with pytest.raises(RuntimeError, match="unbound receipt"):
        run_groups(
            ["one", "two"], execute=capture, grade=pytest.fail, workers=1, readers=1
        )
    assert calls == ["one"]


def test_reader_exception_does_not_issue_a_second_review():
    calls = []

    def grade(key, _):
        calls.append(key)
        raise ValueError("unverified review")

    with pytest.raises(ValueError, match="unverified review"):
        run_groups(["one", "two"], execute=str, grade=grade, workers=1, readers=1)
    assert calls == ["one"]


def test_failed_reader_stops_a_capture_before_admission(monkeypatch):
    from evals.families import queue

    # Force reader completion between submissions to the two pools.
    original = queue.ThreadPoolExecutor.submit
    started = []

    def submit(pool, fn, callback, *args):
        job = original(pool, fn, callback, *args)
        if callback is grade:
            assert isinstance(job.exception(timeout=5), ValueError)
        return job

    def grade(key, evidence):
        raise ValueError("bad reader")

    monkeypatch.setattr(queue.ThreadPoolExecutor, "submit", submit)
    with pytest.raises(ValueError, match="bad reader"):
        run_groups(
            ["one", "two"], execute=started.append, grade=grade, workers=1, readers=1
        )
    assert started == ["one"]
