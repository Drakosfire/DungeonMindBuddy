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
    assert context["source_receipt"] is receipt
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


@pytest.fixture
def reconciliation(reservation, monkeypatch):
    from dataclasses import dataclass

    @dataclass(frozen=True)
    class Result:
        child_revision_id: str
        results: tuple[int, ...]

    record, identity, principal, bound = reservation
    record.update(
        rejected=None, committed=None, committed_json=None, committed_sha256=None
    )
    command, review, source_policy, change_policy, database = (object() for _ in range(5))
    calls = []

    def source(row, **kwargs):
        assert row is record
        assert kwargs["authorize"] is source_policy
        return command

    def reopen(row, source, who, actor, scope, db, *args):
        assert row is record and source is command
        assert (who, actor, scope, db) == (identity, principal, bound, database)
        return review

    def check(read):
        def lookup(db, source, policy, prepared):
            assert (db, source, policy, prepared) == (
                database, command, change_policy, review
            )
            calls.append(prepared)
            return read()

        monkeypatch.setattr(recovery, "_read_commit", lookup)
        return recovery.reconcile_record_commit(
            record,
            identity=identity,
            principal=principal,
            bound=bound,
            database=database,
            domain=None,
            profile=None,
            graph_schema="dm_vnext_graph_v1",
            authorize=source_policy,
            authorize_change=change_policy,
        )

    monkeypatch.setattr(recovery, "reserved_source", source)
    monkeypatch.setattr(recovery, "_review_from_source", reopen)
    return record, Result("child", (1,)), check, calls


def test_unresolved_lookup_never_dispatches_or_marks_saved(reconciliation):
    record, verified, check, calls = reconciliation
    before = dict(record)
    assert check(lambda: None) is None
    assert check(lambda: verified) is verified

    def unavailable():
        raise TimeoutError

    with pytest.raises(TimeoutError):
        check(unavailable)
    assert record == before
    assert len(calls) == 3


@pytest.mark.parametrize(
    "change",
    [
        {"status": "prepared"},
        {"status": "rejected"},
        {"rejected": {}},
        {"committed": {}},
        {"committed_json": "{}"},
        {"committed_sha256": "unexpected"},
    ],
)
def test_contradictory_commit_state_never_reads_change(reconciliation, change):
    record, verified, check, calls = reconciliation
    record.update(change)
    with pytest.raises(ValueError):
        check(lambda: verified)
    assert not calls


def test_committed_result_requires_exact_authority_and_journal(reconciliation):
    record, verified, check, _ = reconciliation
    payload = {"child_revision_id": "child", "results": [1]}
    raw = graph.canonical_json(payload)
    record.update(
        status="committed",
        committed=payload,
        committed_json=raw,
        committed_sha256=graph.sha256_text(raw),
    )
    assert check(lambda: verified) is verified
    with pytest.raises(ValueError, match="missing"):
        check(lambda: None)
    for field, value in (
        ("committed", dict(payload, results=[True])),
        ("committed_json", raw + " "),
        ("committed_sha256", "other"),
    ):
        original = record[field]
        record[field] = value
        with pytest.raises(ValueError, match="differs"):
            check(lambda: verified)
        record[field] = original


@pytest.mark.parametrize("outcome", ["saved", "absent", "unavailable"])
def test_access_denial_during_commit_read_takes_precedence(
    reconciliation, outcome, monkeypatch
):
    _, verified, check, calls = reconciliation

    def revoked(*args):
        raise graph.NativeGraphExplorerError("access_denied", "Denied", 403)

    def read():
        monkeypatch.setattr(graph, "_require_access", revoked)
        if outcome == "unavailable":
            raise TimeoutError
        return verified if outcome == "saved" else None

    with pytest.raises(graph.NativeGraphExplorerError) as error:
        check(read)
    assert error.value.status == 403
    assert len(calls) == 1


def test_binding_change_during_commit_read_blocks_result(reconciliation, monkeypatch):
    _, verified, check, _ = reconciliation

    def read():
        monkeypatch.setattr(graph, "_resolve_binding", lambda world: {})
        return verified

    with pytest.raises(graph.NativeGraphExplorerError) as error:
        check(read)
    assert error.value.code == "binding_changed"


def test_authority_only_reads_the_reviewed_change(monkeypatch):
    import sys
    from types import SimpleNamespace

    calls = []

    class Authority:
        def __init__(self, database, source, authorize):
            calls.append((database, source, authorize))

        def read_prepared_change(self, prepared):
            calls.append(prepared)
            return "verified"

        def commit_and_verify(self, *args):
            pytest.fail("reconciliation attempted a write")

    module = "worldkeeper.integrations.dungeonmind.record_commit"
    monkeypatch.setitem(sys.modules, module, None)
    with pytest.raises(ValueError, match="record commit support"):
        recovery._read_commit(None, None, None, None)
    monkeypatch.setitem(
        sys.modules, module, SimpleNamespace(DungeonMindRecordCommitAuthority=Authority)
    )
    assert recovery._read_commit("db", "source", "policy", "review") == "verified"
    assert calls == [("db", "source", "policy"), "review"]


def _chain(reservation):
    from apps.live_control_server.services.pi_graph_connect import dependent_id

    record, identity, _, _ = reservation
    record["request"].update(
        kind="create_and_connect",
        existing_id="ent:person",
        predicate="knows",
        new_object_end="source",
        next_operation_id=dependent_id(identity),
        next_target_id="ent:harbor",
        next_predicate="visits",
    )
    _save_request(record)
    return record


def test_chain_binds_followup_without_changing_evidence_or_operation(reservation):
    record = _chain(reservation)
    original = recovery._reservation(*reservation)
    assert original.foreign_refs == ["dmb:graph-chain:v1:" + record["request_sha256"]]
    assert "ent:harbor" not in original.body_text and "visits" not in original.body_text
    assert original == recovery._reservation(*reservation)
    record["request"]["next_target_id"] = "ent:other"
    _save_request(record)
    altered = recovery._reservation(*reservation)
    assert original.admission_id == altered.admission_id
    assert original.foreign_refs != altered.foreign_refs
    assert original.body_text == altered.body_text
    for field in ("next_operation_id", "next_target_id", "next_predicate"):
        del record["request"][field]
    _save_request(record)
    single = recovery._reservation(*reservation)
    assert single.foreign_refs == [] and original.body_text == single.body_text


@pytest.mark.parametrize(
    "change",
    [
        {"next_operation_id": str(uuid4())},
        {"next_target_id": ""},
        {"next_predicate": " leading"},
        {"next_predicate": "bad label"},
        {"next_predicate": "knows", "next_target_id": "ent:person"},
        {"next_target_id": None},
    ],
)
def test_invalid_followup_never_builds_a_source(reservation, change):
    record = _chain(reservation)
    record["request"].update(change)
    _save_request(record)
    with pytest.raises((ValueError, graph.NativeGraphExplorerError)):
        recovery._reservation(*reservation)


@pytest.mark.parametrize("change", [{"next_target_id": "ent:other"}, {"next_predicate": "guards"}])
def test_core_rejects_substitution_against_bound_followup(reservation, change, monkeypatch):
    from dungeonmind.application.vnext.native_source_admission import (
        build_native_source_write_parts,
        source_record_command_sha256,
    )
    from dungeonmind.application.vnext.record_publication import RecordPublicationIntent
    from dungeonmind.domain.errors import PersistenceIntegrityError
    from dungeonmind.infrastructure.postgres import record_source

    record = _chain(reservation)
    _, identity, principal, bound = reservation

    def rebuild():
        return recovery.reserved_source(
            record,
            identity=identity,
            principal=principal,
            bound=bound,
            domain=None,
            profile=None,
            authorize=lambda *_: True,
        )

    original = rebuild().request
    parts = build_native_source_write_parts(request=original)
    intent = RecordPublicationIntent(
        original.space_id,
        original.admission_id,
        source_record_command_sha256(original, parts),
        "a" * 64,
    )
    reads = []
    monkeypatch.setattr(
        record_source,
        "read_record_append",
        lambda db, **kw: reads.append(kw["intent"]),
    )
    rebuild().read(None, intent)
    assert reads == [intent]
    record["request"].update(change)
    _save_request(record)
    with pytest.raises(
        PersistenceIntegrityError, match="source intent command mismatch"
    ):
        rebuild().read(None, intent)
    assert reads == [intent]
