from dataclasses import replace
from types import SimpleNamespace
from uuid import uuid4

import pytest

from evals.think_with_me.session_continuity import (
    Record,
    classify,
    digest,
    record_reads,
    verify_quote,
)

OLD = Record("one", "thread", "first", 1, "review", "a" * 64)


@pytest.mark.parametrize(
    "change",
    [
        dict(world="two"),
        dict(conversation="other"),
        dict(run="second"),
        dict(kind="plan"),
    ],
)
def test_different_scope_never_matches_even_with_same_digest(change):
    other = replace(OLD, **change)
    assert classify({OLD}, {other}, {other}) == {"absent": 1}


def test_distinguish_read_citation_and_revision():
    assert classify({OLD}, {OLD}, set()) == {"supplied": 1}
    assert classify({OLD}, {OLD}, {OLD}) == {"reopened": 1}
    for other in (replace(OLD, revision=2), replace(OLD, sha="b" * 64)):
        assert classify({OLD}, {other}, {other}) == {"changed": 1}
        with pytest.raises(ValueError, match="Ambiguous"):
            classify({OLD}, {OLD, other}, set())
    with pytest.raises(ValueError, match="outside"):
        classify({OLD}, set(), {OLD})


def test_reject_replayed_read():
    seen = set()
    record_reads(seen, {"read"})
    with pytest.raises(ValueError, match="reused"):
        record_reads(seen, {"read", "fresh"})


def test_bind_reopened_quote_to_preview_and_current_turn():
    read = uuid4()
    text = "A\nB"
    claim = SimpleNamespace(
        title="Same title",
        ended_at="time",
        source="scene_note",
        read_event_id=read,
        kind="session_record_claim",
        text="summary",
        support=SimpleNamespace(quote=text, record_sha256=OLD.sha),
    )
    saved = dict(world_id="one", turn_id="turn")
    base = dict(
        world_id="one",
        title=claim.title,
        ended_at="time",
        source=claim.source,
        read_id=str(read),
        record_sha256=OLD.sha,
    )
    preview = dict(base, kind=claim.kind, text=claim.text, quote_sha256=digest(text))
    opened = dict(
        data=dict(base, turn_id="turn", segment_index=1, quote=text), visibleQuote="A B"
    )
    verify_quote(claim, preview, opened, 1, saved)
    for edit in (
        dict(turn_id="prior"),
        dict(title="Other session"),
        dict(segment_index=2),
        dict(quote="A B"),
        dict(read_id=str(uuid4())),
    ):
        with pytest.raises(ValueError):
            verify_quote(
                claim,
                preview,
                dict(opened, data=dict(opened["data"], **edit)),
                1,
                saved,
            )
    with pytest.raises(ValueError):
        verify_quote(claim, dict(preview, quote_sha256="c" * 64), opened, 1, saved)
    with pytest.raises(ValueError):
        verify_quote(claim, preview, dict(opened, visibleQuote="A C"), 1, saved)


def test_same_evidence_needs_original_writer_and_exact_payload():
    from evals.think_with_me.session_continuity import verify_writer

    attempt = uuid4()
    prompt = dict(provider_attempt_id=str(attempt), payload_sha256=OLD.sha)
    verify_writer(SimpleNamespace(provider_attempt_id=attempt, envelope_sha256=OLD.sha), prompt)
    for other in (
        None,
        SimpleNamespace(provider_attempt_id=uuid4(), envelope_sha256=OLD.sha),
        SimpleNamespace(provider_attempt_id=attempt, envelope_sha256="d" * 64),
    ):
        with pytest.raises(ValueError, match="writer authorization"):
            verify_writer(other, prompt)


def test_context_must_match_the_cited_passage_even_with_identical_quotes():
    from datetime import datetime, timezone
    from application_state.agent_conversation import world_session_answers as answers
    from application_state.agent_conversation import world_session_records as records
    from application_state.agent_conversation.world_session_selection import WorldSessionRead
    from evals.think_with_me.journey_replay import verify_context

    text = "The crew left. Fox stayed."
    sibling = "The crew returned. Fox stayed."
    source = records.Review(review_sha256=OLD.sha, passages=tuple(
        records.ReviewText(kind="scene_note", element_id=str(i), text=t, sha256=digest(t))
        for i, t in enumerate([text, sibling])
    ))
    pointer = records.WorldSessionPointer(run_id=uuid4(), review_revision=1, title="Dock",
                                         ended_at=datetime.now(timezone.utc), source_count=2)
    record = records.SessionRecord(world_id="one", session=pointer, source=source)
    event = WorldSessionRead(event_id=uuid4(), sequence=1, selection_event_id=uuid4(),
                             handle="test", record=record)
    execution = SimpleNamespace(events=(event,), policy=SimpleNamespace(action=SimpleNamespace(surface_id="world")))
    claim = answers.claim_projector(execution)(dict(kind="session_record_claim", text="Fox stayed.",
        selection_id="record0.0", supporting_quote="Fox stayed."))
    data = dict(quote=claim.support.quote, read_id=str(event.event_id), source="scene_note",
                record_sha256=claim.support.record_sha256)
    legacy = dict(data=data, visibleQuote=data["quote"])
    current = dict(legacy, contextRequested=True, visibleContext=text, data=dict(data, passage_context=text))

    def check(row):
        verify_context({"0": row}, execution, [claim.model_dump(mode="json")])

    verify_context({"0": legacy}, execution, [claim.model_dump(mode="json")], legacy=True)
    with pytest.raises(ValueError):
        verify_context({"0": current}, execution, [claim.model_dump(mode="json")], legacy=True)
    with pytest.raises(ValueError):
        check(legacy)
    with pytest.raises(ValueError):
        verify_context({}, execution, [claim.model_dump(mode="json")])
    check(current)
    for changed in (
        dict(legacy, contextRequested=True),
        dict(legacy, data=current["data"]),
        dict(current, visibleQuote="Fox"),
        dict(current, visibleContext=sibling),
        dict(current, visibleContext=sibling, data=dict(data, passage_context=sibling)),
        dict(current, data=dict(current["data"], read_id=str(uuid4()))),
    ):
        with pytest.raises(ValueError):
            check(changed)


def test_observe_rejects_missing_preview_and_capture_before_grading(monkeypatch):
    from evals.think_with_me import journey_replay as replay

    completion = {"answer_segments": [{"kind": "session_record_claim"}]}
    history = {"turns": [{"plan_context": {"completion": completion}}]}
    monkeypatch.setattr(replay, "check_turn", lambda *args: (history, {}, {}, {}))
    monkeypatch.setattr(replay, "load", lambda *args: {})
    monkeypatch.setattr(replay, "SurfaceNativeExecutionV1", SimpleNamespace(model_validate=lambda data: None))
    with pytest.raises(ValueError, match="Missing or extra citation"):
        replay.observe(None, None, None, None)
