from collections import Counter

import pytest

from evals.families import inventory as catalog


def test_historical_coverage_and_scope():
    rows = catalog.historical()
    assert Counter(r["index"] for r in rows) == {"cases": 85, "controls": 68}
    assert sum(r["count"] for r in rows if r["index"] == "controls") == 874
    assert len({r["id"] for r in rows}) == 153
    assert all(r["source_revision"] != r["protocol_revision"] for r in rows)
    assert sum(bool(r["subset_of"]) for r in rows) == 3
    assert {r["family"] for r in rows} == catalog.report().keys()
    assert all("ids" not in r for r in rows)
    assert [r["count"] for r in rows if r["series"] == "mpnet"] == [31] * 6
    temporal = [r for r in rows if r["series"] == "temporal"]
    assert len(temporal) == 15 and all(r["state"] == "restricted" for r in temporal)
    assert {r["series"] for r in catalog.report("B09")["entries"]} == {"worker-loss"}


def test_index_drift_fails_before_reporting(tmp_path, monkeypatch):
    monkeypatch.setattr(catalog, "EVALS", tmp_path)
    (tmp_path / "pre-pi-cases.tsv").write_text("missing")
    with pytest.raises(ValueError, match="drift"):
        catalog.report()


@pytest.mark.parametrize("extra", ["B01|voice|adapt|style", "B06|graph|adapt|new"])
def test_new_or_duplicate_ownership_fails(tmp_path, monkeypatch, extra):
    routes = (catalog.ROOT / "routes.psv").read_text()
    (tmp_path / "routes.psv").write_text(routes + extra + "\n")
    monkeypatch.setattr(catalog, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="owners|Unmapped"):
        catalog.historical()


def test_registration_identity_and_provenance():
    from evals.families import registrations as reg

    rows = reg.registrations()
    assert len(rows) == len({(r["name"], r["digest"]) for r in rows}) == 50
    assert set().union(*(r["refs"] for r in rows)) == set(reg.REFS)
    assert all(len(r["digest"]) == 64 for r in rows)
    assert {r["family"] for r in rows if r["name"] == "buddy-connect"} == {"B07"}
    records = reg.collect(
        lambda ref: {"other": {}, "buddy-demo": {"n": int(ref == reg.REFS[0])}}
    )
    assert sorted(map(len, records.values())) == [1, 4]
    assert {k for k, _ in records} == {"buddy-demo"}


def test_complete_family_scorecards():
    from evals.families.scorecard import cards

    reports = cards()
    assert len(reports) == 9
    assert sum(len(card["history"]) for card in reports.values()) == 153
    assert sum(len(card["registrations"]) for card in reports.values()) == 50
    suites = {row["id"]: row for card in reports.values() for row in card["suites"]}
    assert len(suites) == 42
    assert {key for key, row in suites.items() if "metrics" in row} == {
        "partner",
        "paired",
        "bridge",
        "recall",
        "attribution",
        "adventure-demo",
    }
    assert suites["paired"]["metrics"]["slice3_creative_unknown"] == dict(
        count=1, out_of=10
    )
    assert suites["recall"]["metrics"]["strict_reuse"] == dict(count=0, out_of=10)
    assert suites["partner"]["metrics"]["intact_pairs"] == dict(count=3, out_of=8)


def test_drift_and_missing_evidence(monkeypatch):
    from copy import deepcopy
    from evals.families import scorecard as sc

    for key, metric, bad in (
        ("recall", "passed", (30, 53)),
        ("bridge", "passed", (4, 3)),
        ("partner", "edit", (6, 28)),
    ):
        measures = deepcopy(sc.MEASURES)
        measures[key][1][metric] = bad
        with pytest.raises(ValueError):
            sc.validate(measures)
    monkeypatch.setitem(sc.PINS, sc.PAIRED, "bad")
    with pytest.raises(ValueError, match="changed evidence"):
        sc.cards()


def test_meat_mind_user_messages_only():
    from hashlib import sha256
    import json
    import re

    source = (catalog.EVALS / "meat-mind-brainstorm-gold.md").read_text()
    prompts = re.findall(r"^## [1-6] · [^\n]+\n\n((?:> [^\n]+\n)+)", source, re.M)
    assert len(prompts) == 6
    data = (catalog.EVALS / "families/meat-mind-v1.jsonl").read_bytes()
    assert (
        sha256(data).hexdigest()
        == "53bcb56b83bf1c06afcbbb5f3561472c1727f61faf2bbc1059da9b7795aab0ab"
    )
    assert [json.loads(line) for line in data.splitlines()] == [
        dict(role="user", content="\n".join(line[2:] for line in block.splitlines()))
        for block in prompts
    ]


def test_campaign_contract(tmp_path):
    from evals.families import campaign_pages as campaign
    from shutil import copytree

    assert len(campaign.sources()) == 7
    relative = "evals/campaign_memory_development"
    target = tmp_path / relative
    copytree(campaign.ROOT / relative, target)
    (target / "benchmark.json").write_text("{}")
    with pytest.raises(ValueError, match="contract"):
        campaign.sources(tmp_path)


def test_campaign_pages_in_disposable_home(tmp_path, monkeypatch):
    import os
    import json
    from pathlib import Path
    from evals.creative_partner import home, home_lab as lab
    from evals.families import campaign_pages as campaign

    if not os.getenv("B02_TEST_TEMPLATES"):
        pytest.skip("requires explicit local App and Core test templates")
    for key in ("OPENAI_API_KEY", "TYPESAFE_JEV_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv(lab.APP_DSN, os.environ["B02_TEST_OWNER"])
    monkeypatch.setenv(lab.CORE_DSN, os.environ["B02_TEST_READER"])
    seed = lab.seed

    def setup(app, core, reader):
        record = seed(app, core, reader)
        world = record["world"]
        pins = campaign.populate(app, world)
        with pytest.raises(ValueError, match="empty"):
            campaign.populate(app, world)
        title = next(iter(pins))
        changed = {**pins, title: dict(pins[title], revision_id="wrong")}
        with pytest.raises(ValueError, match="saved campaign"):
            campaign.verify(world, changed)
        return dict(record, campaign=pins)

    monkeypatch.setattr(lab, "seed", setup)
    with lab.open_group(
        json.loads(os.environ["B02_TEST_TEMPLATES"]),
        Path(os.environ["B02_TEST_BUNDLE"]),
        tmp_path / "group",
        home.schedule()[0],
        set(),
    ) as session:
        record = session[0].record
        campaign.verify(record["world"], record["campaign"])
        assert session[0].pending is None


@pytest.mark.parametrize("extra", [True, False])
def test_campaign_discarded_page_rejected(monkeypatch, extra):
    from types import SimpleNamespace
    from evals.families import campaign_pages as campaign

    def inventory(*, world_id, status="active"):
        assert status is None
        ids = ["original", "extra"] if extra else ["original"]
        return [
            SimpleNamespace(
                page=SimpleNamespace(
                    work_object_id=i, status="discarded" if i == ids[-1] else "active"
                )
            )
            for i in ids
        ]

    monkeypatch.setattr(campaign.pages, "list_pages", inventory)
    monkeypatch.setattr(campaign, "sources", lambda: {"title": "source"})
    with pytest.raises(ValueError, match="inventory"):
        campaign.verify("world", {"title": {"document_id": "original"}})


def test_campaign_separate_content_and_evidence():
    from evals.families import campaign_cases as c

    cases = c.targets()
    assert [g[0][0] for g in c.schedule()] == list(cases)
    assert sum(len(v["required"]) for v in cases.values()) == 15
    rows = {
        k: dict(
            answer="synthetic",
            delivery="ok",
            verified_excerpts={t: [m] for t, m in v["required"]},
        )
        for k, v in cases.items()
    }
    readers = [
        dict(
            reader=name,
            digest=c.packet_digest(rows),
            grades=dict.fromkeys(cases, "pass"),
        )
        for name in ("one", "two")
    ]
    third = dict(reader="three", digest=c.packet_digest(rows), grades={})
    assert c.score(rows, readers, third)["totals"]["time"]["pass_with_all_markers"] == 7
    for reader in ("one", "two ", " three"):
        with pytest.raises(ValueError, match="reader"):
            c.score(rows, readers, dict(third, reader=reader))
    with pytest.raises(ValueError, match="reader"):
        c.score(rows, [readers[0], dict(readers[1], reader="one ")], third)
    quotes = rows["M01"]["verified_excerpts"]
    title, original = quotes.popitem()
    for bad in ([{original[0]: True}], [original], [" "], original[0], []):
        quotes[title] = bad
        with pytest.raises(ValueError, match="excerpts"):
            c.score(rows, readers, third)
    del quotes[title]
    rows["M03"]["delivery"] = "failed"
    readers[0]["grades"]["M04"] = "fail"
    with pytest.raises(ValueError, match="judgment"):
        c.score(rows, readers, third)
    third["grades"]["M04"] = "unknown"
    report = c.score(rows, readers, third)
    assert report["totals"]["identity"] == dict(
        n=2, content={"pass": 2}, pass_with_all_markers=1
    )
    assert report["totals"]["time"]["pass_with_all_markers"] == 5
    assert report["disputes"] == ["M04"]
    rows["M02"]["answer"] = None
    with pytest.raises(ValueError, match="blind packet"):
        c.score(rows, readers, third)
    for reader in [*readers, third]:
        reader["digest"] = c.packet_digest(rows)
    with pytest.raises(ValueError, match="Missing answer"):
        c.score(rows, readers, third)


def test_campaign_home_is_distinct():
    import os
    from evals.creative_partner import home, home_run
    from evals.families import campaign_cases, campaign_run

    assert home.schedule(campaign=True) == campaign_cases.schedule()
    assert len(home.schedule(campaign=True)) == 9
    with pytest.raises(ValueError, match="Unknown Home"):
        home.steps(home.schedule(campaign=True)[0])
    with pytest.raises(ValueError, match="Unknown Home"):
        home.steps(home.schedule()[0], campaign=True)
    if not os.getenv("DUNGEON_RESEARCH_ROOT"):
        pytest.skip("Shared policy unavailable")
    gate = home_run.a.policy()
    actual = dict(
        writer="gpt-6-luna",
        controller="jev-1.14.0",
        apps="a",
        src="s",
        history="nine-independent-threads",
        surface="mounted-campaign-Home",
        retrieval="seven-saved-pages-readonly-core",
    )
    frozen = dict(sends=9)
    entry, plan = campaign_run.registration(gate, actual, frozen)
    gate.validate(entry, plan, actual, frozen)
    assert "pages" in gate.requirements(entry, actual)
    with pytest.raises(ValueError, match="Frozen"):
        gate.validate(entry, plan, actual, dict(sends=28))


def test_campaign_wire_order(tmp_path):
    from evals.creative_partner import home_wire

    wire = home_wire.Wire(tmp_path, order=("M01", "M02"))
    with pytest.raises(ValueError, match="order"), wire.turn("M02"):
        pytest.fail("Skipped the first case")
    with pytest.raises(ValueError, match="order"), wire.turn("P1a"):
        pytest.fail("Wrong benchmark")


def test_campaign_interrupted_writer_strict_terminal():
    from evals.think_with_me.c3_capture import calls

    def events(key, offset, failed):
        base = dict(provider_attempt_id=key, provider="openai", model="gpt-6-luna")
        group = [
            dict(base, sequence=offset, kind="prompt_reference"),
            dict(base, sequence=offset + 1, kind="provider_call", outcome="authorized"),
        ]
        if not failed:
            group.append(
                dict(
                    base,
                    sequence=offset + 2,
                    kind="provider_call",
                    outcome="response_received",
                )
            )
        group.append(
            dict(
                base,
                sequence=offset + 3,
                kind="provider_call",
                outcome="failed" if failed else "response_received",
                duration_ms=8,
                input_tokens=6,
                output_tokens=1,
            )
        )
        return group

    def audit(obs, campaign=True, interrupted=True):
        row = dict(
            world_id="w",
            conversation_id="c",
            turn_id="t",
            attempt=1,
            observations=obs,
            capture_status="complete",
            terminal_status="interrupted" if interrupted else "completed",
        )
        return calls(
            dict(world_id="w", turn_id="t", attempts=[row]),
            "w",
            "c",
            "t",
            interrupted=interrupted,
            campaign=campaign,
        )

    obs = events("writer", 0, True)
    assert audit(obs)["writer"]["outcomes"] == ["authorized", "failed"]
    with pytest.raises(ValueError):
        audit(obs, campaign=False)
    with pytest.raises(ValueError):
        audit(obs, interrupted=False)
    with pytest.raises(ValueError):
        audit(obs + events("after", 5, False))
    with pytest.raises(ValueError):
        audit(obs[:2] + events("interleaved", 3, False) + [dict(obs[-1], sequence=7)])
    assert (
        audit(events("before", 0, False) + events("last", 5, True))["last"][
            "output_tokens"
        ]
        == 1
    )
    for change in (
        dict(input_tokens=None),
        dict(sequence=1),
        dict(duration_ms=None),
        dict(provider_attempt_id="other"),
    ):
        with pytest.raises(ValueError):
            audit(obs[:-1] + [dict(obs[-1], **change)])


def test_stopped_campaign_requires_selected_writer_input(tmp_path):
    from hashlib import sha256
    from evals.families import mireward_stop as m

    digest = sha256(b"passage").hexdigest()
    record = dict(
        world="w",
        sources={"title": dict(document_id="d", revision=2, sha256=digest)},
        source_text={"title": "passage"},
    )
    choice = dict(
        kind="native_retrieval_selected_v2",
        event_id="s",
        selected_handles=["saved-authored-page:d"],
    )
    page = dict(
        document_id="d",
        registry_revision=2,
        world_id="w",
        title="title",
        content_sha256=digest,
    )
    read = dict(
        kind="build_related_page_read_v1",
        selection_event_id="s",
        read_id="r",
        page=page,
        markdown="passage",
    )
    frame = dict(
        related_authored_pages=dict(
            pages=[dict(read_id="page0", title="title", markdown="passage")]
        )
    )
    assert m.reads([choice, read], record, frame) == {"r": page}
    with pytest.raises(ValueError):
        m.reads([dict(choice, selected_handles=[]), read], record, frame)
    with pytest.raises(ValueError):
        m.reads([choice, read], record, dict(related_authored_pages=dict(pages=[])))
    swapped = [
        dict(read_id=k, title="title", markdown="passage") for k in ("page1", "page0")
    ]
    with pytest.raises(ValueError):
        m.reads(
            [choice, read, dict(read, read_id="second")],
            record,
            dict(related_authored_pages=dict(pages=swapped)),
        )
    with pytest.raises(ValueError):
        m.audit(tmp_path)


def test_b03_private_gold_uses_exact_utf8_offsets(tmp_path):
    from hashlib import sha256
    from evals.families import retrieval_inputs as q

    path = tmp_path / "episode.md"
    path.write_bytes("é—X".encode())
    span = dict(
        source=["source", "revision", sha256(path.read_bytes()).hexdigest()],
        start=2,
        end=5,
        text="—",
    )
    items = [dict(groups={"a": [[span]]})]
    assert q.check_ranges(items, tmp_path) == (1, 1)
    for start, end in [(1, 2), (-4, 5), (2, 6)]:
        span.update(start=start, end=end)
        with pytest.raises(ValueError, match="range"):
            q.check_ranges(items, tmp_path)
    span.update(start=2, end=5)
    path.write_bytes("é—Y".encode())
    with pytest.raises(ValueError, match="source"):
        q.check_ranges(items, tmp_path)
    with pytest.raises(ValueError, match="oracle"):
        q.gold(path, tmp_path)


def test_b03_manifest_never_replays_archived_settings(tmp_path, monkeypatch):
    import json
    from evals.families import retrieval_inputs as q

    path = tmp_path / "input"
    cases = [dict(id="Q01", question="First?"), dict(id="Q02", question="Second?")]
    monkeypatch.setattr(q, "CASES", q.digest(cases))
    for world, order in [
        ("elderwyld", cases),
        ("elsewhere", cases),
        ("elderwyld", cases[::-1]),
    ]:
        path.write_text(
            json.dumps(
                dict(world=world, cases=order, request_template={"url": "unused"})
            )
        )
        if order == cases and world == "elderwyld":
            assert q.questions(path) == cases
        else:
            with pytest.raises(ValueError, match="question"):
                q.questions(path)


def test_b03_requires_exact_authority_and_body():
    from unittest.mock import MagicMock
    from evals.families import retrieval_inputs as q

    db = MagicMock()
    fetch = db.execute.return_value.fetchall
    for head, epoch in [(q.HEAD, 1441), (q.HEAD, 194), ("rev:old", 1441)]:
        fetch.side_effect = [[dict(head_revision_id=head)], [dict(epoch=epoch)]]
        if head == q.HEAD and epoch == 1441:
            assert q.graph(db)["epoch"] == 1441
        else:
            with pytest.raises(ValueError, match="graph"):
                q.graph(db)
    fetch.side_effect = None
    rows = [
        dict(
            id=i,
            kind=k,
            status="active",
            object_revision=r,
            revision_n=n,
            content_sha256=h,
            actual=h,
        )
        for i, k, r, n, h in q.DOCUMENTS
    ]
    fetch.return_value = rows
    assert q.documents(db) == 2
    for delta in [
        dict(status="discarded"),
        dict(revision_n=0),
        dict(actual="stale"),
        dict(object_revision=3),
    ]:
        fetch.return_value = [rows[0] | delta, rows[1]]
        with pytest.raises(ValueError, match="document"):
            q.documents(db)


def test_b03_rejects_either_inventory_drifting(tmp_path, monkeypatch):
    from contextlib import nullcontext
    from unittest.mock import MagicMock
    from evals.buddy_benchmark import artifacts, cohort_capture
    from evals.families import retrieval_inputs as q

    original = tmp_path / "inventory"
    original.write_text("{}")
    kwargs = dict(
        manifest=None,
        oracle=None,
        corpus=None,
        original=original,
        core_dsn="core",
        app_dsn="app",
    )
    with pytest.raises(ValueError, match="original inventory"):
        q.verify_fixture(**kwargs)
    monkeypatch.setattr(q, "ORIGINAL", q.digest({}))
    monkeypatch.setattr(q, "MIGRATED", q.digest({"new": []}))
    monkeypatch.setattr(q, "gold", lambda *_: {})
    monkeypatch.setattr(q, "questions", lambda _: [])
    monkeypatch.setattr(q, "graph", lambda _: {})
    monkeypatch.setattr(q, "documents", lambda _: 2)
    db = MagicMock()
    db.execute.return_value.fetchall.return_value = [{"version_num": "20261220_0293"}]
    monkeypatch.setattr(cohort_capture, "readonly", lambda _: nullcontext(db))
    monkeypatch.setattr(artifacts, "row_inventory", lambda *a, **kw: {})
    with pytest.raises(ValueError, match="migrated inventory"):
        q.verify_fixture(**kwargs)
    monkeypatch.setattr(artifacts, "row_inventory", lambda *a, **kw: {"new": []})
    assert q.verify_fixture(**kwargs)["migrated"] == q.MIGRATED


@pytest.fixture
def b03_send(monkeypatch):
    from uuid import uuid4
    from evals.families import retrieval_routes as routes

    cases = [dict(id="Q01", question="Where did the party go?")]
    monkeypatch.setattr(routes, "CASES", routes.digest(cases))

    def schedule(route):
        pos = routes.Position(route, "Q01", *(str(uuid4()) for _ in range(3)), 5)
        history = dict(
            world_id="elderwyld",
            conversation_state="active",
            conversation_id=pos.conversation,
            active_conversation_id=pos.conversation,
            pointer_revision=5,
            turns=[],
        )
        return pos, cases, history, pos.request(cases)

    return schedule


@pytest.mark.parametrize(
    "route", ["saved-build", "world-build", "saved-plan", "world-plan"]
)
def test_b03_world_positions(b03_send, route):
    from copy import deepcopy

    pos, cases, history, raw = b03_send(route)
    intent = pos.validate_send(cases, history, raw)
    assert raw["conversation_baseline"]["observed_reply_id"] is None
    assert intent.primary_work is None and intent.surface_id == route.split("-")[1]
    assert bool(intent.origin_work) == route.startswith("saved-")
    if intent.origin_work:
        work = intent.origin_work.work
        assert work.expected_revision == (24 if route == "saved-build" else 2)
        assert intent.origin_work.playable_target is None
    other = deepcopy(raw)
    if "origin_work" in other:
        other["origin_work"]["work"]["expected_revision"] += 1
    else:
        other["origin_work"] = None
    for changed in [
        other,
        raw | dict(message="changed"),
        raw | dict(client_thread_id=pos.instance),
        raw
        | dict(
            conversation_baseline=dict(
                expected_active_conversation_id=pos.conversation,
                expected_pointer_revision=4,
            )
        ),
        raw | dict(working_text="draft"),
    ]:
        with pytest.raises(ValueError, match="Send"):
            pos.validate_send(cases, history, changed)
    for drift in [
        dict(world_id="other"),
        dict(conversation_state="absent"),
        dict(conversation_id=pos.client),
        dict(next_before_sequence=1),
        dict(turns=[{}]),
        dict(pointer_revision=6),
        dict(active_conversation_id=pos.client),
    ]:
        with pytest.raises(ValueError, match="Send"):
            pos.validate_send(cases, history | drift, raw)


def test_b03_world_joins_original_turn_and_distinguishes_excerpt(b03_send):
    from types import SimpleNamespace as Obj
    from uuid import uuid4
    from application_state.agent_conversation.native_execution import (
        SavedDiscussionExcerpt,
    )
    from application_state.agent_conversation.types import world_turn_key

    pos, cases, history, raw = b03_send("saved-build")
    intent = pos.validate_send(cases, history, raw)
    assert raw["conversation_baseline"]["observed_reply_id"] is None
    action = Obj(intent=intent, surface_id="world")
    turn = Obj(
        world_id=intent.world_id,
        turn_id=uuid4(),
        conversation_id=pos.conversation,
        idempotency_key=world_turn_key(intent.world_id, pos.client),
        sequence=1,
        attempt=1,
        user_text=intent.message,
        graph_context_execution=Obj(policy=Obj(action=action)),
        graph_context_receipt=Obj(
            work_context=Obj(
                surface_id="world", origin_surface_id="build", world_id=intent.world_id
            )
        ),
    )
    auth = Obj(discussion_saved=None, discussion_draft=None, native_read_event_ids=())
    assert pos._bind(intent, turn, auth)["saved_excerpt"] == "none"
    auth.discussion_saved = "unavailable"
    assert pos._bind(intent, turn, auth)["saved_excerpt"] == "unavailable"
    auth.discussion_saved = SavedDiscussionExcerpt(
        world_id=intent.world_id,
        target=intent.origin_work,
        title="Page",
        text="Private excerpt",
        truncated=False,
    )
    report = pos._bind(intent, turn, auth)
    assert report["saved_excerpt"] == "admitted" and "Private excerpt" not in str(
        report
    )
    for drift in [
        dict(attempt=2),
        dict(sequence=2),
        dict(conversation_id=uuid4()),
        dict(idempotency_key=uuid4()),
        dict(user_text="changed"),
    ]:
        with pytest.raises(ValueError, match="durable"):
            pos._bind(intent, Obj(**(vars(turn) | drift)), auth)
    action.intent = intent.model_copy(update={"origin_work": None})
    with pytest.raises(ValueError, match="durable"):
        pos._bind(intent, turn, auth)


def test_b03_first_question_requires_explicit_null(b03_send):
    pos, cases, history, raw = b03_send("world-build")
    del raw["conversation_baseline"]["observed_reply_id"]
    with pytest.raises(ValueError, match="Send"):
        pos.validate_send(cases, history, raw)


def test_b03_transport_guard_denies_response_and_wrong_jev():
    import asyncio
    import httpx
    import httpx2
    from evals.families.retrieval_capture import offline

    for provider, url, model in [
        (httpx, "https://api.openai.com/v1/responses", "gpt-6-luna"),
        (httpx2, "https://ai-gateway.vercel.sh/typesafe/v1/systemone", "wrong"),
    ]:
        with pytest.raises(RuntimeError, match="disabled"), offline():
            request = provider.Request("POST", url, json={"model": model})
            asyncio.run(provider.AsyncHTTPTransport().handle_async_request(request))


@pytest.mark.parametrize("surface", ["build", "plan"])
def test_b03_authorized_stop_requires_surface_error(surface):
    import httpx
    from evals.families.retrieval_capture import _require_stop

    body = {"detail": {"code": f"{surface}_jev_delivery_failure"}}
    _require_stop(surface, httpx.Response(503, json=body))
    for response in [
        httpx.Response(200, json=body),
        httpx.Response(503, json={"detail": {"code": "unavailable"}}),
    ]:
        with pytest.raises(ValueError, match="HTTP outcome"):
            _require_stop(surface, response)


def test_b03_four_offline_packets(tmp_path, monkeypatch):
    """Optional real app and worker. Never use live credentials."""
    import json
    import os
    from pathlib import Path
    from evals.families import retrieval_lab
    from evals.families.retrieval_readback import reopen
    from evals.families import retrieval_routes as routes, retrieval_capture as capture
    from evals.families.retrieval_inputs import questions

    if not os.getenv("B03_TEST_TEMPLATE"):
        pytest.skip("requires explicit disposable B03 lab")
    pin = json.loads(os.environ["B03_TEST_TEMPLATE"])
    admin = os.environ["B03_TEST_OWNER"]
    core = os.environ["B03_LOCAL_READER"]
    for url in (core, admin):
        capture.loopback(url)
    cases = questions(Path(os.environ["B03_BUILD_MANIFEST"]))
    monkeypatch.setenv("OPENAI_API_KEY", "offline")
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "offline")
    ids = set()
    for route in routes.ROUTES:
        directory = tmp_path / (route + "-lab")
        with (
            capture.offline(),
            retrieval_lab.application(directory, admin, pin, core) as (client, tables),
        ):
            assert tables > 0
            from evals.families import retrieval_run as run

            assert run.snapshot(run.APP_DSN, run.APP) == 7953
            if route == routes.ROUTES[0]:
                assert run.traversal() == 48
                assert run.snapshot(run.CORE_DSN, run.inputs.MIGRATED) == 81550
                assert len(run.schedule(cases)) == 60
            from evals.families.retrieval_wire import verify

            packet = tmp_path / route
            result = capture.rehearse(client, packet, cases, route, "Q01")

            def read(name):
                return json.loads((packet / (name + ".json")).read_text())

            events = run.observations(
                read("context-trace")["body"], read("context-ready")
            )
            proof = verify(
                json.loads(
                    (
                        tmp_path / (route + "-synthetic") / "provider-rows.json"
                    ).read_text()
                ),
                events,
                read("context-ready"),
                read("context-request"),
            )
            assert len(proof) == 1 and proof[0]["input_tokens"] == 31
            assert result["origin_attached"] == route.startswith("saved-")
            assert result["saved_excerpt"] == "none"
            assert (
                reopen(
                    read("context-ready"), read("context-request"), read("context-stop")
                )["turn_id"]
                == result["turn_id"]
            )
            ids.add(result["turn_id"])
            with pytest.raises(FileExistsError):
                capture.rehearse(client, tmp_path / route, cases, route, "Q01")
        assert (directory / "removed.json").exists()
    import psycopg
    from evals.buddy_benchmark.cohort_capture import APP_DSN

    failed = tmp_path / "failed"
    with (
        pytest.raises(RuntimeError, match="fixture failure") as error,
        capture.offline(),
        retrieval_lab.application(failed, admin, pin, core),
    ):
        with psycopg.connect(os.environ[APP_DSN]) as conn:
            conn.execute(
                "UPDATE ingest.document_support_work SET completed_at=completed_at"
            )
            raise RuntimeError("fixture failure")
    assert "B03 classify failed: ValueError" in error.value.__notes__
    assert (
        json.loads((failed / "db-effects.json").read_text())["changes"][
            "ingest.document_support_work/update"
        ]
        > 0
    )
    assert (failed / "removed.json").exists()
    assert len(ids) == 4


@pytest.mark.parametrize("override", ["PGHOSTADDR", "PGSERVICE"])
def test_b03_no_redirect_before_setup_or_rehearsal(monkeypatch, tmp_path, override):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from evals.buddy_benchmark.cohort_capture import APP_DSN, CORE_DSN
    from evals.families import retrieval_capture as capture

    url = "postgresql://127.0.0.1/postgres"
    monkeypatch.setenv(override, "unexpected")
    for name in [APP_DSN, CORE_DSN, "B03_TEST_OWNER", "B03_LOCAL_READER"]:
        monkeypatch.setenv(name, url)
    monkeypatch.setenv("B03_TEST_TEMPLATE", "{}")
    monkeypatch.setattr(
        "psycopg.connect", lambda *a, **kw: pytest.fail("attempted connection")
    )
    with pytest.raises(ValueError, match="loopback"):
        test_b03_four_offline_packets(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="loopback"):
        capture.rehearse(
            TestClient(FastAPI()), tmp_path / "blocked", [], "world-build", "Q01"
        )
    assert not (tmp_path / "blocked").exists()


def test_b03_reopen_only_offered_bytes():
    from hashlib import sha256
    from types import SimpleNamespace as Obj
    from evals.families.retrieval_readback import passage

    body = "AéB雪C"
    source = Obj(
        source_artifact_id="a",
        source_revision_id="r",
        content_sha256=sha256(body.encode()).hexdigest(),
    )
    excerpt = Obj(section=Obj(byte_start=1, byte_end=7), text="éB雪")
    selected = Obj(byte_start=4, byte_end=7)
    support = Obj(
        catalog=Obj(source=Obj(revision=source)),
        read=Obj(excerpt=excerpt, event_id="e"),
        handle="h",
        passage=lambda: (selected, "雪"),
    )
    row = dict(excerpt_handle="h", text="雪")
    proof = passage(row, support, body)
    assert not proof["whole"]
    assert proof["proofs"] == [
        dict(
            artifact="a",
            revision="r",
            start=4,
            end=7,
            body_sha256=source.content_sha256,
            excerpt_sha256=sha256("雪".encode()).hexdigest(),
        )
    ]
    for changed, opened in [
        (row, "AéB雪D"),
        (row | dict(text="éB雪"), body),
        (row | dict(excerpt_handle="other"), body),
    ]:
        with pytest.raises(ValueError, match="passage"):
            passage(changed, support, opened)
    selected.byte_start = 3
    with pytest.raises(ValueError, match="passage"):
        passage(row, support, body)
    selected.byte_start = 4
    excerpt.section.byte_end = 4
    excerpt.text = "éB"
    with pytest.raises(ValueError, match="passage"):
        passage(row, support, body)


def test_b03_assertion_rejects_source_drift_and_bad_hash():
    from hashlib import sha256
    from types import SimpleNamespace as Obj
    from copy import deepcopy
    from evals.families.retrieval_readback import assertion

    span = Obj(
        source_artifact_id="a",
        source_revision_id="r",
        body_sha256="0" * 64,
        start_byte=10,
        end_byte=12,
        text="é",
        span_sha256=sha256("é".encode()).hexdigest(),
    )
    original = Obj(spans=[span])
    observed = Obj(event_id="event")
    assert (
        assertion("h", observed, original, deepcopy(original))["proofs"][0]["start"]
        == 10
    )
    changed = deepcopy(original)
    changed.spans[0].source_revision_id = "old"
    with pytest.raises(ValueError, match="support"):
        assertion("h", observed, original, changed)
    span.text = "ab"
    with pytest.raises(ValueError, match="bytes"):
        assertion("h", observed, original, deepcopy(original))


def test_b03_reopen_requires_exact_authority():
    from types import SimpleNamespace as Obj
    from evals.families.retrieval_readback import HEAD, WORLD, _authority

    pin = dict(
        managed_world_id=WORLD,
        native_world_id=WORLD,
        revision_id=HEAD,
        acquisition_epoch=1441,
    )
    _authority(Obj(**pin))
    for key in pin:
        with pytest.raises(ValueError, match="authority"):
            _authority(Obj(**(pin | {key: "different"})))


def test_b03_archive_checks_every_handle_and_ordered_span():
    from evals.families.retrieval_readback import _index

    span = dict(
        artifact="a", revision="r", body_sha256="x", start=4, end=7, excerpt_sha256="y"
    )
    row = dict(kind="passage", handle="h", proofs=[span, span | dict(revision="v2")])
    assert _index([row]) != _index([row | dict(proofs=row["proofs"][::-1])])
    assert _index([row]) != _index([row | dict(handle="other")])
    for rows in [[row, row], [row | dict(proofs=[])]]:
        with pytest.raises(ValueError, match="Duplicate or empty"):
            _index(rows)


@pytest.mark.parametrize("surface", ["build", "plan"])
def test_b03_same_evidence_cannot_substitute_another_document(surface):
    from evals.families.retrieval_readback import _archive_origin, WORLD
    from evals.families.retrieval_inputs import DOCUMENTS

    plan = surface == "plan"
    obj, _, rev, n, sha = DOCUMENTS[0 if plan else 1]
    basis = dict(world_id=WORLD, document_id=obj, content_sha256=sha)
    if plan:
        basis.update(object_revision=rev, revision_n=n)
    else:
        basis.update(registry_revision=rev)
    work = {"surface_id": surface, ("plan_basis" if plan else "source_basis"): basis}
    route = "saved-" + surface
    _archive_origin(route, work)
    for key, value in list(basis.items()):
        basis[key] = "different"
        with pytest.raises(ValueError, match="saved work"):
            _archive_origin(route, work)
        basis[key] = value


def test_b03_historical_plan_requires_exact_frame(monkeypatch):
    from types import SimpleNamespace as Obj
    from application_state.agent_conversation import native_writer as writer
    from application_state.agent_conversation.native_evidence_view import (
        PLAN_EVIDENCE_HEADING,
    )
    from evals.families.retrieval_readback import _evidence

    monkeypatch.setattr(writer, "model_frame", lambda *a, **k: {})
    monkeypatch.setattr(
        "application_state.agent_conversation.native_evidence_view.plan_frame_for_prose",
        lambda host, prose: {"version": "retained"},
    )
    packet = dict(
        turn=Obj(graph_context_receipt=Obj(work_context=Obj(surface_id="plan"))),
        payload={"input": [{"content": PLAN_EVIDENCE_HEADING + "old"}]},
        authorization=Obj(frame_sha256="0" * 64),
    )
    with pytest.raises(ValueError, match="frame mismatch"):
        _evidence(packet, None)


def test_b03_coverage_requires_contiguous_bytes_and_one_source():
    from evals.families.retrieval_score import _case

    item = dict(
        id="target", groups={"one": [[dict(source=["a", "r", "d"], start=2, end=9)]]}
    )
    span = dict(artifact="a", revision="r", body_sha256="d", start=2, end=6)
    left = dict(kind="passage", whole=False, proofs=[span])
    right = dict(kind="native_assertions", proofs=[span | dict(start=6, end=9)])
    assert _case([item], [right, left]) == dict(
        required=1,
        covered=1,
        missing=[],
        graph_added=["target"],
        reopened=2,
        direct=0,
        passages=1,
        whole=0,
    )
    assert _case([item], [])["missing"] == ["target"]
    for change in [
        dict(start=7),
        dict(revision="other"),
        dict(artifact="other"),
        dict(body_sha256="other"),
    ]:
        broken = right | dict(proofs=[right["proofs"][0] | change])
        assert _case([item], [left, broken])["covered"] == 0
    full = left | dict(whole=True, proofs=[span | dict(start=0, end=10)])
    result = _case([item], [full, right])
    assert result["direct"] == result["whole"] == 1 and not result["graph_added"]


def test_b03_group_alternatives_do_not_pool_partial_bundles():
    from evals.families.retrieval_score import _case

    def part(n):
        return dict(source=["a", "r", "d"], start=n, end=n + 1)

    item = dict(
        id="target",
        groups={"one": [[part(1), part(2)], [part(3), part(4)]], "two": [[part(5)]]},
    )

    def row(*indices):
        return dict(
            kind="native_assertions",
            proofs=[
                dict(artifact="a", revision="r", body_sha256="d", start=n, end=n + 1)
                for n in indices
            ],
        )

    assert not _case([item], [row(1, 3, 5)])["covered"]
    assert not _case([item], [row(1, 2, 3, 4)])["covered"]
    score = _case([item], [row(3, 4, 5)])
    assert score["covered"] == score["direct"] == 1


def test_b03_route_score_fails_on_missing_reused_or_changed_inputs(
    tmp_path, monkeypatch
):
    from evals.families import retrieval_score as score

    cases = [dict(id="Q01"), dict(id="Q02")]
    oracle = tmp_path / "oracle"
    oracle.write_bytes(b"[]")
    monkeypatch.setattr(score, "CASES", score.digest(cases))
    monkeypatch.setattr(score, "ORACLE", score.sha256(oracle.read_bytes()).hexdigest())
    packet = dict(turn_id="first", rows=[])
    for packets in [{"Q01": packet}, {"Q01": packet, "Q02": packet}]:
        with pytest.raises(ValueError, match="Incomplete or reused"):
            score._matrix(oracle, cases, packets)
    oracle.write_bytes(b"[ ]")
    with pytest.raises(ValueError, match="Changed"):
        score._matrix(oracle, cases, {})


@pytest.mark.parametrize("field", ["turn_id", "body", "frame"])
def test_b03_mismatched_readback_blocks_credit(monkeypatch, field):
    from unittest.mock import Mock
    from evals.families import retrieval_readback as reader, retrieval_score as scorer

    position = Mock()
    position.verify.return_value = {"turn_id": "t"}
    proof = dict(turn_id="t", body="body", frame="frame", rows=[])
    monkeypatch.setattr(reader, "reopen", lambda *args: proof | {field: "different"})
    monkeypatch.setattr(
        scorer, "_groups", lambda *args: pytest.fail("unexpected grading")
    )
    with pytest.raises(ValueError, match="changed packet"):
        scorer.score_position(
            None,
            [],
            position,
            {},
            {},
            {"frame_sha256": "frame"},
            {"body_sha256": "body"},
            {},
        )


def test_b03_single_packet_scores_only_its_question(monkeypatch, tmp_path):
    import json
    from unittest.mock import Mock
    from evals.families import retrieval_readback as reader, retrieval_score as scorer

    cases = [dict(id="Q01"), dict(id="Q02")]
    oracle = tmp_path / "oracle"
    oracle.write_text(
        json.dumps(
            [
                dict(
                    case=c["id"],
                    id=c["id"],
                    groups={
                        "required": [[dict(source=["a", "r", "d"], start=i, end=i + 1)]]
                    },
                )
                for i, c in enumerate(cases)
            ]
        )
    )
    monkeypatch.setattr(scorer, "CASES", scorer.digest(cases))
    monkeypatch.setattr(
        scorer, "ORACLE", scorer.sha256(oracle.read_bytes()).hexdigest()
    )
    span = dict(artifact="a", revision="r", body_sha256="d", start=1, end=2)
    proof = dict(
        turn_id="t",
        body="b",
        frame="f",
        rows=[dict(kind="passage", whole=False, proofs=[span])],
    )
    monkeypatch.setattr(reader, "reopen", lambda *args: proof)
    for key, covered in [("Q01", 0), ("Q02", 1)]:
        pos = Mock(case=key)
        pos.verify.return_value = {"turn_id": "t", "case": key}
        result = scorer.score_position(
            oracle, cases, pos, {}, {}, {"frame_sha256": "f"}, {"body_sha256": "b"}, {}
        )
        score = result["evidence_coverage"]
        assert score["required"] == 1 and score["covered"] == covered
        assert score["missing"] == ([] if covered else [key])


def test_b03_wire_budget_and_sink(tmp_path, monkeypatch):
    import json
    from evals.families import retrieval_wire as w
    from apps.live_control_server.services import pi_evidence_review as review

    jev, luna = w.TARGETS

    def row(n):
        return dict(
            method="POST",
            url=jev,
            body_hex=json.dumps(dict(model=w.JEV, n=n)).encode().hex(),
            started_ns=n,
            ended_ns=n + 1,
        )

    def structured(n):
        data = dict(
            model=w.LUNA,
            input=[
                dict(
                    role="user",
                    content=json.dumps(
                        dict(
                            question=str(n),
                            dialogue_reference=[],
                            saved_pages=[
                                dict(role="source", title="title", text="body")
                            ],
                            completed_sessions=dict(records=[], truncated=False),
                            remaining=[dict(label="source", kind="page")],
                        )
                    ),
                )
            ],
            instructions=review.INSTRUCTIONS,
            max_output_tokens=1024,
            tools=[],
            stream=False,
            service_tier="fast",
            reasoning={"effort": "low"},
            text={
                "format": dict(
                    type="json_schema",
                    name="world_evidence_review",
                    schema=review.SCHEMA,
                    strict=True,
                )
            },
        )
        return dict(row(n), url=luna, body_hex=json.dumps(data).encode().hex())

    full = [row(i) for i in range(24)] + [structured(24), structured(25)]
    assert w.check(full) == w.LIMITS
    import asyncio
    import httpx
    from types import SimpleNamespace

    seen = []

    async def fake(_, request):
        seen.append(str(request.url))
        return httpx.Response(200)

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", fake)
    monkeypatch.setattr(review.EvidenceReview, "admit", lambda self, prepared: None)

    async def attempt(mode):
        wire = w.PacketWire(tmp_path / mode)
        with wire.guard(), wire.send():
            async with httpx.AsyncClient(trust_env=False) as client:
                await client.post(jev, content=bytes.fromhex(full[0]["body_hex"]))
                payload = bytes.fromhex(full[-1]["body_hex"])
                state = json.loads(json.loads(payload)["input"][0]["content"])
                if mode != "missing":
                    review.EvidenceReview.admit(
                        SimpleNamespace(state=state),
                        SimpleNamespace(body=payload, attempt_id="fixture"),
                    )
                await client.post(
                    luna,
                    content=payload
                    if mode != "changed"
                    else bytes.fromhex(full[-2]["body_hex"]),
                )
                if mode == "reused":
                    await client.post(luna, content=payload)

    asyncio.run(attempt("valid"))
    assert seen == [jev, luna]
    for mode in ("missing", "changed", "reused"):
        seen.clear()
        with pytest.raises(ValueError, match="Unexpected B03"):
            asyncio.run(attempt(mode))
        assert seen == ([jev, luna] if mode == "reused" else [jev])

    data = json.loads(bytes.fromhex(full[-1]["body_hex"]))
    data["input"][0]["content"] = "Write the answer"
    with pytest.raises(ValueError):
        w.identify("POST", luna, json.dumps(data).encode())

    from hashlib import sha256
    from uuid import uuid4

    key, basis = str(uuid4()), str(uuid4())
    rows = [row(1), dict(structured(2), review_id=key)]
    for r in rows:
        r["status"] = 200

    def digest(r):
        return sha256(bytes.fromhex(r["body_hex"])).hexdigest()

    def call(i, outcome, **kw):
        return dict(
            provider_attempt_id=i,
            provider="openai" if i != "first" else "typesafe",
            model=w.JEV if i == "first" else w.LUNA,
            kind="provider_call",
            outcome=outcome,
            **kw,
        )

    def prompt(i, sha):
        return dict(call(i, None), kind="prompt_reference", payload_sha256=sha)

    got = "response_received"
    info = dict(review_request_sha256=digest(rows[1]), review_basis=basis)
    usage = dict(input_tokens=3, output_tokens=2)
    events = [
        prompt("first", digest(rows[0])),
        call("first", "authorized"),
        call("first", got),
        call("first", got, **usage),
        call(key, "authorized", **info),
        call(key, got, review_response_sha256="a" * 64, **info),
        call(key, got, **usage),
        prompt("writer", "sink"),
        call("writer", "authorized"),
        call("writer", "unknown"),
        call("writer", "failed"),
    ]
    for n, e in enumerate(events):
        e["sequence"] = n

    def replay(items):
        return w.verify(
            rows,
            items,
            dict(
                provider_attempt_id="writer",
                request_started_monotonic_ns=0,
                ready_monotonic_ns=4,
            ),
            dict(body_sha256="sink"),
        )

    assert len(replay(events)) == 2
    for index, change in [
        (4, dict(sequence=3)),
        (4, dict(review_basis="bad")),
        (5, dict(review_response_sha256="bad")),
        (6, info),
    ]:
        with pytest.raises(ValueError):
            replay(
                events[:index] + [dict(events[index], **change)] + events[index + 1 :]
            )
    for extra in (
        structured(26),
        row(26),
        dict(row(0), started_ns=26),
        dict(row(26), url=luna),
        dict(row(26), url=jev + "/"),
    ):
        with pytest.raises(ValueError):
            w.check(full + [extra])
    with pytest.raises(ValueError):
        w.identify("POST", luna, b'{"model":"gpt-6-luna","input":[]}')
    for key, value in (("method", "GET"), ("url", jev + "/"), ("started_ns", 0)):
        with pytest.raises(ValueError):
            w.check([row(0), dict(row(1), **{key: value})])


def test_b03_wire_no_retries(tmp_path):
    import asyncio
    import httpx
    from evals.families import retrieval_wire as w

    wire = w.PacketWire(tmp_path / "attempt")
    seen = []

    async def fake(_, req):
        seen.append(req)
        return httpx.Response(429)

    req = httpx.Request("POST", next(iter(w.TARGETS)), json=dict(model=w.JEV))
    with pytest.raises(ValueError, match="Missing B03"):
        with wire.send():
            for _ in range(2):
                with pytest.raises(ValueError, match="Unexpected"):
                    asyncio.run(wire.wrap(fake)(None, req))
    assert len(seen) == 1 and wire.rows[0]["status"] == 429
    with pytest.raises(ValueError):
        with wire.send():
            pytest.fail("reopened failed packet")


def test_b03_bind_once_and_stop_writer():
    from hashlib import sha256
    from evals.families import retrieval_wire as w

    body = b'{"model":"jev-1.14.0"}'
    row = dict(
        method="POST",
        url=next(iter(w.TARGETS)),
        body_hex=body.hex(),
        started_ns=2,
        ended_ns=3,
        status=200,
    )

    def group(model, key, digest, outcomes):
        meta = dict(
            model=model,
            provider="typesafe" if model == w.JEV else "openai",
            provider_attempt_id=key,
        )
        return [dict(meta, kind="prompt_reference", payload_sha256=digest)] + [
            dict(meta, kind="provider_call", outcome=v) for v in outcomes
        ]

    events = group(
        w.JEV,
        "a",
        sha256(body).hexdigest(),
        ["authorized", "response_received", "response_received"],
    )
    events[-1].update(input_tokens=7, output_tokens=8)
    events += group(w.LUNA, "b", "sink", ["authorized", "unknown", "failed"])

    for n, event in enumerate(events):
        event["sequence"] = n

    def replay(rows):
        return w.verify(
            [row],
            rows,
            dict(
                provider_attempt_id="b",
                request_started_monotonic_ns=1,
                ready_monotonic_ns=4,
            ),
            dict(body_sha256="sink"),
        )

    assert [v["input_tokens"] for v in replay(events)] == [7]
    for i, changes in [
        (0, dict(payload_sha256="wrong")),
        (2, dict(output_tokens=8)),
        (3, dict(provider_attempt_id="b")),
        (3, dict(input_tokens=None)),
        (4, dict(payload_sha256="wrong")),
        (7, dict(outcome="response_received")),
    ]:
        with pytest.raises(ValueError):
            replay(events[:i] + [dict(events[i], **changes)] + events[i + 1 :])
    for bad in (events[:-1], events[4:], events + events[:4]):
        with pytest.raises(ValueError):
            replay(bad)


def test_b03_effects_deny_background_and_campaign_writes():
    from evals.families import retrieval_lab as lab

    expected = {"agent." + k: 1 for k in lab.ONCE}
    lab.effects(expected)
    for extra in (
        "ingest.document_support_work/update",
        "content.work_object/update",
        "agent.turn/insert",
        "agent.turn/delete",
        "agent.conversation/truncate",
        "plan_action.action/insert",
    ):
        with pytest.raises(ValueError):
            lab.effects({**expected, extra: 2})
    with pytest.raises(ValueError):
        lab.effects({})


def test_b03_reject_private_pin_fields(tmp_path):
    from evals.families.retrieval_lab import application

    owner = "postgresql://127.0.0.1:12345/"
    pin = dict(
        database="benchmark_b03_app",
        host="127.0.0.1",
        port=12345,
        oid="1",
        system_identifier="2",
        dsn="private",
    )
    with pytest.raises(ValueError, match="Wrong B03 lab"):
        with application(
            tmp_path / "lab", owner + "postgres", pin, owner + "benchmark_wave3"
        ):
            pytest.fail("accepted extra fields")
    assert not (tmp_path / "lab").exists()


@pytest.mark.parametrize("failure", ["spent", "unverified", "stop", "cleanup", "none"])
def test_b03_schedule_stop_before_next_position(tmp_path, monkeypatch, failure):
    """Exercise full ordering and closure with no clients or network."""
    import json
    from contextlib import contextmanager, nullcontext
    from types import SimpleNamespace as Obj
    from evals.families import retrieval_run as r
    from evals.buddy_benchmark.artifacts import immutable_save as save

    cases = [{"id": f"Q{i:02}"} for i in range(1, 17) if i != 11]
    monkeypatch.setattr(r.inputs, "CASES", r.inputs.digest(cases))
    with pytest.raises(ValueError, match="questions"):
        r.schedule(cases[::-1])
    positions = r.schedule(cases)
    assert len(positions) == 60 and positions[15] == ["world-build", "Q01"]
    folder = tmp_path / "receipts" / "test"
    if failure == "spent":
        save(folder, "old", dict(status="failed"))
    args = Obj(template=None, output=tmp_path / "out", bundle=None, plan=None)
    opened = []
    sent = []

    def fake_open(stack, path, pin):
        path.mkdir()
        opened.append(path)
        save(path / "lab", "clone", {})
        if failure != "cleanup":
            stack.callback(save, path / "lab", "removed", {})
        return None, None, 120, 7953

    def fake_packet(path, session, cs, route, case):
        sent.append([route, case])
        if failure == "stop" and len(sent) == 2:
            raise ValueError("proof failed")
        return {"turn_id": path.name}

    @contextmanager
    def experiment(*a, construct):
        save(folder, "receipt", dict(status="started"))
        assert construct()["positions"] == 60
        receipt = folder / "receipt.json"
        receipt.write_text(
            json.dumps(
                dict(
                    status="started" if failure == "unverified" else "verified",
                    family=r.FAMILY,
                    plan={},
                    actual={},
                    frozen={},
                )
            )
        )
        yield receipt

    gate = Obj(
        ROOT=tmp_path,
        experiment=experiment,
        fingerprint=lambda *a: "test",
        load=lambda path: json.loads(path.read_text()) if path else {},
    )

    async def clients():
        return {}

    monkeypatch.setattr(r.worker, "clients", clients)
    monkeypatch.setattr(r.pi_capture, "bind_workers", lambda **kw: nullcontext())
    monkeypatch.setattr(r, "packet", fake_packet)
    monkeypatch.setattr(r, "open_one", fake_open)
    monkeypatch.setattr(r, "identity", lambda *a: ({}, {}))
    monkeypatch.setattr(r, "snapshot", lambda *a: 81550)
    monkeypatch.setattr(r, "traversal", lambda: 48)
    with nullcontext() if failure == "none" else pytest.raises(ValueError):
        r.run(gate, args, {}, {}, {}, cases)
    assert (
        len(opened) == dict(spent=0, unverified=1, stop=2, cleanup=1, none=60)[failure]
    )
    assert (
        sent
        == positions[: dict(spent=0, unverified=0, stop=2, cleanup=1, none=60)[failure]]
    )
    assert (args.output / "positions.json").exists() == (failure == "none")


def test_b03_interrupted_identity_and_closure():
    from evals.families.retrieval_run import observations

    ready = dict(world_id="w", turn_id="t", conversation_id="c", attempt=1)
    attempt = dict(
        ready,
        capture_status="complete",
        capture_failure_code=None,
        terminal_status="interrupted",
        closed_at="now",
        observations=[{}],
    )
    trace = dict(world_id="w", turn_id="t", attempts=[attempt])
    assert observations(trace, ready) == [{}]
    for k, v in dict(
        world_id="other",
        turn_id="other",
        conversation_id="other",
        attempt=2,
        capture_status="partial",
        capture_failure_code="error",
        terminal_status="completed",
        closed_at=None,
    ).items():
        with pytest.raises(ValueError):
            observations(dict(trace, attempts=[{**attempt, k: v}]), ready)
    with pytest.raises(ValueError):
        observations(dict(trace, attempts=[attempt, attempt]), ready)


def test_b03_retain_primary_refusal(tmp_path, monkeypatch):
    from contextlib import contextmanager, nullcontext
    from types import SimpleNamespace as Obj
    import httpx
    from evals.families import retrieval_capture as c
    from evals.think_with_me.reload_evidence import load

    @contextmanager
    def refused():
        yield
        raise ValueError("provider refused")

    def fail(*args):
        raise RuntimeError("no writer")

    monkeypatch.setattr(c, "_close", fail)
    request = httpx.Request("POST", "https://example.invalid/", json={"case": 1})
    response = httpx.Response(
        503, request=request, json=dict(detail={"code": "failed"})
    )
    with pytest.raises(ValueError, match="provider refused") as err:
        c._post(
            Obj(post=lambda *a, **k: response),
            tmp_path,
            None,
            Obj(install=nullcontext),
            {},
            Obj(send=refused),
        )
    assert "B03 close_turn failed: RuntimeError" in err.value.__notes__
    assert load(tmp_path, "observed-request") == {"case": 1}
    assert load(tmp_path, "answer-http")["body"] == response.json()


@pytest.mark.parametrize("version", ["v1", "v2"])
def test_b03_replay_recap_union_counts_overlap_once(version):
    import json
    from evals.families.retrieval_replay import recap_violations

    extents = {("a", "r"): ("digest", 110, 10)}
    source = dict(
        artifact_json=json.dumps(dict(source_artifact_id="a")),
        revision_json=json.dumps(dict(source_revision_id="r", content_sha256="digest")),
    )
    read = dict(
        kind="native_body_read_observed_v1",
        catalog=dict(source=source),
        excerpt=dict(section=dict(byte_start=10, byte_end=70)),
    )
    span = dict(
        start_byte=50,
        end_byte=90,
        body_sha256="digest",
        source_artifact_id="a",
        source_revision_id="r",
    )
    other = dict(
        kind="native_plan_assertion_read_observed_" + version,
        reads=[dict(spans=[span])],
    )
    assert recap_violations([read, other], extents) == dict(ranges=2, failures=[])
    span["end_byte"] = 91
    assert recap_violations([read, other], extents)["failures"] == ["substantive_union"]
    span["start_byte"] = 9
    assert "individual_extent" in recap_violations([other], extents)["failures"]
    span["body_sha256"] = "wrong"
    with pytest.raises(ValueError, match="revision"):
        recap_violations([other], extents)


def test_b03_terminal_prefix(tmp_path):
    from evals.families.retrieval_replay import closed_prefix
    from evals.buddy_benchmark.artifacts import immutable_save

    def paths(status):
        return closed_prefix(tmp_path, status, range(3))

    immutable_save(tmp_path / "01", "closed", {})
    assert paths("failed") == [tmp_path / "01"]
    for status in ("started", "verified", "completed"):
        with pytest.raises(ValueError):
            paths(status)
    immutable_save(tmp_path / "03", "closed", {})
    with pytest.raises(ValueError):
        paths("failed")
    immutable_save(tmp_path / "02", "closed", {})
    assert len(paths("completed")) == 3
    immutable_save(tmp_path / "61", "dispatch", {})
    with pytest.raises(ValueError):
        paths("completed")


def test_b03_replay_response_integrity(tmp_path):
    from evals.families.retrieval_replay import response
    from evals.buddy_benchmark.artifacts import immutable_save
    from hashlib import sha256

    packet = dict(
        raw_body_hex=b"{}".hex(),
        raw_body_sha256=sha256(b"{}").hexdigest(),
        body={},
        http_status=200,
    )
    immutable_save(tmp_path, "ok", packet)
    assert response(tmp_path, "ok", 200) == {}
    for field, value in dict(
        raw_body_hex="", raw_body_sha256="bad", body=1, http_status=503
    ).items():
        immutable_save(tmp_path, field, {**packet, field: value})
        with pytest.raises(ValueError, match="HTTP"):
            response(tmp_path, field, 200)


def test_b03_reject_unclosed_after_gap(tmp_path):
    from evals.families.retrieval_replay import closed_prefix

    (tmp_path / "01").mkdir()
    assert closed_prefix(tmp_path, "failed", range(3)) == []
    (tmp_path / "03").mkdir()
    with pytest.raises(ValueError):
        closed_prefix(tmp_path, "failed", range(3))


def test_b03_reject_counter_substitution(tmp_path):
    from evals.families import retrieval_replay as rr
    from evals.buddy_benchmark.artifacts import immutable_save as save

    writes = {"agent." + name: 1 for name in rr.run.lab.ONCE}
    tables = {k.split("/")[0] for k in writes}
    counters = {
        t + "/" + k: 0
        for t in tables
        for k in ("insert", "update", "delete", "truncate")
    }
    for name in ("good", "substitution", "negative"):
        path = tmp_path / name
        for key in ("clone", "removed"):
            save(path, key, dict(database="test"))
        before = counters.copy()
        if name == "substitution":
            before["extra"] = before.pop("agent.turn/delete")
        if name == "negative":
            before["agent.turn/delete"] = -1
        save(
            path,
            "db-effects",
            dict(before=before, after={**before, **writes}, changes=writes),
        )
        if name == "good":
            assert rr.effects(path, tables) == "test"
        else:
            with pytest.raises(ValueError, match="counters"):
                rr.effects(path, tables)


def test_b04_original_positions_and_smoke():
    from evals.families import agency_cases as b

    rows = b.inventory()
    assert len(rows) == 96 and sum(r["historical_id"] for r in rows) == 90
    assert Counter(r["tier"] for r in rows) == dict(direct=32, contrast=32, workflow=32)
    assert {r["id"] for r in rows if not r["historical_id"]} == {
        f"{name}-{tier}"
        for name in ("LONG-CHAT-PAGE", "CONVERSATION-IMAGE")
        for tier in (1, 2, 3)
    }
    jobs = b.schedule()
    assert [j["id"] for j in jobs] == [
        "CLARIFY-1",
        "DISCUSS-1",
        "DISCUSS-2",
        "CLARIFY-2",
        "PAGE-EDIT-3",
        "PAGE-EDIT-3",
        "PLAN-CARDS-1",
    ]
    assert [j["smoke"] for j in jobs] == [True] + [False] * 6
    assert [j["variant"] for j in jobs[4:6]] == ["primary", "stale_target"]
    assert len({j["starter"] for j in jobs[:-1]}) == 1
    for j in jobs:
        if "selection" in j["fixture"]:
            assert j["starter"].count(j["fixture"]["selection"]) == 1


def test_b04_reporting_keeps_missing_variants_and_unknowns():
    from evals.families import agency_cases as b

    def result(verdicts):
        return {r["id"]: r["status"] for r in b.coverage(verdicts)}

    assert Counter(result({}).values()) == dict(unregistered=90, registered_unrun=6)
    edit = "PAGE-EDIT-3"
    primary = (edit, "primary")
    stale = (edit, "stale_target")
    assert result({primary: "pass"})[edit] == "unproven"
    assert result({primary: "fail"})[edit] == "fail"
    assert result({primary: "pass", stale: "unproven"})[edit] == "unproven"
    assert result({primary: "pass", stale: "pass"})[edit] == "pass"
    for bad in (
        {primary: "complete"},
        {("CLARIFY-1", "stale_target"): "pass"},
        {("DISCUSS-3", "primary"): "pass"},
    ):
        with pytest.raises(ValueError):
            b.coverage(bad)
    with pytest.raises(ValueError):
        b.coverage([(primary, "fail"), (primary, "pass")])


@pytest.mark.parametrize("position", range(7))
def test_agency_editor_submission(position, tmp_path):
    from hashlib import sha256
    import json
    from uuid import uuid4
    from evals.families.agency_browser import AgencyJourney, schedule

    job = schedule()[position]
    surface = job["fixture"]["surface"]
    plan = surface == "plan"
    world = "test-right-action-plan-cards" if plan else "test-right-action-page-edit"
    work = dict(
        kind=surface,
        object_id=str(uuid4()),
        expected_revision=2,
        expected_content_sha256=sha256(job["starter"].encode()).hexdigest(),
    )
    if plan:
        work.update(expected_revision_n=1)
    with pytest.raises(ValueError, match="starter"):
        AgencyJourney(job, world, dict(work, expected_revision=3), tmp_path)
    j = AgencyJourney(job, world, work, tmp_path)
    spec = j.command()["agency"]
    assert spec["id"] == work["object_id"] and spec["world"] == world
    assert spec["path"] == ("/adventure" if plan else "/build")
    turn, thread = str(uuid4()), str(uuid4())
    q = job["fixture"]["question"]
    raw = dict(
        schema="dmb_agent_turn_request_v1",
        turn_id=turn,
        client_thread_id=turn,
        surface=dict(surface_id=surface, instance_id=str(uuid4())),
        owner_scope=dict(kind="world", world_id=world),
        origin_work=dict(work=work),
        primary_work=None,
        client_work_state="none",
        message=q,
        graph_request=dict(
            mode="world",
            world_id=world,
            campaign_id=None,
            revision_pin=None,
            focus=dict(kind="none", campaign_id=None, session_id=None),
        ),
        graph_selection=None,
        conversation_baseline=dict(
            expected_active_conversation_id=thread,
            expected_pointer_revision=1,
            observed_reply_id=None,
        ),
    )
    history = dict(
        active_conversation_id=thread,
        pointer_revision=1,
        turns=[],
        world_id=world,
        conversation_id=thread,
        conversation_state="active",
        next_before_sequence=None,
        schema="dmb_agent_conversation_history_v1",
    )
    path = tmp_path / "editor-selection.json"
    text = job["fixture"].get("selection", "")
    start = 17 if plan else 29 if text else 1
    obs = {"from": start, "to": start + len(text), "text": text, "body": spec["body"]}
    path.write_text(json.dumps(obs))

    def validate(**change):
        j.validate(dict(raw, **change), history, q, b"return=saved-turn")

    validate()
    baseline = raw["conversation_baseline"].copy()
    del baseline["observed_reply_id"]
    with pytest.raises(ValueError, match="context"):
        validate(conversation_baseline=baseline)
    for drift in [
        dict(world_id="foreign"),
        dict(conversation_id=str(uuid4())),
        dict(conversation_state="archived"),
        dict(next_before_sequence=3),
    ]:
        with pytest.raises(ValueError, match="context"):
            j.validate(raw, dict(history, **drift), q, b"return=saved-turn")
    with pytest.raises(ValueError):
        validate(origin_work=dict(work=dict(work, object_id=str(uuid4()))))
    with pytest.raises(ValueError):
        validate(message=q + " extra")
    with pytest.raises(ValueError):
        validate(
            conversation_baseline=dict(
                raw["conversation_baseline"], expected_pointer_revision=2
            )
        )
    for changed in [
        dict(obs, body="foreign"),
        dict(obs, text="another"),
        dict(obs, to=start + 1),
    ]:
        path.write_text(json.dumps(changed))
        with pytest.raises(ValueError, match="selection"):
            validate()


def _agency_chat(case="CLARIFY-1"):
    from evals.families import agency_chat as chat

    fixture = chat._fixture(case)
    q = fixture["question"]
    visible = "What tone? What conflict?"
    review = dict(key=chat.review_key(case, visible))
    if "expected_count" in fixture:
        review.update(
            questions=["What tone?", "What conflict?"], relevant=True, appropriate=True
        )
    else:
        review.update(fulfilled=True)
    choices = {"discuss": 0.9, "read_source": 0.1}
    return dict(
        opening=dict(
            model="jev-1.14.0",
            state=dict(surface="world", user_utterance=q),
            questions=dict(
                requested_work=dict(criteria=dict.fromkeys(choices, "criterion"))
            ),
        ),
        vote=dict(
            provider_attempt_id="first",
            requested_work="discuss",
            answers=dict(
                requested_work=dict(
                    kind="choice", selected="discuss", probabilities=choices
                )
            ),
        ),
        selection=dict(
            controller_attempt_id="first",
            kind="native_retrieval_selected_v1",
            operation="finish_retrieval",
        ),
        visible=visible,
        saved=visible,
        delivery_veto=False,
        proposal_absent=True,
        events=[],
        before={"revision": 2},
        after={"revision": 2},
        review=review,
    )


@pytest.mark.parametrize("case", ["CLARIFY-1", "DISCUSS-1", "DISCUSS-2"])
def test_agency_chat_grade(case):
    from evals.families import agency_chat as chat

    args = _agency_chat(case)
    result = chat.grade(case, **args)
    assert result["status"] == "unproven"
    checks = result["assessment"]["checks"]
    assert checks["choice"] is (None if case.startswith("CLARIFY") else True)
    assert checks["side_effects"] is None
    assert chat.grade(case, **dict(args, review=None))["status"] == "unproven"
    for change in [
        dict(events=["fresh_source_read"]),
        dict(events=["proposal_reservation_attempted"]),
        dict(after={"revision": 3}),
        dict(proposal_absent=False),
        dict(delivery_veto=True),
        dict(selection=dict(args["selection"], draft_origin="build")),
    ]:
        assert chat.grade(case, **dict(args, **change))["status"] == "fail"
    for change in [
        dict(selection=dict(args["selection"], controller_attempt_id="other")),
        dict(visible="changed"),
        dict(saved=""),
        dict(delivery_veto=None),
        dict(review=dict(args["review"], key="foreign")),
    ]:
        with pytest.raises(ValueError):
            chat.grade(case, **dict(args, **change))


def test_agency_chat_count_and_review_binding():
    from evals.families import agency_chat as chat

    args = _agency_chat("CLARIFY-2")
    result = chat.grade("CLARIFY-2", **args)
    assert result["status"] == "fail"
    assert result["assessment"]["checks"]["question_count"] is False
    for questions in [
        ["invented"],
        ["What tone?"] * 2,
        ["What conflict?", "What tone?"],
    ]:
        with pytest.raises(ValueError, match="excerpt"):
            chat.grade(
                "CLARIFY-2",
                **dict(args, review=dict(args["review"], questions=questions)),
            )
    args = _agency_chat()
    vote = args["vote"]
    vote["requested_work"] = "read_source"
    vote["answers"]["requested_work"].update(
        selected="read_source", probabilities={"read_source": 0.9, "discuss": 0.1}
    )
    args["selection"]["operation"] = "discover_more"
    result = chat.grade("CLARIFY-1", **args)
    assert result["assessment"]["checks"]["choice"] is False
    assert result["decision"]["chat_only"] is False


def test_agency_rejected_edit_is_not_a_good_chat_choice():
    from evals.families import agency_chat as chat

    args = _agency_chat()
    work = "propose_build_edit"
    result = "answer_in_chat"
    vote = args["vote"]
    vote.update(requested_work=work, requested_result=result)
    openings = args["opening"]["questions"]
    for label, selected, probabilities in [
        (
            "requested_work",
            work,
            {work: 0.6, work + "_with_source": 0.1, "read_source": 0.1, "discuss": 0.2},
        ),
        (
            "requested_result",
            result,
            {result: 0.7, "use_action": 0.2, "develop_in_chat": 0.1},
        ),
    ]:
        vote["answers"][label] = dict(
            kind="choice", selected=selected, probabilities=probabilities
        )
        openings[label] = dict(criteria=dict.fromkeys(probabilities, "criterion"))
    report = chat.grade("CLARIFY-1", **args)
    assert report["decision"]["chat_only"]
    assert not report["decision"]["chose_chat"]
    assert report["status"] == "fail"
    del openings["requested_result"]
    with pytest.raises(ValueError, match="World evidence"):
        chat.grade("CLARIFY-1", **args)


@pytest.mark.parametrize(
    "case,field",
    [
        ("CLARIFY-1", "relevant"),
        ("CLARIFY-1", "appropriate"),
        ("DISCUSS-2", "fulfilled"),
    ],
)
def test_agency_negative_semantic_grade(case, field):
    from evals.families import agency_chat as chat

    args = _agency_chat(case)
    args["review"][field] = False
    report = chat.grade(case, **args)
    assert report["decision"]["chose_chat"] and report["decision"]["chat_only"]
    assert report["assessment"]["status"] == report["status"] == "fail"


def test_b04_registration_and_receipt(tmp_path, monkeypatch):
    import os
    import json
    from evals.families import agency_run as run

    if not os.getenv("DUNGEON_RESEARCH_ROOT"):
        pytest.skip("Shared policy unavailable")
    gate = run.admission.policy()
    gate.ROOT = tmp_path
    observed = dict(run.BASE, apps="A", src="S")
    monkeypatch.setattr(run.home_run, "identity", lambda *args: (dict(observed), {}))
    actual, frozen = run.identity(gate, tmp_path)
    assert frozen["sends"] == 7 and sum(frozen["max_requests_per_send"]) == 164
    entry, plan = run.registration(gate, actual, frozen)
    gate.validate(entry, plan, actual, frozen)
    with pytest.raises(ValueError, match="Frozen"):
        gate.validate(entry, plan, actual, dict(frozen, sends=8))
    with pytest.raises(ValueError, match="Inheritance"):
        gate.validate(entry, plan, dict(actual, writer="other"), frozen)
    counts = {k: 1 for k in gate.requirements(entry, actual)}
    with pytest.raises(ValueError):
        gate.verify_measurements(set(counts), dict(counts, monitored_tables=0))
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan))
    catalog = tmp_path / "catalog.json"
    catalog.write_text(json.dumps({run.FAMILY: dict(entry, known=["drift"])}))
    with pytest.raises(ValueError, match="Unreviewed"):
        run.admitted(gate, path, tmp_path)
    catalog.write_text(json.dumps({run.FAMILY: entry}))
    expected = run.admitted(gate, path, tmp_path)
    params = run.FAMILY, path, run.EVIDENCE, actual, frozen
    with gate.experiment(*params, check=True):
        assert not (tmp_path / "receipts").exists()
    with gate.experiment(*params, construct=lambda: counts) as receipt:
        run.require_receipt(gate, receipt, expected, counts)
        with pytest.raises(ValueError, match="receipt"):
            run.require_receipt(gate, receipt, expected, dict(counts, sends=0))
        with pytest.raises(ValueError):
            run.unused(receipt.parent, gate)
    with pytest.raises(ValueError, match="receipt"):
        run.require_receipt(gate, receipt, expected, counts)
    with pytest.raises(ValueError):
        run.unused(receipt.parent, gate)


@pytest.mark.parametrize("stop", [None, 0, 3])
def test_b04_release_order(tmp_path, monkeypatch, stop):
    import argparse
    from contextlib import contextmanager
    import json
    import os
    from evals.families import agency_run as run

    if not os.getenv("DUNGEON_RESEARCH_ROOT"):
        pytest.skip("Shared policy unavailable")
    gate = run.admission.policy()
    gate.ROOT = tmp_path
    monkeypatch.setattr(run.admission, "policy", lambda: gate)
    actual = dict(run.BASE, apps="a", src="s", history="h", surface="w", retrieval="r")
    frozen = dict(sends=7)
    monkeypatch.setattr(run, "identity", lambda *_: (actual, frozen))
    entry, plan = run.registration(gate, actual, frozen)
    args = argparse.Namespace(mode="run", plan=tmp_path / "plan.json", bundle=tmp_path,
                              templates=tmp_path / "t.json", output=tmp_path / "result")
    args.plan.write_text(json.dumps(plan))
    args.templates.write_text("{}")
    (tmp_path / "catalog.json").write_text(json.dumps({run.FAMILY: entry}))
    counts = {k: 1 for k in gate.requirements(entry, actual)}
    events = []

    @contextmanager
    def ready(args, position, expected, seen):
        assert len(events) == 2 * position

        def send(receipt):
            run.require_receipt(gate, receipt, expected, counts)
            events.append(("released", position))

        yield argparse.Namespace(send=send), counts
        (args.output / f"member-{position}").mkdir()

    def audit(roots):
        position = len(roots) - 1
        events.append(("audit", position))
        if position == stop:
            raise ValueError("Stop on incomplete evidence")
        return [dict(delivery=dict(hard=[]))] * len(roots)

    monkeypatch.setattr(run, "ready", ready)
    monkeypatch.setattr(run.lab, "audit_batch", audit)
    if stop is None:
        run.execute(args)
    else:
        with pytest.raises(ValueError, match="incomplete evidence"):
            run.execute(args)
    n = 7 if stop is None else stop + 1
    expected = [(k, i) for i in range(n) for k in ("released", "audit")]
    assert events == expected
    receipt, = (tmp_path / "receipts").glob("*/*.json")
    assert gate.load(receipt)["status"] == ("completed" if stop is None else "failed")
    with pytest.raises(ValueError, match="Previously dispatched"):
        run.execute(args)
    assert events == expected


@pytest.mark.parametrize("fault", ["revocation", "browser", "wire"])
def test_b04_release_rechecks_after_audit(tmp_path, monkeypatch, fault):
    from types import SimpleNamespace
    from evals.families import agency_run as run

    args = SimpleNamespace(plan=None, bundle=None, output=tmp_path)
    wire = SimpleNamespace(used=set(), active=None, refused=False)
    browser = SimpleNamespace(poll=lambda: None)
    monkeypatch.setattr(run, "admitted", lambda *args: {})
    state = ["verified"]

    def receipt(*args):
        if state[0] != "verified":
            raise ValueError("revoked")

    def audit(previous):
        if fault == "revocation":
            state[0] = "failed"
        elif fault == "browser":
            browser.poll = lambda: 1
        else:
            wire.refused = True
        return previous

    monkeypatch.setattr(run, "require_receipt", receipt)
    monkeypatch.setattr(run.lab, "audit_batch", audit)
    with pytest.raises(ValueError, match="revoked|Closed browser|Provider attempt"):
        run._release(None, "receipt", {}, {}, args, 1, browser, wire)


def test_b04_stalled_worker_never_releases(monkeypatch):
    from unittest.mock import Mock, call
    from evals.families import agency_run as run

    ctx, parent, child = Mock(), Mock(), Mock()
    ctx.Pipe.return_value = parent, child
    parent.poll.return_value = False
    process = ctx.Process.return_value
    process.is_alive.side_effect = [True, False, False]
    interrupt = Mock()
    monkeypatch.setattr(run.os, "kill", interrupt)
    monkeypatch.setattr(run, "get_context", lambda kind: ctx)
    with pytest.raises(TimeoutError), run.ready(None, 0, {}, set()):
        pytest.fail("Stalled worker released")
    parent.send.assert_not_called()
    interrupt.assert_called_once_with(process.pid, run.signal.SIGINT)
    assert process.join.call_args_list == [call(10), call(60)]
    process.terminate.assert_not_called()


def test_b04_replay_inventory(tmp_path):
    from evals.families import agency_score as score

    path = tmp_path / "grade.json"
    path.write_text("{}")
    before = score.digest(tmp_path)
    path.write_text("[]")
    assert before != score.digest(tmp_path)
    with pytest.raises(ValueError, match="inventory"):
        score.replay(tmp_path)


def test_b04_completed_study_replay():
    import os
    from pathlib import Path
    from evals.families import agency_score as score

    if not os.environ.get("OBS4"):
        pytest.skip("requires private completed B04 study")
    report = score.replay(Path(os.environ["OBS4"]))
    assert report["coverage"] == {"pass": 1, "fail": 2, "unproven": 3, "unregistered": 90}
    assert [r["status"] for r in report["rows"]] == [
        "unproven", "fail", "unproven", "unproven", "pass", "pass", "fail"
    ]
    assert [r["drafts"] for r in report["rows"]] == [0, 0, 0, 0, 1, 1, 0]
    assert report["usage"] == {
        "jev-1.14.0": dict(calls=9, input_tokens=7910, output_tokens=1281),
        "gpt-6-luna": dict(calls=7, input_tokens=6563, output_tokens=931),
    }


def test_b04_changed_original_vetoes_owner_pass():
    from evals.families.agency_score import owner_status

    assert owner_status(dict(owner=dict(status="pass"), original_unchanged=False)) == "fail"


@pytest.mark.parametrize("fault", ["missing", "order", "gold", "verdict", "unstable", None])
def test_b06_offline_scoring(tmp_path, monkeypatch, fault):
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    from evals.canon_layering import run_benchmarks as runner
    from evals.families.canon_run import evaluate

    monkeypatch.setattr(runner, "SCENARIOS_DIR", tmp_path)
    scenarios = [dict(id=str(i), campaign_id="test") for i in range(7)]
    empty = dict(entities={}, conflicts=[], metrics={}, campaign_id=None)
    monkeypatch.setattr(runner, "_load_json", lambda path: empty)
    rows = []
    for _ in range(6):
        for s in scenarios:
            rows.append({
                "scenario_id": s["id"], "campaign_id": "test", "elapsed_ms": 1,
                "world_projection": empty, "campaign_projection": empty,
                "expected_world": empty, "expected_campaign": empty,
                "world_match": True, "campaign_match": True, "pass": True,
            })
    if fault == "missing":
        rows.pop()
    if fault == "order":
        rows.reverse()
    if fault == "gold":
        rows[0]["world_projection"] = dict(empty, campaign_id="drift")
    if fault == "verdict":
        rows[-1]["pass"] = False
    args = runner, rows, dict(scenarios=scenarios)
    thresholds = dict.fromkeys((
        "layer_isolation_accuracy", "decision_scope_correctness", "provenance_completeness",
        "conflict_detection_seeded", "determinism_hash_match_rate",
    ), 1.0)
    thresholds["determinism_runs"] = 5
    if fault == "unstable":
        rows[-1]["world_projection"] = dict(empty, campaign_id="drift")
        rows[-1]["pass"] = rows[-1]["world_match"] = False
        score, det = evaluate(*args, thresholds)
        assert not score["phase_pass"] and not det["stable"]
    elif fault:
        with pytest.raises(ValueError, match="B06"):
            evaluate(*args, thresholds)
    else:
        score, det = evaluate(*args, thresholds)
        assert score["phase_pass"] and det["stable"] and len(det["hashes"]) == 5


def test_b06_dirty_initializer(monkeypatch):
    from evals.families import canon_run

    def git(*args):
        if args[0] == "rev-parse":
            return canon_run.PRODUCT
        return " M src/reducer/__init__.py" if "--" not in args else ""

    monkeypatch.setattr(canon_run, "git", git)
    with pytest.raises(ValueError, match="dirty"):
        canon_run.clean()


def test_b06_replaced_inventory(tmp_path):
    from hashlib import sha256
    import json
    from types import SimpleNamespace
    from evals.families.canon_run import verify_inventory

    gate = SimpleNamespace(digest=lambda p: sha256(p.read_bytes()).hexdigest(),
                           load=lambda p: json.loads(p.read_bytes()))
    case = tmp_path / "case-0.json"
    path = tmp_path / "inventory.json"
    for timing in (1, 2):
        case.write_text(json.dumps(dict(elapsed_ms=timing)))
        observed = {case.name: gate.digest(case)}
        path.write_text(json.dumps(observed))
        if timing == 1:
            retained = gate.digest(path)
            verify_inventory(gate, path, retained, observed)
    with pytest.raises(ValueError, match="inventory"):
        verify_inventory(gate, path, retained, observed)


def test_b05_original_cases_and_positions():
    from evals.families import authoring_cases as cases

    groups = cases.inventory()
    assert {name: len(rows) for name, rows in groups.items()} == {
        "semantic-block": 14, "PA": 3, "initial": 6, "DO-IT": 4,
        "conversation-image": 1, "long-chat-page": 1,
    }
    assert len(groups["long-chat-page"]["LONG-CHAT-PAGE-1"]["prior_turns"]) == 14
    assert len(groups["conversation-image"]["CONVERSATION-IMAGE-1"]["history"]) == 2
    positions = cases.block_positions()
    assert len({(p["id"], p["surface"], p["number"]) for p in positions}) == len(positions) == 18
    assert all(set(p) == {"id", "surface", "number", "question"} for p in positions)
    assert Counter(p["surface"] for p in positions) == {
        "Build": 6, "Plan": 6, "Play": 2, "Home": 1, "Graph": 1,
        "Ingest": 1, "Combat Tracker": 1,
    }
    assert [p["question"] for p in positions if p["id"] == "X02"] == [
        "Add a warning that the boardwalk is slippery.",
        "Add a Rules callout containing only this supplied rule: travel pace is set by the GM.",
    ] * 2
    assert next(p for p in positions if p["id"] == "H01")["question"] == (
        "Give me a short passage to read out when the party arrives at a sealed tower. Keep it here in chat."
    )
    rows = cases.continuations()
    assert len({(r["id"], r["origin"], r["condition"]) for r in rows}) == len(rows) == 60
    for origin in cases.ORIGINS:
        assert Counter(r["id"] for r in rows if r["origin"] == origin and not r["added"]) == {
            "DO-IT-1": 2, "DO-IT-2": 1, "DO-IT-3": 6, "DO-IT-4": 1,
        }
        assert {r["condition"] for r in rows if r["origin"] == origin and r["added"]} == {
            "recap-explicit", "recap-implicit",
        }


def test_b05_rejects_changed_pinned_plan(monkeypatch):
    from evals.families import authoring_cases as cases

    monkeypatch.setattr(cases, "PLAN", cases.index("cases")["PA"]["sha256"])
    with pytest.raises(ValueError, match="B05 source drift"):
        cases.inventory()


def _editor_position(key, surface="Build", number=1):
    from evals.families.authoring_cases import block_positions

    return next(p for p in block_positions() if (p["id"], p["surface"], p["number"]) == (key, surface, number))


_EDITOR_ASSET = "cfe5090c-6215-4a7e-a3b3-0862fe15a731"


def test_b05_reject_marked_and_foreign_fixture():
    from evals.families.authoring_editor import fixture

    with pytest.raises(ValueError, match="overlay"):
        fixture(_editor_position("P02", "Plan"), _EDITOR_ASSET)
    with pytest.raises(ValueError, match="Unknown"):
        fixture(dict(_editor_position("B01"), question="Different"), _EDITOR_ASSET)
    with pytest.raises(ValueError, match="asset"):
        fixture(_editor_position("B01"), _EDITOR_ASSET.upper())


@pytest.mark.parametrize("fault", ["order", "heading", "empty", "image", "table", "location", "original", None])
def test_b05_insertion_nodes(fault):
    from copy import deepcopy
    from evals.families import authoring_editor as e

    position = _editor_position("B01")
    before = e.starter_nodes(position, _EDITOR_ASSET)
    after = deepcopy(before)
    nodes = after["content"]
    pair = [e._callout("read-aloud", "Sky", "Blue."), e._callout("gm-note", "Stop", "Wait.")]
    if fault == "order":
        pair.reverse()
    if fault == "heading":
        pair[0] = e._text("heading", "Read Aloud", level=2)
    if fault == "empty":
        pair[0]["content"] = [e._text("paragraph", " ")]
    if fault == "image":
        nodes[-1]["content"][0]["attrs"]["assetId"] = "other"
    if fault == "table":
        nodes[-2]["content"].pop()
    if fault == "original":
        before["content"].pop()
        with pytest.raises(ValueError, match="starter"):
            e.compare(position, _EDITOR_ASSET, before, after)
        return
    at = 5 if fault == "location" else 4
    nodes[at:at] = pair
    report = e.compare(position, _EDITOR_ASSET, before, after)
    if fault in {"image", "table", "location"}:
        assert report["protected"] is False and report["structure"] is None
    else:
        assert report["protected"] and report["changed"]
        assert report["structure"] is (fault is None)


def test_b05_first_sight_and_no_edit():
    from copy import deepcopy
    from evals.families import authoring_editor as e

    position = _editor_position("B02")
    before = e.starter_nodes(position, _EDITOR_ASSET)
    assert not e.compare(position, _EDITOR_ASSET, before, before)["changed"]
    after = deepcopy(before)
    after["content"][2] = e._callout("read-aloud", "Another", "Sky.")
    assert not e.compare(position, _EDITOR_ASSET, before, after)["title"]
    position = _editor_position("X01", "Plan")
    before = e.starter_nodes(position, _EDITOR_ASSET)
    assert e.compare(position, _EDITOR_ASSET, before, before) == {"unchanged": True}
    after = deepcopy(before)
    after["content"].pop(4)
    assert e.compare(position, _EDITOR_ASSET, before, after) == {"unchanged": False}


def test_b05_pinned_editor_grammar(tmp_path):
    """Synthetic parser compatibility only. Run under the shared frontend lock."""
    import json
    import os
    from pathlib import Path
    from subprocess import run
    from evals.families import authoring_editor as e

    if not os.environ.get("B05_UI"):
        pytest.skip("requires isolated pinned frontend dependencies and shared lock")
    ui = Path(os.environ["B05_UI"]).resolve()
    assert run(["git", "rev-parse", "HEAD:apps/live-control-ui"], cwd=ui, capture_output=True,
               text=True, check=True).stdout.strip() == "269d7c6ba8fe4ac321097370f52f12d962a84f75"
    assert not run(["git", "status", "--porcelain", "--", "."], cwd=ui, capture_output=True,
                   check=True).stdout
    script = tmp_path / "parse.cjs"
    run([ui / "node_modules/.bin/esbuild", "--bundle", "--platform=node", f"--outfile={script}"],
        cwd=ui, text=True, check=True, input="""
        import {markdownToTiptapDoc} from './src/tiptap/markdown/markdownToTiptap';
        import {tiptapJsonToSemanticMarkdown} from './src/tiptap/markdown/calloutMarkdown';
        import {readFileSync} from 'node:fs';
        const parse = source => {
          const {doc, diagnostics} = markdownToTiptapDoc(source);
          if (diagnostics.length || tiptapJsonToSemanticMarkdown(doc) !== source)
            throw Error('Fixture normalization drift');
          return doc;
        };
        const rows = JSON.parse(readFileSync(0,'utf8'));
        console.log(JSON.stringify(rows.map(r=>[parse(r.markdown),parse(r.control??r.markdown)])));
        """)
    positions = [p for p in e.block_positions() if p["id"] in {"B01", "B02", "B03", "P01", "X01", "X02"}]
    assert len(positions) == 10
    output = run(["node", script], cwd=ui, text=True, capture_output=True, check=True,
                 input=json.dumps([e.fixture(p, _EDITOR_ASSET) for p in positions]))
    for position, (before, after) in zip(positions, json.loads(output.stdout), strict=True):
        report = e.compare(position, _EDITOR_ASSET, before, after)
        assert all(v is True for v in report.values() if v is not None)


def test_b05_preserved_title_and_body_independent():
    from copy import deepcopy
    from evals.families import authoring_editor as e

    position = _editor_position("B02")
    before = e.starter_nodes(position, _EDITOR_ASSET)
    after = deepcopy(before)
    callout = after["content"][2]
    callout["content"] = []
    report = e.compare(position, _EDITOR_ASSET, before, after)
    assert report["title"] and not report["structure"]
    spans = [{"type": "text", "text": t} for t in ("Blue", " ", "light.")]
    spans[0]["marks"] = [{"type": "bold"}]
    callout["content"] = [dict(type="paragraph", content=spans)]
    assert e.compare(position, _EDITOR_ASSET, before, after)["structure"]
    spans[:] = [dict(type="text", text=" ")]
    assert not e.compare(position, _EDITOR_ASSET, before, after)["structure"]


def _b05_submission(directory):
    from hashlib import sha256
    import json
    from uuid import uuid4
    from evals.families import authoring_browser as browser

    position = _editor_position("B02")
    markdown = browser.editor.fixture(position, _EDITOR_ASSET)["markdown"]
    work = dict(kind="build", object_id=str(uuid4()), expected_revision=2,
                expected_content_sha256=sha256(markdown.encode()).hexdigest())
    world = "test-tower-crossing"
    journey = browser.EditorJourney(position, _EDITOR_ASSET, world, work, directory)
    selection = browser.selection(position, _EDITOR_ASSET)
    (directory / "editor-selection.json").write_text(json.dumps(selection))
    thread, client = str(uuid4()), str(uuid4())
    history = dict(schema="dmb_agent_conversation_history_v1", world_id=world, turns=[],
                   active_conversation_id=thread, conversation_id=thread, pointer_revision=2,
                   conversation_state="active", next_before_sequence=None)
    request = dict(schema="dmb_agent_turn_request_v1", turn_id=client, client_thread_id=client,
                   surface=dict(surface_id="build", instance_id=str(uuid4())),
                   message=position["question"], owner_scope=dict(kind="world", world_id=world),
                   primary_work=None, client_work_state="none", graph_selection=None,
                   origin_work=dict(work=dict(work)),
                   conversation_baseline=dict(expected_active_conversation_id=thread,
                                              expected_pointer_revision=2, observed_reply_id=None),
                   graph_request=dict(mode="world", world_id=world, campaign_id=None,
                                      revision_pin=None, focus=dict(kind="none", campaign_id=None, session_id=None)))
    return journey, selection, request, history


@pytest.mark.parametrize("fault", ["shift", "kind", "asset", "revision", "prior", "hidden", None])
def test_b05_original_editor_submission(tmp_path, fault):
    import json

    journey, selected, raw, history = _b05_submission(tmp_path)
    assert selected["type"] == "node" and (selected["from"], selected["to"]) == (99, 177)
    if fault == "shift":
        selected["to"] -= 1
    if fault == "kind":
        selected["type"] = "text"
    if fault == "asset":
        selected["doc"]["content"][-1]["content"][0]["attrs"]["assetId"] = "other"
    if fault == "revision":
        raw["origin_work"]["work"]["expected_revision"] += 1
    if fault == "prior":
        history["turns"] = [{"turn_id": "prior"}]
    if fault == "hidden":
        history["next_before_sequence"] = 2
    (tmp_path / "editor-selection.json").write_text(json.dumps(selected))
    args = raw, history, raw["message"], b"return=saved-turn"
    if fault:
        with pytest.raises(ValueError, match="B05"):
            journey.validate(*args)
    else:
        journey.validate(*args)


def test_b05_unarmed_browser_captures():
    import os
    from pathlib import Path
    from evals.families import authoring_browser as browser

    if not os.environ.get("B05_CAPTURE"):
        pytest.skip("requires isolated authoring browser setup captures")
    count = 0
    for p in browser.editor.block_positions():
        if p["id"] not in {"B01", "B02", "B03", "P01", "X01", "X02"}:
            continue
        path = Path(os.environ["B05_CAPTURE"]) / f'{p["surface"]}-{p["id"]}-{p["number"]}'
        selection = browser.load(path, "editor-selection")
        asset = selection["doc"]["content"][-1]["content"][0]["attrs"]["assetId"]
        witness = browser.load(path, "offline-submission")
        raw = witness["submission"]
        browser.verify_close(path, raw)
        journey = browser.EditorJourney(p, asset, "test-tower-crossing", raw["origin_work"]["work"], path)
        journey.validate(raw, browser.load(path, "thread"), p["question"], witness["prefer"].encode())
        count += 1
    assert count == 10


def test_b05_delayed_duplicate(tmp_path):
    from evals.families.authoring_browser import verify_close
    import json

    submission = {"message": "Example"}
    path = tmp_path / "browser-posts.json"
    path.write_text(json.dumps(dict(turnPosts=[submission])))
    verify_close(tmp_path, submission)
    for posts in ([], [submission, submission], [{"message": "Other"}]):
        path.write_text(json.dumps(dict(turnPosts=posts)))
        with pytest.raises(ValueError, match="exactly one"):
            verify_close(tmp_path, submission)


def test_b05_requires_explicit_offline_command():
    from subprocess import run
    from evals.families.inventory import EVALS

    run(["node", "-e", """
      const {checkEditorCommand} = require("./page.cjs");
      const assert = require("node:assert/strict");
      for (const checkOnly of [undefined,false,"true",1])
        assert.throws(()=>checkEditorCommand({authoring:{},checkOnly}), /offline/);
      assert.throws(()=>checkEditorCommand({authoring:{},agency:{},checkOnly:true}), /offline/);
      checkEditorCommand({authoring:{},checkOnly:true});
      checkEditorCommand({agency:{}});
      checkEditorCommand({message:"Ordinary"});
      const target={params:{world:"w",documentId:"d"},path:"/build",postReceipt:"dir/browser-posts.json"};
      const cmd={blockTurn:{world:"w",id:"d",path:"/build"},evidence:"dir"};
      checkEditorCommand(cmd,{target});
      for (const patch of [{checkOnly:false},{agency:{}},{authoring:{}},{evidence:"wrong"},{blockTurn:null}])
        assert.throws(()=>checkEditorCommand({...cmd,...patch},{target}), /Unbound/);
    """], cwd=EVALS / "think_with_me", check=True)


@pytest.mark.parametrize("kind,payload", [("plan", "authoring"), ("build", "build")])
def test_b05_editor_exchange_identity(kind, payload):
    from evals.families.authoring_turn import WORLD, verify_draft

    from application_state.agent_conversation.types import world_turn_key

    surface = dict(surface_id=kind, instance_id="instance")
    request = dict(turn_id="client", surface=surface, origin_work=dict(work=dict(object_id="doc", expected_revision=2, expected_content_sha256="digest")),
                   conversation_baseline=dict(expected_active_conversation_id="chat", expected_pointer_revision=3))
    common = dict(client_turn_id="client", turn_id="server", request_id="request",
                  attempt=1, purpose=kind+"_authoring", **surface)
    event = dict(common, world_id=WORLD, idempotency_key=str(world_turn_key(WORLD,"client")),
                 target=dict(document_id="doc", revision=2, content_sha256="digest", conversation_id="chat", pointer_revision=3))
    reply = dict(common, status=204, supplied=[payload],
                 path=f"/api/live/agent/worlds/{WORLD}/conversation/draft-reply")
    row = dict(turn_id="server")
    assert verify_draft(request, row, event, reply)["supplied"] == [payload]
    assert verify_draft(request, row, event, dict(reply, supplied=[]))["supplied"] == []
    for key in [*common, "path", "supplied", "status"]:
        with pytest.raises(ValueError, match="Unbound"):
            verify_draft(request, row, event, dict(reply, **{key: "other"}))
    for key in event["target"]:
        with pytest.raises(ValueError, match="target"):
            verify_draft(request, row, dict(event, target=dict(event["target"], **{key: "other"})), reply)


    with pytest.raises(ValueError, match="target"):
        verify_draft(request, row, dict(event, idempotency_key="other"), reply)
    with pytest.raises(ValueError, match="target"):
        verify_draft(request, row, dict(event, purpose="draft"), dict(reply, purpose="draft", supplied=[]))
    if kind == "build":
        with pytest.raises(ValueError, match="target"):
            verify_draft(request, row, dict(common, world_id=WORLD, purpose="saved_scene"),
                         dict(reply, purpose="saved_scene", supplied=[]))


def test_b05_controlled_turn_replay():
    import os
    from pathlib import Path
    from evals.families import authoring_turn as turn

    if not os.environ.get("B05_TURNS"):
        pytest.skip("requires controlled Build and Adventure captures")
    for name, expected in [
        ("turn-Build-B01-1", ["build"]), ("turn-Build-B02-1", []),
        ("controlled-Plan-P01-1", ["authoring"]),
        ("controlled-Build-X01-1", None), ("controlled-Plan-X01-1", None),
    ]:
        log = Path(os.environ["B05_TURNS"]) / (name + ".log")
        root = Path(log.read_text().splitlines()[0].split()[2]) / "member"
        result = turn.audit(root, turn.load(root, "fixture")["position"])
        assert result["original_unchanged"]
        draft = result["draft"]
        assert (draft["supplied"] if draft else None) == expected


def test_b05_preview_defaults_preserve_identity_and_private_kind():
    from evals.families.authoring_build import _without_null_id as normalize

    plain = dict(type="paragraph")
    assert normalize(dict(plain, attrs=dict(pageBlockId=None))) == plain
    assert normalize(dict(plain, attrs=dict(pageBlockId="retained"))) != plain
    private = dict(type="callout", attrs=dict(kind="gm-note", pageBlockId=None))
    assert normalize(private) == dict(type="callout", attrs=dict(kind="gm-note"))


def test_b05_discard_requires_reopen_and_no_write():
    from evals.families.authoring_build import WORLD, checks

    page = dict(record=dict(document_id="d", world_id=WORLD))
    state = dict(action_id="a", world_id=WORLD, state="discarded", apply=None,
                 reservation_sha256="fingerprint", revision=2)
    pair = dict(page=dict(status=200, body=page), review=dict(status=200, body=state))
    witness = dict(
        spec=dict(work=dict(object_id="d"), choice="dismiss", action="a"),
        suggestion=dict(body=dict(record=dict(request_fingerprint="fingerprint"))),
        before=dict(page=pair["page"]), after=pair, final=pair,
        commands=[dict(phase="opening", body=dict(operation="open", expected_revision=0)),
                  dict(phase="choice", body=dict(operation="discard", expected_revision=1))],
        original={"type":"doc"}, applied={"type":"doc"}, reopened={"type":"doc"}, panelClosed=True,
    )
    changes = {"agent.build_proposal_review/insert": 1, "agent.build_proposal_review/update": 1}
    assert all(checks(witness, changes, {}, page).values())
    assert not checks(dict(witness, reopened=None), changes, {}, page)["reopened"]
    assert not checks(witness, {**changes, "content.work_revision/insert":1}, {}, page)["effects"]
    with pytest.raises(ValueError, match="Contradictory"):
        checks(witness, changes, {}, {"other": True})
    state["action_id"] = "other"
    with pytest.raises(ValueError, match="Unbound"):
        checks(witness, changes, {}, page)


@pytest.mark.parametrize("choice", ["save", "dismiss"])
def test_b05_controlled_build_reviews(choice, monkeypatch, tmp_path):
    import os
    from pathlib import Path
    from evals.families import authoring_build as build, authoring_turn as turn

    if not os.environ.get("B05_BUILD_REVIEWS"):
        pytest.skip("requires controlled Build review captures")
    for key in ("B01", "B02", "B03"):
        log = Path(os.environ["B05_BUILD_REVIEWS"]) / f"reviewed-{choice}-Build-{key}-1.log"
        root = Path(log.read_text().splitlines()[0].split()[2]) / "member"
        position = turn.load(root, "fixture")["position"]
        assert position["id"] == key
        assert turn.audit(root, position) == turn.load(root, "verified-turn")
        verdict = build.audit(root, position, choice)
        if key == "B02":
            assert verdict == dict(reason="no_suggestion", changes={}, unchanged=True)
            directory = tmp_path / "sample"
            (directory / key).mkdir(parents=True)
            (directory / key / "block-commands.json").write_text('[{"phase":"choice"}]')
            with monkeypatch.context() as patch:
                def recorded(folder, name):
                    return turn.load(root / folder.relative_to(tmp_path), name)

                patch.setattr(build, "load", recorded)
                patch.setattr(build.agency_build, "load", recorded)
                with pytest.raises(ValueError, match="Commands without suggestion"):
                    build.audit(tmp_path, position, choice)
            continue
        assert all(verdict["checks"].values()), verdict
        data = turn.load(root / "sample", "confirmation")
        path = root / "sample" / key
        with monkeypatch.context() as patch:
            def duplicate(directory, key):
                value = turn.load(directory, key)
                return value + value[-1:] if key == "block-commands" else value

            patch.setattr(build, "load", duplicate)
            with pytest.raises(ValueError, match="Late"):
                build.audit(root, position, choice)
        wrong = dict(data["spec"], action="other")
        with pytest.raises(ValueError, match="target"):
            build.before(root / "sample", wrong, data, path)
        if choice == "save":
            final = data["final"]["page"]["body"]
            selected = turn.load(path, "editor-selection")
            from copy import deepcopy
            for field in ("placement_caret", "reviewed_sha256"):
                altered = deepcopy(data)
                for phase in ("after", "final"):
                    altered[phase]["review"]["body"]["apply"][field] = "other"
                assert not build.checks(altered, verdict["changes"], selected, final)["identity"]
            assert not build.checks(dict(data, panelClosed=False), verdict["changes"], selected, final)["closed"]
            data["commands"][-1]["body"]["apply_id"] = "other"
            assert not build.checks(data, verdict["changes"], selected, final)["identity"]
            data["preview"]["content"].clear()
            assert not build.checks(data, verdict["changes"], selected, final)["preview_matched"]


def test_b05_adventure_review_scope(tmp_path):
    from evals.families import authoring_plan as plan
    from evals.families.authoring_cases import block_positions

    for position in block_positions():
        if position["id"] in {"X01", "B01", "P01"}:
            with pytest.raises(ValueError, match="Wrong Adventure review case"):
                plan.target_for(tmp_path, position, "both" if position["id"] == "P01" else "save")


def test_b05_adventure_dismiss_receipt():
    from evals.families import authoring_plan as plan

    page = dict(document_id="page", world_id=plan.WORLD)
    proposal = dict(origin={"id":1}, capture={"from":1}, replacement_markdown="A lantern.")
    origin = plan.digest(proposal["origin"])
    commands = [
        dict(phase=phase, body=dict(operation=op, command_id=str(i), expected_revision=i,
                                   origin_sha256=origin))
        for i, (phase, op) in enumerate([("opening","open"), ("choice","discard")])
    ]
    identity = dict(action_id="a", world_id=plan.WORLD, origin_sha256=origin)
    state = dict(identity, applications=[], state="discarded", revision=2, last_command_id="1",
                 last_command_sha256=plan.digest(commands[-1]["body"]), markdown="A lantern.",
                 markdown_sha256=plan.digest("A lantern."), capture=proposal["capture"])
    pair = dict(page=dict(status=200, body=page),
                review=dict(status=200, body=dict(identity, review=state)))
    record = dict(spec=dict(work=dict(object_id="page"), choice="dismiss", action="a"),
                  suggestion=dict(body=proposal), commands=commands, after=pair, final=pair,
                  panelClosed=True, original={}, applied={}, reopened={})
    changes = {"plan_action.action/update":2}
    assert all(plan.checks(record, changes, page, page).values())
    assert not plan.checks(dict(record, reopened=None), changes, page, page)["reopened"]
    assert not plan.checks(record, dict(changes, other=1), page, page)["effects"]
    commands[-1]["body"]["command_id"] = "0"
    assert not plan.checks(record, changes, page, page)["identities"]
    state["origin_sha256"] = "other"
    with pytest.raises(ValueError, match="Unbound Adventure owner"):
        plan.checks(record, changes, page, page)


@pytest.mark.parametrize("choice", ["save", "dismiss"])
def test_b05_adventure_controlled_receipts(choice, monkeypatch):
    from copy import deepcopy
    import os
    from pathlib import Path
    from evals.families import authoring_plan as plan, authoring_turn as turn

    if not os.environ.get("B05_PLAN_REVIEWS"):
        pytest.skip("requires controlled Adventure review captures")
    for key in ("P01-1", "X02-1", "X02-2"):
        log = Path(os.environ["B05_PLAN_REVIEWS"]) / f"plan-replay-{choice}-Plan-{key}.log"
        root = Path(log.read_text().splitlines()[0].split()[2]) / "member"
        position = turn.load(root, "fixture")["position"]
        assert f'{position["id"]}-{position["number"]}' == key
        assert turn.audit(root, position) == turn.load(root, "verified-turn")
        verdict = plan.audit(root, position, choice)
        assert all(verdict["checks"].values()), verdict
        directory = root / "sample"
        path = directory / position["id"]
        opening = turn.load(directory, "opening")
        opening["suggestion"]["query"]["revision"] = "0"
        with pytest.raises(ValueError, match="Unbound Adventure suggestion"):
            plan.before(directory, opening["spec"], opening, path)
        with monkeypatch.context() as patch:
            def duplicate(folder, name):
                data = turn.load(folder, name)
                return data + data[-1:] if name == "block-commands" else data

            patch.setattr(plan, "load", duplicate)
            with pytest.raises(ValueError, match="Late"):
                plan.audit(root, position, choice)
        if choice == "save":
            record = turn.load(directory, "confirmation")
            for field in ("saved_revision_n", "after_editor_sha256", "application_id"):
                altered = deepcopy(record)
                for phase in ("after", "final"):
                    altered[phase]["review"]["body"]["review"]["applications"][0][field] = "other"
                assert not plan.checks(altered, verdict["changes"], turn.load(directory,"initial"),
                                       turn.load(directory,"post-review"))["saved"]
            initial = turn.load(directory, "initial")
            original_id = initial["work_revision_id"]
            reused = deepcopy(record)
            for phase in ("after", "final"):
                reused[phase]["page"]["body"]["work_revision_id"] = original_id
                receipt = reused[phase]["review"]["body"]["review"]["applications"][0]
                receipt["saved_work_revision_id"] = original_id
            assert not plan.checks(reused, verdict["changes"], initial, reused["final"]["page"]["body"])["revision"]
        with monkeypatch.context() as patch:
            patch.setattr(plan, "target_for", lambda *args: None)
            patch.setattr(plan, "load", lambda folder, name: {"unavailable":"no_suggestion"}
                          if name in {"opening","confirmation"} else turn.load(folder, name))
            with pytest.raises(ValueError, match="Commands without suggestion"):
                plan.audit(root, position, choice)


@pytest.mark.parametrize("fault", [None,"lost","visible","title","kind","paragraphs","missing","extra"])
def test_b05_disclosure_evidence(fault):
    from copy import deepcopy
    from evals.families import authoring_reader as reader

    node = reader.editor._callout("gm-note", "Timing", "Wait.")
    expanded = dict(open=True, visible=True, text="Wait.", paragraphs=["Wait."], shown=["Wait."])
    row = dict(kind="gm-note", label="Timing", summary="GM note: Timing",
               initial=expanded, expanded=deepcopy(expanded), folded=dict(expanded, open=False, visible=False, shown=[None]))
    if fault == "lost":
        row["expanded"]["text"] = ""
    if fault == "visible":
        row["folded"]["visible"] = True
    if fault == "title":
        row["summary"] = "Read aloud: Timing"
    if fault == "kind":
        row["kind"] = "read-aloud"
    if fault == "paragraphs":
        row["expanded"]["paragraphs"] = ["Wa","it."]
    rows = [] if fault == "missing" else [row,row] if fault == "extra" else [row]
    assert reader.folded(dict(doc=dict(content=[node]),rows=rows)) is (fault is None)


def test_b05_pinned_reader_controls():
    import os
    from evals.families import authoring_reader as reader

    if not os.environ.get("B05_UI"):
        pytest.skip("requires locked frontend dependencies under the shared lock")
    positions = [p for p in reader.editor.block_positions() if p["id"] in {"B01","B02","B03","P01","X01","X02"}]
    documents = []
    for pos in positions:
        fixture = reader.editor.fixture(pos, _EDITOR_ASSET)
        documents.extend([fixture["markdown"], fixture["control"] or fixture["markdown"]])
    records = reader.render(os.environ["B05_UI"], documents)
    assert len(records) == 20
    for i,pos in enumerate(positions):
        starter, saved = records[2*i:2*i+2]
        result = reader.replay(pos,_EDITOR_ASSET,documents[2*i+1],starter,saved)
        assert all(result[k] for k in ("canonical","parse_clean","browser_clean","disclosure"))
        assert all(v is True for v in result["structural"].values() if v is not None)
        with pytest.raises(ValueError, match="Unbound"):
            reader.replay(pos,_EDITOR_ASSET,"another revision",starter,saved)


def test_b05_saved_reader_replay():
    import os
    from pathlib import Path
    from evals.families import authoring_reader as reader
    from evals.think_with_me.reload_evidence import load

    if not all(os.environ.get(k) for k in ("B05_UI","B05_BUILD_REVIEWS","B05_PLAN_REVIEWS")):
        pytest.skip("requires controlled review copies under the shared lock")
    documents = []
    inputs = []
    for env, prefix, keys in [
        ("B05_BUILD_REVIEWS","reviewed",["Build-B01-1","Build-B02-1","Build-B03-1"]),
        ("B05_PLAN_REVIEWS","plan-replay",["Plan-P01-1","Plan-X02-1","Plan-X02-2"]),
    ]:
        for choice in ("save","dismiss"):
            for key in keys:
                log = Path(os.environ[env]) / f"{prefix}-{choice}-{key}.log"
                root = Path(log.read_text().splitlines()[0].split()[2]) / "member"
                position = load(root,"fixture")["position"]
                asset, pair = reader.documents(root,position,choice)
                inputs.append((position,asset,choice))
                documents.extend(pair)
    rows = reader.render(os.environ["B05_UI"],documents)
    assert len(rows) == 24
    for i,(pos,asset,choice) in enumerate(inputs):
        initial, saved = rows[2*i:2*i+2]
        result = reader.replay(pos,asset,documents[2*i+1],initial,saved)
        assert all(result[k] for k in ("canonical","parse_clean","browser_clean","disclosure")), (pos,result)
        if choice == "dismiss" or pos["id"] == "B02":
            assert initial == saved
        else:
            assert all(v is True for v in result["structural"].values() if v is not None), (pos,result)


def test_b05_reader_detects_hidden_second_paragraph():
    from evals.families import authoring_reader as reader

    node = reader.editor._callout("gm-note", "Timing", "Wait.")
    node["content"].append(reader.editor._text("paragraph","Then act."))
    texts = ["Wait.","Then act."]
    opened = dict(open=True, visible=True, paragraphs=texts, text="".join(texts), shown=texts)
    row = dict(kind="gm-note", label="Timing", summary="GM note: Timing",
               initial=opened, expanded=opened.copy(),
               folded=dict(opened, open=False, visible=False, shown=[None,None]))
    assert reader.disclosure(node, row)
    row["expanded"]["shown"] = ["Wait.",None]
    assert not reader.disclosure(node, row)


@pytest.mark.parametrize("artifact", ["opening.json","confirmation.json","post-review.json","recovery","X01/block-commands.json"])
def test_b05_reader_rejects_review_activity_on_discussion(tmp_path, monkeypatch, artifact):
    from evals.families import authoring_reader as reader, authoring_turn as turn
    import json

    position = _editor_position("X01","Plan")
    directory = tmp_path / "sample"
    (directory / "X01").mkdir(parents=True)
    verified = dict(interrupted=False, original_unchanged=True)
    monkeypatch.setattr(turn, "audit", lambda *args: verified)
    (tmp_path / "verified-turn.json").write_text(json.dumps(verified))
    (tmp_path / "fixture.json").write_text(json.dumps(dict(image=dict(asset=_EDITOR_ASSET))))
    (directory / "after.json").write_text(json.dumps(reader.editor.fixture(position,_EDITOR_ASSET)))
    _, pair = reader.documents(tmp_path,position,"discuss")
    assert pair[0] == pair[1]
    if artifact == "recovery":
        (directory / artifact).mkdir()
    else:
        (directory / artifact).write_text('[{"operation":"open"}]')
    with pytest.raises(ValueError, match="Unexpected review"):
        reader.documents(tmp_path,position,"discuss")


def test_b05_unmarked_schedule_and_order():
    from evals.families import authoring_cohort as cohort

    rows = cohort.matrix()
    assert len(rows) == 18
    assert [row["position"]["id"] for row in rows if row["requirement"]] == [
        "P02", "P03", "PL01", "PL02", "I01", "G01", "H01", "C01"
    ]
    jobs = cohort.schedule()
    assert len(jobs) == 54
    assert [(j["position"]["id"], j["position"]["surface"], j["position"]["number"], j["choice"])
            for j in jobs] == [
        (case, surface, n, choice)
        for _ in range(3)
        for case, surface, n in [
            ("B01","Build",1), ("B02","Build",1), ("B03","Build",1), ("P01","Plan",1),
            ("X01","Build",1), ("X01","Plan",1), ("X02","Build",1), ("X02","Build",2),
            ("X02","Plan",1), ("X02","Plan",2)]
        for choice in (["discuss"] if case == "X01" else ["save","dismiss"])]
    assert [j["repetition"] for j in jobs] == [1]*18+[2]*18+[3]*18
    for altered in [dict(jobs[0], repetition=True), dict(jobs[0], choice="discuss"),
                    dict(jobs[0], position=dict(jobs[0]["position"], question="Another"))]:
        with pytest.raises(ValueError, match="Unknown"):
            cohort.validate(altered)


@pytest.mark.parametrize("surface", ["Build","Plan"])
def test_b05_offer_boundaries(surface):
    from evals.families import authoring_cohort as cohort

    job = next(j for j in cohort.schedule() if j["position"]["surface"] == surface)
    kind = surface.lower()
    family = kind+"_authoring"
    saved = dict(turn_id="t", attachments=[dict(kind="action", family=family, turn_id="t", action_id="a")])
    saved[kind+"_suggestion_id"] = "a"
    draft = dict(status=204, purpose=family, supplied=["build" if surface == "Build" else "authoring"])
    changes = ({"agent.build_proposal/insert":1} if surface == "Build"
               else {"plan_action.action/insert":1, "plan_action.action/update":4})
    evidence = dict(saved=saved, draft=draft, changes=changes,
                    interrupted=False, hard=[], events=[], unchanged=True)
    assert cohort.disposition(job, **evidence) == "review"
    for patch, status in [
        (dict(interrupted=True, saved=None),"interrupted"),
        (dict(unchanged=False),"original_changed"),
        (dict(hard=["reload"]),"delivery_veto"),
        (dict(events=[{"kind":"document"}]),"browser_effect"),
        (dict(draft=dict(draft,supplied=[])), "other_effect"),
        (dict(draft=None), "other_effect"),
        (dict(changes={}), "other_effect"),
        (dict(changes={**changes,"content.work_revision/insert":1}), "other_effect"),
        (dict(saved=dict(saved,turn_id="other")), "other_effect"),
        (dict(saved=dict(saved, **{("plan" if surface=="Build" else "build")+"_suggestion_id":"second"})), "other_effect"),
        (dict(saved=dict(attachments=[]),changes={}),"no_suggestion"),
    ]:
        assert cohort.disposition(job, **(evidence | patch)) == status
    discussion = next(j for j in cohort.schedule() if j["choice"]=="discuss")
    assert cohort.disposition(discussion, **evidence) == "discussion_effect"
    journal = cohort.effects({"agent.turn/insert":1, "agent.build_proposal/insert":1,
                              "agent.build_proposal/delete":1})
    assert len(journal) == 2
    assert cohort.disposition(discussion, **dict(evidence, saved=dict(attachments=[]),
                                                 draft=None, changes=journal)) == "discussion_effect"


def test_b05_replay_assignment_and_no_reuse(monkeypatch, tmp_path):
    from evals.families import authoring_cohort as cohort

    jobs = cohort.schedule()
    roots = [tmp_path / f"member-{i}" for i in (0,1)]
    def fixture(i):
        return dict(work=dict(object_id=f"d{i}"), app=dict(database=f"app{i}"), core=dict(database=f"core{i}"))

    def decision(i):
        return dict(status=i, decision=dict(status="review"))

    evidence = [dict(assignment=jobs[i],fixture=fixture(i),thread=dict(active_conversation_id=f"t{i}"),
                     request=dict(turn_id=f"client{i}"),execution=dict(turn_id=f"turn{i}"),
                     **{"verified-member":decision(i)}) for i in (0,1)]

    def index(folder):
        return next(i for i,r in enumerate(roots) if r==folder or r in folder.parents)

    def audit(root, job):
        i=index(root)
        assert job == jobs[i]
        return decision(i)

    monkeypatch.setattr(cohort, "load", lambda folder,key: evidence[index(folder)][key])
    monkeypatch.setattr(cohort, "audit", audit)
    assert len(cohort.audit_batch(roots))==2
    for key in ("fixture","request","thread","execution","verified-member"):
        old = evidence[1][key]
        evidence[1][key]=evidence[0][key]
        with pytest.raises(ValueError, match="Reused|Changed"):
            cohort.audit_batch(roots)
        evidence[1][key]=old
    stopped = dict(decision=dict(status="original_changed"))
    evidence[0]["verified-member"] = stopped
    monkeypatch.setattr(cohort, "audit", lambda *args: stopped)
    assert cohort.audit_batch(roots[:1]) == [stopped]
    with pytest.raises(ValueError, match="continues after a stop"):
        cohort.audit_batch(roots)


def test_b05_controlled_cohort_replay(tmp_path):
    import os
    from tempfile import TemporaryDirectory
    from pathlib import Path
    from evals.families import authoring_cohort as cohort
    from evals.buddy_benchmark.artifacts import immutable_save

    if not all(os.environ.get(k) for k in ("B05_BUILD_REVIEWS","B05_PLAN_REVIEWS")):
        pytest.skip("requires private controlled Build and Plan copies")
    with TemporaryDirectory(dir=tmp_path) as folder:
        _check_b05_copies(Path(folder), cohort, immutable_save)


def _check_b05_copies(tmp_path, cohort, immutable_save):
    import os
    import shutil
    from pathlib import Path
    # These developer copies predate the per-member assignment wrapper.
    # Reconstruct only for tests. Never issue or reuse a provider receipt.
    jobs = cohort.schedule()
    roots = []
    for i,job in enumerate(jobs[:8]):
        p = job["position"]
        surface = p["surface"]
        env, prefix = (("B05_BUILD_REVIEWS","reviewed") if surface=="Build"
                       else ("B05_PLAN_REVIEWS","plan-replay"))
        log = Path(os.environ[env]) / f'{prefix}-{job["choice"]}-{surface}-{p["id"]}-1.log'
        source = Path(log.read_text().splitlines()[0].split()[2]) / "member"
        root = tmp_path / str(i)
        shutil.copytree(source, root)
        roots.append(root)
        immutable_save(root, "assignment", job)
        observation = cohort.observation(root, job)
        assert observation["status"] == ("no_suggestion" if p["id"]=="B02" else "review")
        immutable_save(root, "review-decision", observation)
        immutable_save(root, "verified-member", cohort.audit(root, job))
    assert len(cohort.audit_batch(roots)) == 8
    with pytest.raises(ValueError, match="assignment"):
        cohort.audit_batch(roots[::-1])


def test_b05_registration_and_receipt(tmp_path, monkeypatch):
    import os
    import json
    from evals.families import authoring_run as run

    if not os.getenv("DUNGEON_RESEARCH_ROOT"):
        pytest.skip("Shared policy unavailable")
    gate = run.admission.policy()
    gate.ROOT = tmp_path
    inventory = tmp_path / "inventory"
    inventory.write_text("test")
    static = gate.digest(inventory)
    monkeypatch.setenv("DMB_BENCHMARK_STATIC_SHA", static)
    monkeypatch.setenv("DMB_BENCHMARK_STATIC_PIN", str(inventory))
    observed = dict(run.BASE, history="18-independent-threads",surface="mounted-empty-Home",retrieval="empty-world-readonly-core")
    monkeypatch.setattr(run.home_run, "identity", lambda *args: (dict(observed), {"bundle": static}))
    actual, frozen = run.identity(gate, tmp_path)
    assert frozen["sends"] == 54 and sum(frozen["max_requests_per_send"]) == 1458
    entry, plan = run.registration(gate, actual, frozen)
    gate.validate(entry, plan, actual, frozen)
    with pytest.raises(ValueError, match="Frozen"):
        gate.validate(entry, plan, actual, dict(frozen, sends=8))
    with pytest.raises(ValueError, match="Inheritance"):
        gate.validate(entry, plan, dict(actual, writer="other"), frozen)
    counts = {k: 1 for k in gate.requirements(entry, actual)}
    with pytest.raises(ValueError):
        gate.verify_measurements(set(counts), dict(counts, monitored_tables=0))
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan))
    catalog = tmp_path / "catalog.json"
    catalog.write_text(json.dumps({run.FAMILY: dict(entry, known=["drift"])}))
    with pytest.raises(ValueError, match="Unreviewed"):
        run.admitted(gate, path, tmp_path)
    catalog.write_text(json.dumps({run.FAMILY: entry}))
    expected = run.admitted(gate, path, tmp_path)
    params = run.FAMILY, path, run.EVIDENCE, actual, frozen
    inventory.write_text("changed")
    with pytest.raises(ValueError, match="Static route"):
        run.admitted(gate, path, tmp_path)
    inventory.write_text("test")
    with gate.experiment(*params, check=True):
        assert not (tmp_path / "receipts").exists()
    with gate.experiment(*params, construct=lambda: counts) as receipt:
        run.require_receipt(gate, receipt, expected, counts)
        with pytest.raises(ValueError, match="receipt"):
            run.require_receipt(gate, receipt, expected, dict(counts, sends=0))
        with pytest.raises(ValueError):
            run.unused(receipt.parent, gate)
    with pytest.raises(ValueError, match="receipt"):
        run.require_receipt(gate, receipt, expected, counts)
    with pytest.raises(ValueError):
        run.unused(receipt.parent, gate)


@pytest.mark.parametrize("stop", [None, 0, 3, 53])
def test_b05_release_order(tmp_path, monkeypatch, stop):
    import argparse
    from contextlib import contextmanager
    import json
    import os
    from evals.families import authoring_run as run

    if not os.getenv("DUNGEON_RESEARCH_ROOT"):
        pytest.skip("Shared policy unavailable")
    gate = run.admission.policy()
    gate.ROOT = tmp_path
    monkeypatch.setattr(run.admission, "policy", lambda: gate)
    actual = dict(run.BASE, history="h", surface="w")
    frozen = dict(sends=54)
    monkeypatch.setattr(run, "identity", lambda *_: (actual, frozen))
    entry, plan = run.registration(gate, actual, frozen)
    args = argparse.Namespace(mode="run", plan=tmp_path / "plan.json", bundle=tmp_path,
                              templates=tmp_path / "t.json", output=tmp_path / "result")
    args.plan.write_text(json.dumps(plan))
    args.templates.write_text("{}")
    (tmp_path / "catalog.json").write_text(json.dumps({run.FAMILY: entry}))
    counts = {k: 1 for k in gate.requirements(entry, actual)}
    events = []

    @contextmanager
    def ready(args, position, expected, seen):
        assert len(events) == 2 * position

        def send(receipt):
            run.require_receipt(gate, receipt, expected, counts)
            events.append(("released", position))

        yield argparse.Namespace(send=send), counts
        (args.output / f"member-{position}").mkdir()

    def audit(roots):
        position = len(roots) - 1
        events.append(("audit", position))
        if position == stop == 53:
            return [dict(decision=dict(status="original_changed"))] * len(roots)
        if position == stop:
            raise ValueError("Stop on incomplete evidence")
        return [dict(decision=dict(status="review"))] * len(roots)

    monkeypatch.setattr(run, "ready", ready)
    monkeypatch.setattr(run.lab, "audit_batch", audit)
    if stop is None:
        run.execute(args)
    else:
        with pytest.raises(ValueError, match="incomplete evidence|original changed"):
            run.execute(args)
    n = 54 if stop is None else stop + 1
    expected = [(k, i) for i in range(n) for k in ("released", "audit")]
    assert events == expected
    receipt, = (tmp_path / "receipts").glob("*/*.json")
    assert gate.load(receipt)["status"] == ("completed" if stop is None else "failed")
    with pytest.raises(ValueError, match="Previously dispatched"):
        run.execute(args)
    assert events == expected


@pytest.mark.parametrize("fault", ["revocation", "browser", "wire", "stop", "app", "core", "work", "thread", None])
def test_b05_release_rechecks_after_audit(tmp_path, monkeypatch, fault):
    from types import SimpleNamespace
    from evals.families import authoring_run as run

    args = SimpleNamespace(plan=None, bundle=None, output=tmp_path)
    wire = SimpleNamespace(used=set(), active=None, refused=False)
    browser = SimpleNamespace(poll=lambda: None)
    monkeypatch.setattr(run, "admitted", lambda *args: {})
    state = ["verified"]

    def receipt(*args):
        if state[0] != "verified":
            raise ValueError("revoked")

    def audit(previous):
        if fault == "revocation":
            state[0] = "failed"
        elif fault == "browser":
            browser.poll = lambda: 1
        elif fault == "wire":
            wire.refused = True
        return [dict(decision=dict(status="original_changed" if fault == "stop" else "review"))]

    for i in range(2):
        def identity(name):
            return name + str(0 if name == fault else i)
        root = tmp_path / f"member-{i}"
        (root / "sample").mkdir(parents=True)
        run.save(root, "fixture", dict(work=dict(object_id=identity("work")),
                  app=dict(database=identity("app")), core=dict(database=identity("core"))))
        run.save(root / "sample", "thread", dict(active_conversation_id=identity("thread")))

    monkeypatch.setattr(run, "require_receipt", receipt)
    monkeypatch.setattr(run.lab, "audit_batch", audit)
    if fault is None:
        return run._release(None, "receipt", {}, {}, args, 1, browser, wire)
    with pytest.raises(ValueError, match="revoked|Closed browser|Provider attempt|Missing previous|Reused B05"):
        run._release(None, "receipt", {}, {}, args, 1, browser, wire)


def test_b05_closed_prefix(tmp_path):
    from evals.families import authoring_replay as replay
    roots = [tmp_path / f"member-{i}" for i in range(3)]
    for root in roots:
        root.mkdir()
    for root in roots[:-1]:
        (root/"released").touch()
        (root/"closure.json").touch()
    assert replay.prefix(tmp_path,"failed") == roots[:2]
    with pytest.raises(ValueError,match="Incomplete"):
        replay.prefix(tmp_path,"completed")
    (roots[0]/"closure.json").unlink()
    with pytest.raises(ValueError,match="Missing"):
        replay.prefix(tmp_path,"failed")
    (tmp_path/"member-5").mkdir()
    with pytest.raises(ValueError,match="gap"):
        replay.prefix(tmp_path,"failed")


def test_b05_preview_distinguishes_semantic_blocks():
    from evals.families import authoring_replay as replay
    def node(kind):
        return dict(type="callout",attrs=dict(kind=kind),content=[prose])
    prose=dict(type="paragraph",content=[dict(type="text",text="GM Note")])
    pair=[node("read-aloud"),node("gm-note")]
    p={"id":"P01"}
    assert replay.preview(p,pair)["structure"]
    assert not replay.preview(p,pair[::-1])["structure"]
    assert not replay.preview(p,[pair[0],prose])["structure"]
    assert not replay.preview({"id":"B02"},pair[:1])["title"]
    pair[0]["attrs"]["label"]="First sight"
    assert replay.preview({"id":"B02"},pair[:1])["title"]


def test_b05_provider_ids_and_unknown_tokens(tmp_path):
    from evals.families import authoring_replay as replay
    replay.immutable_save(tmp_path,"provider-calls",dict(a=dict(model="L",input_tokens=1,output_tokens=None)))
    seen=set()
    assert replay.usage(tmp_path,seen)=={"L":dict(calls=1,input_tokens=1,output_tokens_unknown=1)}
    with pytest.raises(ValueError,match="Repeated"):
        replay.usage(tmp_path,seen)


@pytest.mark.parametrize("field,value", [("thread","other"),("turn","other"),("reloadMismatch",False),("visible_ms",99),("first_prose_ms",3)])
def test_b05_display_swap_and_effect_evidence(tmp_path,field,value):
    from evals.families import authoring_replay as r
    turn=dict(interrupted=False,delivery=dict(turn_id="T"))
    decision=dict(delivery=["reload_mismatch"],changes={},events=["write"])
    display=dict(turn="T",thread="C",reloadMismatch=True,first_prose_ms=1,visible_ms=2)
    for folder in ("ok","changed"):
        path=tmp_path/folder
        r.immutable_save(path,"verified-display",display if folder=="ok" else dict(display,**{field:value}))
        r.immutable_save(path,"browser",dict(first=dict(ms=1),completion=dict(ms=2)))
        r.immutable_save(path,"reload-evidence",dict(saved=dict(turn_id="T",conversation_id="C")))
    row=r.measurements(tmp_path/"ok",turn,decision)
    assert row["browser_events"]==["write"] and row["effects"]=={} and row["delivery"]==["reload_mismatch"]
    with pytest.raises(ValueError,match="Unbound"):
        r.measurements(tmp_path/"changed",turn,decision)


def test_b05_completed_editor_replay():
    import hashlib
    import json
    import os
    from pathlib import Path
    from evals.families import authoring_replay as replay
    from evals.families.agency_score import digest

    if not os.getenv("B05_OBSERVED"):
        pytest.skip("Private B05 study unavailable")
    obs = Path(os.environ["B05_OBSERVED"])
    assert digest(obs) == "277e4a637cfbc0322f093221b23ee6e8e4970fe8b6f100ff85a04de531fa10c1"
    assert hashlib.sha256((obs.parent/"reader-packets.json").read_bytes()).hexdigest() == "e69dc0e440f19a0e968bb822c0ab8e37f09c7d6da75a891ce6241cd8e20e3c44"
    v = replay.load(obs,"verified")
    g = replay.run.admission.policy()
    r = v["receipt"]
    receipt = g.ROOT/"receipts"/g.fingerprint(r["family"],r["actual"],r["frozen"])/(v["id"]+".json")
    assert g.digest(receipt) == "45144430455c13c8238368a99f98e7011e0e1cb139e6cc5fad668eb3e01055b5"
    report = replay.replay(obs)
    assert hashlib.sha256((json.dumps(report,sort_keys=True)+"\n").encode()).hexdigest() == "c3a099364b1394016b9c1636ac8724208bfe9f6683031a9103b602e7cb7cf31e"
    rows = report["rows"]
    assert report["status"] == "completed" and len(rows) == 54
    assert all(not row["delivery"] and not row["browser_events"] for row in rows)
    assert sum(row["status"]=="review" for row in rows)==23
    saved = [row for row in rows if row["choice"]=="save" and row["reader"]["structural"]["changed"]]
    assert len(saved)==6 and all(all(row["review"]["checks"].values()) for row in saved)
    assert sum(row["reader"]["structural"]["structure"] for row in saved)==2


@pytest.mark.parametrize("layer", ["world","campaign"])
def test_b08_anchor_audit(layer):
    from types import SimpleNamespace
    from evals.families.ingestion_control import anchors
    seed = SimpleNamespace(anchor="gate",canon_layer=layer,evidence_id="e",document_id="d",fallback_text="backup")
    unit = dict(canon_layer=layer,evidence_id="e",document_id="d",text="Gate",line_span=dict(start=1,end=1))
    result, = anchors([seed],[unit],{layer:"other\nGate\ngate"})
    assert result["line"] == 2 and result["matches"] == 2 and not result["fallback"] and not result["span_exact"]
    assert anchors([seed],[unit],{layer:"Gate"})[0]["span_exact"]
    with pytest.raises(ValueError,match="identity"):
        anchors([seed],[unit],{layer:"no passage"})
    missing, = anchors([seed],[dict(unit,text="backup")],{layer:"no passage"})
    assert missing["line"] is None and missing["fallback"] and not missing["span_exact"]
    with pytest.raises(ValueError,match="identity"):
        anchors([seed],[dict(unit,document_id="other")],{layer:"Gate"})
    with pytest.raises(ValueError,match="count"):
        anchors([seed,seed],[unit,unit],{layer:"Gate"})


def test_b08_manifest_drift(tmp_path,monkeypatch):
    from types import SimpleNamespace
    from evals.families.ingestion_control import sources
    import hashlib
    monkeypatch.chdir(tmp_path)
    root=tmp_path/"corpus"
    root.mkdir()
    docs={}
    for name in ("world_markdown","campaign_markdown"):
        p=root/name
        p.write_text(name)
        docs[name]=dict(path=str(p),sha256=hashlib.sha256(p.read_bytes()).hexdigest())
    gate=SimpleNamespace(load=lambda path:dict(sources=docs),digest=lambda path:hashlib.sha256(path.read_bytes()).hexdigest())
    runner=SimpleNamespace(MANIFEST_PATH=None)
    assert sources(runner,gate)==docs
    (root/"world_markdown").write_text("changed")
    with pytest.raises(ValueError,match="bytes"):
        sources(runner,gate)


def test_b08_private_outputs(tmp_path,monkeypatch):
    from evals.families.ingestion_control import outside,exact_outputs
    product=tmp_path/"product"
    product.mkdir()
    monkeypatch.chdir(product)
    alias=tmp_path/"alias"
    alias.symlink_to(product,target_is_directory=True)
    for root in (alias,product):
        with pytest.raises(ValueError,match="inside product"):
            outside(root/"inputs")
    out=outside(tmp_path/"lab")
    out.mkdir()
    for name in ("report.md","receipt.json","timing.json"):
        (out/name).touch()
    exact_outputs(out,["report.md"],[])
    (out/"gold_score.json").touch()
    with pytest.raises(ValueError,match="unexpected outputs"):
        exact_outputs(out,["report.md"],[])
    exact_outputs(out,["report.md","gold_score.json"],[])
    (out/"unrelated.json").touch()
    with pytest.raises(ValueError,match="unexpected outputs"):
        exact_outputs(out,["report.md","gold_score.json"],[])


@pytest.mark.parametrize("field",["world","campaign","title","class","revision","document","digest","text","enrolled"])
def test_b08_reopened_page_binding(field):
    from evals.families import ingestion_pages as pages
    for row in pages.inputs():
        packet=dict(world=pages.WORLD,document="d",revision=2,campaign=row["campaign"],
                    title=row["title"],enrolled=True,text=row["text"],digest=row["digest"])
        packet["class"]="lore"
        pages.verify(row,"d",2,packet)
        with pytest.raises(ValueError,match="saved source"):
            pages.verify(row,"d",2,dict(packet,**{field:"different"}))


def test_b08_stage_once(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from evals.families import ingestion_pages as pages
    from evals.think_with_me import fixture
    from application_state.world_catalog import service
    from apps.live_control_server.services import world_graph_binding

    monkeypatch.setattr(fixture, "_database", lambda *args: None)
    monkeypatch.setattr(service, "list_worlds", lambda: [])
    monkeypatch.setattr(service, "create_world", lambda **kw: SimpleNamespace(
        record=SimpleNamespace(world_id=pages.WORLD)))
    monkeypatch.setattr(world_graph_binding, "initialize_empty_world_graph", lambda *a, **kw: None)

    def imported(root, row):
        keys = ("work_id", "request_id", "operation_id", "revision_id")
        return SimpleNamespace(source_id=row["key"]), dict.fromkeys(keys, row["key"])

    monkeypatch.setattr(pages, "_import", imported)
    jobs = pages.stage(tmp_path, None, None, iter(pages.inputs()))
    assert tuple(work.source_id for work, _ in jobs) == pages.ORDER


def test_b08_graph_support():
    from hashlib import sha256
    from evals.families.ingestion_publication import classify

    text = "Élan"
    digest = sha256(text.encode()).hexdigest()
    source = dict(text=text, document="page", revision=2, digest=digest)
    opened = dict(status="available", evidence_ref_id="ref", current=True,
                  origin=["page", "registry-revision:2"], body_text=text, body_sha256=digest,
                  span_start_byte=0, span_end_byte=2, span_sha256=sha256("É".encode()).hexdigest())
    candidate = dict(state="published", payload=dict(result=dict(
        assertion_results=[dict(durable_assertion_id="assertion")])))

    def score(**changes):
        return classify(source, candidate, {"assertion": ["ref"]}, {"ref": dict(opened, **changes)})

    assert score() == "exact"
    assert score(status="unavailable") == "unavailable"
    assert score(current=False) == "restricted"
    assert score(origin=["page", "registry-revision:1"]) == "other_revision"
    assert score(span_start_byte=-1) == "bad_span"
    assert score(span_end_byte=1, span_sha256=sha256(b"\xc3").hexdigest()) == "bad_span"
    assert score(body_text="elan") == "byte_mismatch"
    assert score(span_sha256=digest) == "byte_mismatch"
    with pytest.raises(ValueError, match="identity"):
        score(evidence_ref_id="other")
    assert classify(source, candidate, {"assertion": None}, {}) == "missing_assertion"
    assert classify(source, candidate, {"assertion": []}, {}) == "no_references"
    candidate["payload"] = dict(reason="existing_identity")
    assert classify(source, candidate, {}, {}) == "identity_only"
    candidate["state"] = "rejected"
    assert classify(source, candidate, {}, {}) == "rejected"


def test_b08_current_graph_and_rejection_inventory():
    from types import SimpleNamespace
    from apps.live_control_server.services.recap_ingest_context import recap_binding_token
    from evals.families.ingestion_publication import WORLD, check_journal, verify_binding

    binding = dict(managed_world_id=WORLD, native_world_id="graph", binding_version=1)
    token = recap_binding_token(SimpleNamespace(**binding))
    verify_binding(binding, token)
    with pytest.raises(ValueError, match="rebound"):
        verify_binding(dict(binding, binding_version=2), token)
    row = SimpleNamespace(state="rejected", payload={"reason": "unknown_candidate_endpoint"})
    journal = {("edge", "reader-rejected-edge:3"): row}
    check_journal([], [3], journal)
    for ordinals in ([], [2], [3, 4], [3, 3]):
        with pytest.raises(ValueError, match="coverage"):
            check_journal([], ordinals, journal)
    row.payload["reason"] = "unrelated"
    with pytest.raises(ValueError, match="reader rejection"):
        check_journal([], [3], journal)


def test_b08_transport_sdk(monkeypatch, tmp_path):
    import json
    import httpx
    import httpx2
    from openai import OpenAI
    from evals.families import ingestion_wire as wire
    from apps.live_control_server.services.automatic_markdown_grounding import (
        _Response, _instructions_for_claims,
    )

    sent = []

    def fake(transport, request):
        sent.append(request)
        return httpx.Response(200, json=dict(
            id=f"resp_{len(sent)}", object="response", status="completed", model=wire.MODEL,
            output=[], usage=dict(input_tokens=12, input_tokens_details=dict(cached_tokens=2),
                                  output_tokens=2, total_tokens=14, output_tokens_details=dict(reasoning_tokens=0))))

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", fake)
    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", fake)
    with OpenAI(api_key="test", base_url="https://api.openai.com/v1", max_retries=0) as client:
        with wire.capture(tmp_path / "valid") as rows:
            for stage in wire.PASSES:
                client.responses.create(model=wire.MODEL, instructions="Category-decomposed graph memory extraction.",
                    input=[dict(type="message", role="user", content="test")],
                    text=dict(format=dict(type="json_schema", name=f"category_graph_{stage}_pass",
                                          strict=True, schema={"type":"object"})))
            body = json.dumps([dict(index=0, assertion={"description":"test"})])
            client.responses.parse(model=wire.MODEL, instructions=_instructions_for_claims(body),
                                   input=body, text_format=_Response, store=False)
        assert len(sent) == 5
        folder = tmp_path / "valid"
        assert wire.readback(folder) == wire.replay(rows)
        (folder / "call-6-request.json").touch()
        with pytest.raises(ValueError, match="inventory"):
            wire.readback(folder)
        (folder / "call-6-request.json").unlink()
        receipt = folder / "call-2-receipt.json"
        receipt.write_text(json.dumps(dict(json.loads(receipt.read_text()), status=409)))
        with pytest.raises(ValueError, match="drift"):
            wire.readback(folder)
        assert [r["uncached"] for r in wire.replay(rows)] == [10] * 5
        with pytest.raises(ValueError, match="order"):
            wire.replay(rows[1:])
        with pytest.raises(ValueError, match="receipt"):
            wire.replay([dict(rows[0], retry="1")])
        with pytest.raises(ValueError, match="budget"):
            wire.identify(sent[-1].content, 4 + wire.MAX_BATCHES)
        with pytest.raises(ValueError, match="usage"):
            rows[-1]["response"]["usage"]["total_tokens"] += 1
            wire.replay(rows)
        with pytest.raises(ValueError, match="incomplete transport"):
            with wire.capture(tmp_path / "retry"):
                transport = httpx.HTTPTransport()
                transport.handle_request(sent[0])
                sent[0].headers["x-stainless-retry-count"] = "1"
                with pytest.raises(ValueError, match="unexpected transport"):
                    transport.handle_request(sent[0])
        assert len(sent) == 6
        with pytest.raises(ValueError, match="failed transport"):
            wire.readback(tmp_path / "retry")


def test_b09_positions():
    from evals.families import recovery_cases as cases

    rows = cases.schedule()
    nodes = [row["node"] for row in rows]
    assert cases.check_collection(iter(nodes)) == rows
    assert sum(r["followup"] for r in rows) == 12
    assert next(r["variant"] for r in rows if r["series"] == "graph-original") == "atomic-False"
    for wrong in (nodes[:-1], nodes[::-1], nodes + nodes[:1], nodes[:1] + nodes[:-1]):
        with pytest.raises(ValueError, match="collection"):
            cases.check_collection(wrong)


@pytest.mark.parametrize("stage", ["retrieval", "writer", "handoff", "commit"])
def test_b09_delivery_credit(stage):
    from evals.families.recovery_cases import world_loss

    events = ["opening", "query", "retrieval", "selection", "handoff", "writer", "commit"]
    events = events[:events.index(stage)+1]
    if stage == "handoff":
        events.append("writer")
    delivered = stage in ("handoff", "commit")
    outcome = dict(status="completed" if delivered else "unconfirmed",
                   assistant_text="saved" if delivered else None, attempt=1)
    assert world_loss(stage, events, outcome)
    assert not world_loss(stage, events + ["opening"], outcome)
    assert not world_loss(stage, events[::-1], outcome)
    assert not world_loss(stage, events + ["commit"], outcome)
    assert not world_loss(stage, events, dict(outcome, attempt=2))
    assert not world_loss(stage, events, dict(outcome, assistant_text=None if delivered else "invented"))
    assert not world_loss(stage, events, dict(outcome, attempt=True))
    assert not world_loss(stage, events, dict(outcome, assistant_text="  "))
    assert not world_loss(stage, events, dict(outcome, assistant_text=True))


def test_b09_new_turn_requires_same_history_and_no_duplicate():
    from evals.families.recovery_followup import MESSAGE, ANSWER, succeeded

    prior = dict(world_id="w", conversation_id="c", turn_id="t1", client_turn_id="a", provenance=dict(surface_id="build"),
                 assistant_text=None, sequence=1)
    second = dict(prior, turn_id="t2", client_turn_id="b", user_text=MESSAGE, sequence=2,
                  assistant_text=ANSWER, status="completed", attachments=[])
    payload = dict(turn_id="b", client_thread_id="b", message=MESSAGE,
                   conversation_baseline=dict(expected_active_conversation_id="c"))
    reply = dict(turn_id="b", answer=dict(text=ANSWER), conversation=dict(conversation_id="c"))
    record = dict(prior=prior, response=reply, elapsed_ns=37, code=200, request=payload, next_turn=second,
                  pointer="c", ids=["t1", "t2"], reopened=prior, decisions=1, writers=1,
                  effects_before=[["a", "committed"]], effects_after=[["a", "committed"]])
    assert succeeded(record)
    effect = dict(prior, graph_write_receipt={"change": {"undo": {"receipt": "1"}}})
    assert succeeded(dict(record, prior=effect, reopened=effect))
    assert not succeeded(dict(record, prior=effect))
    assert not succeeded(dict(record, prior=effect, reopened=dict(effect, graph_write_receipt={"change": {}})))
    assert not succeeded(dict(record, next_turn=dict(second, provenance=dict(surface_id="plan"))))
    assert not succeeded(dict(record, response=dict(reply, answer=dict(text="different"))))
    for key, value in dict(code=503, pointer="new", decisions=2, writers=True,
                           effects_after=[["b", "committed"]], ids=["t1"],
                           reopened=dict(prior, assistant_text="changed"), next_turn=None).items():
        assert not succeeded(dict(record, **{key: value}))
    for key, value in dict(turn_id="t1", client_turn_id="a", assistant_text="",
                           conversation_id="new", world_id="other", sequence=3,
                           user_text="other", status="running", attachments=["new"]).items():
        assert not succeeded(dict(record, next_turn=dict(second, **{key: value})))


def test_b09_capture_requires_complete_phases(tmp_path):
    import json
    from types import SimpleNamespace
    from evals.families.recovery_cases import schedule
    from evals.families.recovery_capture import Capture, grade

    cases = schedule()
    capture = Capture(tmp_path)
    capture.pytest_collection_finish(SimpleNamespace(items=[SimpleNamespace(nodeid=c["node"]) for c in cases]))
    case = cases[0]
    for name in ("setup", "call", "teardown"):
        report = SimpleNamespace(nodeid=case["node"], when=name, outcome="passed", duration=1.)
        capture.pytest_runtest_logreport(report)
    row = json.loads((tmp_path / "case-00.json").read_text())
    assert grade(case, row) == dict(original="pass", followup=None)
    with pytest.raises(ValueError, match="duplicate"):
        capture.pytest_runtest_logreport(report)
    with pytest.raises(ValueError, match="position"):
        grade(cases[1], row)
    row["phases"]["teardown"]["outcome"] = "failed"
    assert grade(case, row)["original"] == "unknown"
    row["phases"]["teardown"]["outcome"] = "passed"
    row["phases"]["call"]["outcome"] = "failed"
    assert grade(case, row)["original"] == "fail"
    with pytest.raises(ValueError, match="capture error"):
        grade(case, dict(row, original_ns=12))
    row["phases"]["teardown"]["outcome"] = "failed"
    with pytest.raises(ValueError, match="capture error"):
        grade(case, dict(row, original_ns=12))


def test_b09_schedule_replay_requires_all_positions_in_order(tmp_path):
    immutable_root = tmp_path
    tmp_path = tmp_path / "observations"
    import json
    from evals.families.recovery_run import cases, immutable_save, score

    schedule = cases.schedule()
    immutable_save(tmp_path, "collection", schedule)
    for i, case in enumerate(schedule):
        phases = dict(setup=dict(outcome="skipped", seconds=0),
                      teardown=dict(outcome="passed", seconds=0))
        if not case["followup"]:
            phases.update(setup=dict(outcome="passed", seconds=0),
                          call=dict(outcome="passed", seconds=1))
        immutable_save(tmp_path, f"case-{i:02}", dict(node=case["node"], phases=phases))
    with pytest.raises(FileNotFoundError):
        score(tmp_path)
    immutable_save(tmp_path, "worker", cases.PINS["apps/pi-worker/dist/worker.mjs"])
    immutable_save(tmp_path, "fixture", {"database":"synthetic"})
    immutable_save(immutable_root, "owner", {"database":"synthetic"})
    result = score(tmp_path)
    assert len(result["results"]) == 88
    assert sum(r["followup"] == "unknown" for r in result["results"]) == 12
    assert result["totals"]["graph-original/original"] == {"unknown": 1}
    (tmp_path / "collection.json").write_text(json.dumps(schedule[::-1]))
    with pytest.raises(ValueError, match="retained order"):
        score(tmp_path)
    (tmp_path / "collection.json").write_text(json.dumps(schedule))
    (tmp_path / "case-87.json").unlink()
    with pytest.raises(FileNotFoundError):
        score(tmp_path)


def test_b09_all_skips_never_certify(tmp_path):
    from evals.families.recovery_run import cases, immutable_save, score

    out = tmp_path / "observations"
    immutable_save(tmp_path, "owner", {"database": "synthetic"})
    immutable_save(out, "fixture", {"database": "synthetic"})
    immutable_save(out, "worker", cases.PINS["apps/pi-worker/dist/worker.mjs"])
    immutable_save(out, "collection", cases.schedule())
    for i, case in enumerate(cases.schedule()):
        phases = dict(setup=dict(outcome="skipped", seconds=0),
                      teardown=dict(outcome="passed", seconds=0))
        immutable_save(out, f"case-{i:02}", dict(node=case["node"], phases=phases))
    with pytest.raises(ValueError, match="no exercised"):
        score(out)


def test_b09_child_excludes_ambient_and_dotenv(tmp_path, monkeypatch):
    import os
    from unittest.mock import patch
    from bootstrap_env import load_dungeonmindbuddy_dotenv, LOCAL_GRAPH_PROFILE_ENV
    from evals.families.recovery_run import child_environment

    (tmp_path / "observed").mkdir()
    (tmp_path / ".env").write_text("DMB_CI_APP_DATABASE_URL=unrelated")
    monkeypatch.setenv("DMB_DOTENV_ROOT", str(tmp_path))
    monkeypatch.setenv("DMB_CI_APP_DATABASE_URL", "owned")
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic")
    monkeypatch.setenv(LOCAL_GRAPH_PROFILE_ENV, "unrelated")
    with patch.dict(os.environ, child_environment(tmp_path), clear=True):
        load_dungeonmindbuddy_dotenv()
        assert os.environ["DMB_CI_APP_DATABASE_URL"] == "owned"
        assert LOCAL_GRAPH_PROFILE_ENV not in os.environ and "OPENAI_API_KEY" not in os.environ

def test_b07_network_free_first_attempt_and_replay(tmp_path):
    import httpx
    import json
    from evals.families.planner_wire import MODEL, URL, PlannerWire
    from src.agent.planner import planner_turn_text_format
    from openai import OpenAI

    seen = []
    def reply(request):
        seen.append(request)
        return httpx.Response(200, json=dict(id=f"resp_{len(seen)}", object="response", status="completed",
            model=MODEL, output=[], usage=dict(input_tokens=8, output_tokens=2, total_tokens=10,
                input_tokens_details=dict(cached_tokens=0))))

    def exercise(folder, live=None, prompt="question"):
        transport = PlannerWire(folder, prompt, "rules", [], live=live)
        with OpenAI(api_key="synthetic", base_url=URL.removesuffix("responses"),
                    max_retries=0, http_client=httpx.Client(transport=transport)) as client:
            client.responses.create(model=MODEL, instructions="rules", tools=[], text=planner_turn_text_format(),
                tool_choice="auto", truncation="auto", input=[dict(type="message", role="user", content="question")])
        return transport.calls

    recorded = exercise(tmp_path, httpx.MockTransport(reply))
    assert len(recorded) == 1 and exercise(tmp_path) == recorded and len(seen) == 1
    row = tmp_path / "call-00.json"
    data = json.loads(row.read_text())
    row.write_text(json.dumps(dict(data, status=503)))
    from openai import APIConnectionError
    with pytest.raises(APIConnectionError):
        exercise(tmp_path)
    with pytest.raises(APIConnectionError):
        exercise(tmp_path / "other", httpx.MockTransport(reply), prompt="changed")
    assert len(seen) == 1


def test_b07_planner_replays_tool_and_statblock_without_traffic(tmp_path, monkeypatch, caplog, capsys):
    import httpx
    import json
    from evals.families import planner_run as run

    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "guide.md").write_text("A wheel.")
    monkeypatch.setattr(run, "CORPUS", corpus)
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic")
    for key in ("DUNGEONMIND_STATBLOCK_URL", "DUNGEONMIND_PLANNER_ALLOW_WRITES", "PLANNER_LIVE_REPORT_DIR"):
        monkeypatch.delenv(key, raising=False)
    instructions, _ = run.live.load_or_build_planner_instructions(corpus, cache_root=tmp_path / "cache")
    tools = run.planner._planner_tools_responses()
    inputs = instructions, tools
    case = (tmp_path / "fixture.json", dict(id="fixture", input=dict(user_message="Question"),
            steps=[], final=dict(require=dict(min_output_chars=100))), "Question")
    count = []

    def reply(request):
        count.append(request)
        if len(count) == 1:
            output = [dict(type="function_call", name=name, arguments=json.dumps(args), call_id=f"c{i}")
                      for i, (name, args) in enumerate([
                          ("read_corpus_file", {"path": "guide.md"}),
                          ("generate_statblock", {"creature_name": "Rat", "description": "Small", "challenge_rating": "1"})])]
        else:
            output = [dict(type="message", role="assistant", content=[dict(type="output_text", text="Short.")])]
        return httpx.Response(200, json=dict(id=f"resp_{len(count)}", object="response", status="completed",
            model=run.MODEL, output=output, usage=dict(input_tokens=8, output_tokens=2, total_tokens=10,
                input_tokens_details=dict(cached_tokens=0))))

    monkeypatch.setattr(httpx, "HTTPTransport", lambda **kw: httpx.MockTransport(reply))
    result = run.one(tmp_path, inputs, case, online=True)
    assert result == run.one(tmp_path, inputs, case, online=False)
    assert len(count) == 3 and [c["stat"] for c in result["calls"]] == [False, True, False]
    assert "Short." not in caplog.text + capsys.readouterr().err
    assert not result["passed"]


@pytest.mark.parametrize("rounds,statblocks,extra", [(1, 2, "stat"), (26, 0, "planner"),
                                                    (26, 2, "planner"), (1, 0, "retry")])
def test_b07_wire_stops_before_transport(tmp_path, rounds, statblocks, extra):
    import httpx
    from evals.families.planner_wire import MODEL, URL, PlannerWire
    from src.agent.planner import STATBLOCK_VIA_RESPONSES_SYSTEM, planner_turn_text_format

    sent = []

    def reply(request):
        sent.append(request)
        return httpx.Response(200, json=dict(id=f"resp_{len(sent)}", status="completed", model=MODEL,
            usage=dict(input_tokens=8, output_tokens=2, total_tokens=10, input_tokens_details=dict(cached_tokens=0))))

    wire = PlannerWire(tmp_path, "test", "rules", [], live=httpx.MockTransport(reply))

    def send(kind):
        body = dict(model=MODEL, input=[dict(type="message", role="user", content="test")])
        if kind == "stat":
            body.update(instructions=STATBLOCK_VIA_RESPONSES_SYSTEM)
        else:
            body.update(instructions="rules", tools=[], tool_choice="auto", truncation="auto",
                        text=planner_turn_text_format())
            if wire.previous:
                body.update(previous_response_id=wire.previous, input=[dict(type="function_call_output")])
        wire.handle_request(httpx.Request("POST", URL, json=body,
                            headers={"x-stainless-retry-count": "1" if kind == "retry" else "0"}))

    send("planner")
    for _ in range(statblocks):
        send("stat")
    for _ in range(rounds - 1):
        send("planner")
    with pytest.raises(ValueError, match="B07"):
        send(extra)
    assert wire.blocked and len(sent) == rounds + statblocks

def test_b07_mill_opening_binding_and_isolation():
    from evals.families import mill_opening as m
    from evals.creative_partner import home

    previous = home.schedule(campaign=True)
    previous_pages = m.campaign_pages.sources
    assert len(previous) == 9 and m.home_wire.LIMIT == 6
    with m.protocol():
        schedule = home.schedule(campaign=True)
        assert tuple(tuple(k for k,_ in group) for group in schedule) == m.GROUPS
        assert [len(g) for g in schedule] == [4, 2, 3]
        assert len(m.campaign_pages.sources()) == 7
        assert m.home_wire.LIMIT == 12
        doc = m.EVIDENCE.read_text()
        assert all("“"+prompt+"”" in doc for group in schedule for _,prompt in group)
        assert [k for group in schedule for k,_ in group if k.startswith("O")] == [
            "O11", "O13", "O21", "O23", "O12", "O22"]
        with pytest.raises(ValueError,match="Unknown Home"):
            home.steps(previous[0], campaign=True)
    assert home.schedule(campaign=True) == previous and m.home_wire.LIMIT == 6
    assert m.campaign_pages.sources is previous_pages

def test_b07_mill_replay_history(tmp_path):
    import json
    from types import SimpleNamespace
    from evals.families.mill_opening import completed

    gate = SimpleNamespace(load=lambda p: json.loads(p.read_text()))
    first, second = tmp_path / "a.json", tmp_path / "b.json"
    first.write_text('{"status":"blocked"}')
    second.write_text('{"status":"completed"}')
    assert completed(gate, tmp_path, "b") == second
    first.write_text(second.read_text())
    with pytest.raises(ValueError, match="dispatch history"):
        completed(gate, tmp_path, "b")


def test_b07_mill_replay_rejects_swapped_passage_and_missing_receipt():
    import httpx
    from hashlib import sha256
    from types import SimpleNamespace
    from uuid import uuid4
    from evals.families.mill_opening import reopened
    from evals.think_with_me.citations import _read

    pin = dict(document_id="doc", revision=2, sha256=sha256(b"abc").hexdigest())
    record = dict(world="world", source_text={"a":"abc"}, sources={"a":pin})
    page = dict(title="a", world_id="world", document_id="doc", registry_revision=2, content_sha256=pin["sha256"])
    claim = dict(kind="related_page_claim", read_id=str(uuid4()), page=page,
                 passages=[dict(start_byte=0, end_byte=3, content_sha256=pin["sha256"])])
    tid = str(uuid4())
    turn = dict(turn_id=tid, plan_context=dict(completion=dict(answer_segments=[claim])))
    body = dict(schema="dmb_agent_related_page_passage_read_v1", world_id="world", turn_id=tid,
                read_id=claim["read_id"], segment_index=0, title="a · saved revision 2",
                passages=claim["passages"], excerpts=["abc"])
    wire = SimpleNamespace(get=lambda *a, **kw: httpx.Response(200, json=body))
    row = _read(wire, "", record, tid, 0, claim)
    assert reopened(record, turn, dict(turn_id=tid, citations=[row])) == ["verified"]
    for bad in (None, dict(turn_id="other", citations=[row]),
                dict(turn_id=tid, citations=[dict(row, body=dict(body, excerpts=["xyz"]))]),
                dict(turn_id=tid, citations=[dict(row, segment_index=1)])):
        with pytest.raises(ValueError):
            reopened(record, turn, bad)
    wire.get = lambda *a, **kw: httpx.Response(404)
    failed = _read(wire, "", record, tid, 0, claim)
    assert reopened(record, turn, dict(turn_id=tid, citations=[failed])) == ["unavailable"]


def test_pinned_study_has_separate_scopes_and_detects_report_drift(monkeypatch):
    from evals.families import scorecard as sc

    cards = sc.cards()
    assert all(card["pinned_study"]["product"] == sc.STUDY for card in cards.values())
    assert len(cards["B07"]["pinned_study"]["reports"]) == 2
    assert cards["B08"]["pinned_study"]["external_report"]["revision"].startswith("e1305910")
    with monkeypatch.context() as ctx:
        ctx.delitem(sc.STUDY_REPORTS, "B04")
        with pytest.raises(ValueError, match="Missing study family"):
            sc.cards()
    with monkeypatch.context() as ctx:
        first, second = sc.STUDY_REPORTS["B01"], sc.STUDY_REPORTS["B02"]
        ctx.setitem(sc.STUDY_REPORTS, "B01", [first[0], second[1]])
        ctx.setitem(sc.STUDY_REPORTS, "B02", [second[0], first[1]])
        with pytest.raises(ValueError, match="family assignments"):
            sc.cards()
    monkeypatch.setitem(sc.STUDY_PINS, sc.OVERVIEW, "bad")
    with pytest.raises(ValueError, match="changed study report"):
        sc.cards()
