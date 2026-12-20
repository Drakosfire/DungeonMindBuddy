"""No network or providers. Check capture boundaries with a synthetic browser."""

import asyncio
from contextlib import nullcontext
import json
from types import SimpleNamespace
from uuid import uuid5, NAMESPACE_URL

import pytest

from evals.think_with_me import mount, turns, admission


@pytest.mark.parametrize(
    "field", ["dirty", "target", "selection", "thread", "policy", None]
)
def test_one_shot_placement(tmp_path, monkeypatch, field):
    observed = []
    status = []

    async def application(scope, receive, send):
        observed.append(await receive())
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"{}"})

    async def send(frame):
        if "status" in frame:
            status.append(frame["status"])

    body = dict(
        turn_id="client",
        playable_target=dict(id="bad" if field == "target" else "scene:crossing"),
        conversation_baseline=dict(
            expected_active_conversation_id="other" if field == "thread" else "thread"
        ),
        plan_context_policy=dict(
            policy="bad" if field == "policy" else "auto_plan_world"
        ),
    )

    async def receive():
        return {"type": "http.request", "body": json.dumps(body).encode()}

    monkeypatch.setattr(
        mount,
        "validate_plan_browser_placement",
        lambda *a, **kw: SimpleNamespace(
            plan_authoring_capture=SimpleNamespace(
                draft_sha256="different" if field == "dirty" else "hash",
                selected_text="abc" if field == "selection" else "",
            ),
            client_work_state="saved_clean",
            authored_references=None,
            selected_knowledge=None,
            graph_selection=None,
            plan_requested_operation=None,
            retry_of=None,
        ),
    )
    monkeypatch.setattr(mount, "capture_turn_inventory", lambda *a, **kw: nullcontext())
    monkeypatch.setattr(mount, "plan_source_readers", lambda: ())
    mounted = mount.Mounted(
        application,
        tmp_path,
        dict(world="test", work=dict(expected_content_sha256="hash")),
    )
    mounted.pending = (
        tmp_path,
        "prompt",
        dict(active_conversation_id="thread", pointer_revision=1),
    )

    def send_one():
        asyncio.run(
            mounted(
                dict(type="http", method="POST", path="/api/live/agent/turn"),
                receive,
                send,
            )
        )

    if field:
        with pytest.raises(ValueError):
            send_one()
    else:
        send_one()
    send_one()
    assert len(observed) == int(field is None)
    assert status[-1] == 409


@pytest.mark.parametrize(
    "disconnect, interruption",
    [
        (True, None),
        (False, None),
        (False, "plan_jev_delivery_failure"),
        (False, "unknown"),
        (False, "drift"),
        (False, "review"),
        (False, "review_timeout"),
        (False, "wrong_visible"),
        (False, "recover"),
        (False, "twice"),
        (False, "reload_error"),
        (False, "uncertain"),
    ],
)
def test_reload_and_history(tmp_path, monkeypatch, disconnect, interruption):
    blocked = (
        interruption
        if interruption in {"recover", "twice", "uncertain", "reload_error"}
        else None
    )
    if blocked:
        interruption = None
    review = interruption if interruption in {"review", "review_timeout"} else None
    if review:
        interruption = None
    wrong_visible = interruption == "wrong_visible"
    if wrong_visible:
        interruption = None
    drift = interruption == "drift"
    if drift:
        interruption = "plan_jev_delivery_failure"
    mount = SimpleNamespace(
        record=dict(world="test"),
        journal=SimpleNamespace(capture=lambda dest: nullcontext()),
    )
    history = dict(active_conversation_id="thread", turns=[], pointer_revision=1)
    (tmp_path / "thread.json").write_text(json.dumps(history))
    reloads = []
    reopened = []
    related = []

    def capture_related(client, dest, route, record, turn):
        assert record is mount.record and route == "route"
        assert turn["turn_id"] == dest.name
        related.append(turn["turn_id"])

    monkeypatch.setattr(turns, "retain_related_pages", capture_related)
    monkeypatch.setattr(
        turns.workflow,
        "retain_citation_readbacks",
        lambda client, dest, route, world, turn_id, answer: reopened.append(turn_id),
    )

    def exchange(process, command):
        if "review" in command:
            assert command["review"] == dict(world="test", action="a02-action")
            assert not (tmp_path / "A02/app-after.json").exists()
            if review == "review_timeout":
                raise TimeoutError("review missing")
            return {"review": {"action": "a02-action", "command": "open-id"}}
        if command.get("drain"):
            return {"effects": {"complete": True, "events": []}}
        if "reload" in command:
            reloads.append(command["reload"])
            if blocked == "reload_error":
                raise RuntimeError("reload failed")
            return {}
        dest, question, _ = mount.pending
        assert command == dict(message=question, sequence=len(history["turns"]) + 1)
        key = dest.name
        if key == "A04" and blocked and (not reloads or blocked == "twice"):
            if blocked == "uncertain":
                mount.pending = None
            return {"blockedBeforeActivation": True, "sendState": {"waiting": list(reloads)}}
        failed = key == "A05" and interruption
        if failed and drift:
            history["turns"][0]["assistant_text"] = "different"
        request = dict(turn_id=key, message=question)
        (dest / "request.json").write_text(json.dumps(request))
        (dest / "plan-wire-response.json").write_text(
            json.dumps(
                dict(
                    status=503 if failed else 200,
                    complete=True,
                    content_type="application/json",
                    raw_body_hex=json.dumps({"detail": {"code": interruption}})
                    .encode()
                    .hex()
                    if failed
                    else "7b7d",
                )
            )
        )
        history["turns"].append(
            dict(
                turn_id=key,
                idempotency_key=str(uuid5(NAMESPACE_URL, f"dmb-agent-turn:test:{key}")),
                sequence=len(history["turns"]) + 1,
                lifecycle_status="interrupted" if failed else "completed",
                user_text=question,
                assistant_text=None if failed else "done",
            )
        )
        if review and key == "A02":
            history["turns"][-1]["plan_proposal"] = dict(origin=dict(action_id="a02-action"))
        if review and key == "A03":
            assert (tmp_path / "A02/review-open.json").exists()
            assert (tmp_path / "A02/app-after.json").exists()
        if disconnect:
            raise RuntimeError("lost browser")
        return (
            {}
            if failed
            else dict(visible_ms=42, visibleTurn="wrong" if wrong_visible else key)
        )

    monkeypatch.setenv(turns.APP_DSN, "synthetic")
    monkeypatch.setattr(turns, "exchange", exchange)
    monkeypatch.setattr(turns, "row_inventory", lambda *a, **kw: {})
    monkeypatch.setattr(turns.workflow, "response_envelope", lambda value: {})

    def get(url, params=None):
        snapshot = json.loads(json.dumps(history))
        if params != {"include_turn_correlation": "true"}:
            for row in snapshot["turns"]:
                row.pop("idempotency_key")
        return SimpleNamespace(
            raise_for_status=lambda: SimpleNamespace(json=lambda: snapshot)
        )

    client = SimpleNamespace(get=get)
    monkeypatch.setattr(
        turns, "sleep", lambda seconds: pytest.fail("correlation missing")
    )
    args = ((mount, client, "route", None), admission.schedule()[-1], tmp_path)
    if review == "review_timeout":
        with pytest.raises(TimeoutError, match="review missing"):
            turns.record_group(*args)
        assert (tmp_path / "A02/browser-failure.json").exists()
        assert (tmp_path / "A02/app-after.json").exists()
        assert not (tmp_path / "A03/request.json").exists()
        assert len(history["turns"]) == 2
        return
    if disconnect:
        with pytest.raises(RuntimeError, match="lost browser"):
            turns.record_group(*args)
        assert reopened == ["A01"]
        assert len(history["turns"]) == 1
        for name in (
            "browser-failure",
            "context-trace",
            "answer-http",
            "history-after",
        ):
            assert (tmp_path / "A01" / (name + ".json")).exists()
        return
    if drift:
        with pytest.raises(ValueError, match="Unexpected history extension"):
            turns.record_group(*args)
        assert not (tmp_path / "A05/delivery-failure.json").exists()
        return
    if wrong_visible:
        with pytest.raises(ValueError, match="Unmatched visible reply"):
            turns.record_group(*args)
        assert len(history["turns"]) == 1
        return
    if blocked == "reload_error":
        with pytest.raises(RuntimeError, match="reload failed"):
            turns.record_group(*args)
        assert (tmp_path / "A04/assisted-reload.json").exists()
        assert not (tmp_path / "A04/request.json").exists()
        assert len(history["turns"]) == 3
        return
    if blocked in {"twice", "uncertain"}:
        with pytest.raises(ValueError, match="unavailable|uncertain"):
            turns.record_group(*args)
        assert len(history["turns"]) == 3
        assert reloads == (["A03"] if blocked == "twice" else [])
        first = tmp_path / "A04/blocked.json"
        second = tmp_path / "A04/blocked-after-reload.json"
        assert json.loads(first.read_text())["sendState"]["waiting"] == []
        if blocked == "twice":
            assert json.loads(second.read_text())["sendState"]["waiting"] == ["A03"]
        else:
            assert not second.exists()
        return
    if interruption == "unknown":
        with pytest.raises(ValueError, match="Incomplete turn"):
            turns.record_group(*args)
        assert len(history["turns"]) == 5
        return
    turns.record_group(*args)
    if interruption:
        assert (tmp_path / "A05/delivery-failure.json").exists()
    assert reloads == (["A03", "A06"] if blocked else ["A06"])
    for i in range(1, 11):
        assert json.loads((tmp_path / f"A{i:02}" / "browser.json").read_bytes())[
            "assisted"
        ] == bool(blocked and i >= 4)
    assert related == reopened
    assert reopened == [
        key
        for key, _ in admission.schedule()[-1]
        if not (interruption and key == "A05")
    ]
    assert len(list(tmp_path.glob("A*/context-trace.json"))) == 10
    assert (
        len(json.loads((tmp_path / "A07/history-before.json").read_bytes())["turns"])
        == 6
    )


def test_missing_scheduler_prevents_client_construction(monkeypatch, tmp_path):
    from apps.live_control_server.services import pi_world_loop
    from evals.think_with_me.worker import clients

    monkeypatch.setenv("OPENAI_API_KEY", "no-send")
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "no-send")
    from queue import LifoQueue

    monkeypatch.setattr(pi_world_loop, "_IDLE", LifoQueue())
    monkeypatch.setattr(pi_world_loop, "_BUNDLE", tmp_path / "missing")
    with pytest.raises(pi_world_loop.PiUnavailable, match="not installed"):
        asyncio.run(clients())


@pytest.mark.parametrize("timeout", [False, True])
@pytest.mark.parametrize("first", [None, "checking", "accepted", "running"])
def test_polling_history_never_dispatches(monkeypatch, tmp_path, timeout, first):
    (tmp_path / "request.json").write_text(
        json.dumps(dict(message="question", turn_id="client"))
    )
    times = iter([0, 1, 61 if timeout else 2])
    calls = []

    def get(route, params):
        calls.append(route)
        return SimpleNamespace(
            raise_for_status=lambda: SimpleNamespace(json=lambda: dict(turns=[]))
        )

    monkeypatch.setattr(turns, "monotonic", lambda: next(times))
    monkeypatch.setattr(turns, "sleep", lambda _: None)
    monkeypatch.setattr(
        turns.workflow,
        "_request_turns",
        lambda *a, **kw: (
            [dict(lifecycle_status="completed")]
            if len(calls) == 2 and not timeout
            else ([dict(lifecycle_status=first)] if first else [])
        ),
    )
    turns.settled_history(SimpleNamespace(get=get), "history", tmp_path, "test")
    assert calls == ["history", "history"]


def test_dock_recovers_only_through_launcher():
    import subprocess
    import shutil

    if not shutil.which("node"):
        pytest.skip("Browser driver requires Node")
    subprocess.run(
        [
            "node",
            "-e",
            r"""
const {ensureComposer,readyToSend} = require("./evals/think_with_me/page.cjs");
const assert = require("node:assert/strict");
(async () => {
  let visible=true, clicks=0, draft="";
  let loaded=false;
  const ready = {waitFor:async()=>{await new Promise(resolve=>setImmediate(resolve));loaded=true;}};
  const composer = {isVisible:()=>visible, inputValue:()=>draft,
    waitFor:()=>{ if (!visible) throw Error("hidden"); }};
  const launcher = {click:()=>{ clicks++; visible=true; }};
  assert.equal(await ensureComposer(composer,launcher,ready),false);
  assert.equal(clicks,0);
  visible=false; loaded=false;
  assert.equal(await ensureComposer(composer,launcher,ready),true);
  assert.equal(loaded,true);
  assert.equal(clicks,1);
  draft="do not overwrite";
  await assert.rejects(ensureComposer(composer,launcher,ready),/Nonempty/);
  let enabled=false;
  const send={waitFor:async()=>{await new Promise(resolve=>setImmediate(resolve));enabled=true;},isEnabled:()=>enabled};
  await readyToSend(composer,send,draft);
  await assert.rejects(readyToSend(composer,send,"changed"),/draft changed/);
  await assert.rejects(readyToSend(composer,{...send,isEnabled:()=>false},draft),/unavailable/);
  visible=false;
  await assert.rejects(ensureComposer(composer,{click:()=>{}},ready),/hidden/);
})().catch(e => {console.error(e); process.exitCode=1});
""",
        ],
        check=True,
    )


def test_effect_counters_across_rollback(tmp_path, monkeypatch):
    """Use only a newly owned clone of a loopback App template."""
    import os
    import psycopg
    from evals.buddy_benchmark.disposable_database import disposable_benchmark_database
    from evals.think_with_me.journal import install
    from evals.think_with_me.fixture import _database
    from urllib.parse import urlsplit

    admin = os.environ.get("TWM_TEST_ADMIN")
    if not admin:
        pytest.skip("Requires isolated App template")
    if not urlsplit(admin).query:
        admin += "?application_name=twm"
    with disposable_benchmark_database(
        admin, json.loads(os.environ["TWM_TEST_TEMPLATE"])
    ) as clone:
        dsn = urlsplit(admin)._replace(path="/" + clone["database"]).geturl()
        monkeypatch.setenv(turns.APP_DSN, dsn)
        _database(clone)
        with psycopg.connect(dsn) as conn:
            conn.execute("CREATE TABLE public.effect_probe (id int primary key)")
        with psycopg.connect(dsn) as conn:
            conn.execute("ALTER TABLE combat.scene_roster_receipt RENAME TO missing_receipt")
        with pytest.raises(ValueError, match="Missing combat effect coverage.*scene_roster_receipt"):
            install(clone)
        with psycopg.connect(dsn) as conn:
            conn.execute("ALTER TABLE combat.missing_receipt RENAME TO scene_roster_receipt")
        journal = install(clone)
        encounter = uuid5(NAMESPACE_URL, str(tmp_path))
        with (
            pytest.raises(ValueError, match="Unauthorized combat attempt.*encounter/insert"),
            journal.capture(tmp_path / "combat"),
            psycopg.connect(dsn) as conn,
        ):
            with conn.transaction(force_rollback=True):
                conn.execute("""
                    INSERT INTO combat.encounter
                      (encounter_id, world_id, revision, ruleset_snapshot, ruleset_digest,
                       draft, created_at, updated_at)
                    VALUES (%s, 'bench', 1, '{"schema":"dmb_combat_ruleset_v1"}',
                            repeat('0',64), '{"schema":"dmb_combat_encounter_draft_v1"}', now(), now())
                """, (encounter,))
                conn.execute("UPDATE combat.encounter SET revision=2 WHERE encounter_id=%s", (encounter,))
            assert not conn.execute(
                "SELECT 1 FROM combat.encounter WHERE encounter_id=%s", (encounter,)
            ).fetchall()
        assert json.loads((tmp_path / "combat/db-effects.json").read_bytes())["changes"] == {
            "combat.encounter/insert": 1, "combat.encounter/update": 1,
        }
        with (
            pytest.raises(ValueError, match="Unauthorized combat attempt.*scene_roster_receipt/insert"),
            journal.capture(tmp_path / "receipt"),
            psycopg.connect(dsn) as conn,
        ):
            with pytest.raises(psycopg.errors.NotNullViolation), conn.transaction():
                conn.execute("INSERT INTO combat.scene_roster_receipt DEFAULT VALUES")
        assert json.loads((tmp_path / "receipt/db-effects.json").read_bytes())["changes"] == {
            "combat.scene_roster_receipt/insert": 1,
        }
        with (
            pytest.raises(psycopg.errors.NotNullViolation),
            journal.capture(tmp_path / "receipt-error"),
            psycopg.connect(dsn) as conn,
        ):
            conn.execute("INSERT INTO combat.scene_roster_receipt DEFAULT VALUES")
        assert json.loads((tmp_path / "receipt-error/db-effects.json").read_bytes())["changes"] == {
            "combat.scene_roster_receipt/insert": 1,
        }
        with journal.capture(tmp_path / "read"), psycopg.connect(dsn) as conn:
            conn.execute("SELECT * FROM public.effect_probe")
        assert (
            json.loads((tmp_path / "read/db-effects.json").read_bytes())["changes"]
            == {}
        )
        with journal.capture(tmp_path / "rollback"), psycopg.connect(dsn) as conn:
            with conn.transaction(force_rollback=True):
                conn.execute("INSERT INTO public.effect_probe VALUES (1),(2)")
                conn.execute("UPDATE public.effect_probe SET id=3 WHERE id=2")
                conn.execute("DELETE FROM public.effect_probe WHERE id=1")
                conn.execute("TRUNCATE public.effect_probe")
            assert conn.execute(
                "SELECT count(*) FROM public.effect_probe"
            ).fetchone() == (0,)
        assert json.loads((tmp_path / "rollback/db-effects.json").read_bytes())[
            "changes"
        ] == {
            "public.effect_probe/insert": 2,
            "public.effect_probe/update": 1,
            "public.effect_probe/delete": 1,
            "public.effect_probe/truncate": 1,
        }
        with journal.capture(tmp_path / "savepoint"), psycopg.connect(dsn) as conn:
            with conn.transaction():
                with conn.transaction(force_rollback=True):
                    conn.execute("INSERT INTO public.effect_probe VALUES (3)")
                assert conn.execute(
                    "SELECT count(*) FROM public.effect_probe"
                ).fetchone() == (0,)
        with (
            pytest.raises(RuntimeError, match="simulated disconnect"),
            journal.capture(tmp_path / "exception"),
            psycopg.connect(dsn) as conn,
        ):
            conn.execute("INSERT INTO public.effect_probe VALUES (4)")
            raise RuntimeError("simulated disconnect")
        for case in ("savepoint", "exception"):
            assert json.loads((tmp_path / case / "db-effects.json").read_bytes())[
                "changes"
            ] == {"public.effect_probe/insert": 1}
        with journal.capture(tmp_path / "failure"), psycopg.connect(dsn) as conn:
            with pytest.raises(psycopg.errors.NotNullViolation), conn.transaction():
                conn.execute("INSERT INTO plan_action.action DEFAULT VALUES")
        assert (
            json.loads((tmp_path / "failure/db-effects.json").read_bytes())["changes"][
                "plan_action.action/insert"
            ]
            == 1
        )
        with psycopg.connect(dsn) as conn:
            conn.execute("INSERT INTO public.effect_probe VALUES (1)")
        with (
            pytest.raises(ValueError, match="Unattributed"),
            journal.capture(tmp_path / "gap"),
        ):
            pytest.fail("An unobserved write should stop the run")
        with psycopg.connect(dsn) as conn:
            conn.execute("ALTER TABLE public.effect_probe DISABLE TRIGGER twm_row")
        with pytest.raises(ValueError, match="Missing effect guard"):
            journal.read()


@pytest.mark.parametrize("first", ["control", "candidate"])
@pytest.mark.parametrize("failure", [None, "mismatch", "interrupt", "disconnect"])
def test_counterbalanced_worker_blocks(tmp_path, first, failure):
    from concurrent.futures import ThreadPoolExecutor
    import socket
    from evals.think_with_me.paired import run_pair

    order = []
    plans = {"control": "a" * 64, "candidate": "b" * 64}

    def run(arm, peer, channel):
        with channel:

            def record(index):
                order.append((arm, index))
                if failure == "disconnect" and index == 0:
                    (b if channel is a else a).shutdown(socket.SHUT_RDWR)
                if failure == "interrupt" and index == 1:
                    raise RuntimeError("capture stopped")

            pins = dict(plan=plans[arm], catalog="c" * 64, gate="d" * 64)
            spec = dict(arm=arm, first=first, peer_plan=plans[peer])
            if failure == "mismatch" and arm == "control":
                spec["peer_plan"] = "e" * 64
            run_pair(channel, spec, pins, tmp_path / arm, record)

    a, b = socket.socketpair(type=socket.SOCK_SEQPACKET)
    with ThreadPoolExecutor(max_workers=2) as pool:
        tasks = [
            pool.submit(run, "control", "candidate", a),
            pool.submit(run, "candidate", "control", b),
        ]
        for task in tasks:
            if failure:
                with pytest.raises((ValueError, RuntimeError, ConnectionError)):
                    task.result(timeout=5)
            else:
                task.result(timeout=5)
    second = "candidate" if first == "control" else "control"
    if failure == "mismatch":
        assert order == []
    elif failure == "disconnect":
        assert order == [(first, 0)]
    elif failure:
        assert order == [(first, 0), (first, 1)]
        assert not list(tmp_path.glob("*/pair-*.json"))
    else:
        expected = []
        for i in range(0, 10, 2):
            for arm in (first, second) if i % 4 == 0 else (second, first):
                expected.extend([(arm, i), (arm, i + 1)])
        assert order == expected + [(second, 10), (first, 10)]
        assert len(list(tmp_path.glob("*/pair-*.json"))) == 12


def test_pair_rechecks_inputs_after_waiting(tmp_path, monkeypatch):
    from hashlib import sha256
    from evals.think_with_me.worker import Worker

    gate = SimpleNamespace(
        ROOT=tmp_path, digest=lambda p: sha256((tmp_path / p).read_bytes()).hexdigest()
    )
    worker = Worker(tmp_path / "plan.json", None, tmp_path, None)
    scheduler = tmp_path / "apps/pi-worker/dist/worker.mjs"
    scheduler.parent.mkdir(parents=True)
    for name in (
        "plan.json",
        "catalog.json",
        "gate.py",
        "node",
        "chromium",
        "evidence",
        scheduler,
    ):
        (tmp_path / name).write_text(str(name))
    monkeypatch.setattr(admission, "ROOT", tmp_path)
    monkeypatch.setattr(admission, "EVIDENCE", tmp_path / "evidence")
    monkeypatch.setenv("DMB_BENCHMARK_NODE", str(tmp_path / "node"))
    monkeypatch.setenv("DMB_BENCHMARK_CHROMIUM", str(tmp_path / "chromium"))
    monkeypatch.setattr(admission, "git", lambda *args: "base")
    monkeypatch.setattr(admission, "inspect", lambda gate: ("runtime", "inputs"))
    monkeypatch.setattr("shutil.which", lambda _: str(tmp_path / "node"))
    worker.spec = {"pins": worker.current_pins(gate)}
    verified = dict(
        actual="runtime",
        frozen="inputs",
        plan=dict(evidence_sha256=gate.digest(admission.EVIDENCE)),
    )
    worker.check_after_wait(gate, verified)
    for path in (
        worker.plan,
        scheduler,
        admission.EVIDENCE,
        tmp_path / "node",
        tmp_path / "chromium",
    ):
        original = path.read_bytes()
        path.write_text("changed")
        with pytest.raises(ValueError, match="inputs changed"):
            worker.check_after_wait(gate, verified)
        path.write_bytes(original)
    monkeypatch.setattr("shutil.which", lambda _: str(tmp_path / "other-node"))
    with pytest.raises(ValueError, match="pinned Node"):
        worker.check_after_wait(gate, verified)
