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
    for bad in [
        request,
        dict(request, page_key="play"),
        dict(request, page_key="build"),
    ]:
        with pytest.raises(ValueError):
            capture.validate_world(
                bad, record, "How?", history, b"return=saved-turn", page=True
            )
    from apps.live_control_server.models.agent_turn import AgentTurnRequest

    if "page_key" in AgentTurnRequest.model_fields:
        capture.validate_world(
            dict(request, page_key="plan"),
            record,
            "How?",
            history,
            b"return=saved-turn",
            page=True,
        )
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
        capture_status="complete",
        terminal_status="completed",
        observations=[
            dict(event, kind="prompt_reference", sequence=0),
            dict(event, outcome="authorized", sequence=1, input_tokens=None),
            dict(event, sequence=2, input_tokens=None),
            dict(event, sequence=3, output_tokens=5, duration_ms=12),
        ],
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
        [dict(attempt, capture_status="incomplete")],
        [dict(attempt, terminal_status="failed")],
        [dict(attempt, observations=attempt["observations"][:1])],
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


def test_candidate_browser_scorecard(tmp_path):
    from evals.think_with_me.scorecard import audit_browser
    from evals.buddy_benchmark.artifacts import immutable_save

    data = {}
    for index, group in enumerate(admission.schedule()):
        history = dict(active_conversation_id=str(index), turns=[])
        for n, (case, msg) in enumerate(group, 1):
            path = tmp_path / f"group-{index}" / case

            def rows(count):
                return [
                    dict(sequence=str(i + 1), state="completed") for i in range(count)
                ]

            if case == "A07":
                reload = dict(
                    turns=rows(n - 1), priorEffects=dict(complete=True, events=[])
                )
                capture.bind_browser(reload, history)
                immutable_save(path, "reload", reload)
            history["turns"].append(
                dict(
                    turn_id=case,
                    sequence=n,
                    user_text=msg,
                    assistant_text="Answer",
                    lifecycle_status="completed",
                )
            )
            immutable_save(path, "history-after", history)
            browser = dict(
                turns=rows(n),
                display=dict(sequence=n),
                visible_ms=31,
                reopened=False,
                reopenedForReply=False,
                status=200,
                assisted=False,
            )
            capture.bind_browser(browser, history)
            immutable_save(path, "browser", browser)
            data[case] = dict(
                turn_id=case,
                conversation_id=str(index),
                visible_ms=31,
                assisted=False,
                reloaded=case == "A07",
            )
    assert audit_browser(tmp_path, data)["unassisted_visible"]
    browser["turns"][1]["sequence"] = "1"
    with pytest.raises(ValueError):
        capture.bind_browser(browser, history)


@pytest.mark.parametrize("reason", ["missing terminal", "failed turn"])
def test_preserve_failure(reason, monkeypatch, tmp_path):
    from types import SimpleNamespace
    from evals.buddy_benchmark.artifacts import immutable_save
    import httpx

    immutable_save(tmp_path, "request", dict(turn_id="client"))
    session = (
        SimpleNamespace(record=dict(world="baths"), arm="candidate", drafts=[]),
        SimpleNamespace(
            get=lambda url: httpx.Response(
                200,
                json=dict(attempts=[dict(observations=[dict(kind="provider_call")])]),
            )
        ),
        "/conversation",
        None,
    )
    monkeypatch.setattr(capture, "attempt_rows", lambda *a: [dict(turn_id="failed")])
    with (
        pytest.raises(RuntimeError, match=reason),
        capture.preserve_failure(session, tmp_path, "thread"),
    ):
        raise RuntimeError(reason)
    for name in ["failure-attempts", "failure-drafts", "failure-call-events-0"]:
        assert (tmp_path / (name + ".json")).is_file()


def test_changed_recipe(monkeypatch, tmp_path):
    from types import SimpleNamespace

    recipe = dict(pair=dict(arm="control"), browser_capture={})
    monkeypatch.setattr(
        admission, "policy", lambda: SimpleNamespace(load=lambda path: deepcopy(recipe))
    )
    monkeypatch.setattr(
        c3,
        "verify_entry",
        lambda *a, **kw: recipe.update(browser_capture={"bundle": "other"}),
    )
    worker = c3.LocalPair(
        "control", None, tmp_path / "recipe", tmp_path, None, object()
    )
    with pytest.raises(ValueError, match="Recipe changed"):
        worker.construct()


def test_no_previous_draft_on_pre_send_failure(tmp_path):
    from types import SimpleNamespace
    import json

    mount = SimpleNamespace(arm="candidate", drafts=[{"request_id": "old"}])
    with (
        pytest.raises(RuntimeError),
        capture.preserve_failure((mount, None, None, None), tmp_path, "thread"),
    ):
        raise RuntimeError("reload failed")
    assert json.loads((tmp_path / "failure-drafts.json").read_bytes()) == []


def test_separate_usage_receipt():
    def series(key, offset):
        identity = dict(
            provider="typesafe", model="jev-1.14.0", provider_attempt_id=key
        )
        auth = dict(
            identity, kind="provider_call", sequence=offset + 1, outcome="authorized"
        )
        receipt = dict(auth, sequence=offset + 2, outcome="response_received")
        return [
            dict(identity, kind="prompt_reference", sequence=offset),
            auth,
            receipt,
            dict(kind="context_snapshot", sequence=offset + 3),
            dict(
                receipt,
                sequence=offset + 4,
                duration_ms=17.4,
                input_tokens=10,
                output_tokens=4,
            ),
        ]

    def read(events):
        row = dict(
            world_id="w",
            conversation_id="c",
            turn_id="t",
            attempt=1,
            capture_status="complete",
            terminal_status="completed",
            observations=events,
        )
        return capture.calls(
            dict(world_id="w", turn_id="t", attempts=[row]), "w", "c", "t"
        )

    first = series("a", 0)
    calls = read(first + series("b", 5))
    assert set(calls) == {"a", "b"}
    assert sum(c["input_tokens"] + c["output_tokens"] for c in calls.values()) == 28
    for idx, change in [
        (0, dict(provider_attempt_id="wrong")),
        (0, dict(model="wrong")),
        (1, dict(provider_attempt_id=None)),
        (2, dict(output_tokens=4)),
        (4, dict(sequence=2)),
        (4, dict(model="other")),
        (4, dict(provider="other")),
        (4, dict(duration_ms=None)),
        (4, dict(input_tokens=None)),
        (4, dict(output_tokens=-1)),
        (4, dict(outcome="failed")),
        (4, dict(provider_attempt_id="other")),
    ]:
        bad = deepcopy(first)
        bad[idx].update(change)
        with pytest.raises(ValueError):
            read(bad)
    for bad in [
        first[1:],
        first + [first[-1]],
        [first[0]] + first,
        first[2:],
        first[:-1],
        first[:2] + first[3:],
        first + series("b", 5)[:-1],
        [first[-1]],
        [first[1], first[2]],
    ]:
        with pytest.raises(ValueError):
            read(bad)


def test_placement_usage_requires_separate_accounting():

    def event(key, sequence, **fields):
        return dict(
            provider_attempt_id=key,
            sequence=sequence,
            provider="typesafe",
            model="jev-1.14.0",
            **fields,
        )

    def usage(key, sequence):
        return event(
            key,
            sequence,
            kind="provider_call",
            outcome="response_received",
            input_tokens=12,
            output_tokens=4,
            duration_ms=10.3,
        )

    def lifecycle(key, sequence):
        return [
            event(key, sequence, kind="prompt_reference"),
            event(key, sequence + 1, kind="provider_call", outcome="authorized"),
            event(key, sequence + 2, kind="provider_call", outcome="response_received"),
            usage(key, sequence + 4),
        ]

    one = usage("placement", 5)
    account = dict(
        provider="typesafe",
        requested_model="jev-1.14.0",
        response_model="jev-1.14.0",
        status="ok",
        runtime_api_request_id="generationengine:placement",
        usage=dict(status="reported", input_tokens=12, output_tokens=4),
    )

    def read(extra, records, client="key", opening=None, truncated=False):
        log = dict(
            schema="dmb_agent_turn_trace_v1",
            turn_id=client,
            status="ok",
            model_calls=[
                dict(account, runtime_api_request_id="generationengine:" + key)
                for key in ("opening", "writer")
            ]
            + records,
        )
        if opening:
            log["model_calls"][0].update(opening)
        events = lifecycle("opening", 0) + extra + lifecycle("writer", 6)
        if truncated:
            events = events[3:]
        row = dict(
            world_id="w",
            conversation_id="c",
            turn_id="t",
            attempt=1,
            capture_status="complete",
            terminal_status="completed",
            observations=events,
        )
        return capture.calls(
            dict(world_id="w", turn_id="t", attempts=[row]),
            "w",
            "c",
            "t",
            accounting=lambda: capture._accounting(log, "key"),
        )

    assert len(read([one], [account])) == 3
    with pytest.raises(ValueError):
        read([one], [account], truncated=True)
    for change in (
        {"status": "error"},
        {"usage": dict(account["usage"], input_tokens=99)},
    ):
        with pytest.raises(ValueError):
            read([one], [account], opening=change)
    with pytest.raises(ValueError):
        read([dict(one, sequence=3)], [account])
    with pytest.raises(ValueError):
        read([], [account])
    with pytest.raises(ValueError):
        read([one], [account], "peer")
    for records in [
        [],
        [account, account],
        [dict(account, status="error")],
        [dict(account, runtime_api_request_id="generationengine:other")],
        [dict(account, requested_model="other")],
        [dict(account, usage=dict(account["usage"], output_tokens=5))],
    ]:
        with pytest.raises(ValueError):
            read([one], records)
    for extra in [
        [one, one],
        [dict(one, duration_ms=None)],
        [dict(one, input_tokens=None)],
        [dict(one, provider_attempt_id="opening")],
        [dict(one, outcome="failed")],
    ]:
        with pytest.raises(ValueError):
            read(extra, [account])


def test_both_world_admission():
    from evals import twm_world as world
    from evals.think_with_me.mount import uses_world

    for arm in world.PRODUCTS:
        worker = world.WorldPair(arm, None, None, None, None, None)
        assert worker.arm == arm and uses_world(worker)
        old = c3.LocalPair(arm, None, None, None, None, None)
        assert uses_world(old) == (arm == "candidate")


def test_world_activation_is_the_only_product_delta():
    from evals import twm_world as w

    paths = [w.PAGE, w.ACTIVATION]
    old = {w.PAGE: "        return WorldQuestionIntentV1(**common,\n", w.ACTIVATION: ""}
    new = {
        w.PAGE: "        return WorldQuestionIntentV1(**common, page_key=request.page_key,\n",
        w.ACTIVATION: '                fields["result_format"] = "chat_or_action"\n',
    }
    w.check_delta(paths, old, new)
    for changed, after in [
        (paths + ["src/other.py"], new),
        (paths, {**new, w.ACTIVATION: new[w.ACTIVATION] * 2}),
        (paths, {**new, w.PAGE: old[w.PAGE]}),
        (paths, old),
        ([], new),
    ]:
        with pytest.raises(ValueError, match="product delta"):
            w.check_delta(changed, old, after)


@pytest.mark.parametrize("arm", ["candidate", "control"])
def test_page_projection(arm):
    from evals.think_with_me.world_projection import project

    active = arm == "candidate"
    page = {"page_at_send": "Adventure"} if active else {}
    result = {"requested_result": "develop_in_chat"} if active else {}
    vote = dict(provider_attempt_id="a", requested_work="revise_passage", **result)
    opening = dict(
        state=dict(surface="world", user_utterance="Now?", **page),
        questions=dict(requested_work=dict(criteria={"revise_passage": ""})),
    )
    if active:
        opening["questions"]["requested_result"] = dict(criteria=result.values())
    event = dict(
        kind="native_retrieval_selected_v1",
        controller_attempt_id="a",
        operation="finish_retrieval",
        creative_response=True if active else None,
    )
    execution = dict(
        policy=dict(action=dict(intent={"page_key": "plan"} if active else {})),
        events=[event],
    )
    import json

    frame = dict(requested_work="discuss", **page, **result)

    def check(current):
        return project(
            arm,
            "Now?",
            vote,
            opening,
            execution,
            [dict(input=[dict(content=json.dumps(current))])],
        )

    value = check(frame)
    assert not value["purpose_mismatch"]
    if active:
        event.pop("creative_response")
        dropped = dict(frame)
        del dropped["requested_result"]
        assert check(dropped)["purpose_mismatch"]
        opening["state"]["pending_revision"] = {}
        event["revision_response"] = {"relation": "accept"}
        assert not check(dropped)["purpose_mismatch"]
        event["revision_response"]["relation"] = "new_topic"
        assert check(dropped)["purpose_mismatch"]
        del opening["state"]["pending_revision"], event["revision_response"]
        event["creative_response"] = True
    assert value["vote"]["requested_work"] == "revise_passage"
    assert value["effective"]["world_action"] is None
    for key in ("page_at_send", "requested_result"):
        with pytest.raises(ValueError, match="writer frame"):
            check(dict(frame, **{key: "wrong"}))
    opening["state"]["page_at_send"] = "Home"
    with pytest.raises(ValueError, match="opening"):
        check(frame)


def test_opening_provider_body_is_bound(tmp_path):
    import hashlib
    from evals.think_with_me.world_projection import payload

    directory = tmp_path / "artifacts/out/agent_request_evidence"
    directory.mkdir(parents=True)
    ref = dict(
        evidence_id=str(uuid4()),
        payload_utf8_bytes=2,
        payload_sha256=hashlib.sha256(b"{}").hexdigest(),
    )
    packet = directory / (ref["evidence_id"] + ".json")
    packet.write_bytes(b"{}")
    assert payload(tmp_path, ref) == {}
    packet.write_bytes(b"[]")
    with pytest.raises(ValueError, match="Changed provider"):
        payload(tmp_path, ref)


def test_partial_opening_preserves_interrupted_writer(tmp_path):
    import hashlib
    import json
    from evals.think_with_me.world_projection import partial

    root = tmp_path / "artifacts/out/agent_request_evidence"
    root.mkdir(parents=True)

    def ref(mode, body):
        raw = json.dumps(body).encode()
        key = str(uuid4())
        (root / (key + ".json")).write_bytes(raw)
        return dict(
            api_mode=mode,
            provider_attempt_id=key,
            evidence_id=key,
            payload_utf8_bytes=len(raw),
            payload_sha256=hashlib.sha256(raw).hexdigest(),
        )

    opening = ref("decision", {})
    writer = ref(
        "responses",
        dict(input=[dict(content='{"requested_result":"develop_in_chat"}')]),
    )
    vote = dict(
        status="observed",
        requested_work="discuss",
        provider_attempt_id=opening["provider_attempt_id"],
    )
    row = partial(tmp_path, vote, [opening, writer])
    assert row["interrupted"] and row["vote"] == vote
    assert row["requests"][1]["requested_result"] == "develop_in_chat"
    assert row["requests"][1]["payload_sha256"] == writer["payload_sha256"]
    assert partial(tmp_path, dict(status="unknown"), [opening])["interrupted"]
    with pytest.raises(ValueError, match="Unbound interrupted"):
        partial(tmp_path, vote, [writer])


def review_series(seq):
    common = dict(
        kind="provider_call",
        provider_attempt_id=str(uuid4()),
        provider="openai",
        model="gpt-6-luna",
    )
    proof = dict(review_basis=str(uuid4()), review_request_sha256="a" * 64)
    return [
        dict(common, **proof, outcome="authorized", sequence=seq),
        dict(
            common,
            **proof,
            outcome="response_received",
            sequence=seq + 1,
            review_response_sha256="b" * 64,
        ),
        dict(
            common,
            outcome="response_received",
            sequence=seq + 2,
            input_tokens=43,
            output_tokens=5,
            duration_ms=17.3,
        ),
    ]


def test_ordered_review_budget_and_projection():
    from evals.think_with_me.world_projection import review_evidence

    first, second = review_series(5), review_series(11)
    events = first + second
    ids = [p[0]["provider_attempt_id"] for p in (first, second)]
    summary = dict(review_provider_attempt_ids=ids, writer_provider_attempt_ids=[])

    def project(rows, interrupted=False):
        return review_evidence(
            rows, summary, registered_reads=True, interrupted=interrupted, max_reviews=2
        )

    assert [r["provider_attempt_id"] for r in project(events)] == ids
    assert [r["outcome"] for r in project(first + second[:1], True)] == [
        "response_received",
        "authorized",
    ]
    assert capture._review_groups([], interrupted=False, max_reviews=0) == {}
    for limit in (0, 1, True, -1, 2.0):
        with pytest.raises(ValueError):
            capture._review_groups(events, interrupted=False, max_reviews=limit)
    with pytest.raises(ValueError):
        capture._review_groups(events, interrupted=False)
    for bad in (
        second + first,
        first + second[:1],
        first[:1] + second,
        first + review_series(7),
        first + first,
    ):
        with pytest.raises(ValueError):
            project(bad)
    with pytest.raises(ValueError):
        project(first[:1] + second, True)
    for e in second[:2]:
        e["review_basis"] = first[0]["review_basis"]
    with pytest.raises(ValueError, match="repeated"):
        project(events)


def test_charge_review_attempts_once():
    a, b = review_series(5), review_series(10)
    opening = review_series(1)
    for e in opening:
        for k in list(e):
            if k.startswith("review_"):
                del e[k]
        e.update(provider="typesafe", model="jev-1.14.0")
    prompt = dict(opening[0], sequence=0, kind="prompt_reference")
    attempt = dict(
        world_id="w",
        conversation_id="c",
        turn_id="t",
        attempt=1,
        capture_status="complete",
        terminal_status="completed",
        observations=[prompt] + opening + a + b,
    )
    trace = dict(world_id="w", turn_id="t", attempts=[attempt])
    records = [
        dict(
            provider=e["provider"],
            requested_model=e["model"],
            response_model=e["model"],
            status="ok",
            runtime_api_request_id="generationengine:" + e["provider_attempt_id"],
            usage=dict(status="reported", input_tokens=43, output_tokens=5),
        )
        for e in (opening[0], a[0], b[0])
    ]

    def read():
        return capture.calls(
            trace, "w", "c", "t", accounting=lambda: records, max_reviews=2
        )

    assert len(read()) == 3
    assert sum(r["input_tokens"] for r in read().values()) == 129
    records[-1]["usage"]["input_tokens"] = 42
    with pytest.raises(ValueError, match="usage"):
        read()
    records.pop()
    with pytest.raises(ValueError, match="attempt IDs"):
        read()


def test_legacy_review_limit_is_not_inferred_from_a_trace():
    from types import SimpleNamespace

    opts = dict(registered_reads=True, max_reviews=3)
    mount = SimpleNamespace(pi_options=opts)
    assert capture.review_limit(mount) == 1
    opts["single_loop"] = True
    assert capture.review_limit(mount) == 3
    opts["registered_reads"] = False
    with pytest.raises(ValueError):
        capture.review_limit(mount)


def test_interleaving_rejected_even_with_renumbered_sequences():
    a, b = review_series(1), review_series(10)
    with pytest.raises(ValueError, match="Interleaved"):
        capture._review_groups(
            a[:1] + b + a[1:], interrupted=False, max_reviews=2
        )
