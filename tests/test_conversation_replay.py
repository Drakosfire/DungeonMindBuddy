from types import SimpleNamespace
import pytest
from evals.think_with_me import full_replay as pair, journey_replay as journey


def test_proposal_confirmation():
    work = dict(
        object_id="doc", expected_revision="rev", expected_content_sha256="hash"
    )
    origin = dict(playable_target=dict(id="scene:crossing"), work=work)
    basis = dict(
        document_id="doc",
        object_revision="rev",
        content_sha256="hash",
        world_id="world",
    )
    action = dict(kind="action", family="plan_authoring", action_id="a")
    saved = dict(
        attachments=[action],
        plan_suggestion_id="a",
        plan_suggestion_basis=basis,
        world_id="world",
    )
    writes = {"plan_action.action/insert": 1, "plan_action.action/update": 4}

    def target():
        return pair.proposal(saved, {"origin_work": origin}, writes.copy())[
            "target_matches"
        ]

    assert target()
    basis["world_id"] = "other"
    assert not target()
    writes["plan_action.action/insert"] = 2
    with pytest.raises(ValueError, match="proposal"):
        target()


def test_replay_delivery_integrity(monkeypatch, tmp_path):
    monkeypatch.setattr(
        pair.reload_evidence,
        "delivery_rows",
        lambda *a, **k: [{"hard": ["reload_mismatch"]}],
    )
    (tmp_path / "delivery.json").write_text('[{"hard":[]}]')
    with pytest.raises(ValueError, match="delivery record"):
        pair.verify_group(tmp_path, [], "candidate", {})


def test_closed_group_required(tmp_path, monkeypatch):
    monkeypatch.setattr(pair, "load", lambda _, key: dict(oid=key))
    with pytest.raises(ValueError, match="cleanup"):
        pair.replay(tmp_path, "control", {})


@pytest.mark.parametrize(
    "field", ["world_id", "title", "ended_at", "review_sha256", "text"]
)
def test_session_binding(monkeypatch, field):
    review = dict(
        world_id="w",
        run_id="r",
        title="t",
        ended_at="2026-01-01",
        sha256="h",
        sources=[dict(sha256="p", kind="note", text="abc")],
    )
    src = dict(kind="review", review_sha256="h", passages=[dict(review["sources"][0])])
    item = dict(
        session=dict(run_id="r", title="t", ended_at="2026-01-01"),
        world_id="w",
        source=src,
    )
    event = dict(kind="world_session_read_v1", record=item, event_id="e")
    monkeypatch.setattr(
        journey.session.SessionRecord,
        "model_validate",
        lambda _: SimpleNamespace(source=src),
    )
    monkeypatch.setattr(journey.session, "_passages", lambda _: [("note", "abc")])
    monkeypatch.setattr(journey.session, "canonical_sha256", lambda _: "digest")

    def pins():
        return journey.source_pins(
            [event], dict(world="w", session=dict(review=review)), {}
        )[0]

    assert pins()[0]["read_id"] == "e"
    if field == "world_id":
        item[field] = "other"
    elif field == "text":
        src["passages"][0][field] = "other"
    elif field == "review_sha256":
        src[field] = "other"
    else:
        item["session"][field] = "2026-01-02"
    with pytest.raises(ValueError):
        pins()


def test_writer_only_and_unavailable(monkeypatch, tmp_path):
    import json

    data = {
        "pi-verified": dict(
            writer_provider_attempt_ids=["w"],
            review_provider_attempt_ids=["r"],
            events=["review"],
            invocation_count=1,
            terminal_reason="written",
            projected=False,
            steps=[],
            work="read_source",
        ),
        "context-trace": dict(
            body=dict(
                attempts=[
                    dict(
                        observations=[
                            dict(
                                kind="prompt_reference",
                                api_mode="responses",
                                provider_attempt_id=x,
                            )
                            for x in "rw"
                        ]
                    )
                ]
            )
        ),
        "pi-capture": dict(
            reviews=[
                dict(response='{"move":"stop"}', basis="e", selection='{"sequence":0}')
            ]
        ),
    }
    monkeypatch.setattr(journey, "load", lambda _, key: data[key])

    def payload(_, o):
        record = dict(kind=o["provider_attempt_id"], passages=[])
        return dict(
            input=[
                dict(
                    content=json.dumps(dict(completed_sessions=dict(records=[record])))
                )
            ]
        )

    monkeypatch.setattr(journey.world_projection, "payload", payload)
    events = [dict(kind="world_session_read_v1", event_id="e", sequence=1, record=None)]
    assert journey.source_pins(events, {}, {}) == ([], [])
    summary = journey.audit_loop(tmp_path, events)
    assert summary["writer_records"] == ["w"]
    assert summary["unavailable_reads"] == ["e"]
