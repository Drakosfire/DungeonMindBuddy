"""Opt-in qualification on separate disposable APP and paired native databases."""

from datetime import UTC, datetime
from functools import partial
from uuid import uuid4

import psycopg
import pytest
from dungeonmind.application.vnext import initialize_empty_knowledge_space
from dungeonmind.infrastructure.postgres import PostgresDatabase, PostgresNativeSourceEvidenceRepository

from application_state.world_catalog.service import save_world
from apps.live_control_server.integrations.dungeonmind.world_purge_preview import preview_native_world
from apps.live_control_server.services.world_batch_preview import preview_world_batch
from apps.live_control_server.services.world_local_review import review_local_world
from graph_memory.vnext.domain_runtime import (
    dungeonbuddy_dnd5e_custom_predicate_profile, dungeonbuddy_world_domain_contract,
)
from tests.application_state.test_world_catalog_postgres import _catalog, stamp_dsn
from tests.test_native_recap_source_admission import native_core_dsn  # noqa: F401


@pytest.fixture
def owned(stamp_dsn, native_core_dsn, monkeypatch, tmp_path):
    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path))
    record = _catalog().records[0].model_copy(update={"access_grants": []})
    save_world(record, expected_revision=0)
    database = PostgresDatabase(native_core_dsn)
    return record, database, PostgresNativeSourceEvidenceRepository(database)


def initialize(repo, space):
    initialize_empty_knowledge_space(
        repository=repo, space_id=space, initialization_id="fixture:"+space, created_at=datetime.now(UTC),
        domain_contract=dungeonbuddy_world_domain_contract(),
        semantic_profile=dungeonbuddy_dnd5e_custom_predicate_profile(),
    )


def test_native_review_requires_owned_existing_head_and_replays_exact_digest(owned, stamp_dsn):
    from application_state.errors import ApplicationStateNotFoundError
    from apps.live_control_server.services.world_batch_recovery import _expire_unclaimed

    record, database, repo = owned
    actor, world = record.owner_subject, record.world_id
    space = record.native_graph_binding.native_world_id
    local = review_local_world(actor_subject=actor, world_id=world)
    operation = uuid4()
    with pytest.raises(ApplicationStateNotFoundError):
        preview_native_world(database, actor_subject="other", local=local, operation_id=operation)

    def review():
        return preview_world_batch(actor_subject=actor, world_ids=[world], allowed=frozenset({world}),
                                   operations={world:operation}, preview=partial(preview_native_world, database))

    assert review().unavailable == (world,)
    with database.transaction() as conn:
        assert not conn.execute("SELECT FROM dungeonmind.knowledge_spaces WHERE space_id=%s", (space,)).fetchone()
    initialize(repo, space)
    original = repo.get_head(space)
    batch = review()
    assert not batch.unavailable
    assert batch.eligible[0].native["request"]["expected_revision_id"] == original.head_revision_id
    summary = batch.display(actor)
    assert summary["eligible"]["totals"]["revisions"] == 1
    assert summary == review().display(actor)
    assert repo.get_head(space) == original
    with psycopg.connect(stamp_dsn) as conn:
        assert not conn.execute("SELECT FROM workspace.purge_operation").fetchone()
    size = retain_pdf(repo, space)
    updated = review().display(actor)
    assert updated["eligible"]["totals"]["source_bytes"] == size
    assert updated["eligible"]["totals"]["source_records"] == 1
    assert updated["eligible"]["confirmation"] != summary["eligible"]["confirmation"]
    assert _expire_unclaimed(actor, world, operation) == "not_started"
    assert review().unavailable == (world,)


def pdf_upload(space):
    from hashlib import sha256
    from io import BytesIO

    from dungeonmind.contracts.vnext.pdf_region import NativePdfSourceAdmissionV1
    from pypdf import PdfWriter

    stream = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    writer.write(stream)
    data = stream.getvalue()
    return NativePdfSourceAdmissionV1(
        space_id=space, admission_id="fixture:pdf", created_at=datetime.now(UTC),
        content_sha256=sha256(data).hexdigest(), source_classification="test:pdf",
        authority="primary", visibility={"kind": "public"},
    ), data


def retain_pdf(repo, space):
    command, data = pdf_upload(space)
    repo.retain_native_pdf_source(command, data)
    return len(data)


def test_preview_reuses_read_only_connection_and_sees_intervening_upload(owned, native_core_dsn, monkeypatch):
    record, _, repo = owned
    database = PostgresDatabase(native_core_dsn)
    space = record.native_graph_binding.native_world_id
    initialize(repo, space)
    local = review_local_world(actor_subject=record.owner_subject, world_id=record.world_id)
    connections = []
    connect = database.connect
    get_head = PostgresNativeSourceEvidenceRepository.get_head

    def track():
        conn = connect()
        connections.append(conn)
        return conn

    def upload_after_head(reader, key):
        result = get_head(reader, key)
        assert connections[0].read_only
        retain_pdf(repo, key)
        return result

    monkeypatch.setattr(database, "connect", track)
    monkeypatch.setattr(PostgresNativeSourceEvidenceRepository, "get_head", upload_after_head)
    native, _ = preview_native_world(database, actor_subject=record.owner_subject, local=local, operation_id=uuid4())
    assert len(connections) == 1 and connections[0].closed
    assert native["counts"]["pdf_sources"] == 1


def test_preview_rechecks_binding_and_conflicting_claim_before_native_access(owned, monkeypatch):
    from apps.live_control_server.services.world_purge_consent import claim_world_purge

    record, database, repo = owned
    actor, world = record.owner_subject, record.world_id
    stale = review_local_world(actor_subject=actor, world_id=world)
    new_binding = record.native_graph_binding.model_copy(update={"native_world_id": "native:replacement",
                                                                 "binding_version": 8})
    save_world(record.model_copy(update={"native_graph_binding": new_binding}),
               expected_revision=stale.binding.catalog_revision)
    current = review_local_world(actor_subject=actor, world_id=world)
    initialize(repo, new_binding.native_world_id)

    def unexpected(*args, **kwargs):
        pytest.fail("native head read before verifying exclusive ownership")

    with monkeypatch.context() as patch:
        patch.setattr(PostgresNativeSourceEvidenceRepository, "get_head", unexpected)
        assert preview_native_world(database, actor_subject=actor, local=stale, operation_id=uuid4()) is None
    operation = uuid4()
    native, provider = preview_native_world(database, actor_subject=actor, local=current, operation_id=operation)
    claim_world_purge(actor_subject=actor, world_id=world, operation_id=operation, expected=current,
                      native_preview=native, provider_preview=provider, confirmation=provider["confirmation"])
    monkeypatch.setattr(PostgresNativeSourceEvidenceRepository, "get_head", unexpected)
    assert preview_native_world(database, actor_subject=actor, local=current, operation_id=uuid4()) is None


@pytest.fixture
def purge_database(owned, native_core_dsn):
    """Exercise the provider as an externally provisioned disposable role."""
    _, admin, _ = owned
    with admin.transaction() as conn:
        if conn.execute("SELECT 1 FROM pg_roles WHERE rolname='dmb_fixture_purge'").fetchone() is None:
            pytest.skip("requires isolated dmb_fixture_purge role")
        assert conn.execute("""
            SELECT NOT (rolsuper OR rolcanlogin OR rolinherit OR rolcreaterole OR rolcreatedb OR rolbypassrls)
            AND NOT EXISTS (SELECT FROM pg_auth_members WHERE member=r.oid)
            AS restricted FROM pg_roles r WHERE rolname='dmb_fixture_purge'
        """).fetchone()["restricted"]
        conn.execute("SET LOCAL search_path TO dungeonmind")
        conn.execute("""
            GRANT USAGE ON SCHEMA dungeonmind TO dmb_fixture_purge;
            GRANT SELECT ON worlds, world_identity_claim, knowledge_operator_source_preparations,
                knowledge_operator_source_artifacts TO dmb_fixture_purge;
            GRANT SELECT, INSERT(operation_id,purge_id,cancellation,fingerprint) ON deletion_decision TO dmb_fixture_purge;
            GRANT SELECT, INSERT ON knowledge_deletion_receipts TO dmb_fixture_purge;
            GRANT SELECT, UPDATE(epoch) ON knowledge_native_source_authority TO dmb_fixture_purge;
            GRANT SELECT, DELETE ON selective_read_records, selective_read_buckets,
                selective_read_proofs, selective_read_activations, knowledge_native_read_artifacts,
                knowledge_native_span_terms, knowledge_native_source_spans, knowledge_native_source_withdrawals,
                knowledge_native_pdf_sources, knowledge_prospective_publication_results,
                knowledge_head_events, knowledge_heads TO dmb_fixture_purge;
            GRANT SELECT, DELETE, UPDATE(space_id) ON knowledge_spaces, knowledge_revisions,
                knowledge_space_provisioning_receipts, knowledge_publication_receipts,
                knowledge_native_source_admissions, knowledge_native_source_extensions,
                knowledge_native_source_publications TO dmb_fixture_purge
        """)
    database = PostgresDatabase(native_core_dsn + "?options=-crole%3Ddmb_fixture_purge")
    with database.transaction() as conn:
        assert conn.execute("SELECT current_user").fetchone()["current_user"] == "dmb_fixture_purge"
        assert not conn.execute("""
            SELECT has_any_column_privilege('dungeonmind.knowledge_deletion_receipts', 'UPDATE') AS allowed
        """).fetchone()["allowed"]
        for privilege in ("DELETE", "TRUNCATE"):
            assert not conn.execute("""
                SELECT has_table_privilege('dungeonmind.knowledge_deletion_receipts', %s) AS allowed
            """, (privilege,)).fetchone()["allowed"]
    return database


def test_world_review_requires_receipt_read_before_claim(owned, purge_database):
    from dungeonmind.domain.errors import PersistenceIntegrityError

    record, admin, repo = owned
    space = record.native_graph_binding.native_world_id
    initialize(repo, space)
    head = repo.get_head(space)
    local = review_local_world(actor_subject=record.owner_subject, world_id=record.world_id)
    with admin.transaction() as conn:
        conn.execute("REVOKE SELECT ON dungeonmind.knowledge_deletion_receipts FROM dmb_fixture_purge")
    with pytest.raises(PersistenceIntegrityError, match="knowledge_deletion_receipts") as denied:
        preview_native_world(purge_database, actor_subject=record.owner_subject, local=local, operation_id=uuid4())
    assert isinstance(denied.value.__cause__, psycopg.errors.InsufficientPrivilege)
    assert repo.get_head(space) == head
    assert review_local_world(actor_subject=record.owner_subject, world_id=record.world_id) == local


@pytest.mark.parametrize("record_backed", [False, True])
def test_restricted_world_deletion_recovers_ack(
    owned, stamp_dsn, monkeypatch, purge_database, record_backed,
):
    if record_backed:
        _, admin, _ = owned
        with admin.transaction() as conn:
            conn.execute("""
                GRANT SELECT ON dungeonmind.knowledge_graph_storage TO dmb_fixture_purge;
                GRANT SELECT, DELETE, UPDATE(space_id) ON dungeonmind.knowledge_record_versions
                    TO dmb_fixture_purge;
                GRANT EXECUTE ON FUNCTION dungeonmind.release_record_world(text) TO dmb_fixture_purge
            """)
    _confirm_world(owned, stamp_dsn, monkeypatch, True, purge_database, record_backed=record_backed)


@pytest.mark.parametrize("lose_ack", [False, True])
def test_confirm_native_world_preserves_other_owner_and_identical_pdf(owned, stamp_dsn, monkeypatch, lose_ack):
    _confirm_world(owned, stamp_dsn, monkeypatch, lose_ack, owned[1])


def _populate_converted_world(repo, space):
    from hashlib import sha256
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1
    from dungeonmind.infrastructure.postgres.record_source import RecordSourceCommand
    from tests.test_record_statement_write import convert_lane

    db = repo._database
    parent = repo.get_head(space).head_revision_id
    convert_lane(db, space, parent)
    text = "A lighthouse stands on the island."
    digest = sha256(text.encode()).hexdigest()
    request = NativeTextSourceAdmissionV1(
        space_id=space, admission_id="island", expected_parent_revision_id=parent,
        created_at=datetime.now(UTC), body_text=text, expected_body_sha256=digest,
        source_classification="dungeonbuddy.source:worldbuilding", authority="primary",
        visibility={"kind": "public"},
        spans=[dict(client_ref="island", evidence_role="support", start_byte=0,
                    end_byte=len(text.encode()), expected_slice_sha256=digest)],
    )
    writer = RecordSourceCommand(
        request, dungeonbuddy_world_domain_contract(), dungeonbuddy_dnd5e_custom_predicate_profile(),
        lambda _, selected: selected == request,
    )
    intent = writer.prepare(db)
    writer.dispatch(db, intent)
    assert writer.read(db, intent) is not None
    with db.transaction() as conn:
        assert conn.execute(
            "SELECT 1 FROM dungeonmind.knowledge_record_versions WHERE space_id=%s", (space,)
        ).fetchone()


def _confirm_world(owned, stamp_dsn, monkeypatch, lose_ack, database, *, record_backed=False):
    import asyncio
    from application_state.errors import ApplicationStateConflictError
    from apps.live_control_server.integrations.dungeonmind.world_purge_execution import dispatch_native_world
    from apps.live_control_server.services.world_batch_confirmation import confirm_world_batch
    from tests.application_state.test_world_catalog_postgres import _world

    record, _, repo = owned
    actor, world = record.owner_subject, record.world_id
    space = record.native_graph_binding.native_world_id
    other = "native:preserved"
    binding = record.native_graph_binding.model_copy(update={"native_world_id": other})
    save_world(_world("preserved", owner="neighbor", binding=binding).model_copy(update={"access_grants":[]}),
               expected_revision=0)
    for key in (space, other):
        initialize(repo, key)
        if record_backed and key == space:
            _populate_converted_world(repo, key)
        retain_pdf(repo, key)
    survivor = repo.get_head(other)
    from dungeonmind.infrastructure.postgres.vnext_deletion import PostgresDeletionAuthority

    confirms = []
    original_confirm = PostgresDeletionAuthority.confirm

    def confirm(self, **kwargs):
        confirms.append(kwargs["request"]["operation_id"])
        receipt = original_confirm(self, **kwargs)
        if lose_ack:
            raise ConnectionError("native commit succeeded but its acknowledgement was lost")
        return receipt

    monkeypatch.setattr(PostgresDeletionAuthority, "confirm", confirm)

    def pdfs():
        with database.transaction() as conn:
            return {r["space_id"]: bytes(r["body_bytes"]) for r in conn.execute(
                "SELECT space_id,body_bytes FROM dungeonmind.knowledge_native_pdf_sources")}

    before = pdfs()
    assert before[space] == before[other]
    review = preview_world_batch(actor_subject=actor, world_ids=[world,"preserved"], allowed=frozenset({world}),
                                 preview=partial(preview_native_world, database))
    assert review.unavailable == ("preserved",)
    operation = review.eligible[0].operation_id
    calls = []

    def dispatch(**kwargs):
        calls.append(kwargs)
        with pytest.raises(ApplicationStateConflictError):
            dispatch_native_world(database, actor_subject="neighbor", operation_id=operation)
        dispatch_native_world(database, **kwargs)

    def unexpected(**kwargs):
        pytest.fail("verified first dispatch should not require a second readback")

    def submit():
        return asyncio.run(confirm_world_batch(
            actor_subject=actor, selection=review.eligible,
            confirmation=review.display(actor)["eligible"]["confirmation"], dispatch=dispatch, readback=unexpected))

    assert submit() == {world:"complete"}
    assert submit() == {world:"complete"}
    assert calls == [dict(actor_subject=actor, operation_id=operation)]
    assert confirms == [str(operation)]
    with pytest.raises(ApplicationStateConflictError):
        dispatch_native_world(database, actor_subject=actor, operation_id=operation)
    assert repo.get_head(space) is None
    assert repo.get_head(other) == survivor
    if record_backed:
        with database.transaction() as conn:
            assert not conn.execute(
                "SELECT 1 FROM dungeonmind.knowledge_record_versions WHERE space_id=%s", (space,)
            ).fetchone()
            assert not conn.execute(
                "SELECT 1 FROM dungeonmind.knowledge_graph_storage WHERE space_id=%s", (space,)
            ).fetchone()
    assert pdfs() == {other:before[other]}
    with psycopg.connect(stamp_dsn) as conn:
        assert conn.execute("SELECT world_id FROM workspace.managed_world").fetchall() == [("preserved",)]
        assert conn.execute("""SELECT receipt IS NOT NULL, cleaned_at IS NOT NULL
            FROM workspace.purge_operation WHERE operation_id=%s""", (operation,)).fetchone() == (True, True)


def test_changed_native_inventory_cannot_remove_local_or_native_world(owned, stamp_dsn):
    from worldkeeper import PurgeVersionConflict
    from apps.live_control_server.integrations.dungeonmind.world_purge_execution import dispatch_native_world
    from apps.live_control_server.services.world_purge_consent import claim_world_purge

    record, database, repo = owned
    actor, world = record.owner_subject, record.world_id
    space = record.native_graph_binding.native_world_id
    initialize(repo, space)
    local = review_local_world(actor_subject=actor, world_id=world)
    operation = uuid4()
    native, provider = preview_native_world(database, actor_subject=actor, local=local, operation_id=operation)
    claim_world_purge(actor_subject=actor, world_id=world, operation_id=operation, expected=local,
                      native_preview=native, provider_preview=provider, confirmation=provider["confirmation"])
    retain_pdf(repo, space)
    with pytest.raises(PurgeVersionConflict):
        dispatch_native_world(database, actor_subject=actor, operation_id=operation)
    assert repo.get_head(space)
    with database.transaction() as conn:
        assert conn.execute("SELECT 1 FROM dungeonmind.knowledge_native_pdf_sources WHERE space_id=%s",
                            (space,)).fetchone()
    with psycopg.connect(stamp_dsn) as conn:
        assert conn.execute("""SELECT acknowledgement_sha256, receipt, cleaned_at
            FROM workspace.purge_operation JOIN workspace.managed_world USING(world_id)
            WHERE operation_id=%s""", (operation,)).fetchone() == (None, None, None)


def test_readback_outage_after_pin_retains_app_world_without_redispatch(owned, stamp_dsn, monkeypatch):
    import asyncio
    from dungeonmind.infrastructure.postgres.vnext_deletion import PostgresDeletionAuthority
    from apps.live_control_server.integrations.dungeonmind.world_purge_execution import dispatch_native_world
    from apps.live_control_server.services.world_batch_confirmation import confirm_world_batch

    record, database, repo = owned
    actor, world = record.owner_subject, record.world_id
    space = record.native_graph_binding.native_world_id
    initialize(repo, space)
    review = preview_world_batch(actor_subject=actor, world_ids=[world], allowed=frozenset({world}),
                                 preview=partial(preview_native_world, database))
    op = review.eligible[0].operation_id
    dispatches, reads, retries = [], [], []

    def dispatch(**kwargs):
        dispatches.append(kwargs["operation_id"])
        dispatch_native_world(database, **kwargs)

    def unavailable(self, **kwargs):
        reads.append(kwargs["request"]["operation_id"])
        raise ConnectionError("receipt unavailable")

    def readback(**kwargs):
        retries.append(kwargs["operation_id"])
        raise ConnectionError("readback still offline")

    monkeypatch.setattr(PostgresDeletionAuthority, "receipt", unavailable)
    for _ in range(2):
        result = asyncio.run(confirm_world_batch(
            actor_subject=actor, selection=review.eligible,
            confirmation=review.display(actor)["eligible"]["confirmation"], dispatch=dispatch, readback=readback))
        assert result == {world:"recover_native"}
        with psycopg.connect(stamp_dsn) as conn:
            assert conn.execute("""SELECT acknowledgement_sha256 IS NOT NULL, receipt, cleaned_at
                FROM workspace.purge_operation JOIN workspace.managed_world USING(world_id)
                WHERE operation_id=%s""", (op,)).fetchone() == (True, None, None)
    assert repo.get_head(space) is None
    assert dispatches == [op]
    assert reads == [str(op), str(op)]
    assert retries == [op, op]

    from apps.live_control_server.routes.world_deletion import WorldDeletionProvider
    from apps.live_control_server.services.world_batch_recovery import recover_world_batch

    def no_cancel(*args, **kwargs):
        pytest.fail("a pinned success must never be cancelled")

    def recover():
        provider = WorldDeletionProvider.native(database, allow_cancel=True)
        return asyncio.run(recover_world_batch(
            actor_subject=actor, allowed=frozenset({world}), operations={world: op}, readback=provider.settle))

    def pin():
        with psycopg.connect(stamp_dsn) as conn:
            return conn.execute("SELECT acknowledgement_sha256 FROM workspace.purge_operation "
                                "WHERE operation_id=%s", (op,)).fetchone()[0]

    original = pin()
    monkeypatch.setattr(PostgresDeletionAuthority, "cancel", no_cancel)
    with monkeypatch.context() as patch:
        patch.setattr(PostgresDeletionAuthority, "decision", lambda *args, **kwargs: None)
        assert recover() == {world: "recover_native"}
        assert pin() == original
    assert recover() == {world: "complete"}
    assert pin() == original
    assert dispatches == [op]


@pytest.mark.parametrize("record_backed", [False, True])
def test_reserved_graph_activation_releases_both_locks_for_deletion(stamp_dsn, native_core_dsn, monkeypatch, record_backed):
    from application_state.world_catalog.service import get_world
    from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as source
    from apps.live_control_server.services.world_graph_binding import initialize_empty_world_graph
    from tests.application_state.test_purge_journal import _insert

    reserved = _catalog().records[3].model_copy(update={"access_grants": []})
    save_world(reserved, expected_revision=0)
    world = reserved.world_id
    space = reserved.native_graph_binding.native_world_id
    repo = PostgresNativeSourceEvidenceRepository(PostgresDatabase(native_core_dsn))
    monkeypatch.setattr(source, "_repository", lambda: repo)

    def authorize(target):
        assert target == world
        assert get_world(target).record.owner_subject == reserved.owner_subject

    if record_backed:
        from tests.test_record_statement_write import convert_lane

        monkeypatch.setattr(source, "_genesis_repository", lambda repo: repo)
        source._ensure_native_source_space(repo, world, space, authorize_world=authorize)
        convert_lane(repo._database, space, repo.get_head(space).head_revision_id)
        monkeypatch.setattr(type(repo), "get_revision", lambda *_: pytest.fail("snapshot load"))

    active = initialize_empty_world_graph(world, authorize_world=authorize)
    assert get_world(world).record == active
    assert active.native_graph_binding.status == "active"
    assert active.native_graph_binding.initialization_revision_id == repo.get_head(space).head_revision_id
    with psycopg.connect(stamp_dsn) as conn:
        with conn.transaction(force_rollback=True):
            _insert(conn, world, space, target_kind="world")


def test_pdf_upload_during_unrelated_world_removal(owned, stamp_dsn, monkeypatch):
    from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as source
    from tests.application_state.test_purge_journal import _insert

    record, _, repo = owned
    binding = record.native_graph_binding
    space = binding.native_world_id
    initialize(repo, space)
    monkeypatch.setattr(source, "_repository", lambda: repo)
    monkeypatch.setattr(source, "_source_world_binding", lambda *_: binding)
    with psycopg.connect(stamp_dsn) as conn:
        _insert(conn, "unrelated", "native:unrelated", target_kind="world")
    command, data = pdf_upload(space)
    revision = source.retain_pdf_in_bound_world(record.world_id, binding, command, data)
    assert repo.get_native_pdf_source(space, revision.source_revision_id)[3] == data


def test_world_claim_after_genesis_blocks_text_publication(tmp_path, stamp_dsn, native_core_dsn, monkeypatch):
    from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as source
    from tests.application_state.test_purge_journal import _insert
    from apps.live_control_server.services.world_container_registry import create_world_container
    from tests.test_demo_j1_native_world_source_admission import _committed_source, _admit

    reserved = create_world_container(name="Publication race", owner_subject="owner")
    world, record = _committed_source(tmp_path, provisioned=True, world=reserved)
    space = world.native_graph_binding.native_world_id
    repo = PostgresNativeSourceEvidenceRepository(PostgresDatabase(native_core_dsn))
    monkeypatch.setattr(source, "_repository", lambda: repo)
    publish = source.publish_native_text_source_evidence
    heads = []

    def claim_after_genesis(**kwargs):
        heads.append(repo.get_head(space))
        with psycopg.connect(stamp_dsn) as conn:
            # Simulate a reservation reviewed before genesis. The native provider
            # will reject retirement, but publication must stop while the claim exists.
            _insert(conn, world.world_id, space, target_kind="world", target_id=space,
                    catalog_revision=1, binding_version=world.native_graph_binding.binding_version,
                    absent_provisioning_id=world.native_graph_binding.provisioning_id)
        return publish(**kwargs)

    monkeypatch.setattr(source, "publish_native_text_source_evidence", claim_after_genesis)
    with pytest.raises(source.NativeWorldSourceAdmissionError) as blocked:
        _admit(tmp_path, record.document_id)
    assert blocked.value.code == "world_removal_pending"
    assert heads == [repo.get_head(space)] and heads[0] is not None


def test_reserved_world_review_requires_native_absence_and_exact_owner(owned, stamp_dsn):
    from dataclasses import replace

    from dungeonmind.application.vnext.deletion import DeletionRefused
    from worldkeeper import ReservedWorldPurgeTarget

    from application_state.errors import ApplicationStateConflictError, ApplicationStateNotFoundError
    from apps.live_control_server.integrations.dungeonmind.world_purge_preview import _provider_wire
    from apps.live_control_server.services.world_local_review import confirm_local_world

    _, database, repo = owned
    record = _catalog().records[3].model_copy(update={"access_grants": []})
    save_world(record, expected_revision=0)
    actor, world = record.owner_subject, record.world_id
    binding = record.native_graph_binding
    space = binding.native_world_id
    local = review_local_world(actor_subject=actor, world_id=world)
    operation = uuid4()
    review = partial(preview_native_world, database, operation_id=operation)
    with pytest.raises(ApplicationStateNotFoundError):
        review(actor_subject="other", local=local)
    stale = replace(local, binding=replace(local.binding, provisioning_id="provision:" + "f" * 32))
    assert review(actor_subject=actor, local=stale) is None
    native, provider = review(actor_subject=actor, local=local)
    assert native["request"]["absent_provisioning_id"] == binding.provisioning_id
    assert "expected_revision_id" not in native["request"]
    assert not any(native["counts"].values())
    assert _provider_wire().validate_python(provider).target == ReservedWorldPurgeTarget(
        space, binding.provisioning_id)
    assert review(actor_subject=actor, local=local) == (native, provider)
    with pytest.raises(ApplicationStateConflictError):
        with confirm_local_world(actor_subject=actor, world_id=world, expected=stale):
            pytest.fail("Stale reservation reached World confirmation")
    with psycopg.connect(stamp_dsn) as conn:
        assert not conn.execute("SELECT FROM workspace.purge_operation").fetchone()
    with database.transaction() as conn:
        assert not conn.execute("SELECT FROM dungeonmind.knowledge_spaces WHERE space_id=%s", (space,)).fetchone()
    initialize(repo, space)
    head = repo.get_head(space)
    with pytest.raises(DeletionRefused):
        review(actor_subject=actor, local=local)
    assert repo.get_head(space) == head


@pytest.mark.parametrize("offline", [False, True])
def test_mixed_batch_retires_reserved_and_active_worlds(owned, stamp_dsn, purge_database, monkeypatch, offline):
    import asyncio
    from hashlib import sha256

    from dungeonmind.infrastructure.postgres.vnext_deletion import PostgresDeletionAuthority

    from application_state.errors import ApplicationStateConflictError
    from apps.live_control_server.integrations.dungeonmind.world_purge_execution import dispatch_native_world
    from apps.live_control_server.services.world_batch_recovery import _expire_unclaimed
    from apps.live_control_server.services.world_batch_confirmation import confirm_world_batch
    from apps.live_control_server.services.world_purge_consent import claim_world_purge

    active, admin, repo = owned
    actor = active.owner_subject
    initialize(repo, active.native_graph_binding.native_world_id)
    reserved, sibling = _catalog().records[3:5]
    for record in (reserved, sibling):
        save_world(record.model_copy(update={"access_grants": []}), expected_revision=0)
    space = reserved.native_graph_binding.native_world_id
    with psycopg.connect(stamp_dsn) as conn:
        conn.execute("""INSERT INTO content.work_object
            (work_object_id, kind, world_id, title, status, object_revision, created_at, updated_at)
            VALUES (gen_random_uuid(),'plan',%s,'Test','active',1,now(),now())""", (reserved.world_id,))
    keys = [reserved.world_id, active.world_id]
    review = preview_world_batch(actor_subject=actor, world_ids=keys, allowed=frozenset(keys),
                                 preview=partial(preview_native_world, purge_database))
    assert not review.unavailable
    summary = review.display(actor)["eligible"]
    assert [row["world_id"] for row in summary["worlds"]] == keys
    assert summary["totals"]["adventures"] == summary["totals"]["revisions"] == 1
    item = review.eligible[0]

    expired = uuid4()
    stale = preview_world_batch(actor_subject=actor, world_ids=[reserved.world_id], allowed=frozenset(keys),
                                operations={reserved.world_id: expired}, preview=partial(preview_native_world, purge_database))
    prior, = stale.eligible
    assert _expire_unclaimed(actor, reserved.world_id, expired) == "not_started"
    with pytest.raises(ApplicationStateConflictError, match="expired"):
        claim_world_purge(actor_subject=actor, world_id=reserved.world_id, operation_id=expired,
                          expected=prior.local, native_preview=prior.native, provider_preview=prior.provider,
                          confirmation=prior.provider["confirmation"])
    with pytest.raises(ApplicationStateConflictError):
        claim_world_purge(actor_subject=actor, world_id=reserved.world_id, operation_id=item.operation_id,
                          expected=item.local, native_preview=item.native,
                          provider_preview=dict(item.provider, target={"space_id": space}),
                          confirmation=item.provider["confirmation"])

    dispatched = []
    original = PostgresDeletionAuthority.confirm

    def drop_ack(self, **kwargs):
        dispatched.append(kwargs["request"]["managed_world_id"])
        result = original(self, **kwargs)
        if dispatched[-1] == reserved.world_id:
            raise ConnectionError("Lost reservation retirement acknowledgement")
        return result

    monkeypatch.setattr(PostgresDeletionAuthority, "confirm", drop_ack)

    def readback(**kwargs):
        if not offline:
            pytest.fail("The provider should recover the receipt on first dispatch")

    def submit():
        return asyncio.run(confirm_world_batch(
            actor_subject=actor, selection=review.eligible, confirmation=summary["confirmation"],
            dispatch=partial(dispatch_native_world, purge_database), readback=readback))

    if offline:
        from apps.live_control_server.integrations.dungeonmind.world_purge_execution import recover_native_world
        from apps.live_control_server.services.world_batch_recovery import recover_world_batch

        receipt = PostgresDeletionAuthority.receipt

        def outage(self, **kwargs):
            if kwargs["request"]["managed_world_id"] == reserved.world_id:
                raise ConnectionError("unavailable")
            return receipt(self, **kwargs)

        with monkeypatch.context() as patch:
            patch.setattr(PostgresDeletionAuthority, "receipt", outage)
            assert submit() == {reserved.world_id: "recover_native", active.world_id: "complete"}
        calls = []

        def settle(**kwargs):
            calls.append(kwargs["operation_id"])
            recover_native_world(purge_database, allow_cancel=True, **kwargs)

        for _ in range(2):
            result = asyncio.run(recover_world_batch(
                actor_subject=actor, allowed=frozenset(keys), readback=settle,
                operations={w.local.binding.managed_world_id: w.operation_id for w in review.eligible}))
            assert result == dict.fromkeys(keys, "complete")
        assert calls == [item.operation_id]
    else:
        assert submit() == dict.fromkeys(keys, "complete")
    assert submit() == dict.fromkeys(keys, "complete")
    assert dispatched == keys
    with psycopg.connect(stamp_dsn) as conn:
        assert conn.execute("SELECT world_id FROM workspace.managed_world").fetchall() == [(sibling.world_id,)]
        assert not conn.execute("SELECT FROM content.work_object").fetchone()
    with admin.transaction() as conn:
        assert not conn.execute("SELECT FROM dungeonmind.knowledge_spaces WHERE space_id=%s", (space,)).fetchone()
        assert len(conn.execute("""SELECT FROM dungeonmind.world_identity_claim
            WHERE space_key=%s AND retired""", (sha256(space.encode()).hexdigest(),)).fetchall()) == 2


@pytest.mark.parametrize("reservation", [False, True])
def test_recover_uncommitted_claim_only_after_verified_cancellation(
        owned, stamp_dsn, purge_database, monkeypatch, reservation):
    import asyncio
    from dungeonmind.infrastructure.postgres.vnext_deletion import PostgresDeletionAuthority
    from application_state.errors import ApplicationStateConflictError
    from apps.live_control_server.integrations.dungeonmind.world_purge_execution import (
        dispatch_native_world, recover_native_world,
    )
    from apps.live_control_server.services.world_batch_recovery import recover_world_batch
    from apps.live_control_server.services.world_purge_consent import claim_world_purge

    active, admin, repo = owned
    record = active
    if reservation:
        record = _catalog().records[3].model_copy(update={"access_grants": []})
        save_world(record, expected_revision=0)
    else:
        initialize(repo, record.native_graph_binding.native_world_id)
    actor, world = record.owner_subject, record.world_id
    space = record.native_graph_binding.native_world_id
    op = uuid4()
    local = review_local_world(actor_subject=actor, world_id=world)
    native, provider = preview_native_world(purge_database, actor_subject=actor, local=local, operation_id=op)
    claim_world_purge(actor_subject=actor, world_id=world, operation_id=op, expected=local,
                      native_preview=native, provider_preview=provider, confirmation=provider["confirmation"])
    if not reservation:
        retain_pdf(repo, space)
    with psycopg.connect(stamp_dsn) as conn:
        conn.execute("REVOKE EXECUTE ON FUNCTION workspace.release_world_claim FROM PUBLIC")

    with pytest.raises(ApplicationStateConflictError):
        recover_native_world(purge_database, actor_subject="neighbor", operation_id=op, allow_cancel=True)

    from apps.live_control_server.routes.world_deletion import WorldDeletionProvider

    def recover(allowed):
        provider = WorldDeletionProvider.native(purge_database, allow_cancel=allowed)
        return asyncio.run(recover_world_batch(
            actor_subject=actor, operations={world: op}, allowed=frozenset({world}),
            readback=provider.settle))

    assert recover(False) == {world: "recover_native"}
    with admin.transaction() as conn:
        assert not conn.execute("SELECT FROM dungeonmind.deletion_decision").fetchall()
    cancel = PostgresDeletionAuthority.cancel
    calls = []

    def interrupt(self, **kwargs):
        calls.append(kwargs["request"]["operation_id"])
        cancel(self, **kwargs)
        raise TimeoutError

    monkeypatch.setattr(PostgresDeletionAuthority, "cancel", interrupt)
    assert recover(True) == {world: "recover_native"}
    assert recover(False) == {world: "recover_native"}
    assert recover(True) == {world: "not_started"}
    assert recover(True) == {world: "not_started"}
    assert calls == [str(op)]
    with pytest.raises(ApplicationStateConflictError):
        dispatch_native_world(purge_database, actor_subject=actor, operation_id=op)
    with admin.transaction() as conn:
        proof = conn.execute("SELECT cancellation FROM dungeonmind.deletion_decision").fetchone()["cancellation"]
        if not reservation:
            assert conn.execute("SELECT FROM dungeonmind.knowledge_native_pdf_sources").fetchone() is not None
    with psycopg.connect(stamp_dsn) as conn:
        assert conn.execute("SELECT proof FROM workspace.world_cancellation").fetchall() == [(proof,)]
    assert review_local_world(actor_subject=actor, world_id=world) == local


def test_world_provider_requires_opt_in_and_separate_connections(monkeypatch):
    from apps.live_control_server.integrations.dungeonmind.world_deletion_provider import hosted_world_deletion

    monkeypatch.delenv("DMB_WORLD_DELETION_ENABLED", raising=False)
    assert hosted_world_deletion() is None
    monkeypatch.setenv("DMB_WORLD_DELETION_ENABLED", "1")
    monkeypatch.setenv("DUNGEONMIND_WORLD_GRAPH_AUTHORITY_DATABASE_URL",
                       "postgresql://dmb_world_purge:private@localhost/native")
    monkeypatch.setenv("DMB_WORLD_PURGE_PASSWORD", "private")
    with pytest.raises(RuntimeError, match="World deletion configuration") as error:
        hosted_world_deletion()
    assert "private" not in str(error.value)


def test_hosted_registration_with_disposable_logins(
        owned, stamp_dsn, purge_database, native_core_dsn, monkeypatch):
    """Opt in only on isolated clusters prepared with the two temporary logins."""
    import os
    from apps.live_control_server.integrations.dungeonmind.world_deletion_provider import hosted_world_deletion
    from apps.live_control_server.services.world_purge_consent import claim_world_purge
    from apps.live_control_server.services.world_purge_status import world_purge_statuses

    if os.environ.get("DMB_TEST_WORLD_LOGINS") != "1":
        pytest.skip("requires disposable World deletion logins")
    record, admin, repo = owned
    actor, world = record.owner_subject, record.world_id
    space = record.native_graph_binding.native_world_id
    initialize(repo, space)
    monkeypatch.setenv("DMB_WORLD_DELETION_ENABLED", "1")
    monkeypatch.setenv("DUNGEONMIND_WORLD_GRAPH_AUTHORITY_DATABASE_URL", native_core_dsn)
    with psycopg.connect(stamp_dsn) as conn:
        conn.execute("""
            GRANT USAGE ON SCHEMA workspace,application_state TO dmb_world_settlement;
            GRANT SELECT ON application_state.schema_migrations,workspace.purge_operation,
                workspace.managed_world,workspace.world_access_grant,workspace.guest_release_asset,
                workspace.guest_release_pointer TO dmb_world_settlement;
            GRANT SELECT, UPDATE ON workspace.world_native_binding,workspace.guest_release,
                workspace.guest_release_publication_receipt TO dmb_world_settlement;
            GRANT UPDATE(revision) ON workspace.managed_world TO dmb_world_settlement;
            GRANT UPDATE(acknowledgement_sha256) ON workspace.purge_operation TO dmb_world_settlement;
            GRANT EXECUTE ON FUNCTION workspace.lock_world_admission TO dmb_world_settlement;
            GRANT EXECUTE ON FUNCTION workspace.release_world_claim TO dmb_world_settlement
        """)
    def register():
        # The fixture owner is a superuser. Check the actual restricted role
        # for the ordinary service connection during registration.
        from application_state.config import APPLICATION_STATE_DSN_ENV
        from urllib.parse import urlsplit

        with monkeypatch.context() as patch:
            url = urlsplit(stamp_dsn)
            runtime = url._replace(netloc="dmb_app_runtime@" + url.netloc.rsplit("@", 1)[-1])
            patch.setenv(APPLICATION_STATE_DSN_ENV, runtime.geturl())
            return hosted_world_deletion()

    with pytest.raises(RuntimeError, match="permissions"):
        register()
    with psycopg.connect(stamp_dsn) as conn:
        conn.execute("REVOKE EXECUTE ON FUNCTION workspace.release_world_claim FROM PUBLIC")
        conn.execute("GRANT EXECUTE ON FUNCTION workspace.release_world_claim TO dmb_app_runtime")
    with pytest.raises(RuntimeError, match="permissions"):
        register()
    with psycopg.connect(stamp_dsn) as conn:
        conn.execute("REVOKE EXECUTE ON FUNCTION workspace.release_world_claim FROM dmb_app_runtime")
    with admin.transaction() as conn:
        conn.execute("GRANT UPDATE(retired) ON dungeonmind.world_identity_claim TO dmb_world_purge")
    with pytest.raises(RuntimeError, match="permissions"):
        register()
    with admin.transaction() as conn:
        conn.execute("REVOKE UPDATE(retired) ON dungeonmind.world_identity_claim FROM dmb_world_purge")
    provider = register()
    assert provider is not None
    assert os.environ["DMB_WORLD_SETTLEMENT_PASSWORD"] not in repr(provider)
    assert os.environ["DMB_WORLD_PURGE_PASSWORD"] not in repr(provider)
    for cancel in (True, False):
        op = uuid4()
        local = review_local_world(actor_subject=actor, world_id=world)
        native, preview = provider.preview(actor_subject=actor, operation_id=op, local=local)
        claim_world_purge(actor_subject=actor, world_id=world, operation_id=op, expected=local,
                          native_preview=native, provider_preview=preview, confirmation=preview["confirmation"])
        if cancel:
            provider.settle(actor_subject=actor, operation_id=op)
            assert repo.get_head(space) is not None
        else:
            provider.dispatch(actor_subject=actor, operation_id=op)
            assert repo.get_head(space) is None
        assert world_purge_statuses(actor_subject=actor, operations={world: op}) == {
            world: "not_started" if cancel else "finish_local"}
    with admin.transaction() as conn:
        conn.execute("GRANT UPDATE ON dungeonmind.deletion_decision TO dmb_world_purge")
    with pytest.raises(RuntimeError, match="permissions"):
        register()
