"""Offline checks. No credentials or provider access."""

from copy import deepcopy
from uuid import uuid4
import pytest
from evals.think_with_me import admission, c3, c3_capture as capture


def test_world_contract():
    key, thread, doc = [str(uuid4()) for _ in range(3)]
    work = dict(
        kind="plan",
        object_id=doc,
        expected_revision=2,
        expected_revision_n=1,
        expected_content_sha256="a" * 64,
    )
    record = dict(world="baths", work=work)
    history = dict(active_conversation_id=thread, pointer_revision=1, turns=[])
    request = dict(
        schema="dmb_agent_turn_request_v1",
        turn_id=key,
        client_thread_id=key,
        owner_scope=dict(kind="world", world_id="baths"),
        graph_request=dict(
            mode="world",
            world_id="baths",
            campaign_id=None,
            revision_pin=None,
            focus=dict(kind="none", campaign_id=None, session_id=None),
        ),
        primary_work=None,
        client_work_state="none",
        graph_selection=None,
        surface=dict(surface_id="plan", instance_id="pin"),
        conversation_baseline=dict(
            expected_active_conversation_id=thread,
            expected_pointer_revision=1,
            observed_reply_id=None,
        ),
        message="How?",
        origin_work=dict(
            work=work,
            scene_saved=True,
            playable_target=dict(
                schema="dmb_plan_playable_target_v1", kind="scene", id="scene:crossing"
            ),
        ),
    )

    def validate(r, prefer=b"return=saved-turn"):
        capture.validate_world(r, record, "How?", history, prefer)

    validate(request)
    validate({k: v for k, v in request.items() if k != "origin_work"})
    with pytest.raises(ValueError):
        validate(request, None)
    for change in [
        dict(message="Other"),
        dict(client_thread_id="other"),
        dict(primary_work=work),
        dict(client_work_state="saved_clean"),
        dict(origin_work=dict(work=dict(work, expected_revision=3))),
        dict(working_text={"text": "private"}),
        dict(origin_work=dict(work=work, text_selection=True)),
        dict(
            conversation_baseline=dict(
                request["conversation_baseline"],
                retry_discussion=dict(turn_id=doc, revision=2),
            )
        ),
        dict(
            conversation_baseline=dict(
                request["conversation_baseline"], expected_pointer_revision=3
            )
        ),
    ]:
        with pytest.raises(ValueError):
            validate(dict(request, **change))


def test_calls():
    event = dict(
        kind="provider_call",
        provider_attempt_id="x",
        provider="typesafe",
        model="jev-1.14.0",
        outcome="response_received",
        input_tokens=15,
    )
    attempt = dict(
        world_id="w",
        conversation_id="thread",
        turn_id="t",
        attempt=1,
        observations=[dict(event, outcome="started"), event],
    )
    obj = dict(world_id="w", turn_id="t", attempts=[attempt])

    def read(a):
        return capture.calls(dict(obj, attempts=a), "w", "thread", "t")

    assert len(read([attempt])) == 1
    for bad in [
        [],
        [attempt, attempt],
        [dict(attempt, conversation_id="peer")],
        [dict(attempt, attempt=2)],
        [dict(attempt, observations=[event, dict(event, input_tokens=2)])],
    ]:
        with pytest.raises(ValueError):
            read(bad)


def test_match():
    spec = dict(
        app=dict(inventory=dict(sha256="a")),
        core=dict(inventory=dict(sha256="b")),
        runtime=dict(dependencies=dict(engine=dict(sha256="c"))),
        pins=dict(node="n", chromium="b", scheduler="p"),
        record={"world": "fixture"},
        receipts=["r"],
    )
    for path in [
        ("app", "inventory", "sha256"),
        ("record", "world"),
        ("pins", "scheduler"),
        ("receipts",),
    ]:
        other = deepcopy(spec)
        target = other
        for part in path[:-1]:
            target = target[part]
        target[path[-1]] = "drift"
        assert c3.matched(other) != c3.matched(spec)
    assert [len(g) for g in admission.schedule()] == [1] * 10 + [10]
