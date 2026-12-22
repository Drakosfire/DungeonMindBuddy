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


def test_release_pair_matches_ordered_binaries():
    from evals import twm_slices as s

    products = {arm: dict(scheduler=arm, bundle="ui-" + arm) for arm in s.ARMS}

    def make(arm):
        r = recipe(arm)
        r["pins"]["scheduler"] = arm
        r["browser_capture"] = dict(bundle_inventory=dict(sha256="ui-" + arm))
        return r

    left, right = map(make, s.ARMS)
    digest = s.matched(left, "control", products)
    assert s.matched(right, "candidate", products) == digest
    right["record"]["world"] = "different"
    assert s.matched(right, "candidate", products) != digest
    for key in ("scheduler", "bundle"):
        r = make("candidate")
        if key == "scheduler":
            r["pins"]["scheduler"] = "control"
        else:
            r["browser_capture"]["bundle_inventory"]["sha256"] = "ui-control"
        with pytest.raises(ValueError, match="Unregistered"):
            s.matched(r, "candidate", products)
    right["pair"]["first"] = "candidate"
    with pytest.raises(ValueError, match="Unregistered"):
        s.matched(right, "candidate", products)


def test_release_observer_contract(monkeypatch):
    from evals import twm_slices as s

    p = dict(scheduler="a", registered_reads=False)
    assert s.options(p) == dict(expected_scheduler="a", projection=True)
    p["registered_reads"] = True
    monkeypatch.setattr(s.pi_capture, "observe", lambda *, registered_reads: None)
    monkeypatch.setattr(s.pi_capture, "verify", lambda: None)
    with pytest.raises(ValueError, match="observer"):
        s.options(p)
    monkeypatch.setattr(s.pi_capture, "verify", lambda *, registered_reads: None)
    assert s.options(p) == dict(
        expected_scheduler="a", projection=True, registered_reads=True
    )


def test_release_pins_reject_drift(monkeypatch):
    from evals import twm_slices as s

    spec = {
        arm: dict(
            scheduler="e" * 64,
            bundle="f" * 64,
            revision=rev * 40,
            registered_reads=False,
        )
        for arm, rev in zip(s.ARMS, "ab")
    }
    spec["evidence"] = "evals/think_with_me/report.md"
    drift = {}

    def git(cmd, *args):
        if cmd == "merge-base":
            return args[0]
        if cmd == "cat-file":
            return "commit"
        if cmd == "diff":
            return drift.get("diff", "evals/twm_slices.py")
        return drift.get(
            args[0], args[0] if args[0].endswith(":apps") else args[0].split(":")[1]
        )

    monkeypatch.setattr(s.a, "git", git)
    pair = s.products(spec)
    assert pair["candidate"]["revision"] == "b" * 40
    extra = dict(single_loop=True, max_reviews=3, registered_reads=True)
    mixed = s.products(dict(spec, candidate=spec["candidate"] | extra))
    assert mixed["control"] == pair["control"]
    assert mixed["candidate"] == pair["candidate"] | extra
    for path in (
        "uv.lock",
        s.ROOT + "turns.tsv",
        s.ROOT + "score.py",
        s.ROOT + "quality.py",
    ):
        drift["b" * 40 + ":" + path] = "other"
        with pytest.raises(ValueError, match="frozen"):
            s.products(spec)
        drift.clear()
    drift["diff"] = "evals/plan-authoring-benchmark.md\nevals/twm_slices.py"
    assert s.products(spec) == pair
    drift["diff"] = "evals/unrelated.py"
    with pytest.raises(ValueError, match="Unrelated"):
        s.products(spec)
    drift.clear()
    spec["candidate"]["revision"] = "a" * 40
    with pytest.raises(ValueError, match="ancestor"):
        s.products(spec)


def test_release_receipt_requires_exact_arm_and_registered_measurements(tmp_path):
    from evals import twm_slices as s

    pair = {arm: dict(revision=arm, apps=arm, src=arm) for arm in s.ARMS}
    actual = s.capabilities(dict(apps="candidate", src="candidate"), pair["candidate"])
    with pytest.raises(ValueError, match="tree"):
        s.capabilities(dict(apps="control", src="candidate"), pair["candidate"])
    family = s.family(pair)
    freeze = dict(products=pair)
    record = dict(freeze=freeze, capabilities=dict(apps="control", src="control"))
    gate = SimpleNamespace(
        ROOT=tmp_path,
        load=lambda p: {family: record},
        validate=lambda *args: None,
        requirements=lambda *args: {"matched_schemas"},
        verify_measurements=lambda keys, values: all(values[k] for k in keys),
    )
    receipt = dict(
        family=family,
        plan=dict(freeze=freeze),
        actual=actual,
        frozen=freeze,
        status="verified",
        measurements=dict(matched_schemas=1),
    )
    pair["candidate"].update(single_loop=True, max_reviews=1, registered_reads=True)
    s.check_receipt(gate, receipt, "candidate")
    for wrong in (1.0, True):
        changed = dict(pair, candidate=dict(pair["candidate"], max_reviews=wrong))
        with pytest.raises(ValueError, match="Unbound"):
            s.check_receipt(
                gate, dict(receipt, frozen=dict(products=changed)), "candidate"
            )
    with pytest.raises(ValueError, match="Unbound"):
        s.check_receipt(gate, receipt, "control")
    with pytest.raises(KeyError):
        s.check_receipt(gate, dict(receipt, measurements={}), "candidate")


def test_unrelated_local_overlay_is_rejected(monkeypatch):
    from evals import twm_slices as s

    monkeypatch.setattr(
        s,
        "products",
        lambda spec: {"control": dict(revision="old", overlay=["evals/twm_slices.py"])},
    )
    monkeypatch.setattr(
        s.a,
        "git",
        lambda cmd, *args: {
            "show": "old",
            "status": "",
            "diff": "evals/other.md\nevals/twm_slices.py",
        }[cmd],
    )
    with pytest.raises(ValueError, match="overlay"):
        s.inspect_pair(None, {}, "control")


@pytest.mark.parametrize("interrupted", [False, True])
def test_review_before_ballot_is_not_writer(tmp_path, monkeypatch, interrupted):
    from contextlib import nullcontext
    import json
    from evals.think_with_me import veto_projection
    from evals.think_with_me import world_projection as w

    rows = [("decision", "open"), ("decision", "next")]
    if not interrupted:
        rows.append(("responses", "writer"))
    prompts = [
        dict(
            kind="prompt_reference",
            api_mode=m,
            provider_attempt_id=k,
            payload_sha256=k + "-hash",
        )
        for m, k in rows
    ]
    prompts[1:1] = review_events()
    turn = dict(
        turn_id="turn",
        user_text="question",
        lifecycle_status="interrupted" if interrupted else "completed",
    )
    saved = {
        "request": {},
        "history-after": dict(turns=[turn], active_conversation_id="thread"),
        "context-trace": dict(body=dict(attempts=[dict(observations=prompts)])),
    }
    summary = dict(
        review_provider_attempt_ids=["review"],
        writer_provider_attempt_ids=[] if interrupted else ["writer"],
    )
    monkeypatch.setattr(w, "load", lambda path, name: saved[name])
    monkeypatch.setenv(w.APP_DSN, "offline")
    conn = SimpleNamespace(
        execute=lambda *a: SimpleNamespace(fetchall=lambda: [dict(execution={})])
    )
    monkeypatch.setattr(w, "readonly", lambda _: nullcontext(conn))
    monkeypatch.setattr(
        w.workflow,
        "first_requested_work",
        lambda _: dict(status="observed", provider_attempt_id="open", attempt=1),
    )
    monkeypatch.setattr(veto_projection, "attach", lambda *a, **kw: a[3])
    monkeypatch.setattr(pair, "replay", lambda *a, **kw: summary)
    monkeypatch.setattr(pair, "check_revision", lambda *a, **kw: None)
    # A review has no writer frame. Parsing it as a writer would fail.
    monkeypatch.setattr(w, "payload", lambda d, p: dict(kind=p["provider_attempt_id"]))
    monkeypatch.setattr(
        w, "project", lambda *a, **kw: dict(writers=a[5], revision_relation=None)
    )
    w.retain(
        tmp_path,
        [("A04", "question")],
        "candidate",
        dict(world="world"),
        pi=True,
        pi_options=dict(projection=True, registered_reads=True),
    )
    output = json.loads((tmp_path / "A04/opening-evidence.json").read_bytes())
    if interrupted:
        assert output["interrupted"] and "writers" not in output
        assert [r["provider_attempt_id"] for r in output["requests"]] == [
            "open",
            "next",
        ]
    else:
        assert output["writers"] == [{"kind": "writer"}]
    assert output["evidence_reviews"] == [
        dict(
            provider_attempt_id="review",
            review_basis="batch",
            review_request_sha256="a" * 64,
            review_response_sha256="b" * 64,
            outcome="response_received",
        )
    ]


def review_events():
    auth = dict(
        kind="provider_call",
        provider="openai",
        provider_attempt_id="review",
        outcome="authorized",
        review_basis="batch",
        review_request_sha256="a" * 64,
    )
    return [
        auth,
        dict(auth, outcome="response_received", review_response_sha256="b" * 64),
        dict(
            kind="provider_call",
            provider="openai",
            provider_attempt_id="review",
            outcome="response_received",
            input_tokens=42,
        ),
    ]


def audit_review(events, *, interrupted=False, reads=True, ids=("review",)):
    return world_projection.review_evidence(
        events,
        dict(review_provider_attempt_ids=list(ids), writer_provider_attempt_ids=[]),
        registered_reads=reads,
        interrupted=interrupted,
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("review_basis", "foreign"),
        ("provider_attempt_id", "foreign"),
        ("review_request_sha256", "c" * 64),
        ("review_response_sha256", None),
        ("provider", "other"),
    ],
)
def test_mismatched_review(field, value):
    events = review_events()
    events[1][field] = value
    with pytest.raises(ValueError):
        audit_review(events)


def test_review_interruption_and_role_conflicts():
    auth, receipt, usage = review_events()
    for prefix in ([auth], [auth, dict(auth, outcome="failed")]):
        assert (
            audit_review(prefix, interrupted=True)[0]["review_response_sha256"] is None
        )
        with pytest.raises(ValueError):
            audit_review(prefix)
    prompt = dict(
        kind="prompt_reference", api_mode="decision", provider_attempt_id="review"
    )
    for events in (
        [],
        [receipt, auth],
        [auth, receipt, receipt],
        [auth, auth],
        [auth, receipt, prompt],
    ):
        with pytest.raises(ValueError):
            audit_review(events)
    for opts in (dict(reads=False), dict(ids=()), dict(ids=("review", "extra"))):
        with pytest.raises(ValueError):
            audit_review([auth, receipt, usage], **opts)


def test_legacy_response_roles():
    prompts = [
        dict(kind="prompt_reference", api_mode="responses", provider_attempt_id="w")
    ]
    summary = dict(writer_provider_attempt_ids=["w"])
    assert (
        world_projection.review_evidence(
            prompts, summary, registered_reads=False, interrupted=False
        )
        == []
    )
    with pytest.raises(ValueError):
        world_projection.review_evidence(
            prompts, summary, registered_reads=True, interrupted=False
        )
    with pytest.raises(ValueError):
        audit_review(prompts, ids=())


def test_per_arm_loop_contract_requires_both_observers(monkeypatch):
    from evals import twm_slices as s

    pin = dict(scheduler="digest", registered_reads=True)
    for bad in (
        dict(max_reviews=2),
        dict(single_loop=True),
        dict(single_loop=True, max_reviews=-1),
        dict(single_loop=1, max_reviews=2),
        dict(single_loop=True, max_reviews=False),
        dict(single_loop=True, max_reviews=2, registered_reads=False),
    ):
        with pytest.raises(ValueError, match="contract"):
            s.options(dict(pin, **bad))

    def old(*, registered_reads):
        pass

    def new(*, registered_reads, single_loop=False, max_reviews=1):
        pass

    for observe, verify in ((old, new), (new, old), (new, new)):
        monkeypatch.setattr(s.pi_capture, "observe", observe)
        monkeypatch.setattr(s.pi_capture, "verify", verify)
        original = dict(
            expected_scheduler="digest", projection=True, registered_reads=True
        )
        assert s.options(pin) == original
        for limit in (0, 1, 3):
            extra = dict(single_loop=True, max_reviews=limit)
            if old in (observe, verify):
                with pytest.raises(ValueError, match="Single-loop"):
                    s.options(pin | extra)
            else:
                assert s.options(pin | extra) == original | extra


def test_loop_revision_uses_observer_instead_of_frame_position(tmp_path):
    import json
    from evals.think_with_me import pi_capture

    packet = dict(events=[])
    (tmp_path / "pi-capture.json").write_text(json.dumps(packet))
    summary = dict(capture_sha256=pi_capture._digest(packet, sort=True), revision=True)
    pair.check_revision(tmp_path, summary, "amend", single_loop=True)
    with pytest.raises(ValueError, match="revision"):
        pair.check_revision(tmp_path, summary, None, single_loop=True)


def test_loop_terminals_and_ordered_steps():
    step = dict(event="decision", sequence=0, digest="a" * 64)
    later = dict(step, sequence=3, operation="read", private="hidden")
    base = dict(
        lifecycle_status="completed",
        invocation_count=1,
        terminal_reason="committed",
        steps=[step, later],
        revision=False,
        writer_provider_attempt_ids=[],
    )

    def project(**updates):
        return world_projection.loop_evidence(base | updates, "completed")

    for reason in ("question", "committed", "declined"):
        observed = project(terminal_reason=reason)
        assert observed["terminal_reason"] == reason
        assert "private" not in observed["steps"][1]
    assert project(terminal_reason="written", writer_provider_attempt_ids=["w"])
    for invalid in (
        dict(invocation_count=True),
        dict(invocation_count=0),
        dict(invocation_count=2),
        dict(terminal_reason="written"),
        dict(terminal_reason="interrupted"),
        dict(terminal_reason="unknown"),
        dict(steps=[]),
        dict(revision=0),
        dict(steps=[step, step]),
        dict(steps=[later, step]),
        dict(steps=[dict(step, digest="bad")]),
        dict(steps=[dict(step, operation=None)]),
    ):
        with pytest.raises(ValueError):
            project(**invalid)
    for count in (0, 1):
        partial = dict(
            base,
            invocation_count=count,
            lifecycle_status="interrupted",
            terminal_reason="interrupted",
            steps=[],
        )
        assert world_projection.loop_evidence(partial, "interrupted")["steps"] == []
        with pytest.raises(ValueError):
            world_projection.loop_evidence(
                dict(partial, terminal_reason="written"), "interrupted"
            )


@pytest.mark.parametrize(
    "arm,options",
    [
        ("control", {"registered_reads": False}),
        ("candidate", {"registered_reads": False}),
        ("candidate", {}),
        ("control", {"single_loop": True, "max_reviews": 2}),
        ("candidate", {"single_loop": True, "max_reviews": 1}),
        ("candidate", {"single_loop": True, "max_reviews": 3}),
    ],
)
def test_release_observer_settings(arm, options):
    from evals import twm_slices as s

    spec = {
        k: dict(revision=rev, registered_reads=True)
        for k, rev in zip(s.ARMS, s.SLICE_FOUR)
    }
    spec["candidate"].update(single_loop=True, max_reviews=2)
    s.check_release_options(spec)
    spec[arm] = {"revision": spec[arm]["revision"], "registered_reads": True, **options}
    with pytest.raises(ValueError):
        s.check_release_options(spec)


def test_release_overlay_requires_the_complete_exact_shipped_delta(monkeypatch):
    from evals import twm_slices as s

    def unchanged(*args):
        assert args[2:5] == (s.SLICE_FOUR[1], "HEAD", "--")
        assert args[5:] == s.SLICE_FOUR_FILES
        return ""

    monkeypatch.setattr(s.a, "git", unchanged)
    files = s.SLICE_FOUR_FILES
    assert len(files) == 15
    s.check_overlay(s.SLICE_FOUR, "control", [*files, "evals/twm_slices.py"])
    for releases, arm, paths in (
        (s.SLICE_FOUR, "control", files[:-1]),
        (s.SLICE_FOUR, "control", (*files, "evals/creative_partner/home_lab.py")),
        (s.SLICE_FOUR, "candidate", files),
        (s.SLICE_FOUR[::-1], "control", files),
    ):
        with pytest.raises(ValueError):
            s.check_overlay(releases, arm, paths)
    monkeypatch.setattr(s.a, "git", lambda *args: files[0])
    with pytest.raises(ValueError):
        s.check_overlay(s.SLICE_FOUR, "control", files)


def test_composition_overlay_requires_the_complete_exact_shipped_delta(monkeypatch):
    from evals import twm_slices as s

    def unchanged(*args):
        assert args[2:5] == (s.SLICE_FIVE[1], "HEAD", "--")
        assert args[5:] == s.SLICE_FIVE_FILES
        return ""

    monkeypatch.setattr(s.a, "git", unchanged)
    files = s.SLICE_FIVE_FILES
    assert len(files) == 22
    s.check_overlay(s.SLICE_FIVE, "control", [*files, "evals/twm_slices.py"])
    for releases, arm, paths in (
        (s.SLICE_FIVE, "control", files[:-1]),
        (s.SLICE_FIVE, "control", (*files, "evals/creative_partner/extra.py")),
        (s.SLICE_FIVE, "candidate", files),
        (s.SLICE_FIVE[::-1], "control", files),
    ):
        with pytest.raises(ValueError):
            s.check_overlay(releases, arm, paths)
    monkeypatch.setattr(s.a, "git", lambda *args: files[0])
    with pytest.raises(ValueError):
        s.check_overlay(s.SLICE_FIVE, "control", files)


@pytest.mark.parametrize("arm", ["control", "candidate"])
def test_composition_requires_both_single_loops(arm):
    from evals import twm_slices as s

    spec = {k: dict(revision=r, registered_reads=True, single_loop=True, max_reviews=2)
            for k, r in zip(s.ARMS, s.SLICE_FIVE)}
    s.check_release_options(spec)
    spec[arm]["max_reviews"] = 1
    with pytest.raises(ValueError):
        s.check_release_options(spec)

def test_unused_positions_only(tmp_path):
    import socket
    from concurrent.futures import ThreadPoolExecutor
    from evals.think_with_me import admission, paired, worker

    order = []
    plans = {"control": "a" * 64, "candidate": "b" * 64}

    def run(arm, peer, channel):
        with channel:
            spec = dict(arm=arm, first="control", peer_plan=plans[peer])
            pins = dict(plan=plans[arm], catalog="c" * 64, gate="d" * 64)
            paired.run_pair(channel, spec, pins, tmp_path / arm,
                            lambda i: order.append((arm, i)), diagnostic=True)

    left, right = socket.socketpair(type=socket.SOCK_SEQPACKET)
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(run, "control", "candidate", left),
                pool.submit(run, "candidate", "control", right)]
        for job in jobs:
            job.result(timeout=5)
    assert order == [
        ("candidate", 4), ("candidate", 5),
        ("candidate", 6), ("candidate", 7), ("control", 6), ("control", 7),
        ("control", 8), ("control", 9), ("candidate", 8), ("candidate", 9),
        ("candidate", 10), ("control", 10),
    ]
    for arm, start in (("control", 6), ("candidate", 4)):
        obj = SimpleNamespace(arm=arm, family=paired.UNREACHED)
        assert worker.Worker.first_group(obj) == start
        sent = [key for name, i in order if name == arm for key, _ in admission.schedule()[i]]
        assert sent == [f"B{i:02}" for i in range(start + 1, 11)] + [f"A{i:02}" for i in range(1, 11)]


def test_unused_rejects_receipt_drift():
    from evals import twm_slices as s

    from pathlib import Path
    gate = SimpleNamespace(ROOT=Path("."), digest=lambda path: "changed")
    with pytest.raises(ValueError, match="receipt changed"):
        s.diagnostic_evidence(gate)
    assert s.family({}, dict(evidence=s.DIAGNOSTIC_REPORT)) == s.UNREACHED


def test_native_release_inventory_is_ordered():
    from evals import twm_slices as s

    products = {arm: dict(scheduler=s.SIX_WORKERS[i], bundle=s.SIX_UI,
                          revision=s.SLICE_SIX[i], single_loop=True,
                          max_reviews=2, registered_reads=True)
                for i, arm in enumerate(s.ARMS)}
    s.check_release_options(dict(products, evidence=s.SIX_REPORT))
    signatures = []
    for i, arm in enumerate(s.ARMS):
        row = products[arm]
        assert s.options(row).get("native_calls", False) is (i == 1)
        data = recipe(arm)
        data["pins"]["scheduler"] = row["scheduler"]
        data["browser_capture"] = dict(bundle_inventory=dict(sha256=s.SIX_UI))
        deps = data["runtime"]["dependencies"]
        deps["generationengine"] = dict(sha256=s.INVENTORIES[i])
        signatures.append(s.matched(data, arm, products))
        deps["generationengine"]["sha256"] = s.INVENTORIES[1-i]
        with pytest.raises(ValueError, match="engine inventory"):
            s.matched(data, arm, products)
    assert signatures[0] == signatures[1]
    products["control"]["scheduler"] = s.SIX_WORKERS[1]
    with pytest.raises(ValueError, match="Slice 6"):
        s.check_release_options(dict(products, evidence=s.SIX_REPORT))
