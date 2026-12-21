"""Synthetic histories only."""

import json
import pytest
from evals.creative_partner import suite as s


def fixture(arm, failures=()):
    cases = s.cases()
    result = []
    for group in s.GROUPS:
        replies = []
        for key in group:
            request = s.dialogue([cases[k] for k in group], replies)
            answer = None if key in failures else arm + key
            result.append(
                dict(
                    id=key,
                    status="failed" if answer is None else "completed",
                    answer=answer,
                    input_sha256=s.binding(request),
                    private="SECRET",
                )
            )
            if answer is None:
                break
            replies.append(answer)
    return result


def test_frozen_prompts_and_history():
    rows = s.cases()
    arm = s.replay(fixture("x"))
    assert len(arm) == 28
    for key in s.IDS[:16]:
        assert arm[key]["request"] == [
            dict(
                role="user",
                content=rows[key]["context"] + "\n\n" + rows[key]["message"],
            )
        ]
    for arc in s.ARCS:
        history = arm[arc[-1]]["request"]
        assert [r["role"] for r in history] == ["user", "assistant"] * 5 + ["user"]
        assert [r["content"] for r in history[1::2]] == ["x" + key for key in arc[:-1]]
        assert [r["content"] for r in history[2::2]] == [
            rows[key]["message"] for key in arc[1:]
        ]


def test_originals_and_failure_boundary():
    rows = fixture("x", {"P1a", "A3"})
    result = s.replay(rows)
    assert result["P1b"]["status"] == result["B6"]["status"] == "completed"
    assert result["A3"]["status"] == "failed"
    assert result["A4"] == result["A6"] == {"status": "blocked"}
    for bad in (rows[:-1], rows + rows[:1], rows[1:], rows[:1] + rows):
        with pytest.raises(ValueError):
            s.replay(bad)
    rows[0]["answer"] = "unsaved"
    with pytest.raises(ValueError):
        s.replay(rows)


def test_mixed_history_fails():
    rows = fixture("left")
    rows[16]["answer"] = "foreign"
    with pytest.raises(ValueError, match="A2"):
        s.replay(rows)


def test_blind_pairs_and_baseline():
    arms = {"control": fixture("x"), "candidate": fixture("y")}
    (north, south), key = s.blind(arms)
    assert len(key) == 112
    for case in s.IDS:
        assert [key[r["token"]]["arm"] for r in north[case]] == [
            key[r["token"]]["arm"] for r in reversed(south[case])
        ]
    assert north["A6"][0]["request"] != north["A6"][1]["request"]
    assert all(
        label not in json.dumps([north, south])
        for label in ("SECRET", "control", "candidate", "input_sha256")
    )
    packets, key = s.blind({"baseline": arms["control"]})
    assert len(key) == 56 and all(len(p["A1"]) == 1 for p in packets)


def test_fixed_positions_through_blocked_arc(monkeypatch):
    draws = iter([0, 1] * 5)
    monkeypatch.setattr(s, "randbelow", lambda _: next(draws))
    packets, key = s.blind({"one": fixture("x", {"A2"}), "two": fixture("y")})
    for packet in packets:
        for group in s.PAIRS + s.ARCS:
            for column in (0, 1):
                assert len({key[packet[k][column]["token"]]["arm"] for k in group}) == 1
    assert packets[0]["A6"][0]["status"] == "blocked"
    assert packets[1]["A6"][1]["status"] == "blocked"


def scored(captures):
    from evals.creative_partner.grade import axes

    packets, key = s.blind(captures)
    readers = []
    for i, packet in enumerate(packets):
        grades = {}
        for case, items in packet.items():
            for row in items:
                if row["status"] == "completed":
                    grades[row["token"]] = dict(
                        verdict="Keep",
                        quote=row["answer"],
                        control_violation=False,
                        next_decision_or_repair="Use it",
                        axes=dict.fromkeys(axes(case), 2),
                    )
        readers.append(dict(reader=f"r{i}", grades=grades))
    return dict(captures=captures, packets=packets, key=key, readers=readers)


def test_agreement_disputes_and_control_incidents():
    from evals.creative_partner.grade import score

    data = scored({"base": fixture("x")})
    packets, readers = data["packets"], data["readers"]

    def row(i, k):
        return readers[i]["grades"][packets[i][k][0]["token"]]

    for i in range(2):
        row(i, "A4").update(verdict="Replace", control_violation=True)
        row(i, "P8b").update(
            verdict="Edit", next_decision_or_repair="Trim the last sentence"
        )
    row(0, "B6").update(verdict="Edit")
    result = score(**data)["arms"]["base"]
    assert result["control_violations"] == ["A4"]
    assert len(result["intact_contrasts"]) == 7
    assert result["arcs"]["A"]["later_keeps"] == ["A5", "A6"]
    assert result["arcs"]["A"]["ending"] and not result["arcs"]["A"]["intact"]
    assert result["verdicts"]["B6"] == "Unknown" and result["usable"] == 25
    data["adjudication"] = dict(
        reader="third", grades={packets[0]["B6"][0]["token"]: row(1, "B6")}
    )
    result = score(**data)["arms"]["base"]
    assert result["usable"] == 26 and result["original_agreement"] == 27
    data["adjudication"]["reader"] = "r0"
    with pytest.raises(ValueError):
        score(**data)


def test_missing_and_failed_do_not_disappear():
    from evals.creative_partner.grade import score

    data = scored({"base": fixture("x", {"A2"})})
    data["readers"][0]["grades"].pop(data["packets"][0]["P2a"][0]["token"])
    result = score(**data)["arms"]["base"]
    assert not result["calibration_met"] and result["usable"] == 22
    assert (
        result["verdicts"]["A2"] == "failed" and result["verdicts"]["A6"] == "blocked"
    )
    assert result["verdicts"]["P2a"] == "Unknown"


def test_opposite_order_preference_and_packet_binding():
    from evals.creative_partner.grade import score

    data = scored({"one": fixture("x"), "two": fixture("y")})
    for packet, reader in zip(data["packets"], data["readers"]):
        reader["preference"] = {
            k: "left" if items[0]["answer"].startswith("x") else "right"
            for k, items in packet.items()
        }
    assert score(**data)["reader_preferences"] == [{"one": 28}] * 2
    data["packets"][0]["A1"][0]["answer"] = "modified"
    with pytest.raises(ValueError):
        score(**data)


@pytest.mark.parametrize(
    "change",
    [
        dict(quote="invented"),
        dict(control_violation=True),
        dict(axes={}),
        dict(next_decision_or_repair=""),
    ],
)
def test_grade_evidence(change):
    from evals.creative_partner.grade import score

    data = scored({"base": fixture("x")})
    next(iter(data["readers"][0]["grades"].values())).update(change)
    with pytest.raises(ValueError):
        score(**data)


def test_axis_conflict_and_unresolved_incident_survive():
    from evals.creative_partner.grade import score

    data = scored({"base": fixture("x")})
    key = data["packets"][0]["A4"][0]["token"]
    data["readers"][0]["grades"][key].update(verdict="Replace", control_violation=True)
    for i in range(2):
        token = data["packets"][i]["P1a"][0]["token"]
        row = data["readers"][i]["grades"][token]
        row.update(verdict="Edit")
        row["axes"]["playability"] = i
    result = score(**data)["arms"]["base"]
    assert result["reported_violations"] == ["A4"]
    assert result["disputes"] == ["P1a", "A4"]
    assert result["verdicts"]["A4"] == result["verdicts"]["P1a"] == "Unknown"
    assert result["axes"]["P4b"] == {"restraint": 2, "ownership": 2}


@pytest.mark.parametrize("case,limit", [("P8a", 120), ("P8b", 45)])
def test_bounds(case, limit):
    from evals.creative_partner.grade import decision, axes

    review = dict(
        axes=dict.fromkeys(axes(case), 2),
        verdict="Keep",
        quote="word",
        control_violation=False,
        next_decision_or_repair="Use the contingency",
    )
    assert decision(
        case, dict(status="completed", answer="word " * (limit - 1)), review
    ) == ("Keep", False)
    with pytest.raises(ValueError, match="Length"):
        decision(case, dict(status="completed", answer="word " * limit), review)


def test_flipped_order_fails_even_when_both_packets_change():
    from evals.creative_partner.grade import score

    data = scored({"one": fixture("x"), "two": fixture("y")})
    for packet in data["packets"]:
        for case in s.ARCS[0]:
            packet[case].reverse()
    with pytest.raises(ValueError, match="Changed review packet"):
        score(**data)


def test_explicit_unknown_can_be_resolved_but_not_a_missing_grade():
    from evals.creative_partner.grade import score

    data = scored({"base": fixture("x")})
    case = "A3"
    key = data["packets"][0][case][0]["token"]
    first = data["readers"][0]["grades"]
    original = first[key]
    first[key] = dict(
        verdict="Unknown",
        control_violation=False,
        next_decision_or_repair="Unclear which door",
    )
    assert score(**data)["arms"]["base"]["disputes"] == [case]
    data["adjudication"] = dict(reader="third", grades={key: original})
    result = score(**data)["arms"]["base"]
    assert result["usable"] == 28 and result["original_agreement"] == 27
    del first[key]
    with pytest.raises(ValueError, match="Unexpected adjudication"):
        score(**data)


def mounted_groups():
    from evals.creative_partner import home

    groups = []
    for i, group in enumerate(home.schedule()):
        thread = f"thread-{i}"
        chat = dict(active_conversation_id=thread, world_id="w", turns=[])
        delivery = []
        requests = []
        for seq, (case, text) in enumerate(group, 1):
            chat["turns"].append(
                dict(
                    turn_id="saved-" + case,
                    user_text=text,
                    assistant_text="answer " + case,
                    sequence=seq,
                    lifecycle_status="completed",
                )
            )
            delivery.append(dict(case=case, turn_id="saved-" + case, hard=[]))
            requests.append(
                dict(
                    turn_id=case,
                    client_thread_id=case,
                    message=text,
                    owner_scope=dict(kind="world", world_id="w"),
                    surface=dict(surface_id="workspace", instance_id="admission-index"),
                    conversation_baseline=dict(expected_active_conversation_id=thread),
                )
            )
        groups.append((chat, delivery, requests))
    return groups


def test_home_projection_and_delivery_veto():
    from evals.creative_partner import home

    groups = mounted_groups()
    assert len(groups) == 18
    groups[-1][1][-1]["hard"] = ["reload_mismatch"]
    records, veto = home.project(groups)
    assert veto == dict(B6=["reload_mismatch"])
    assert records == [
        {k: v for k, v in row.items() if k != "private"} for row in fixture("answer ")
    ]
    assert all(
        set(step) == {"page", "message", "id", "reload"} and step["page"] == "Home"
        for group in home.schedule()
        for step in home.steps(group)
    )


def test_home_closed_prefix(tmp_path):
    from evals.creative_partner import home

    prefix = home.Prefix(tmp_path, home.schedule()[-2])
    sent = []
    for case, _ in prefix:
        sent.append(case)
        if case == "A2":
            (tmp_path / case).mkdir()
            (tmp_path / case / "delivery-failure.json").write_text("{}")
    assert sent == [k for k, _ in prefix] == ["A1", "A2"]
    groups = mounted_groups()
    chat, delivery, requests = groups[-2]
    for rows in (chat["turns"], delivery, requests):
        del rows[2:]
    with pytest.raises(ValueError, match="Missing original"):
        home.project(groups)
    chat["turns"][-1].update(assistant_text=None, lifecycle_status="interrupted")
    with pytest.raises(ValueError, match="interruption"):
        home.project(groups)
    delivery[-1]["hard"] = ["delivery_failure"]
    records, veto = home.project(groups)
    outcomes = s.replay(records)
    assert outcomes["A2"]["answer"] is None and veto == dict(A2=["delivery_failure"])
    assert (
        outcomes["A3"]["status"] == "blocked"
        and outcomes["B1"]["status"] == "completed"
    )


@pytest.mark.parametrize(
    "change",
    [
        "thread",
        "origin",
        "client",
        "surface",
        "message",
        "sequence",
        "unknown",
        "extra",
    ],
)
def test_home_rejects_unbound(change):
    from evals.creative_partner import home

    groups = mounted_groups()
    history, delivery, requests = groups[-1]
    request = requests[0]
    if change == "thread":
        history["active_conversation_id"] = groups[0][0]["active_conversation_id"]
    elif change == "origin":
        request["origin_work"] = {}
    elif change == "client":
        request.update(turn_id="A1", client_thread_id="A1")
    elif change == "surface":
        request["surface"]["instance_id"] = "admission-combat"
    elif change == "message":
        request["message"] += " altered"
    elif change == "sequence":
        history["turns"][1]["sequence"] = 1
    elif change == "unknown":
        delivery[0]["hard"] = ["unknown"]
    else:
        requests.append(request)
    with pytest.raises(ValueError):
        home.project(groups)


def test_home_rejects_shared_template(monkeypatch):
    from evals.creative_partner import home_lab as lab

    for name, value in lab.LOCAL.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("DMB_AGENT_GRAPH_LOCAL_PROFILE", raising=False)
    pin = dict(
        host="127.0.0.1",
        port=5432,
        system_identifier="1",
        oid="5",
        database="benchmark_run_1",
    )
    with pytest.raises(ValueError, match="identity fields"):
        lab.templates(dict(app=pin, core=dict(pin, dsn="must not be persisted")))
    with pytest.raises(ValueError, match="separate templates"):
        lab.templates(dict(app=pin, core=pin))
    monkeypatch.setenv("DMB_AUTH_MODE", "hosted")
    with pytest.raises(ValueError, match="Runtime qualification"):
        lab.templates(dict(app=pin, core=pin))


def test_empty_home_mount(tmp_path, monkeypatch):
    import os
    from pathlib import Path
    from evals.creative_partner import home_lab as lab, home

    if not os.environ.get("B01_TEST_TEMPLATES"):
        pytest.skip("requires disposable App/Core templates and built Home")
    for name in ("OPENAI_API_KEY", "TYPESAFE_JEV_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    pins = json.loads(os.environ["B01_TEST_TEMPLATES"])
    monkeypatch.setenv(lab.APP_DSN, os.environ["B01_TEST_OWNER"])
    monkeypatch.setenv(lab.CORE_DSN, os.environ["B01_TEST_READER"])
    seen = set()
    for i, group in enumerate(home.schedule()[:2]):
        directory = tmp_path / f"group-{i}"
        with lab.open_group(
            pins, Path(os.environ["B01_TEST_BUNDLE"]), directory, group, seen
        ) as session:
            assert session[0].journal.tables
            assert session[0].pending is None
            assert lab.load(directory, "opened")["path"] == "/"
        for label in ("app", "core"):
            assert (tmp_path / f"group-{i}-data" / (label + "-removed.json")).is_file()
    assert len(seen) == 2


def test_home_wire_closes_on_budget(tmp_path, monkeypatch):
    import asyncio
    import httpx
    import httpx2
    from evals.creative_partner.home_wire import Wire, TARGETS, LIMIT

    sent = []

    async def fake(self, request):
        sent.append(request.content)

    for module in (httpx, httpx2):
        monkeypatch.setattr(module.AsyncHTTPTransport, "handle_async_request", fake)

    wire = Wire(tmp_path)
    with pytest.raises(ValueError, match="budget"), wire.observe(), wire.turn("A1"):
        for i in range(LIMIT + 1):
            mod = (httpx2, httpx)[i % 2]
            url, model = list(TARGETS.items())[i % 2]
            req = mod.Request("POST", url, json=dict(model=model, number=i))
            asyncio.run(mod.AsyncHTTPTransport().handle_async_request(req))
    assert len(sent) == LIMIT
    assert len(json.loads((tmp_path / "A1/requests.json").read_text())) == LIMIT


def test_home_wire_rejects_unregistered_traffic(tmp_path):
    import httpx
    from evals.creative_partner.home_wire import Wire, TARGETS

    url, model = next(iter(TARGETS.items()))
    valid = httpx.Request("POST", url, json=dict(model=model))
    with pytest.raises(ValueError):
        Wire(tmp_path).accept(valid)
    for i, bad in enumerate(
        [
            httpx.Request("POST", url, json=dict(model="other")),
            httpx.Request("POST", url + "/elsewhere", json=dict(model=model)),
            valid,
        ]
    ):
        wire = Wire(tmp_path / str(i))
        with pytest.raises(ValueError), wire.turn("A1"):
            wire.accept(valid)
            wire.accept(bad)
        assert len(wire.requests) == 1


def test_home_registration_contract():
    from evals.creative_partner import home_run as runner
    import os

    if not os.environ.get("DUNGEON_RESEARCH_ROOT"):
        pytest.skip("requires shared OverMind policy")
    gate = runner.a.policy()
    actual = dict(
        writer="gpt-6-luna",
        apps="app",
        src="src",
        controller="jev-1.14.0",
        surface="home",
        history="threads",
        retrieval="empty",
    )
    frozen = dict(sends=28)
    record, plan = runner.registration(gate, actual, frozen)
    gate.validate(record, plan, actual, frozen)
    with pytest.raises(ValueError, match="Frozen"):
        gate.validate(record, plan, actual, dict(sends=29))
    with pytest.raises(ValueError, match="Incorrect"):
        gate.validate(record, plan, dict(actual, controller="other"), frozen)
    with pytest.raises(ValueError, match="Inactive"):
        gate.verify_measurements(gate.requirements(record, actual), dict(groups=18))


@pytest.mark.parametrize("campaign", [False, True], ids=["creative", "campaign"])
def test_home_synthetic_turns(tmp_path, monkeypatch, campaign):
    """Real worker, UI and reload, synthetic provider transports only."""
    import os
    from pathlib import Path
    import httpx
    import httpx2
    from evals.creative_partner import home_run as runner

    prefix = "B02" if campaign else "B01"
    if not os.getenv(prefix + "_TEST_TEMPLATES"):
        pytest.skip("requires isolated Home lab")
    for name in ("OPENAI_API_KEY", "TYPESAFE_JEV_API_KEY"):
        monkeypatch.setenv(name, "synthetic-not-secret")
    monkeypatch.setenv(runner.home_lab.APP_DSN, os.environ[prefix + "_TEST_OWNER"])
    monkeypatch.setenv(runner.home_lab.CORE_DSN, os.environ[prefix + "_TEST_READER"])

    async def decision(_, request):
        questions = json.loads(request.content)["questions"]
        answers = {}
        for name, row in questions.items():
            choice = {
                "requested_work": "discuss",
                "revision_reply": "new_topic",
                "operation": "finish_retrieval",
                "requested_result": "answer_in_chat",
            }.get(name, "exclude")
            assert choice in row["criteria"]
            answers[name] = dict(
                type="choice",
                choice=choice,
                confidence=1,
                probabilities={k: float(k == choice) for k in row["criteria"]},
            )
        return httpx2.Response(
            200,
            request=request,
            json=dict(
                model="jev-1.14.0",
                answers=answers,
                usage=dict(input_tokens=31, output_tokens=7),
            ),
        )

    interrupt = campaign

    async def writer(_, request):
        nonlocal interrupt
        text = json.dumps(
            dict(
                schema="dmb_surface_evidence_answer_v8",
                answer_segments=[
                    dict(kind="discussion", text="Synthetic fixture reply.")
                ],
                limitations=[],
                requested_detail_gaps=[],
            )
        )
        if interrupt:
            text = "{}"
            interrupt = False
        item = dict(
            type="message",
            id="msg_writer",
            role="assistant",
            status="completed",
            content=[dict(type="output_text", text=text, annotations=[])],
        )
        result = dict(
            id="resp_writer",
            object="response",
            created_at=1,
            status="completed",
            model="gpt-6-luna",
            service_tier="fast",
            output=[item],
            usage=dict(
                input_tokens=600,
                output_tokens=100,
                total_tokens=700,
                input_tokens_details=dict(cached_tokens=400),
                output_tokens_details=dict(reasoning_tokens=60),
            ),
        )
        if not json.loads(request.content).get("stream"):
            return httpx.Response(200, request=request, json=result)
        frames = [
            dict(
                type="response.output_item.added",
                output_index=0,
                item=dict(item, status="in_progress", content=[]),
            ),
            dict(
                type="response.output_text.delta",
                item_id=item["id"],
                output_index=0,
                content_index=0,
                delta=text,
            ),
            dict(type="response.completed", response=result),
        ]
        data = "".join(
            "data: " + json.dumps(dict(frame, sequence_number=i)) + "\n\n"
            for i, frame in enumerate(frames)
        )
        return httpx.Response(
            200,
            request=request,
            headers={"content-type": "text/event-stream"},
            content=data,
        )

    monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", decision)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", writer)
    from evals.creative_partner import home_replay

    groups = runner.home.schedule(campaign=campaign)
    if not campaign:
        groups = [groups[-2]]
    seen = set()
    captured = []
    wire = runner.home_wire.Wire(
        tmp_path / "wire", order=tuple(k for g in groups for k, _ in g)
    )
    with (
        wire.observe(),
        runner.pi_capture.bind_workers(expected_scheduler=runner.SCHEDULER),
    ):
        for i, group in enumerate(groups):
            root = tmp_path / f"group-{i:02}"
            with runner.home_lab.open_group(
                json.loads(os.environ[prefix + "_TEST_TEMPLATES"]),
                Path(os.environ[prefix + "_TEST_BUNDLE"]),
                root,
                group,
                seen,
                campaign=campaign,
            ) as session:
                history, events, requests = runner.capture(
                    session, root, group, wire, campaign=campaign
                )
                captured.append((history, events, requests))
            assert len(history["turns"]) == len(events) == len(requests) == len(group)
            if campaign and not i:
                assert events[0]["hard"] == ["delivery_failure"]
                assert history["turns"][0]["assistant_text"] is None
            else:
                assert all(not row["hard"] for row in events)
    if campaign:
        records, vetoes = runner.home.project(captured, campaign=True)
        runner.save(tmp_path, "records", records)
        runner.save(tmp_path, "delivery-vetoes", vetoes)
        result = home_replay.replay(tmp_path, campaign=True)
        assert result["attempts"] == 9 and result["vetoes"] == {
            "M01": ["delivery_failure"]
        }
        assert records[1]["status"] == "completed"
        with pytest.raises(ValueError):
            runner.home.project(captured)


def test_home_same_model_wire_order_and_digest():
    from evals.creative_partner.home_wire import verify

    rows = [dict(model="m", sha256=k) for k in ("abc", "def")]
    calls = {
        k: dict(
            model="m", outcomes=["authorized", "response_received", "response_received"]
        )
        for k in ("1", "2")
    }
    events = [
        dict(kind="prompt_reference", provider_attempt_id=k, payload_sha256=v)
        for k, v in zip(calls, ("abc", "def"), strict=True)
    ]
    assert [r["attempt"] for r in verify(rows, calls, events)] == ["1", "2"]
    with pytest.raises(ValueError, match="digest"):
        verify(rows[::-1], calls, events)
    with pytest.raises(ValueError):
        verify(rows, calls, events[:1])


def test_home_bad_first_digest_stops_story(tmp_path, monkeypatch):
    from contextlib import nullcontext
    from types import SimpleNamespace
    from evals.creative_partner import home_run as runner

    wire = SimpleNamespace(folder=tmp_path, turn=lambda key: nullcontext())
    mount = SimpleNamespace(journal=SimpleNamespace(capture=lambda path: nullcontext()))
    started = []

    def record(session, root, group, *, campaign=False):
        for key in group:
            with session[0].journal.capture(root / key):
                started.append(key)

    data = {
        "request": {},
        "browser": {"submission": {}},
        "provider-calls": {"1": {"model": "m"}},
        "requests": [{"model": "m", "sha256": "changed"}],
        "context-trace": {
            "body": {
                "attempts": [
                    {
                        "observations": [
                            dict(
                                kind="prompt_reference",
                                provider_attempt_id="1",
                                payload_sha256="original",
                            )
                        ]
                    }
                ]
            }
        },
    }
    monkeypatch.setattr(runner.home, "record", record)
    monkeypatch.setattr(runner, "load", lambda path, name: data[name])
    with pytest.raises(ValueError, match="digest"):
        runner.capture((mount,), tmp_path, ["first", "second"], wire)
    assert started == ["first"]


def test_home_wire_replay_binds_body(tmp_path):
    from hashlib import sha256
    from evals.creative_partner.home_replay import audit_wire

    body = b'{"model":"m"}'
    row = dict(model="m", sha256=sha256(body).hexdigest())
    (tmp_path / "requests.json").write_text(json.dumps([row]))

    def store(raw):
        (tmp_path / "1.json").write_text(json.dumps(dict(row, body_hex=raw.hex())))

    calls = {"a": dict(model="m")}
    events = [
        dict(
            kind="prompt_reference",
            provider_attempt_id="a",
            payload_sha256=row["sha256"],
        )
    ]
    store(body)
    assert audit_wire(tmp_path, calls, events)[0]["binding"] == "digest"
    store(body + b" ")
    with pytest.raises(ValueError, match="outbound"):
        audit_wire(tmp_path, calls, events)
    store(body)
    (tmp_path / "2.json").write_text("{}")
    with pytest.raises(ValueError, match="inventory"):
        audit_wire(tmp_path, calls, events)


def test_home_timing_binds_original(tmp_path):
    from evals.creative_partner.home_replay import timing

    (tmp_path / "reloaded-world.json").write_text(
        json.dumps(dict(first=dict(ms=10), completion=dict(ms=40)))
    )
    record = dict(
        turn="t", thread="c", reloadMismatch=False, first_prose_ms=10, visible_ms=40
    )

    def check(**changes):
        (tmp_path / "verified-display.json").write_text(
            json.dumps(dict(record, **changes))
        )
        return timing(tmp_path, dict(turn_id="t", hard=[]), "c")

    assert check() == (10, 40)
    for wrong in [dict(thread="d"), dict(visible_ms=42), dict(reloadMismatch=True)]:
        with pytest.raises(ValueError, match="verified-display"):
            check(**wrong)
