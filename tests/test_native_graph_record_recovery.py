"""Replay authored Graph operations using the original App reservation."""

from datetime import timedelta, timezone
from hashlib import sha256
from uuid import uuid4

import pytest

from apps.live_control_server.services import (
    native_graph_explorer as graph,
    native_graph_record_recovery as recovery,
)


@pytest.fixture
def reservation(monkeypatch):
    principal = graph.NativeGraphPrincipal(
        subject="editor", role="gm", auth_method="local_operator"
    )
    bound = dict(
        managed_world_id="sample", native_world_id="space:one", binding_version=4
    )
    identity = graph.NativeGraphExplorerOperationRequest(
        managed_world_id="sample", operation_id=str(uuid4())
    )
    request = dict(
        **bound,
        operation_id=identity.operation_id,
        expected_revision_id="revision:one",
        kind="create_object",
        name="Écho",
        object_kind="person",
    )
    now = graph._now()
    record = dict(
        **bound,
        operation_id=identity.operation_id,
        principal_subject=principal.subject,
        expected_revision_id=request["expected_revision_id"],
        created_at=now,
        updated_at=now,
        status="unknown",
        request=request,
    )
    _save_request(record)
    monkeypatch.setattr(graph, "_resolve_binding", lambda world: dict(bound))

    def access(actor, world):
        assert (actor, world) == (principal, "sample")

    monkeypatch.setattr(graph, "_require_access", access)
    return record, identity, principal, bound


def _save_request(record):
    record["request_json"] = graph.canonical_json(record["request"])
    record["request_sha256"] = graph.sha256_text(record["request_json"])


def test_reservation_rebuilds_same_source_after_journal_updates(reservation):
    record, identity, principal, bound = reservation
    original = recovery._reservation(*reservation)
    record["updated_at"] += timedelta(hours=1)
    assert recovery._reservation(*reservation) == original
    assert original.created_at == record["created_at"]
    assert original.admission_id == graph._source_admission_id(
        identity.operation_id, principal.subject, bound
    )
    assert original.origin.object_id == identity.operation_id
    assert original.expected_parent_revision_id == record["expected_revision_id"]
    raw = original.body_text.encode()
    assert "Écho" in original.body_text
    (span,) = original.spans
    assert (span.start_byte, span.end_byte) == (0, len(raw))
    assert (
        original.expected_body_sha256
        == span.expected_slice_sha256
        == sha256(raw).hexdigest()
    )


def test_source_bytes_survive_a_different_database_timezone(reservation):
    record, *_ = reservation
    original = recovery._reservation(*reservation)
    record["created_at"] = record["created_at"].astimezone(
        timezone(timedelta(hours=-5))
    )
    recovered = recovery._reservation(*reservation)
    assert recovered.model_dump_json() == original.model_dump_json()
    record["created_at"] = record["created_at"].replace(tzinfo=None)
    with pytest.raises(ValueError, match="timestamp"):
        recovery._reservation(*reservation)


@pytest.mark.parametrize(
    "field",
    [
        "managed_world_id",
        "native_world_id",
        "operation_id",
        "binding_version",
        "expected_revision_id",
        "principal_subject",
    ],
)
def test_wrong_scope_never_reaches_core(reservation, field):
    record, identity, principal, bound = reservation
    old = record[field]
    record[field] = 5 if field == "binding_version" else str(uuid4())
    with pytest.raises(ValueError):
        recovery._reservation(*reservation)
    if field != "principal_subject":
        record["request"][field], record[field] = record[field], old
        _save_request(record)
        with pytest.raises(ValueError):
            recovery._reservation(*reservation)


def test_malformed_or_changed_request_rejected(reservation):
    record, *_ = reservation
    record["request"]["name"] = "another"
    with pytest.raises(ValueError):
        recovery._reservation(*reservation)
    record["request"]["name"] = " padded "
    _save_request(record)
    with pytest.raises(ValueError):
        recovery._reservation(*reservation)


def test_binding_changed_before_read(reservation, monkeypatch):
    monkeypatch.setattr(
        graph, "_resolve_binding", lambda world: dict(reservation[3], binding_version=6)
    )
    with pytest.raises(graph.NativeGraphExplorerError) as error:
        recovery._reservation(*reservation)
    assert error.value.code == "binding_changed"


def test_revoked_during_core_read_wins_over_missing_record(reservation, monkeypatch):
    record, identity, principal, bound = reservation
    source = recovery._reservation(*reservation)
    record.update(
        source_admission_id=source.admission_id, prepared={}, status="prepared"
    )
    seen = []

    def revoked(*args):
        raise graph.NativeGraphExplorerError("access_denied", "Denied", 403)

    class Command:
        request = source

        def prepare(self, database):
            return "pin"

        def read(self, database, pin):
            seen.append(pin)
            monkeypatch.setattr(graph, "_require_access", revoked)
            return None

    monkeypatch.setattr(recovery, "reserved_source", lambda *args, **kwargs: Command())
    with pytest.raises(graph.NativeGraphExplorerError) as error:
        recovery.reopen_record_review(
            record,
            identity=identity,
            principal=principal,
            bound=bound,
            database=None,
            domain=None,
            profile=None,
            graph_schema="dm_vnext_graph_v1",
            authorize=None,
        )
    assert error.value.status == 403
    assert seen == ["pin"]


def test_source_support_is_explicit(reservation):
    from importlib.util import find_spec

    record, identity, principal, bound = reservation
    kwargs = dict(
        identity=identity,
        principal=principal,
        bound=bound,
        domain=None,
        profile=None,
        authorize=lambda *_: False,
    )
    if find_spec("dungeonmind.infrastructure.postgres.record_source") is None:
        with pytest.raises(ValueError, match="record source support"):
            recovery.reserved_source(record, **kwargs)
    else:
        command = recovery.reserved_source(record, **kwargs)
        assert command.request == recovery._reservation(*reservation)
        assert command.authorize is kwargs["authorize"]


@pytest.mark.parametrize(
    "schema", ["dm_vnext_graph_v1", graph.NATIVE_AUDIENCE_GRAPH_SCHEMA]
)
def test_reopen_uses_verified_source_and_original_intent(
    reservation, monkeypatch, schema
):
    from types import SimpleNamespace
    from graph_memory.vnext.domain_runtime import dungeonbuddy_dnd5e_manual_profile

    record, identity, principal, bound = reservation
    source = recovery._reservation(*reservation)
    profile = dungeonbuddy_dnd5e_manual_profile()
    receipt_json = {"source_authority_epoch": 1}
    receipt = SimpleNamespace(
        publication_receipt=SimpleNamespace(published_revision_id="child"),
        bindings=[SimpleNamespace(evidence_ref_id="evidence:one")],
        model_dump=lambda **kw: dict(receipt_json),
    )
    record.update(
        source_admission_id=source.admission_id,
        source_receipt=dict(receipt_json),
        prepared={"stored": "packet"},
        parent_revision_id="child",
    )

    class Command:
        request = source

        def prepare(self, database):
            return "pin"

        def read(self, database, pin):
            assert pin == "pin"
            return receipt

        def dispatch(self, *args):
            pytest.fail("review recovery attempted a write")

    monkeypatch.setattr(recovery, "reserved_source", lambda *args, **kwargs: Command())
    calls = []

    def decode(packet, **kwargs):
        calls.append(packet)
        return kwargs

    monkeypatch.setattr(recovery, "decode_record_review", decode)

    def reopen():
        return recovery.reopen_record_review(
            record,
            identity=identity,
            principal=principal,
            bound=bound,
            database=None,
            domain="pinned",
            profile=profile,
            graph_schema=schema,
            authorize=None,
        )

    context = reopen()
    assert context["verified_source"] is receipt
    assert context["publication_id"] == graph._publication_id(
        identity.operation_id, principal.subject, bound
    )
    assert (
        context["domain_contract"] == "pinned"
        and context["semantic_profile"] is profile
    )
    assert context["intent"] == graph._intent(
        record["request"],
        "evidence:one",
        bound["native_world_id"],
        profile,
        audience_schema=schema == graph.NATIVE_AUDIENCE_GRAPH_SCHEMA,
        principal_subject=principal.subject,
    )
    for field, value in (
        ("parent_revision_id", "other"),
        ("source_receipt", {"source_authority_epoch": True}),
        ("source_admission_id", "other"),
        ("status", "rejected"),
    ):
        old = record[field]
        record[field] = value
        with pytest.raises(ValueError):
            reopen()
        record[field] = old
    receipt = None
    with pytest.raises(ValueError, match="source readback"):
        reopen()
    assert calls == [record["prepared"]]
