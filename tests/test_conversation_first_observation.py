from hashlib import sha256
from uuid import uuid4

import pytest
from starlette.applications import Starlette

from apps.live_control_server.services import world_observation as observer
from evals.conversation_first.observation import Journal, replay


@pytest.fixture
def capture(tmp_path, monkeypatch):
    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AUTH_MODE", "local_operator")
    app = Starlette()
    journal = Journal(
        tmp_path / "journal", app, "world", {"version": "world_experiment_v1"}
    )
    trace = type(
        "Trace", (), {"correlation": {}, "world_experiment": app.state.world_experiment}
    )
    return journal, trace


def send(trace, client):
    token = observer.begin(trace, client)
    try:
        observer.current().emit(
            "start", scheduler="pinned", phase="world", pid=3, sequence=1
        )
        observer.current().emit("request", pid=3, sequence=1, wire="{}")
    finally:
        observer.end(token, True)


def check(journal, tips, scheduler="pinned"):
    return replay(
        journal.directory,
        tips,
        world="world",
        profile=journal.profile,
        scheduler=scheduler,
    )


def test_same_client_distinct_executions(capture):
    journal, trace = capture
    client = str(uuid4())
    send(trace, client)
    send(trace, client)
    tips = journal.seal()
    assert len(tips) == 2
    for key, rows in check(journal, tips).items():
        assert rows[-1]["data"]["unacknowledged"] == [3, 1]
        assert (
            tips[key]["digest"]
            == sha256((journal.directory / key / "4").read_bytes()).hexdigest()
        )
    with pytest.raises(ValueError, match="scheduler"):
        check(journal, tips, "drift")


@pytest.mark.parametrize("damage", ["alter", "remove", "extra", "tip"])
def test_corruption(capture, damage):
    journal, trace = capture
    send(trace, str(uuid4()))
    tips = journal.seal()
    (key,) = tips
    path = journal.directory / key / "2"
    if damage == "alter":
        path.write_bytes(path.read_bytes() + b" ")
    elif damage == "remove":
        path.unlink()
    elif damage == "extra":
        (path.parent / "5").touch()
    else:
        tips[key]["digest"] = "0" * 64
    with pytest.raises(ValueError):
        check(journal, tips)


def test_duplicate_and_partial(capture):
    journal, trace = capture
    events = observer.SendEvents(trace.world_experiment, trace, str(uuid4()))
    events.emit("begin")
    with pytest.raises(ValueError, match="order"):
        journal.observe((journal.directory / events.id / "1").read_bytes())
    with pytest.raises(ValueError, match="Incomplete"):
        check(journal, journal.seal())


def test_candidate_default_and_prior_worker():
    from evals import twm_slices as s
    from evals.think_with_me import observed
    from evals.conversation_first.synthetic import fingerprint
    from apps.live_control_server.services.world_experiment import Profile

    assert observed.PAIRED == fingerprint(paired=True)
    assert observed.EMPTY == fingerprint(paired=False)
    assert observed.PROFILE == Profile(version="world_experiment_v1").digest()
    spec = {
        arm: dict(
            revision=rev,
            scheduler=observed.SCHEDULER,
            bundle=s.SEVEN_UI[1],
            registered_reads=True,
            single_loop=True,
            max_reviews=2,
        )
        for arm, rev in zip(s.ARMS, s.SLICE_EIGHT, strict=True)
    }
    spec["evidence"] = s.EIGHT_REPORT
    s.check_release_options(spec)
    for arm in s.ARMS:
        assert s.options(spec[arm])["native_calls"]
        with pytest.raises(ValueError):
            s.check_release_options(
                dict(spec, **{arm: dict(spec[arm], scheduler="0" * 64)})
            )
    with pytest.raises(ValueError):
        s.check_release_options(dict(spec, evidence=s.SEVEN_REPORT))


def test_ballot_coverage_and_order():
    from evals.think_with_me.observed import order

    keys = ["opening", "ballot", "review", "writer"]
    events = [dict(kind=k, data=dict(provider_attempt_id=k)) for k in keys]
    capture = {k + "s": [dict(provider=k)] for k in keys}
    refs = dict.fromkeys(keys + ["resolution"])
    order(events, capture, refs)
    for bad in [
        events[:1] + events[2:],
        events[:1] + events[2:3] + events[1:2] + events[3:],
    ]:
        with pytest.raises(ValueError, match="order"):
            order(bad, capture, refs)
