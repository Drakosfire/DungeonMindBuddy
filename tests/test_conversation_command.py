import pytest
from evals.conversation_first import command as c, full_report as report
from evals.conversation_first.readers import save


def test_cannot_verify_changed_report(tmp_path, monkeypatch):
    data = dict(intervals=[], inputs=dict(start=100))
    monkeypatch.setattr(report, "report", lambda root: data)
    monkeypatch.setattr(report, "summary", lambda data: "expected")
    digest = report.seal(tmp_path, data)
    save(
        tmp_path / "timing.json",
        dict(
            start=100,
            end=110,
            report=digest,
            elapsed=c.measurement.breakdown(100, 110, []),
        ),
    )
    assert c.verify(tmp_path)["elapsed"]["under_minute"]
    timing = c.load(tmp_path / "timing.json")
    import json

    (tmp_path / "timing.json").write_text(
        json.dumps(
            dict(timing, start=104, elapsed=c.measurement.breakdown(104, 110, []))
        )
    )
    with pytest.raises(ValueError):
        c.verify(tmp_path)
    (tmp_path / "timing.json").write_text(json.dumps(timing))
    (tmp_path / "report.md").write_text("changed")
    with pytest.raises(ValueError):
        c.verify(tmp_path)


def test_original_client(tmp_path):
    save(tmp_path / "request.json", dict(turn_id="first"))
    save(tmp_path / "reloaded-world.json", dict(saved=dict(client_turn_id="resend")))
    with pytest.raises(ValueError):
        report.position(tmp_path)


def test_failure_stops_journey(tmp_path):
    class Child:
        calls = 0

        def poll(self):
            self.calls += 1
            return None if self.calls == 1 else 1

    with pytest.raises(RuntimeError, match="Pair stopped"):
        c.collect(tmp_path, {"pair": Child()})
    assert not (tmp_path / "journey.release").exists()


def test_prior_reply(tmp_path, monkeypatch):
    monkeypatch.setattr(
        report.admission, "schedule", lambda: [[("A01", "p"), ("A02", "q")]]
    )
    for arm in report.ARMS:
        group = tmp_path / arm / "run/group-00"
        group.mkdir(parents=True)
        save(group / "clone.json", {})
        save(group / "removed.json", {})
        first = dict(user_text="p", assistant_text="old", turn_id="1")
        for k, rows in (
            ("A01", [first]),
            (
                "A02",
                [
                    dict(first, assistant_text="edited"),
                    dict(user_text="q", assistant_text="new", turn_id="2"),
                ],
            ),
        ):
            (group / k).mkdir()
            save(group / k / "history-after.json", dict(turns=rows))
    with pytest.raises(ValueError, match="prefix"):
        report.pairs(tmp_path, [0])


def test_wait_clock(tmp_path):
    from evals.conversation_first import provider_wait as w
    import asyncio
    import httpx

    req = httpx.Request(
        "POST", "https://api.openai.com/v1/responses", content=b"example"
    )

    async def send(self, r):
        assert r is req
        await r.extensions["trace"]("http11.receive_response_headers.started", {})
        await r.extensions["trace"]("http11.receive_response_headers.complete", {})
        return 1

    with (tmp_path / "wait.jsonl").open("x") as out:
        assert asyncio.run(w.observe(send, out)(None, req)) == 1
    assert "trace" not in req.extensions
    assert not w.windows(tmp_path, "candidate")
    d = tmp_path / "run/group-00/B01"
    d.mkdir(parents=True)
    save(
        d / "context-trace.json",
        dict(
            body=dict(
                attempts=[
                    dict(
                        observations=[
                            dict(
                                kind="prompt_reference",
                                payload_sha256=w.sha256(b"example").hexdigest(),
                                provider_attempt_id="attempt",
                            )
                        ]
                    )
                ]
            )
        ),
    )
    (span,) = w.windows(tmp_path, "candidate")
    assert span.evidence_id == "candidate:attempt" and span.end_ns > span.start_ns


def test_clock_keeps_original_trace():
    import asyncio
    import io
    import httpx2
    from evals.conversation_first import provider_wait as w
    from apps.live_control_server.services.agent_turn_trace import send_with_wire_timing

    seen = []
    req = httpx2.Request(
        "POST", "https://ai-gateway.vercel.sh/typesafe/v1/systemone", content=b"review"
    )
    stream = io.StringIO()

    async def send(self, r):
        for name in [
            "send_request_body.complete",
            "receive_response_headers.started",
            "receive_response_headers.complete",
        ]:
            await r.extensions["trace"]("http11." + name, {})
        return 42

    class Transport:
        handle_async_request = w.observe(send, stream)

    assert asyncio.run(send_with_wire_timing(Transport(), req, seen.append)) == 42
    assert seen == ["body_sent"] and stream.getvalue() and "trace" not in req.extensions


def test_closed_recall_only(tmp_path, monkeypatch):
    folder = tmp_path / "lab/supplemental/run/group-00"
    (folder / "cold").mkdir(parents=True)
    group = [dict(id="cold", group="Home", message="What?", key="first")]
    save(folder / "fixture.json", dict(steps=group, app=1, core=2))
    save(folder / "app-removed.json", 1)
    save(folder / "core-removed.json", 3)
    with pytest.raises(ValueError, match="Unclosed"):
        report.early_recall(tmp_path, 0, [(0, group)])
    (folder / "core-removed.json").write_text("2")
    save(folder / "cold/reloaded-world.json", dict(saved=dict(assistant_text="A")))
    monkeypatch.setattr(report.journey_review, "recall_read", lambda folder, rows: rows)
    assert report.early_recall(tmp_path, 0, [(0, group)]) == [
        dict(title="Home", key="first", answer="A", prompt="What?")
    ]


def test_closure_needs_complete_delivery_and_removal(tmp_path):
    save(tmp_path / "clone.json", dict(id=1))
    marker = tmp_path / "removed.json"
    marker.write_text('{"id":1}')
    assert not c.closed(tmp_path, ["B01"])
    save(tmp_path / "delivery.json", [dict(case="B01", turn_id="id", evidence="sha")])
    marker.write_text("")
    assert not c.closed(tmp_path, ["B01"])
    marker.write_text('{"id":1}')
    assert c.closed(tmp_path, ["B01"])
    assert not c.closed(tmp_path, ["B02"])
