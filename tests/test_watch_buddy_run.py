from urllib.error import HTTPError

import pytest

from scripts.watch_buddy_run import watch


def observe(*responses):
    waits = []
    events = iter(responses)

    def read(run):
        assert run == 123
        event = next(events)
        if isinstance(event, Exception):
            raise event
        return event

    return watch(123, read=read, sleep=waits.append, clock=lambda: sum(waits)), waits


def error(code, **headers):
    return HTTPError("private", code, "private", headers, None)


LIVE = dict(id=123, run_attempt=2, status="in_progress")
DONE = dict(LIVE, status="completed", conclusion="success")


def test_gateway_then_recovery(capsys):
    code, waits = observe(LIVE, error(502, **{"X-GitHub-Request-Id": "AB:123"}), DONE)
    assert code == 0 and waits[0] == 15 and 2 <= waits[1] < 3
    output = capsys.readouterr().out
    assert "HTTP=502" in output and "request=AB:123" in output
    assert "last=attempt=2 status=in_progress age=15s" in output and "private" not in output


def test_bounded_failures():
    code, waits = observe(*[TimeoutError() for _ in range(5)])
    assert code == 2 and [int(delay) for delay in waits] == [2, 5, 10, 20]


def test_retry_headers():
    assert observe(error(403, **{"Retry-After": "0"}), DONE)[0] == 0
    assert observe(error(403, **{"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1"}), DONE)[0] == 0
    assert observe(error(403, **{"Retry-After": "45"}), DONE) == (0, [45])
    assert observe(error(429, **{"Retry-After": "2000"})) == (2, [])


@pytest.mark.parametrize("event", [error(401), error(403), error(404), dict(DONE, id=999),
                                   dict(DONE, conclusion=None), {}, None])
def test_uncertain(event):
    assert observe(event) == (2, [])


def test_cancelled():
    assert observe(dict(DONE, conclusion="cancelled")) == (1, [])
