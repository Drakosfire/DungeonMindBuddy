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


def test_source_label_only_on_exact_cited_pair():
    from evals.think_with_me import cited_discussion as cd

    p = cd.old.c.NativeRetrievalDecisionInputV2(
        request_id=uuid4(),
        parent_attempt_id=uuid4(),
        scope_sha256="a" * 64,
        question="Which was documented?",
        candidates=(),
        source_authority_status="unavailable",
        source_revision=None,
        graph_revision=None,
        allowed_operations=("discover_more", "finish_retrieval"),
        world_opening_version="v4",
        source_scope="optional_v1",
        history_format="completed_pairs",
        dialogue=[
            dict(role=role, content=word)
            for role, word in (
                ("user", "First"),
                ("assistant", "Earlier"),
                ("user", "Another"),
                ("assistant", "Later"),
            )
        ],
    )
    before = cd.transfer._wire(cd.old.c.prepare_decision(p))
    sha = cd.old.digest(before)
    _, result, _ = cd.variant(p, sha, 0)
    first, last = result.state["completed_exchanges"]
    assert first["cited_source"] == cd.LABEL and "cited_source" not in last
    assert cd.transfer._wire(cd.old.c.prepare_decision(p)) == before
    for wrong in (-1, 2, True):
        with pytest.raises(ValueError):
            cd.variant(p, sha, wrong)
    with pytest.raises(ValueError):
        cd.variant(p, "b" * 64, 0)
