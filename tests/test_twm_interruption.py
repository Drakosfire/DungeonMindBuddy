"""No model, runtime or network. Exercise both workers with synthetic retained rows."""

import json
import socket
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid5, NAMESPACE_URL

import httpx
import pytest

from evals.buddy_benchmark.artifacts import immutable_save as save
from evals.think_with_me import (
    admission,
    paired,
    turns,
    c3_capture,
    interrupted,
    scorecard,
)
from evals.think_with_me.reload_evidence import load, delivery_report
from tests.test_twm_reload import fixture
from tests.test_think_with_me_score import fixture as observations, adopt


class Lab:
    def __init__(self, arm, thread, seed):
        self.arm, self.seed = arm, seed
        self.record = {"world": "world"}
        self.history = dict(world_id="world", active_conversation_id=thread, turns=[])
        self.journal = self
        self.drafts = []
        self.rows = []
        self.counts = load(seed, "db-effects")["before"]

    @contextmanager
    def capture(self, dest):
        before = self.counts
        yield
        diff = (
            {}
            if dest.name == "final-reload"
            else load(self.seed, "db-effects")["changes"]
        )
        self.counts = {k: v + diff.get(k, 0) for k, v in before.items()}
        save(dest, "db-effects", dict(before=before, after=self.counts, changes=diff))

    def get(self, route, **kwargs):
        result = self.history
        if route.endswith("active/messages"):
            result = dict(
                self.history,
                schema="dmb_active_conversation_messages_v5",
                conversation_id=self.history["active_conversation_id"],
                messages=[
                    dict(t, status=t["lifecycle_status"]) for t in self.history["turns"]
                ],
            )
        if route.endswith("context-trace"):
            result = self.trace
        if route.endswith("turn-outcome"):
            saved = self.history["turns"][-1].copy()
            saved["status"] = saved.pop("lifecycle_status")
            result = dict(status="found", saved_turn=saved)
        return httpx.Response(
            200, json=result, request=httpx.Request("GET", "http://test")
        )

    def command(self, cmd):
        clean = dict(complete=True, events=[])
        if "drain" in cmd:
            return dict(effects=clean)
        if "reload" in cmd:
            return dict(priorEffects=clean, turns=self.rows)
        if "snapshot" in cmd:
            return dict(displays=[{} for _ in cmd["snapshot"]])
        if "verify" in cmd:
            return dict(measurement=dict(reloadMismatch=False))
        d, msg, _ = self.pending
        self.pending = None
        k = d.name
        assert cmd["message"] == msg
        n = cmd["sequence"]
        client = "client-" + k
        thread = self.history["active_conversation_id"]
        fail = k in {"A06", "B06", "A2"}
        state = "interrupted" if fail else "completed"
        request = load(self.seed, "request")
        request.update(
            message=msg,
            turn_id=client,
            client_thread_id=client,
            conversation_baseline={},
        )
        save(d, "request", request)
        save(d, "turn-inventory", dict(client_turn_id=client, source_starts=[]))
        answer = load(self.seed, "answer-http")["body"]
        answer.update(turn_id=client, client_thread_id=client)
        answer["conversation"]["conversation_id"] = thread
        answer["answer"]["trace"]["turn_id"] = client
        if fail:
            answer = dict(detail=dict(code="plan_jev_delivery_failure"))
        status = 503 if fail else 200
        save(
            d,
            "plan-wire-response",
            dict(
                status=status,
                complete=True,
                content_type="application/json",
                raw_body_hex=json.dumps(answer).encode().hex(),
            ),
        )
        key = str(uuid5(NAMESPACE_URL, f"dmb-agent-turn:world:{client}"))
        text = None if fail else "Prose"
        self.history["turns"].append(
            dict(
                turn_id=k,
                sequence=n,
                user_text=msg,
                assistant_text=text,
                lifecycle_status=state,
                idempotency_key=key,
            )
        )
        self.trace = load(self.seed, "context-trace")["body"]
        attempt = self.trace["attempts"][0]
        for obj in (self.trace, attempt):
            obj.update(turn_id=k, conversation_id=thread)
        attempt["terminal_status"] = state
        self.rows.append(
            dict(id=k, message=msg, reply=text, sequence=str(n), state=state)
        )
        return dict(
            status=status,
            visible_ms=None if fail else 1,
            visibleTurn=None if fail else k,
            turns=self.rows,
            reopened=False,
            reopenedForReply=False,
            **({} if fail else {"display": {"sequence": n}}),
        )


def setup_lab(tmp_path, monkeypatch):
    fixture(tmp_path / "seed", "control", monkeypatch)
    seed = tmp_path / "seed" / "B01"
    monkeypatch.setenv(turns.APP_DSN, "unused")
    monkeypatch.setattr(
        turns, "row_inventory", lambda *a, **kw: load(seed, "app-before")
    )
    monkeypatch.setattr(turns, "retain_related_pages", lambda *args: None)
    monkeypatch.setattr(turns.workflow, "retain_citation_readbacks", lambda *args: None)
    for module in (turns, c3_capture):
        monkeypatch.setattr(module, "exchange", Lab.command)

    def rows(world, thread, client):
        case = client.split("-")[1]
        return [
            dict(
                world_id=world,
                conversation_id=thread,
                client_turn_id=client,
                turn_id=case,
                sequence=int(case[1:]) if case.startswith("A") else 1,
                attempt=1,
                status="interrupted" if case in {"A06", "B06", "A2"} else "completed",
                predecessor_id=None,
                successor_id=None,
            )
        ]

    monkeypatch.setattr(c3_capture, "attempt_rows", rows)
    return seed


def simulate(tmp_path, monkeypatch, both_world=False):
    seed = setup_lab(tmp_path, monkeypatch)
    schedule = admission.schedule()

    def worker(arm, ch, digit, other):
        root = tmp_path / arm
        seen = []

        def run(i):
            directory = root / f"group-{i:02}"
            group = schedule[i]
            thread = group[0][0] if i != 10 else "arc"
            lab = Lab(arm, thread, seed)
            lab.both_world = both_world
            save(directory, "thread", lab.history)
            turns.record_group((lab, lab, "/history", lab), group, directory)
            seen.extend(k for k, _ in group)

        with ch:
            paired.run_pair(
                ch,
                dict(arm=arm, first="control", peer_plan=other * 64),
                dict(plan=digit * 64, catalog="cat", gate="gate"),
                root,
                run,
            )
        assert seen == [k for group in schedule for k, _ in group]

    a, b = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    with ThreadPoolExecutor(2) as pool:
        jobs = [
            pool.submit(worker, "control", a, "1", "2"),
            pool.submit(worker, "candidate", b, "2", "1"),
        ]
        for job in jobs:
            job.result(timeout=30)


@pytest.mark.parametrize("both_world", [False, True])
def test_mixed_schedule(tmp_path, monkeypatch, both_world):
    simulate(tmp_path, monkeypatch, both_world)
    # Citation scoring is separate from the synthetic delivery exercise.
    monkeypatch.setattr(scorecard, "audit_saved_pages", lambda *_: None)
    for arm in paired.ARMS:
        if both_world:
            for group, case in [(5, "B06"), (10, "A06"), (10, "A07")]:
                path = tmp_path / arm / f"group-{group:02}" / case
                assert load(path, "reload-evidence")["arm"] == arm
                assert (path / ("reloaded-world.json" if case == "A07" else "interrupted-world-reloaded.json")).exists()
        caps = observations()
        for case, c in caps.items():
            c.update(answer="Prose", visible_ms=1)
            if case in {"A06", "B06"}:
                c.update(delivered=False, answer=None, visible_ms=None)
        reviews = adopt({k: v for k, v in caps.items() if v["delivered"]})
        result = delivery_report(tmp_path / arm, caps, reviews)
        assert not result["development_pass"]
        assert set(result["delivery_hard"]) == {"A06", "B06"}
        for k in ["A06", "B06"]:
            assert result["original"]["turns"][k]["status"] == "fail"
        assert result["original"]["turns"]["A07"]["status"] == "pass"
        assert result["original"]["turns"]["B07"]["status"] == "pass"


def test_reject_incomplete_and_foreign_failure_evidence(tmp_path, monkeypatch):
    simulate(tmp_path, monkeypatch)
    d = tmp_path / "control" / "group-05" / "B06"
    turn = load(d, "history-after")["turns"][0]
    for name, mutate in [
        ("plan-wire-response", lambda x: x.update(complete=False)),
        ("answer-http", lambda x: x["body"]["detail"].update(code="other")),
        ("attempt-rows", lambda x: x.append(x[0])),
        ("attempt-rows", lambda x: x[0].update(successor_id="retry")),
        ("attempt-rows", lambda x: x[0].update(client_turn_id="foreign")),
        ("history-after", lambda x: x["turns"][0].update(assistant_text="reply")),
        ("history-before", lambda x: x.update(active_conversation_id="other")),
        ("context-trace", lambda x: x.update(raw_body_sha256="wrong")),
        ("turn-inventory", lambda x: x.update(client_turn_id="other")),
        ("browser", lambda x: x.update(visible_ms=1)),
    ]:
        path = d / (name + ".json")
        old = path.read_bytes()
        obj = json.loads(old)
        mutate(obj)
        path.write_text(json.dumps(obj))
        with pytest.raises(ValueError):
            interrupted.verify(d, turn)
        path.write_bytes(old)
    trace = load(d, "context-trace")["body"]
    trace["attempts"][0]["observations"].pop()
    with pytest.raises(ValueError):
        c3_capture.calls(trace, "world", "B06", "B06", interrupted=True)
    for arm in paired.ARMS:
        final = load(tmp_path / arm / "group-05", "final-browser")
        final["turns"][0]["reply"] = "invented"
        with pytest.raises(ValueError):
            interrupted.projection(final, turn, arm)
    with pytest.raises(ValueError):
        interrupted.projection({"turns": []}, turn, "control")


def test_stream_must_end_in_one_correlated_error(tmp_path, monkeypatch):
    simulate(tmp_path, monkeypatch)
    d = tmp_path / "control" / "group-05" / "B06"
    turn = load(d, "history-after")["turns"][0]
    wire = load(d, "plan-wire-response")
    wire["content_type"] = "text/event-stream; charset=utf-8"
    body = load(d, "answer-http")["body"]
    event = dict(
        schema="dmb_build_turn_stream_v1",
        client_turn_id="client-B06",
        kind="error",
        status=503,
        detail=body["detail"],
    )

    def check(*events):
        raw = "".join("data: " + json.dumps(e) + "\n\n" for e in events)
        wire["raw_body_hex"] = raw.encode().hex()
        (d / "plan-wire-response.json").write_text(json.dumps(wire))
        interrupted.verify(d, turn)

    check(event)
    with pytest.raises(ValueError, match="terminal 503"):
        check(dict(event, kind="result", response=body))
    with pytest.raises(ValueError, match="Ambiguous"):
        check(event, event)
    with pytest.raises(ValueError, match="another request"):
        check(dict(event, client_turn_id="other"))


def test_review_limit_survives_interrupted_reload(tmp_path, monkeypatch):
    from hashlib import sha256
    from tests.test_twm_c3 import review_series
    from evals.think_with_me.reload_evidence import finish_group

    simulate(tmp_path, monkeypatch, both_world=True)
    root = tmp_path / "control" / "group-05"
    d = root / "B06"
    trace = load(d, "context-trace")
    trace["body"]["attempts"][0]["observations"].extend(
        review_series(100) + review_series(120)[:1]
    )
    raw = json.dumps(trace["body"]).encode()
    trace.update(raw_body_hex=raw.hex(), raw_body_sha256=sha256(raw).hexdigest())
    (d / "context-trace.json").write_text(json.dumps(trace))
    turn = load(d, "history-after")["turns"][0]
    calls = interrupted.verify(d, turn, max_reviews=2)
    (d / "provider-calls.json").write_text(json.dumps(calls))
    (root / "delivery.json").unlink()
    args = root, admission.schedule()[5], "control"
    with pytest.raises(ValueError, match="budget"):
        finish_group(*args, world_host=True)
    finish_group(*args, world_host=True, max_reviews=2)
    assert load(root, "delivery")[0]["hard"] == ["delivery_failure"]


def test_creative_partner_preserves_interrupted_prefix(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from evals.creative_partner import home

    seed = setup_lab(tmp_path, monkeypatch)
    lab = Lab("candidate", "story", seed)
    group = home.schedule()[-2]
    lab.journey = SimpleNamespace(
        steps={row["id"]: row for row in home.steps(group)},
        arrive=lambda *args: None,
    )
    directory = tmp_path / "story"
    save(directory, "thread", lab.history)
    assert home.record((lab, lab, "/history", lab), directory, group) == group[:2]
    delivery = load(directory, "delivery")
    assert [row["hard"] for row in delivery] == [[], ["delivery_failure"]]
    assert not (directory / "A3").exists()
    path = directory / "A2"
    turn = load(path, "reload-evidence")["saved"]
    assert interrupted.verify(path, turn, creative_partner=True)
    with pytest.raises(KeyError):
        interrupted.verify(path, turn)
    request = load(path, "request")
    request["message"] += " altered"
    (path / "request.json").write_text(json.dumps(request))
    with pytest.raises(ValueError):
        interrupted.verify(path, turn, creative_partner=True)


@pytest.mark.parametrize("page,surface", [
    ("Home", "workspace"), ("Adventure Prep", "plan"),
    ("Adventure Run", "play"), ("Build", "build"),
])
def test_supplemental_failure_matches_original_send(tmp_path, page, surface):
    d = tmp_path / "R02"
    d.mkdir()
    step = dict(id=d.name, message="Who arrived?", page=page)
    request = dict(surface=dict(surface_id=surface), message=step["message"], owner_scope=dict(world_id="world"),
                   turn_id="client", client_thread_id="client")
    turn = dict(turn_id="saved", user_text=step["message"],
                lifecycle_status="interrupted", assistant_text=None)
    save(d, "request", request)
    from evals.think_with_me.journey import PAGES
    save(tmp_path, "fixture", dict(steps=[step], record=dict(world="world", active="run-id",
         plan=dict(document_id="doc"), build=dict(document_id="doc"))))
    params = dict(world="world")
    if surface in ("plan", "build"):
        params.update(documentId="doc")
    if surface == "play":
        params.update(mode="run", run="run-id")
    location = dict(name=page, path=PAGES[page][0], params=params)
    save(d, "arrival", dict(location=location))
    save(d, "browser", dict(status=200, submission=request, location=location,
                            visible_ms=None, visibleTurn=None))
    save(d, "delivery-failure", dict(status=503, turn_id="saved"))

    def check(code):
        detail = dict(code=code)
        event = dict(schema="dmb_build_turn_stream_v1", client_turn_id="client",
                     kind="error", status=503, detail=detail)
        raw = ("data: " + json.dumps(event) + "\n\n").encode()
        wire = dict(raw_body_hex=raw.hex(), status=200, complete=True,
                    content_type="text/event-stream")
        (d / "plan-wire-response.json").write_text(json.dumps(wire))
        (d / "answer-http.json").write_text(json.dumps(dict(status=503, body=dict(detail=detail))))
        interrupted.terminal(d, turn, step=step)

    for other in {"workspace", "plan", "play", "build", "unknown"} - {surface}:
        with pytest.raises(ValueError, match="Unrecognized"):
            check(other + "_jev_delivery_failure")
    check(surface + "_jev_delivery_failure")
    if page == "Home":
        with pytest.raises(ValueError, match="Unrecognized"):
            interrupted.terminal(d, turn, step=dict(step, page="Graph"))
    with pytest.raises(ValueError):
        interrupted.terminal(d, dict(turn, assistant_text="answer"), step=step)
    with pytest.raises(ValueError):
        interrupted.terminal(d, turn, step=dict(step, message="Different"))
    with pytest.raises(ValueError):
        interrupted.terminal(d, turn, step=dict(step, id="R03"))
    with pytest.raises(ValueError):
        interrupted.terminal(d, turn, step=step, campaign=True)
    with pytest.raises(ValueError):
        interrupted.delivery_code(False, step=step, request=dict(request, client_thread_id="other"))
    with pytest.raises(ValueError):
        interrupted.delivery_code(False, step=step, request=dict(request, surface=dict(surface_id="other")))


def test_supplemental_verify_original_page(tmp_path, monkeypatch):
    simulate(tmp_path, monkeypatch)
    d = tmp_path / "candidate" / "group-05" / "B06"
    turn = load(d, "history-after")["turns"][0]
    req = dict(load(d, "request"), surface=dict(surface_id="plan"))
    (d / "request.json").write_text(json.dumps(req))
    step = dict(id=d.name, message=req["message"], page="Adventure Prep")
    save(d.parent, "fixture", dict(steps=[step], record=dict(world="world", plan=dict(document_id="doc"))))
    location = dict(name=step["page"], path="/adventure", params=dict(world="world", documentId="doc"))
    save(d, "arrival", dict(location=location))
    browser = dict(load(d, "browser"), location=location, submission=req)
    path = d / "browser.json"
    path.write_text(json.dumps(browser))
    assert interrupted.verify(d, turn, step=step)
    with pytest.raises(ValueError, match="Ambiguous"):
        interrupted.verify(d, turn, step=step, creative_partner=True)
    for change in (dict(submission=dict(req, message="other")), dict(location=dict(name="Home"))):
        path.write_text(json.dumps(dict(browser, **change)))
        with pytest.raises(ValueError, match="Unrecognized"):
            interrupted.verify(d, turn, step=step)
    for wrong in (dict(location, path="/graph"), dict(location, params=dict(world="world", documentId="doc", mode="run")),
                  dict(location, params=dict(world="world", documentId="other")),
                  dict(location, params=dict(world="world"))):
        path.write_text(json.dumps(dict(browser, location=wrong)))
        (d / "arrival.json").write_text(json.dumps(dict(location=wrong)))
        with pytest.raises(ValueError, match="location"):
            interrupted.verify(d, turn, step=step)
    # The last location lacks documentId. A return via navigation permits that.
    fixture = load(d.parent, "fixture")
    fixture["steps"] = [dict(step, id="first"), dict(step, id="away", page="Home"), step]
    (d.parent / "fixture.json").write_text(json.dumps(fixture))
    assert interrupted.verify(d, turn, step=step)


def test_play_interruption_closes_with_next_send(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from evals.think_with_me.reload_evidence import delivery_rows

    seed = setup_lab(tmp_path, monkeypatch)
    lab = Lab("candidate", "play-thread", seed)
    directory = tmp_path / "play"
    steps = [dict(id=f"A{n}", message=f"Question {n}", page="Adventure Run") for n in (1, 2, 3)]
    group = [(s["id"], s["message"]) for s in steps]
    location = dict(name="Adventure Run", path="/adventure",
                    params=dict(world="world", mode="run", run="active"))
    lab.record.update(active="active")
    lab.journey = SimpleNamespace(
        steps={s["id"]: s for s in steps},
        arrive=lambda process, dest, *args: save(dest, "arrival", dict(location=location)),
    )
    save(directory, "thread", lab.history)
    save(directory, "fixture", dict(record=lab.record, steps=steps))

    def send(self, cmd):
        result = Lab.command(self, cmd)
        if "message" not in cmd:
            return result
        path = directory / self.rows[-1]["id"]
        request = dict(load(path, "request"), surface=dict(surface_id="play"))
        (path / "request.json").write_text(json.dumps(request))
        result.update(submission=request, location=location)
        if result["status"] == 503:
            wire = load(path, "plan-wire-response")
            body = dict(detail=dict(code="play_jev_delivery_failure"))
            wire.update(raw_body_hex=json.dumps(body).encode().hex())
            (path / "plan-wire-response.json").write_text(json.dumps(wire))
        return result

    monkeypatch.setattr(turns, "exchange", send)
    args = directory, group, "candidate"
    mounted = lab.journey.steps
    lab.journey.steps = dict(reversed(list(mounted.items())))
    with pytest.raises(ValueError, match="mount"):
        turns.record_group((lab, lab, "/history", lab), group, directory, supplemental_steps=steps)
    assert lab.rows == []
    lab.journey.steps = mounted
    turns.record_group((lab, lab, "/history", lab), group, directory, supplemental_steps=steps)
    rows = delivery_rows(*args, world_host=True, supplemental_steps=steps)
    assert rows == load(directory, "delivery")
    assert [r["hard"] for r in rows] == [[], ["delivery_failure"], []]
    assert [r["message"] for r in lab.rows] == [s["message"] for s in steps]
    assert load(directory / "A3", "history-before")["turns"][-1]["assistant_text"] is None
    with pytest.raises(ValueError, match="schedule"):
        delivery_rows(*args, world_host=True, supplemental_steps=steps[::-1])
    with pytest.raises(ValueError):
        delivery_rows(*args, world_host=True)
    final = load(directory, "final-browser")
    for bad in (None, dict(complete=True, events=[{"kind": "document"}])):
        changed = dict(final, priorEffects=bad)
        (directory / "final-browser.json").write_text(json.dumps(changed))
        with pytest.raises(ValueError, match="pre-reload effects"):
            delivery_rows(*args, world_host=True, supplemental_steps=steps)
    final["turns"][1]["reply"] = "Invented answer"
    (directory / "final-browser.json").write_text(json.dumps(final))
    with pytest.raises(ValueError, match="interruption display"):
        delivery_rows(*args, world_host=True, supplemental_steps=steps)


@pytest.mark.parametrize("fault", ["none", "wrong_code", "wrong_surface", "missing_marker"])
def test_recap_workspace_closes_then_stops(tmp_path, monkeypatch, fault):
    from types import SimpleNamespace
    from evals.think_with_me import supplemental_run as run

    lab = Lab("candidate", "workspace-thread", setup_lab(tmp_path, monkeypatch))
    directory = tmp_path / "workspace"
    step = dict(id="B06", message="Question 2", page="Statblock")
    group = [("B06", step["message"])]
    location = dict(name="Statblock", path="/statblock", params=dict(world="world"))
    lab.journey = SimpleNamespace(
        steps={"B06": step}, recap_readback=True,
        arrive=lambda process, dest, *args: save(dest, "arrival", dict(location=location)),
    )
    save(directory, "thread", lab.history)
    save(directory, "fixture", dict(record=lab.record, steps=[step]))
    path = directory / "B06"

    def send(self, cmd):
        result = Lab.command(self, cmd)
        if "message" not in cmd:
            return result
        request = dict(load(path, "request"), surface=dict(surface_id="workspace"))
        if fault == "wrong_surface":
            request["surface"]["surface_id"] = "plan"
        (path / "request.json").write_text(json.dumps(request))
        result.update(submission=request, location=location)
        if fault != "wrong_code":
            wire = load(path, "plan-wire-response")
            body = dict(detail=dict(code="workspace_jev_delivery_failure"))
            wire.update(raw_body_hex=json.dumps(body).encode().hex())
            (path / "plan-wire-response.json").write_text(json.dumps(wire))
        return result

    monkeypatch.setattr(turns, "exchange", send)
    ledger = []
    monkeypatch.setattr(run, "ledger", lambda folder, record, cases: ledger.extend(cases))
    if fault == "missing_marker":
        original = turns.immutable_save
        monkeypatch.setattr(turns, "immutable_save", lambda folder, key, value:
                            None if key == "delivery-failure" else original(folder, key, value))
    expected = {"none": "Interrupted recap delivery", "wrong_code": "Incomplete turn",
                "wrong_surface": "Unbound supplemental interruption", "missing_marker": "delivery-failure"}
    with pytest.raises((ValueError, FileNotFoundError), match=expected[fault]):
        run.observe_group((lab, lab, "/history", lab), group, directory, lab.record, [step], recap=True)
    assert len(lab.rows) == 1
    if fault == "none":
        assert ledger == group
        assert load(directory, "delivery")[0]["hard"] == ["delivery_failure"]
        assert load(directory, "final-history")["turns"][-1]["assistant_text"] is None
    else:
        assert not (directory / "delivery.json").exists()
