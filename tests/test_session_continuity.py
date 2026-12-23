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
    verify_writer(
        SimpleNamespace(provider_attempt_id=attempt, envelope_sha256=OLD.sha), prompt
    )
    for other in (
        None,
        SimpleNamespace(provider_attempt_id=uuid4(), envelope_sha256=OLD.sha),
        SimpleNamespace(provider_attempt_id=attempt, envelope_sha256="d" * 64),
    ):
        with pytest.raises(ValueError, match="writer authorization"):
            verify_writer(other, prompt)


@pytest.mark.parametrize(
    "drift",
    [
        {"tools": [{}]},
        {"store": True},
        {"stream": False},
        {"parallel_tool_calls": True},
        {"model": "other"},
        {"service_tier": "other"},
        {"reasoning": {"effort": "high"}},
        {"instructions": "missing"},
    ],
)
def test_synthesis_replaces_only_the_comparison(drift):
    from evals.think_with_me import session_synthesis as study

    body = dict(
        model=study.MODEL,
        tools=[],
        store=False,
        stream=True,
        parallel_tool_calls=False,
        service_tier="fast",
        reasoning={"effort": "low"},
        instructions="before " + study.SESSION_COMPARISON.text + " after",
        input=[{"content": "unchanged"}],
    )
    assert study.change(body) == dict(
        body, instructions="before " + study.GUIDANCE + " after"
    )
    with pytest.raises(ValueError):
        study.change(body | drift)
    with pytest.raises(ValueError):
        study.change(dict(body, instructions=body["instructions"] * 2))


def test_synthesis_keeps_distinct_transfers():
    from evals.think_with_me import session_synthesis as study

    assert len(set(study.ORDER)) == len(study.ORDER) == 16
    assert sum(k == "R04" for i, k in study.ORDER) == 10
    assert study.ORDER[-6:] == (
        (0, "cold"),
        (1, "R01"),
        (1, "R02"),
        (1, "R03"),
        (5, "R03"),
        (20, "cold"),
    )


def test_resolution_preserves_original_comparison_verbatim():
    from evals.think_with_me import session_synthesis as study

    prefix, separator, original = study.RESOLVED.partition("\n\n")
    assert separator and prefix.startswith("Resolve the session")
    assert original == study.SESSION_COMPARISON.text
    assert study.GUIDANCE == study.RESOLVED + "\n\n" + study.SUPPORT
    assert study.GUIDANCE.count(study.SESSION_COMPARISON.text) == 1


def test_session_field_order_is_local_and_reversible():
    import json
    from evals.think_with_me import session_synthesis as study

    props = {k: {"type": "string"} for k in study.BEFORE}
    props["kind"]["const"] = "session_record_claim"
    claim = dict(properties=props, required=list(props), additionalProperties=False)
    variants = [{"type": "string"}, claim]
    body = dict(text=dict(format=dict(schema=dict(properties=dict(
        answer_segments=dict(items=dict(anyOf=variants)))))))
    before = json.dumps(body)
    result = study.reorder(body)
    assert json.dumps(body) == before
    assert json.dumps(result) != before
    assert json.dumps(study.reorder(result, reverse=True)) == before
    with pytest.raises(ValueError):
        study.reorder(result)
    variants.append(claim)
    with pytest.raises(ValueError):
        study.reorder(body)
    variants.pop()
    claim["required"].pop()
    with pytest.raises(ValueError):
        study.reorder(body)
    variants.pop()
    with pytest.raises(ValueError):
        study.reorder(body)
