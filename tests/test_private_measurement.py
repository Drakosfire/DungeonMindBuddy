"""No external transports. Match actual decisions and bytes at the owner seams."""

# ruff: noqa: F401, F811  -- pytest fixtures imported from owning modules
import asyncio
from contextlib import nullcontext
from contextvars import copy_context
from dataclasses import replace
import json
from types import SimpleNamespace

import pytest

from apps.live_control_server import private_measurement as m
from apps.live_control_server.integrations.dungeonmind.native_corpus_source import NativeRecapTransferBudget
from apps.live_control_server.services.native_graph_reads import read_selected
from tests.test_native_plan_assertions import lane, query, grant, publish, GM
from tests.test_native_plan_assertions import native_read_admission_probes, _ordinary_native_case
from tests.test_native_plan_statements import lane as statement_lane
from tests.test_plan_jev_writer import plan_adapter, stage_graph, graph_answer, WriterWire


def test_owner_expiry_isolation_and_failure(monkeypatch):
    owner = object()
    with m.measure(owner, "op", "turn", "hidden scope") as snapshot:
        with pytest.raises(PermissionError):
            snapshot(object())
        inherited = copy_context()
        with m.measure(object(), "separate", "turn", "scope"):
            m.note("other", lambda _: ())
        assert len(snapshot(owner)[1]) == 1
        assert "hidden" not in repr(snapshot(owner))
        m.note("broken", lambda _: 1 / 0)
        assert snapshot(owner)[0]
    with pytest.raises(PermissionError):
        snapshot(owner)
    inherited.run(m.note, "late", lambda _: pytest.fail("expired capture"))


def spend():
    b = NativeRecapTransferBudget(lambda: None)
    b._extents = {("private", "rev"): ("sha", 100, 0)}
    a = SimpleNamespace(
        source_artifact_id="private", source_classification="dungeonbuddy.source:session_recap"
    )
    r = SimpleNamespace(source_revision_id="rev", content_sha256="sha")
    p = SimpleNamespace(evidence_ref_id="secret", start_byte=0, end_byte=30)
    results = [b.reserve(a, r, p, 100) for _ in range(4)]
    return results, b._charged, b._covered


def test_budget_repeated_negative_and_fault(monkeypatch):
    before = spend()
    owner = object()
    with m.measure(owner, "operation", "turn", "scope") as snapshot:
        assert spend() == before
        incomplete, rows = snapshot(owner)
        assert not incomplete and "secret" not in repr(rows)
        assert [r[-1][-1] for r in rows if r[3] == "reservation"] == [(30, 30), (60, 30), (90, 30), (90, 30)]
        assert rows[-1][-1][2] == "refused"
        monkeypatch.setattr(m._Window, "tag", lambda *_: 1 / 0)
        assert spend() == before and snapshot(owner)[0]


@pytest.mark.parametrize("error", [asyncio.CancelledError, RuntimeError, KeyboardInterrupt])
def test_interruption_and_retry(error):
    calls = []

    @m.phase("direct")
    def work():
        calls.append(1)
        if len(calls) == 1:
            raise error()
        return 42

    owner = object()
    for enabled in (False, True):
        calls.clear()
        with m.measure(owner, "o", "t", "s") if enabled else nullcontext() as snapshot:
            with pytest.raises(error):
                work()
            assert work() == 42 and len(calls) == 2
            if enabled:
                assert [x[3] for x in snapshot(owner)[1]] == ["turn", "begin", "interrupted", "begin", "end"]


def test_paired_native(lane):
    publish(lane)
    context, q = query(lane)
    auth = grant(context)
    expected = read_selected(context, auth, GM)
    owner = object()
    with m.measure(owner, "o", "t", "s") as snapshot:
        fresh, again = query(lane)
        assert again == q
        assert read_selected(fresh, auth, GM) == expected
        assert read_selected(fresh, auth, GM) == expected
        incomplete, rows = snapshot(owner)
        assert not incomplete
        kinds = [r[3] for r in rows]
        assert kinds.count("offer") == 1 and kinds.count("delivery") == kinds.count("grant") == 2
        assert "joint" in kinds and expected[0]
        offer = next(r[-1] for r in rows if r[3] == "offer")
        refs = snapshot(owner, references=(auth.assertion_ids[0], "absent", auth.assertion_ids[0]))
        results = m.first_losses(snapshot(owner), offer[0], "assertion", refs)
        assert results == (("delivered", "delivered"), ("absent",), ("delivered", "delivered"))
    for enabled in (False, True):
        with m.measure(owner, "o", "t", "s") if enabled else nullcontext() as snapshot:
            with pytest.raises(ValueError, match="GM authority"):
                read_selected(context, auth, replace(GM, role="player"))
            if enabled:
                assert not {"grant", "delivery"} & {r[3] for r in snapshot(owner)[1]}


@pytest.mark.parametrize("enabled", [False, True])
def test_writer_private(plan_adapter, enabled):
    owner = object()
    with (
        m.measure(owner, "operation", plan_adapter.request.turn_id, "scope")
        if enabled
        else nullcontext() as snapshot
    ):
        writer = stage_graph(plan_adapter)
        wire = WriterWire(plan_adapter, json.dumps(graph_answer()))
        saved = asyncio.run(writer.run(transport=wire, api_key="synthetic-not-secret"))
        assert saved.status == "completed" and len(wire.calls) == 1
        assert wire.calls[0].content == writer.prepared.body
        assert saved.completion.citation_map.entries[0].evidence_ref_ids == ["evidence:park:0"]
        if enabled:
            incomplete, rows = snapshot(owner)
            kinds = [r[3] for r in rows]
            assert not incomplete, kinds
            assert kinds.count("writer_packet") == kinds.count("clauses") == 1
            assert any(r[3] == "usage" and r[-1][4:7] == (600, 100, 400) for r in rows)
            assert "evidence:park:0" not in repr(rows)


def test_guest_release_and_denied_labels(monkeypatch):
    from tests.test_guest_release_projection import adapter, _projection, project_selected_graph

    monkeypatch.setattr(adapter, "verify_relationship_citation", lambda **_: "release-excerpt")
    owner = object()
    results = []
    for enabled in (False, True):
        with m.measure(owner, "operation", "turn", "private") if enabled else nullcontext() as snapshot:
            from uuid import UUID

            ids = iter(UUID(int=i) for i in (1, 2, 3))
            monkeypatch.setattr(adapter, "uuid4", lambda: next(ids))
            results.append(
                project_selected_graph(
                    _projection(),
                    expected_world_id="private-world",
                    expected_revision="private-revision",
                    selected_node_ids={"private-node-a", "private-node-b"},
                    selected_edge_ids={"private-edge"},
                    citation_selections={"private-edge": ("evidence", {}, ())},
                    source_access=object(),
                )
            )
            if enabled:
                assert len(snapshot(owner)[1]) == 1
    assert results[0] == results[1] and "private-" not in json.dumps(results)


@pytest.mark.parametrize("failure", [None, "incomplete", "timeout", "malformed", "opening_timeout"])
def test_turn_equivalence(
    application_state_dsn, tmp_path, monkeypatch, native_read_admission_probes, failure
):
    from tests.test_source_statements import make_lane
    import httpx2
    from fastapi.testclient import TestClient

    send, post = httpx2.AsyncClient.send, TestClient.post
    observed = []
    for mode in ("off", "on", "fault"):
        record = []

        async def capture(client, request, *args, **kwargs):
            record.append(("request", request.content))
            return await send(client, request, *args, **kwargs)

        def reply(client, *args, **kwargs):
            result = post(client, *args, **kwargs)
            data = result.json()
            record.append(
                ("response", result.status_code, data.get("detail"), data.get("answer", {}).get("text"))
            )
            return result

        with monkeypatch.context() as patch:
            patch.setattr(httpx2.AsyncClient, "send", capture)
            patch.setattr(TestClient, "post", reply)
            folder = tmp_path / mode
            folder.mkdir()
            case = make_lane(folder, patch, narrow=True)
            saved = _turn(case, folder, patch, native_read_admission_probes, failure, mode)
            if failure is None:
                record.append(("saved", _saved_projection(saved)))
        assert any(item[0] == "request" for item in record)
        assert any(item[0] == "response" for item in record)
        observed.append(record)
    assert observed[0] == observed[1] == observed[2]


def _turn(lane, tmp_path, monkeypatch, native_read_admission_probes, failure, mode):
    owner = object()
    if mode == "fault":
        monkeypatch.setattr(m._Window, "tag", lambda *_: 1 / 0)
    with m.measure(owner, "operation", "turn", "scope") if mode != "off" else nullcontext() as read:
        retained = _ordinary_native_case(
            lane, tmp_path, monkeypatch, False, False, None, failure, False, native_read_admission_probes
        )
        if read:
            incomplete, rows = read(owner)
            assert incomplete == (mode == "fault")
            if not incomplete and failure is None:
                kinds = [r[3] for r in rows]
                assert {"writer_packet", "commit", "phase", "offer", "grant", "delivery", "clauses"} <= set(
                    kinds
                )
                assert "B fled" not in repr(rows)
        return retained


def _saved_projection(turn):
    # Cross-world UUIDs differ. Resolve each citation to its retained read and
    # segment, and compare the exact source interval, body and passage digests.
    completion = turn.completion
    events = {e.event_id: e for e in turn.graph_context_execution.events}
    citations = []
    for c in completion.native_assertion_citations:
        e = events[c.read_event_id]
        (read,) = [r for r in e.reads if r.assertion.assertion_id == c.assertion_id]
        (span,) = [s for s in read.spans if s.evidence_ref_id == c.evidence_ref_id]
        assert c.provider_attempt_id == completion.producing_provider_attempt_id
        assert c.span_sha256 == span.span_sha256 and c.source_revision_id == span.source_revision_id
        citations.append(
            (
                c.segment_index,
                e.sequence,
                read.assertion.predicate,
                c.start_byte,
                c.end_byte,
                c.body_sha256,
                c.span_sha256,
            )
        )
    assert citations
    return (
        completion.answer_context_status,
        tuple((s.kind, s.text) for s in completion.answer_segments),
        tuple(citations),
    )


def test_statement_equivalence(statement_lane):
    lane = statement_lane
    from tests.test_native_plan_statements import commit, query as statement_query, selected

    commit(lane)
    ctx, _ = statement_query(lane)
    expected = selected(lane, ctx)
    owner = object()
    with m.measure(owner, "operation", "turn", "scope") as snapshot:
        assert selected(lane, ctx) == expected
        incomplete, rows = snapshot(owner)
        assert not incomplete and expected[0]
        assert {"statement_verified", "delivery"} <= {r[3] for r in rows}


def test_lanes_preserve_actual_shared_spend(monkeypatch):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as corpus
    from apps.live_control_server.services import source_statements as statements
    from apps.live_control_server.services import native_graph_reads as graph

    calls = []
    artifact = SimpleNamespace(
        source_artifact_id="s", source_classification="dungeonbuddy.source:session_recap"
    )
    revision = SimpleNamespace(source_revision_id="r", content_sha256="h")
    pin = SimpleNamespace(
        evidence_ref_id="p",
        start_byte=0,
        end_byte=30,
        source_artifact_id="s",
        source_revision_id="r",
        slice_sha256="digest",
    )
    passage = SimpleNamespace(pin=pin, text="synthetic")
    access = SimpleNamespace(source_view=SimpleNamespace(read_native_evidence_spans=lambda: None))

    def open_batch(access, ids, *, reserve_transfer, **kwargs):
        calls.append(tuple(ids))
        ok = reserve_transfer(artifact, revision, pin, 100)
        return SimpleNamespace(passages=(passage if ok else None,), complete=ok)

    for module in (corpus, statements, graph):
        monkeypatch.setattr(module, "open_admitted_native_evidence_spans", open_batch)
    monkeypatch.setattr(
        corpus, "_registered_recap_passage", lambda *_: (SimpleNamespace(span_pin=pin), passage)
    )
    monkeypatch.setattr(corpus, "_recap_context_types", lambda *_: set())
    owner = object()
    for enabled in (False, True):
        calls.clear()
        budget = NativeRecapTransferBudget(lambda: None)
        budget._extents = {("s", "r"): ("h", 100, 0)}
        with m.measure(owner, "op", "turn", "scope") if enabled else nullcontext() as snapshot:
            results, _ = corpus._capture_named_recap_passages(
                None, access, {"s": SimpleNamespace(evidence_ref_ids=["p"])}, reserve_transfer=budget
            )
            assert results
            assert corpus._open_direct_recap_nominations(
                access, (corpus._DirectRecapNomination(pin, None),), reserve_transfer=budget, budget=budget
            ) == [passage]
            assert statements._open_statement_passage(access, "p", reserve_transfer=budget) == passage
            assert graph._bounded_assertion_passages(
                access, ("p",), nullcontext, reserve_transfer=budget
            ) == {"p": None}
            assert calls == [("p",)] * 4
            assert budget._charged == {("s", "r", "h"): 90}
            if enabled:
                bad, rows = snapshot(owner)
                assert not bad
                assert [r[2] for r in rows if r[3] == "reservation"] == [
                    "lexical",
                    "direct",
                    "statement",
                    "assertion",
                ]
                assert [r[-1] for r in rows if r[3] == "refusal"] == [("transfer",)]


def test_interleaved_retries():
    rows = [(0, 0, "discovery", "offer", ("query", "world", "revision", ("a", "b"), ()))]
    for event, success in (("A", True), ("B", False), ("A", True)):
        rows.append((len(rows), 0, "selected", "grant", ("query", event, "assertion", ("a",))))
        result = (event, (("a", ("evidence",)),), ()) if success else (event, (), ("a",))
        rows.append((len(rows), 0, "selected", "delivery", result))
    assert m.first_losses((False, rows), "query", "assertion", ("a", "b", "c")) == (
        ("delivered", "unavailable", "delivered"),
        ("not_granted",),
        ("absent",),
    )


def test_statement_citations_join_same_segment():
    owner = object()
    citations = [
        SimpleNamespace(
            statement_id=i,
            segment_index=0,
            read_revision_id="head",
            source_revision_id="source",
            clause_sha256="clause" + i,
        )
        for i in ("one", "two")
    ]
    answer = SimpleNamespace(
        producing_provider_attempt_id="writer",
        answer_segments=["sentence"],
        native_clause_citations=citations,
    )
    with m.measure(owner, "op", "turn", "scope") as view:
        m.clauses(SimpleNamespace(completion=answer))
        bad, rows = view(owner)
        assert not bad
        a, b = rows[-1][-1][2][1]
        assert a[0] == b[0] == 0
        assert a[4:] == view(owner, references=("one", "head", "source", "clauseone"))
        assert b[4:] == view(owner, references=("two", "head", "source", "clausetwo"))


def test_interrupted_selection_and_retry(lane, monkeypatch):
    from apps.live_control_server.services import native_graph_reads as native

    publish(lane)
    owner = object()
    with m.measure(owner, "operation", "turn", "scope") as read:
        ctx, _ = query(lane)
        auth = grant(ctx)
        with monkeypatch.context() as patch:

            def stop(*args, **kwargs):
                raise asyncio.CancelledError

            patch.setattr(native, "_read_assertions", stop)
            with pytest.raises(asyncio.CancelledError):
                read_selected(ctx, auth, GM)
        assert read_selected(ctx, auth, GM)[0]
        q, ref = read(owner, references=(auth.query_sha256, auth.assertion_ids[0]))
        assert m.first_losses(read(owner), q, "assertion", (ref,)) == (("unknown", "delivered"),)
