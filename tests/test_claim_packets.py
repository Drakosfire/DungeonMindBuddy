from uuid import uuid4

import pytest

from evals.think_with_me import claim_packets as packets


def sample():
    return packets.continuity.answers.SessionClaim(
        world_id="world", read_event_id=uuid4(), title="Visible title", text="Prose",
        source="scene_note", ended_at="2026-12-10T00:00:00Z",
        support=dict(record_sha256="a" * 64, passage=0, visible_chars=8, quote="Evidence"),
    )


def test_mounted_requires_original_verification_and_keeps_segment_positions(monkeypatch):
    claim = sample()
    item = claim.model_dump(mode="json")
    segments = [dict(kind="discussion"), item, item]
    turn = dict(plan_context=dict(completion=dict(answer_segments=segments)))
    monkeypatch.setattr(packets.continuity, "check_turn",
                        lambda *_: (dict(turns=[turn]), "saved", None, "trace"))
    calls = []

    def verify(path, saved, row, trace, *, legacy):
        calls.append((path, saved, row, trace, legacy))
        if legacy:
            raise ValueError("unverified")

    monkeypatch.setattr(packets.continuity, "records", verify)
    expected = dict(claim="Prose", title="Visible title", source="scene_note", quote="Evidence")
    assert packets.mounted("turn") == {1: expected, 2: expected}
    assert calls == [("turn", "saved", turn, "trace", False)]
    with pytest.raises(ValueError, match="unverified"):
        packets.mounted("turn", legacy=True)
    segments.clear()
    assert packets.mounted("turn") == {}


def test_isolated_uses_bound_title_and_rejects_unbound_quote(monkeypatch):
    def project(raw):
        if raw["supporting_quote"] != "Evidence":
            raise ValueError("unbound")
        return sample()

    monkeypatch.setattr(packets.continuity.answers, "claim_projector", lambda _: project)
    raw = dict(kind="session_record_claim", supporting_quote="Evidence")
    assert packets.isolated(None, [raw])[0]["title"] == "Visible title"
    with pytest.raises(ValueError, match="unbound"):
        packets.isolated(None, [raw, dict(raw, supporting_quote="other")])


def test_readings_require_complete_opposite_orders_and_keep_splits():
    rows = [dict(id=str(i), code=c, why="reason") for i, c in enumerate("SXU")]
    other = rows[::-1]
    assert packets.bind_readings(rows, [rows, [*other[:2], dict(other[2], code="U")]]) == {
        "0": "split", "1": "X", "2": "U",
    }
    for bad in (rows, other[:2], other + other[:1],
                [dict(other[0], code="pass"), *other[1:]],
                [dict(other[0], why=" "), *other[1:]]):
        with pytest.raises(ValueError):
            packets.bind_readings(rows, [rows, bad])
    with pytest.raises(ValueError):
        packets.bind_readings(rows + rows, [rows, other])
    with pytest.raises(ValueError):
        packets.bind_readings(rows, [rows])
