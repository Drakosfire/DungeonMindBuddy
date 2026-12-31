"""Detect lost dependencies on current receipts without scheduling inference."""

import pytest
from application_state.ingest.role_publication import EvidenceGap, _gaps, endpoints


@pytest.fixture
def batch():
    claims = {
        c: dict(
            local=c,
            pins={d: ["1", d] for d in deps},
            fingerprint=c,
            evidence=list(deps),
        )
        for c, deps in (
            ("now", ["page"]),
            ("past", ["page", "first", "second"]),
            ("bare", ["page", "first"]),
        )
    }
    roles = [
        dict(claim=c, locator=str(i), role="actor", index=i, surface="Fin")
        for i, c in enumerate(("now", "past", "past"))
    ]
    receipts = [
        dict(client_op_id=k, durable_object_id="id-" + k)
        for k in (*claims, "0", "1", "2")
    ]
    return (
        "page",
        "campaign",
        dict(document="page", campaign="campaign", claims=claims, roles=roles),
        receipts,
    )


def test_changed_and_missing_support(batch):
    owners = {"page": "campaign", "first": "world", "second": "world"}
    pins = {"page": ["1", "page"], "first": ["2", "changed"]}
    assert _gaps("world", pins, owners, [batch]) == (
        EvidenceGap("page", "id-bare", ("first",)),
        EvidenceGap("page", "id-past", ("first", "second")),
    )
    assert [e.claim for e in endpoints("world", *batch, pins, owners)] == ["id-now"]
    pins.update(first=["2", "first", 1], second=["1", "second"])
    assert not _gaps("world", pins, owners, [batch])
    assert len(tuple(endpoints("world", *batch, pins, owners))) == 3
    pins["first"][2] = 2
    assert {g.claim for g in _gaps("world", pins, owners, [batch])} == {
        "id-bare",
        "id-past",
    }


def test_scope_and_receipt_checks(batch):
    pins = {k: ["1", k] for k in ("page", "first", "second")}
    owners = {"page": "campaign", "first": "other", "second": "world"}
    assert not _gaps("world", None, None, None)
    with pytest.raises(ValueError, match="scope"):
        _gaps("world", pins, owners, [batch])
    batch[-1].pop()
    with pytest.raises(ValueError, match="receipts"):
        _gaps("world", pins, owners, [batch])


def test_unknown_claim_is_not_a_healthy_snapshot(batch):
    batch[2]["roles"][0]["claim"] = "unknown"
    with pytest.raises(ValueError, match="receipts"):
        _gaps("world", {}, {}, [batch])
    with pytest.raises(ValueError, match="receipts"):
        tuple(endpoints("world", *batch, {}, {}))
