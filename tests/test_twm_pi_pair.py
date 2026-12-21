"""Offline checks for the shared Slice 2 worker header and evidence projection."""

from types import SimpleNamespace
import pytest

from evals import twm_pi
from evals.think_with_me import pi_pair as pair, world_projection
from evals.think_with_me import c3


def recipe(arm):
    return dict(
        pair=dict(arm=arm, first="control"),
        pins=dict(node="n", chromium="c", scheduler=pair.PRODUCTS[arm]["scheduler"]),
        record=dict(world="w"),
        receipts=["r"],
        app=dict(inventory=dict(sha256="a")),
        core=dict(inventory=dict(sha256="b")),
        runtime=dict(dependencies={"x": dict(sha256="f")}),
    )


def test_common_header():
    left, right = recipe("control"), recipe("candidate")
    assert c3.matched(left) != c3.matched(right)
    assert pair.matched(left, "control") == pair.matched(right, "candidate")
    right["pins"]["chromium"] = "other"
    assert pair.matched(left, "control") != pair.matched(right, "candidate")
    right["pins"]["chromium"] = "c"
    right["record"]["world"] = "other"
    assert pair.matched(left, "control") != pair.matched(right, "candidate")


@pytest.mark.parametrize(
    "arm,other", [("control", "candidate"), ("candidate", "control")]
)
def test_wrong_scheduler(arm, other, monkeypatch):
    spec = recipe(arm)
    worker = object.__new__(twm_pi.WorldPair)
    worker.arm = arm
    monkeypatch.setattr(c3.LocalPair, "current_pins", lambda *args: spec["pins"])
    assert worker.current_pins(None) == spec["pins"]
    for wrong in (pair.PRODUCTS[other]["scheduler"], "0" * 64):
        spec["pins"]["scheduler"] = wrong
        with pytest.raises(ValueError, match="scheduler"):
            pair.matched(spec, arm)
        with pytest.raises(ValueError, match="Scheduler drift"):
            worker.current_pins(None)
    with pytest.raises(ValueError):
        pair.matched(recipe(arm), other)


def test_pi_vote_and_effect_are_distinct():
    vote = dict(provider_attempt_id="original", requested_work="propose_adventure_edit")
    effective = dict(operation="finish_retrieval", world_action=None)
    observed = dict(opening_provider_attempt_id="original", work="discuss")
    pair.check_choice(observed, vote, effective)
    for bad in (
        dict(work="propose_adventure_edit"),
        dict(opening_provider_attempt_id="other"),
    ):
        with pytest.raises(ValueError):
            pair.check_choice(dict(observed, **bad), vote, effective)
    pair.check_choice(
        dict(observed, work=vote["requested_work"]),
        vote,
        dict(effective, world_action=vote["requested_work"]),
    )
    pair.check_choice(
        dict(observed, work="read_saved_origin"),
        dict(vote, requested_work="read_saved_origin"),
        dict(effective, saved_origin=True),
    )


@pytest.mark.parametrize("arm", ["control", "candidate"])
def test_resultless_world(arm):
    vote = dict(requested_work="discuss", provider_attempt_id="first")
    opening = dict(
        state=dict(surface="world", user_utterance="How?"),
        questions=dict(requested_work=dict(criteria={"discuss": "Discuss"})),
    )
    execution = dict(
        policy=dict(action=dict(intent={})),
        events=[
            dict(
                kind="native_retrieval_selected_v1",
                controller_attempt_id="first",
                operation="finish_retrieval",
            )
        ],
    )
    summary = dict(opening_provider_attempt_id="first", work="discuss")

    def check():
        return world_projection.project(
            arm, "How?", vote, opening, execution, [], pi_summary=summary
        )

    assert check()["arm"] == arm
    opening["questions"]["requested_result"] = {}
    with pytest.raises(ValueError):
        check()
    del opening["questions"]["requested_result"]
    execution["policy"]["action"]["intent"]["page_key"] = "plan"
    with pytest.raises(ValueError):
        check()


@pytest.mark.parametrize("status", ["completed", "interrupted"])
def test_replay_requires_same_observation(status, tmp_path, monkeypatch):
    import json
    from evals import think_with_me

    def verify(path, request, turn, trace, **kwargs):
        assert (
            path == tmp_path
            and trace == {"key": "trace"}
            and request["turn_id"] == "client"
        )
        assert kwargs == pair.options("candidate") and kwargs["projection"]
        return dict(lifecycle_status=status, work="discuss")

    monkeypatch.setattr(
        think_with_me, "pi_capture", SimpleNamespace(verify=verify), raising=False
    )
    (tmp_path / "context-trace.json").write_text(
        json.dumps(dict(body=dict(key="trace")))
    )

    def replay():
        return pair.replay(
            tmp_path, "candidate", dict(turn_id="client"), dict(lifecycle_status=status)
        )

    with pytest.raises(FileNotFoundError):
        replay()
    path = tmp_path / "pi-verified.json"
    path.write_text(json.dumps(dict(lifecycle_status=status, work="discuss")))
    assert replay()["lifecycle_status"] == status
    path.write_text(json.dumps(dict(lifecycle_status=status, work="edit")))
    with pytest.raises(ValueError):
        replay()


def test_control_leads_first_block():
    spec = recipe("control")
    spec["pair"]["first"] = "candidate"
    with pytest.raises(ValueError, match="order"):
        pair.matched(spec, "control")


def test_mixed_world_schedule(tmp_path, monkeypatch):
    from evals import think_with_me
    from tests.test_twm_interruption import Lab, simulate, load
    from evals.think_with_me import admission

    def verify(path, request, turn, trace, **opts):
        arm = path.parent.parent.name
        assert opts == pair.options(arm)
        return dict(
            lifecycle_status=turn["lifecycle_status"],
            scheduler=opts["expected_scheduler"],
        )

    monkeypatch.setattr(
        think_with_me, "pi_capture", SimpleNamespace(verify=verify), raising=False
    )
    monkeypatch.setattr(
        Lab, "pi_options", property(lambda lab: pair.options(lab.arm)), raising=False
    )
    simulate(tmp_path, monkeypatch, both_world=True)
    for arm in pair.PRODUCTS:
        for index, group in enumerate(admission.schedule()):
            for case, _ in group:
                path = tmp_path / arm / f"group-{index:02}" / case
                observed = load(path, "pi-verified")
                assert observed["scheduler"] == pair.PRODUCTS[arm]["scheduler"]
                assert observed["lifecycle_status"] == (
                    "interrupted" if case in ("A06", "B06") else "completed"
                )


@pytest.mark.parametrize(
    "relation,expected", [(None, False), ("new_topic", False), ("amend", True)]
)
def test_revision_handoff(tmp_path, relation, expected):
    import json
    from evals.think_with_me import pi_capture

    def record(flag):
        packet = dict(events=[{}, dict(result=dict(revision=flag))])
        (tmp_path / "pi-capture.json").write_text(json.dumps(packet))
        return dict(capture_sha256=pi_capture._digest(packet, sort=True))

    original = record(expected)
    pair.check_revision(tmp_path, original, relation)
    wrong = record(not expected)
    with pytest.raises(ValueError, match="Inconsistent Pi revision"):
        pair.check_revision(tmp_path, wrong, relation)
    with pytest.raises(ValueError, match="Changed Pi capture"):
        pair.check_revision(tmp_path, original, relation)
