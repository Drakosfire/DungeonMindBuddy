"""Experiment controls belong to local bootstrap, never to a conversation request."""
from types import SimpleNamespace

import pytest
from fastapi import FastAPI

from application_state.agent_conversation.response_prompt import DIRECT, VOICE, ResponsePrompt
from apps.live_control_server.services.agent_turn_trace import AgentTurnTraceBuilder
from apps.live_control_server.services.world_experiment import Profile, bind, install, writer_prompt

DEFAULT = {"version": "world_experiment_v1"}
CHANGED = {**DEFAULT, "writer_voice": "Give a concise answer."}


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AUTH_MODE", "local_operator")
    return FastAPI()


def turn(app, *, world="a", auth="local_operator", role="gm"):
    trace = AgentTurnTraceBuilder(agent_thread_id=None, turn_id="client", runtime="pi", backend="test", mode="test")
    bind(app, SimpleNamespace(auth_method=auth, role=role), SimpleNamespace(
        world_question=True, owner_scope=SimpleNamespace(world_id=world)), trace)
    return trace


@pytest.mark.parametrize("invalid", [
    {}, {"version": "v2"}, {**DEFAULT, "tools": ["write"]}, {**DEFAULT, "endpoint": "other"},
    *[{**DEFAULT, "writer_voice": v} for v in (" ", "b\x00", None, 3, VOICE.text, "a" * 4097)],
])
def test_invalid_manifest(app, invalid):
    with pytest.raises(ValueError):
        install(app, world_id="a", manifest=invalid)


@pytest.mark.parametrize("key,value", [
    ("DMB_DEPLOYMENT_ENVIRONMENT", "production"), ("DMB_AUTH_MODE", "hosted_dms"),
    ("DMB_DEPLOYMENT_ENVIRONMENT", ""), ("DMB_AUTH_MODE", ""),
])
def test_local_required_at_boot_and_use(app, monkeypatch, key, value):
    install(app, world_id="a", manifest=CHANGED)
    trace = turn(app)
    monkeypatch.setenv(key, value)
    with pytest.raises(ValueError):
        install(FastAPI(), world_id="a", manifest=CHANGED)
    with pytest.raises(ValueError):
        turn(app)
    with pytest.raises(ValueError):
        writer_prompt(trace, ResponsePrompt((VOICE, DIRECT)))


@pytest.mark.parametrize("kwargs", [
    {"world": "b"}, {"auth": "hosted_owner"}, {"auth": "hosted_guest"}, {"role": "player"},
])
def test_scope(app, kwargs):
    install(app, world_id="a", manifest=CHANGED)
    with pytest.raises(ValueError):
        turn(app, **kwargs)


def test_immutable_private_profile(app):
    manifest = dict(CHANGED)
    key = install(app, world_id="a", manifest=manifest)
    manifest.clear()
    assert key == Profile.model_validate(CHANGED).digest() != Profile.model_validate(DEFAULT).digest()
    with pytest.raises(ValueError):
        install(app, world_id="a", manifest=DEFAULT)
    trace = turn(app, auth="local_session")
    assert trace.world_experiment.digest == key
    prompt = ResponsePrompt((VOICE, DIRECT))
    edited = writer_prompt(trace, prompt)
    assert edited.instructions == CHANGED["writer_voice"] + "\n\n" + DIRECT.text
    assert writer_prompt(turn(FastAPI()), prompt) is prompt
    assert CHANGED["writer_voice"] not in str(trace.finalize(status="ok"))
    with pytest.raises(ValueError, match="unavailable"):
        writer_prompt(trace, ResponsePrompt((DIRECT,)))


@pytest.mark.parametrize("specialist", ["revision", "authoring"])
def test_specialist_writer_refuses_inactive_voice_before_dispatch(app, specialist):
    from apps.live_control_server.services.plan_jev_writer import PlanJevWriter

    install(app, world_id="a", manifest=CHANGED)
    writer = object.__new__(PlanJevWriter)
    writer.instructions = specialist
    writer.prompt_components = None
    adapter = SimpleNamespace(trace=turn(app), _broker_execution=lambda: pytest.fail("dispatch initialized"))
    with pytest.raises(ValueError, match="unavailable"):
        writer._initialize_dispatch(adapter)


def test_observer_rejects_wrong_domain_digest_even_with_valid_chain(app):
    from hashlib import sha256
    from apps.live_control_server.services import world_observation as obs

    received = []

    def retain(wire):
        received.append(wire)
        return sha256(wire).hexdigest()

    key = install(app, world_id="a", manifest=DEFAULT, observe=retain)
    token = obs.begin(turn(app), "client")
    obs.current().emit("domain", body="{}", sha256="0" * 64)
    obs.end(token, True)
    with pytest.raises(ValueError, match="Changed provider request"):
        obs.verify(received, client="client", world="a", profile_sha256=key,
                   final_sha256=sha256(received[-1]).hexdigest())


def test_observe_once_and_reject_drift(app):
    import json
    from hashlib import sha256
    from apps.live_control_server.services import world_observation as obs

    received = []

    def retain(wire):
        received.append(wire)
        return sha256(wire).hexdigest()

    key = install(app, world_id="a", manifest=DEFAULT, observe=retain)
    token = obs.begin(turn(app), "client")
    obs.current().emit("request", pid=9, sequence=4, wire="{}")
    obs.end(token, False)
    assert obs.current() is None
    evidence = dict(client="client", world="a", profile_sha256=key, final_sha256=sha256(received[-1]).hexdigest())
    assert obs.verify(received, **evidence)[-1]["data"]["unacknowledged"] == [9, 4]
    for broken in (received[1:], received[:-1], received[::-1], received * 2,
                   [*received[:2], received[-1].replace(b"false", b"true")],
                   [received[0], received[1].replace(b"pid", b"qid"), received[2]]):
        with pytest.raises(ValueError):
            obs.verify(broken, **evidence)
    assert json.loads(received[0])["sequence"] == 1


def test_reject_observation_loss(app):
    from hashlib import sha256
    from apps.live_control_server.services import world_observation as obs

    def lose_end(wire):
        return sha256(wire).hexdigest() if b'"kind":"begin"' in wire else None

    install(app, world_id="a", manifest=DEFAULT, observe=lose_end)
    token = obs.begin(turn(app), "client")
    with pytest.raises(RuntimeError, match="acknowledgment"):
        obs.end(token, True)
    assert obs.current() is None


@pytest.mark.parametrize("field", ["reasoning", "synthesis", "review_read_description"])
@pytest.mark.parametrize("value", [" ", None, 1, "a" * 2049, "b\x00"])
def test_section_rejections(app, field, value):
    with pytest.raises(ValueError):
        install(app, world_id="a", manifest={**DEFAULT, field: value})


def test_legacy_dump_and_redundant_tool(app):
    from apps.live_control_server.services.pi_evidence_review import READ
    assert Profile.model_validate(DEFAULT).model_dump() == {**DEFAULT, "writer_voice": VOICE.text}
    with pytest.raises(ValueError, match="Redundant"):
        install(app, world_id="a", manifest={**DEFAULT, "review_read_description": READ["description"]})


@pytest.mark.parametrize("settings", [None, {}, {"exchanges":4}, {"characters":1201},
    {"exchanges":0,"order":"after"}, {"optional_lookup":1}, {"evidence":" "}, {"action":"save"}])
def test_opening_overrides_rejected(app, settings):
    with pytest.raises(ValueError):
        install(app, world_id="a", manifest={**DEFAULT,"opening":settings})


@pytest.mark.parametrize("settings", [{}, {"output_tokens":1025}, {"calls":3}, {"reads":3},
    {"effort":"high"}, {"admission_ms":0}, {"calls":False}, {"endpoint":"other"},
    {"calls":0,"output_tokens":512}, {"admission_ms":None}])
def test_reject_review_expansion(app, settings):
    with pytest.raises(ValueError):
        install(app, world_id="a", manifest={**DEFAULT, "review":settings})


def test_review_stops(monkeypatch):
    from apps.live_control_server.services import pi_evidence_review as review
    from apps.live_control_server.services.world_experiment import ReviewLimits
    reviewer = review.EvidenceReview(SimpleNamespace(adapter=None), None, None)
    monkeypatch.setattr(review, "monotonic", lambda: reviewer.review_started + 1)
    assert not reviewer._within_limits(ReviewLimits(admission_ms=1000))
    assert reviewer._within_limits(ReviewLimits(admission_ms=1001))
    reviewer.continued["optional"] = "first"
    assert not reviewer._within_limits(ReviewLimits(reads=1))
    reviewer.review_calls = 1
    assert not reviewer._within_limits(ReviewLimits(calls=1))
    assert reviewer._within_limits(ReviewLimits())


def test_private_creative_owner_binding():
    from dataclasses import replace
    from types import SimpleNamespace
    from application_state.agent_conversation.service import ConversationAdmission
    from application_state.agent_conversation.conversation_objective import actor_key
    from apps.live_control_server.services.hosted_native_graph_access import HostedOwnerGraphPrincipal
    from apps.live_control_server.services.world_experiment import creative_scope

    owner = HostedOwnerGraphPrincipal(subject="hosted_dms:one", role="gm", auth_method="hosted_owner",
                                      managed_world_id="managed", dms_subject="one")
    admission = ConversationAdmission("managed", actor_key(owner.subject), "client", None, 1, None, None, None)
    def scope(principal, receipt=admission):
        return creative_scope(SimpleNamespace(request=SimpleNamespace(_admission=receipt), native_principal=principal))

    assert scope(owner).branch == "world-lore-v1"
    assert scope(owner, None) is None
    assert scope(owner, replace(admission, actor=actor_key("hosted_dms:two"))) is None
    assert scope(SimpleNamespace(**vars(owner))) is None
    for change in (dict(managed_world_id="other"), dict(role="player"), dict(dms_subject="two"),
                   dict(auth_method="hosted_guest")):
        assert scope(replace(owner, **change)) is None
