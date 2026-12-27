"""Synthetic World RPC receipts, independent of the selected release."""

import asyncio
from hashlib import sha256
import json
from uuid import uuid4

import pytest
from application_state.agent_conversation.types import world_turn_key
from evals.think_with_me import pi_capture as pc


def receipt(tmp_path, *, projection=True, work="discuss", interrupted=False):
    client, thread, key = (str(uuid4()) for _ in range(3))
    path = tmp_path / "case"
    path.mkdir()
    evidence = tmp_path / "artifacts/out/agent_request_evidence"
    evidence.mkdir(parents=True)
    request = dict(
        turn_id=client,
        client_thread_id=client,
        owner_scope=dict(world_id="world"),
        message="And then?",
        conversation_baseline=dict(expected_active_conversation_id=thread),
    )
    status = "interrupted" if interrupted else "completed"
    turn = dict(
        turn_id=key,
        user_text=request["message"],
        lifecycle_status=status,
        idempotency_key=str(world_turn_key("world", client)),
    )
    trace = dict(
        world_id="world",
        turn_id=key,
        attempts=[
            dict(
                attempt=1,
                conversation_id=thread,
                world_id="world",
                turn_id=key,
                terminal_status=status,
                observations=[],
            )
        ],
    )
    messages = [
        dict(role="user", content="Can we sail?"),
        dict(role="assistant", content="At dawn."),
        dict(role="user", content=request["message"]),
    ]
    menu = ["discuss", "read_source"]
    selection = dict(work=work, revision=False)
    binding = pc._digest([messages, menu, selection])
    inputs = [
        dict(role="user", content=json.dumps(x))
        for x in [
            dict(dialogue_reference=messages[:-1]),
            {},
            dict(user_question=request["message"]),
        ]
    ]

    def witness(mode, body):
        provider, ident = str(uuid4()), str(uuid4())
        raw = json.dumps(body).encode()
        (evidence / (ident + ".json")).write_bytes(raw)
        digest = sha256(raw).hexdigest()
        trace["attempts"][0]["observations"].append(
            dict(
                kind="prompt_reference",
                api_mode=mode,
                provider_attempt_id=provider,
                evidence_id=ident,
                payload_sha256=digest,
                payload_utf8_bytes=len(raw),
            )
        )
        return dict(
            client=client,
            world="world",
            conversation=thread,
            turn=key,
            attempt=1,
            provider=provider,
            digest=digest,
        )

    opening = witness(
        "decision",
        dict(
            state=dict(user_utterance=request["message"]),
            questions=dict(requested_work=dict(criteria=dict.fromkeys(menu))),
        ),
    )
    rows = []

    def event(name, digest=None, **data):
        rows.append(
            dict(event=name, sequence=8 + len(rows), pid=42, digest=digest, **data)
        )

    event("world", pc._digest([messages, menu]), messages=messages, menu=menu)
    if work == "discuss":
        event("context" if projection else "write", binding, result=selection)
        if projection:
            event("write", binding, input=inputs)
    else:
        event("handoff", binding, result=selection)
    if interrupted:
        event("failed", result="failed")
    else:
        event("complete", result="written" if work == "discuss" else "transferred")
    args = dict(
        directory=path,
        request=request,
        turn=turn,
        trace=trace,
        expected_scheduler="a" * 64,
        projection=projection,
    )
    record = dict(
        scheduler=args["expected_scheduler"],
        projection=projection,
        request=pc._digest(request, sort=True),
        events=rows,
        openings=[dict(opening, work=work)],
        writers=[witness("responses", dict(input=inputs))],
    )
    return args, record


def store(args, record):
    (args["directory"] / "pi-capture.json").write_text(
        json.dumps(record, sort_keys=True)
    )


@pytest.mark.parametrize("projection", [False, True])
@pytest.mark.parametrize("work", ["discuss", "read_source"])
def test_read_only(tmp_path, projection, work):
    args, record = receipt(tmp_path, projection=projection, work=work)
    store(args, record)
    files = {p: p.stat().st_mtime_ns for p in tmp_path.rglob("*")}
    result = pc.verify(**args)
    assert result == pc.verify(**args)
    assert files == {p: p.stat().st_mtime_ns for p in tmp_path.rglob("*")}
    assert result["work"] == work and result["projected"] == (
        projection and work == "discuss"
    )


@pytest.mark.parametrize(
    "drift",
    [
        "scheduler",
        "request",
        "turn",
        "work",
        "messages",
        "digest",
        "provider",
        "attempt",
        "sequence",
        "pid",
        "projection",
        "delivery",
        "missing_writer",
        "extra_projection",
        "wrong_thread",
        "lifecycle",
    ],
)
def test_drift(tmp_path, drift):
    args, r = receipt(tmp_path)
    events = r["events"]
    match drift:
        case "scheduler":
            args["expected_scheduler"] = "b" * 64
        case "request":
            args["request"]["origin_work"] = {}
        case "turn":
            args["turn"]["idempotency_key"] = "wrong"
        case "work":
            r["openings"][0]["work"] = "read_source"
        case "messages":
            events[0]["messages"][1]["role"] = "user"
        case "digest":
            events[1]["digest"] = "invalid"
        case "provider":
            r["writers"][0]["provider"] = "other"
        case "attempt":
            r["openings"][0]["attempt"] = 2
        case "sequence":
            events[2]["sequence"] += 1
        case "pid":
            events[-1]["pid"] += 1
        case "projection":
            events[2]["input"][1]["content"] = "edited"
        case "delivery":
            events.pop()
        case "missing_writer":
            r["writers"] = []
        case "extra_projection":
            events[1]["input"] = []
        case "wrong_thread":
            args["trace"]["attempts"][0]["conversation_id"] = "wrong"
        case "lifecycle":
            args["turn"]["lifecycle_status"] = "interrupted"
    store(args, r)
    with pytest.raises(ValueError):
        pc.verify(**args)


def test_private_files_required(tmp_path):
    args, r = receipt(tmp_path)
    with pytest.raises(FileNotFoundError):
        pc.verify(**args)
    store(args, r)
    next(tmp_path.glob("artifacts/out/agent_request_evidence/*.json")).write_bytes(
        b"{}"
    )
    with pytest.raises(ValueError, match="Changed provider request"):
        pc.verify(**args)


def test_interruption(tmp_path):
    args, r = receipt(tmp_path, interrupted=True)
    store(args, r)
    assert pc.verify(**args)["lifecycle_status"] == "interrupted"
    args["trace"]["attempts"][0]["terminal_status"] = args["turn"][
        "lifecycle_status"
    ] = "completed"
    with pytest.raises(ValueError, match="scheduler path"):
        pc.verify(**args)


def test_bind_before_prestart(tmp_path, monkeypatch):
    from apps.live_control_server.services import pi_world_loop as pi

    file = tmp_path / "worker.mjs"
    file.write_bytes(b"stub")
    monkeypatch.setattr(pi, "_BUNDLE", file)
    expected = sha256(b"stub").hexdigest()
    with (
        pytest.raises(ValueError, match="scheduler drift"),
        pc.bind_workers(expected_scheduler="0" * 64),
    ):
        pytest.fail("unreachable")
    with pc.bind_workers(expected_scheduler=expected):
        with pc.observe(tmp_path, {}, expected_scheduler=expected, projection=True):
            with pytest.raises(ValueError, match="unverified worker"):
                worker = pi._Worker.__new__(pi._Worker)
                worker.process = object()
                worker.exchange(b"{}", "world")
        assert (tmp_path / "pi-capture.json").stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize("error", [RuntimeError, asyncio.CancelledError])
def test_preclaim_failure_preserves_cause(tmp_path, monkeypatch, error):
    from types import SimpleNamespace
    from apps.live_control_server.services import pi_world_loop as pi
    from apps.live_control_server.services.plan_jev_dispatch import PlanJevDispatch

    async def fail(self):
        raise error("before claim")

    monkeypatch.setattr(PlanJevDispatch, "run", fail)
    file = tmp_path / "worker.mjs"
    file.write_bytes(b"stub")
    monkeypatch.setattr(pi, "_BUNDLE", file)
    expected = sha256(b"stub").hexdigest()
    owner = SimpleNamespace(
        _world_request=object(), adapter=SimpleNamespace(fence=None)
    )
    with pc.bind_workers(expected_scheduler=expected):
        with (
            pytest.raises(error, match="before claim"),
            pc.observe(tmp_path, {}, expected_scheduler=expected, projection=True),
        ):
            asyncio.run(PlanJevDispatch.run(owner))
    assert json.loads((tmp_path / "pi-capture.json").read_bytes())["openings"] == []


def test_world_read_chain_verifies_continuity():
    messages = [dict(role="user", content="Which place?")]
    menu = ["discuss", "read_source"]
    reads = ["read_source"]
    opening = [messages, menu, reads]
    choice = dict(work="read_source", revision=False)
    result = dict(
        observation="unavailable", offers=["select_candidates", "finish_retrieval"]
    )
    stop = dict(operation="finish_retrieval", selection="a" * 64)
    rows = [
        dict(
            event="world",
            pid=1,
            sequence=1,
            digest=pc._digest(opening),
            messages=messages,
            menu=menu,
            reads=reads,
        )
    ]
    bound = pc._digest([*opening, choice])
    for name, response in [("read", choice), ("choose", result), ("context", stop)]:
        if name != "read":
            bound = pc._digest([bound, response])
        rows.append(
            dict(
                event=name, pid=1, sequence=len(rows) + 1, digest=bound, result=response
            )
        )
    rows.extend(
        [
            dict(event="write", pid=1, sequence=5, digest=bound, input=["reply"]),
            dict(event="complete", pid=1, sequence=6, digest=None, result="written"),
        ]
    )

    def check(prefix=rows):
        return pc._events(
            json.loads(json.dumps(prefix, sort_keys=True)),
            "Which place?",
            True,
            len(prefix) < 6,
            "read_source",
        )

    assert check() == (messages, True, ["reply"])
    for i in range(2, 5):
        assert check(rows[:i]) == (messages, True, None)
    stop["operation"] = "discover_more"
    with pytest.raises(ValueError, match="unoffered"):
        check()
    stop["operation"] = "finish_retrieval"
    result["observation"] = "different"
    with pytest.raises(ValueError, match="binding"):
        check()


def test_ballot_provenance():
    raw = json.dumps(dict(controller_attempt_id="id", operation="finish_retrieval"))
    record = dict(
        events=[
            dict(event="choose", result=dict(observation='{"candidates":[]}')),
            dict(
                event="context",
                result=dict(
                    operation="finish_retrieval",
                    selection=sha256(raw.encode()).hexdigest(),
                ),
            ),
        ],
        ballots=[dict(provider="id", digest="wire", selection=raw)],
    )
    prompts = [
        {},
        dict(api_mode="decision", provider_attempt_id="id", payload_sha256="wire"),
    ]
    bodies = dict(id=dict(state=dict(candidates=[])))
    pc._verify_ballots(record, prompts, bodies, False)
    with pytest.raises(ValueError, match="read attempts"):
        pc._verify_ballots(record, prompts[:1], bodies, False)
    with pytest.raises(ValueError, match="missing read ballot"):
        pc._verify_ballots(dict(events=record["events"]), [], {}, False)
    pc._verify_ballots(dict(events=record["events"][:1]), [], {}, True)
    record["ballots"][0]["selection"] = raw + " "
    with pytest.raises(ValueError, match="read outcome"):
        pc._verify_ballots(record, prompts, bodies, False)
    bodies["id"]["state"]["candidates"].append("changed")
    with pytest.raises(ValueError, match="read input"):
        pc._verify_ballots(record, prompts, bodies, False)


def test_registered_history_result(tmp_path):
    args, record = receipt(tmp_path)
    first, context, write, _ = record["events"]
    first["reads"] = ["read_source"]
    opening = [first["messages"], first["menu"], first["reads"]]
    first["digest"] = pc._digest(opening)
    binding = pc._digest([*opening, context["result"]])
    context["digest"] = write["digest"] = binding
    store(args, record)
    with pytest.raises(ValueError, match="selection binding"):
        pc.verify(**args)
    context["digest"] = write["digest"] = pc._digest(
        [binding, dict(conversation=first["messages"][:-1])]
    )
    store(args, record)
    assert pc.verify(**args)["projected"]


@pytest.mark.parametrize(
    "relation,expected",
    [
        ("repeat", "discuss"),
        ("answer", "read_source"),
        ("new_topic", "read_saved_work_and_source"),
    ],
)
def test_revision_updates_effective_work_only(monkeypatch, relation, expected):
    from types import SimpleNamespace

    monkeypatch.setattr(pc, "_witness", lambda _: {})
    raw = "read_saved_work_and_source"
    owner = SimpleNamespace(
        world_work=raw,
        selection_event=SimpleNamespace(
            operation="discover_more",
            revision_response=SimpleNamespace(relation=relation),
        ),
    )
    assert pc._opening_witness(owner, False) == dict(work=raw)
    assert pc._opening_witness(owner, True)["work"] == expected
    assert owner.world_work == raw


def test_single_invocation_receipt_chain():
    def row(event, wire, digest=None):
        rows.append(
            dict(
                event=event,
                pid=7,
                sequence=len(rows) + 1,
                digest=digest,
                wire=json.dumps(wire),
                **{k: v for k, v in wire.items() if k != "phase" and k != "sequence"},
            )
        )

    rows = []
    messages = [dict(role="user", content="What next?")]
    menu, reads = ["discuss"], []
    start = dict(phase="world", messages=messages, menu=menu, reads=reads)
    record = dict(events=rows, starts=[dict(pid=7, phase="world", sequence=1)])
    row("world", start, pc._digest([messages, menu, reads]))
    vote = dict(work="discuss", revision=False)
    digest = pc._digest([messages, menu, reads, vote])
    row("context", dict(sequence=1, result=vote), digest)
    material = dict(work={}, rules="{}", evidence={})
    row("write", dict(sequence=2, result=material), digest)
    rows[-1]["input"] = pc._loop_writer(material, messages)
    row("complete", dict(sequence=3, result="written"))

    def verify():
        return pc._loop_events(record, "What next?", "discuss", False, 2)[0]

    assert verify()["terminal_reason"] == "written"
    old = rows.pop()
    record["native_calls"] = True
    text = "Névé [1]\nNext"
    row("complete", dict(sequence=3, result={"written": text}))
    assert (
        pc._loop_events(record, "What next?", "discuss", False, 2, text)[0][
            "terminal_reason"
        ]
        == "written"
    )
    for wrong in (None, "later answer", text + " "):
        with pytest.raises(ValueError):
            pc._loop_events(record, "What next?", "discuss", False, 2, wrong)
    rows.pop()
    with pytest.raises(ValueError):
        pc._loop_events(record, "What next?", "discuss", False, 2, text)
    rows.append(old)
    with pytest.raises(ValueError):
        pc._loop_events(record, "What next?", "discuss", False, 2, text)
    del record["native_calls"]
    record["starts"].append(record["starts"][0])
    with pytest.raises(ValueError, match="invocation count"):
        verify()
    record["starts"].pop()
    saved = rows[2]["wire"]
    rows[2]["result"] = dict(material, rules="changed")
    rows[2]["wire"] = json.dumps(dict(sequence=2, result=rows[2]["result"]))
    with pytest.raises(ValueError, match="writer material mismatch"):
        verify()
    rows[2].update(result=material, wire=saved)
    rows[1]["result"] = dict(vote, work="read_source")
    with pytest.raises(ValueError, match="changed host input"):
        verify()
    rows[1]["result"] = vote
    rows[1]["event"] = "place"
    with pytest.raises(ValueError, match="invalid context"):
        verify()


@pytest.mark.parametrize("outcome", ["committed", "declined", "question"])
def test_registered_receipt_needs_the_original_owner(outcome):
    rows = [
        dict(event="world"),
        dict(event="action", digest="a" * 64),
        dict(
            event="complete",
            digest=None,
            result=dict(owner="prepare_combat", outcome=outcome),
        ),
    ]

    def verify(work):
        return pc._loop_action(rows, "prepare_combat", work, "a" * 64, [], False)

    assert verify("prepare_combat") == outcome
    if outcome == "committed":
        with pytest.raises(ValueError, match="action receipt"):
            verify("preview_prepare_combat")
    start = dict(
        owner="prepare_combat",
        offer=dict(name="pick", choices=dict(pick=["one"])),
        nextOffer=None,
    )
    rows.insert(
        2, dict(event="decide", result=start, digest=pc._digest(["a" * 64, start]))
    )
    if outcome == "declined":
        assert verify("prepare_combat") == outcome
    else:
        with pytest.raises(ValueError, match="action receipt"):
            verify("prepare_combat")
    rows.pop(2)
    rows[-1]["result"]["owner"] = "another_owner"
    with pytest.raises(ValueError, match="action receipt"):
        verify("prepare_combat")


def test_native_delta():
    def observation(pages, records):
        return json.dumps(
            dict(
                question="Where?",
                dialogue_reference=[],
                saved_pages=pages,
                completed_sessions=dict(records=records, truncated=False),
                remaining=["B"],
            )
        )

    a = observation(["old"], [1])
    b = observation(["old", "new"], [1, 2])
    call = dict(
        call_id="call_a", name="read_source", arguments='{"detail": "What next?"}'
    )
    record = dict(
        events=[dict(event="review", review_input=x) for x in (a, b)],
        reviews=[dict(response=json.dumps(call))],
    )
    assert pc._native_history(record, 0) == [dict(role="user", content=a)]
    history = pc._native_history(record, 1)
    assert history[1] == dict(type="function_call", **call)
    assert history[2]["call_id"] == "call_a"
    assert json.loads(history[2]["output"]) == dict(
        saved_pages=["new"],
        completed_sessions=dict(records=[2], truncated=False),
        remaining=["B"],
    )
    for wrong in (observation(["other"], [1, 2]), observation(["old"], [2])):
        record["events"][1]["review_input"] = wrong
        with pytest.raises(ValueError, match="changed evidence"):
            pc._native_history(record, 1)
    for invalid in (
        dict(call, call_id=""),
        dict(call, name="write"),
        dict(call, arguments='{"detail":"a","detail":"b"}'),
        dict(move="read_source", detail="a"),
    ):
        with pytest.raises(ValueError):
            pc._decision(invalid)


def test_legacy_review_wire():
    instructions, schema = pc._legacy_review()
    assert sha256(instructions.encode()).hexdigest() == "1865b1d9953a06166a13d25ea2030fd97bc13643de703a891c8c68f460533b96"
    assert schema["properties"]["move"]["enum"] == ["read_source", "clarify", "finish"]


def test_domain_without_action_choice_is_a_partial_capture():
    messages = [dict(role="user", content="What next?")]
    start = dict(phase="world", messages=messages, menu=["discuss"], reads=[], domain="v1")
    basis = [messages, start["menu"], [], "domain_v1"]
    vote = dict(selected="imagine", receipt="a" * 64)
    rows = [dict(event="domain", pid=7, sequence=1, wire=json.dumps(start),
                 messages=messages, menu=start["menu"], reads=[], digest=pc._digest(basis))]
    for index, (event, result, digest) in enumerate([
        ("world", vote, pc._digest([*basis, vote])), ("failed", "failed", None)
    ], 1):
        rows.append(dict(event=event, pid=7, sequence=index+1, result=result, digest=digest,
                         wire=json.dumps(dict(sequence=index, result=result))))
    record = dict(events=rows, scheduler=pc.domain_capture.SCHEDULER,
                  starts=[dict(pid=7, phase="world", sequence=1)])
    with pytest.raises(ValueError, match="missing Action"):
        pc._loop_events(record, "What next?", None, True, 2)


@pytest.mark.parametrize("version", ["segmented_v1", "make_v2", "change_v3", "document_v4", "placement_v5", "caret_v6"])
@pytest.mark.parametrize("domain", ["change", "imagine"])
def test_action_menu_follows_registered_domain(version, domain):
    from application_state.agent_conversation.jev_retrieval_contract import prepare_decision
    from tests.test_jev_retrieval_contract import _domain_pair

    parent, _, _ = _domain_pair()
    parent = parent.model_copy(update={"domain_menu": version, "capabilities": ("write_document", "edit_document")})
    if version in ("placement_v5", "caret_v6"):
        parent = parent.model_copy(update=dict(saved_origin="build", draft_origin="build", suggestion_origin="build"))
    menu = prepare_decision(parent).questions[0].options
    raw = parent.model_dump_json(by_alias=True)
    narrowed = pc._action_menu(raw, domain, menu)
    assert "write_document" in menu and "write_document" not in narrowed
    assert ("edit_document" in narrowed) == (domain == "change")
    with pytest.raises(ValueError, match="worker authorization menu"):
        pc._action_menu(raw, domain, narrowed)
