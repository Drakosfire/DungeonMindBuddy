"""Receipt-bound removal using disposable drafts and a real APP journal."""

from pathlib import Path
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb
import pytest

from application_state.errors import ApplicationStateConflictError, ApplicationStateNotFoundError
from application_state.world_catalog import service
from application_state.world_catalog.purge import ProvisioningReservation, locked_world_review
from apps.live_control_server.services import statblock_generation_reconciliation as generation
from apps.live_control_server.services import threat_draft_store as store
from apps.live_control_server.services.world_statblock_erasure import erase_world_statblock_files, statblock_manifest
from apps.live_control_server.services.world_statblock_inventory import review_world_statblocks
from tests.application_state.test_world_catalog_postgres import _catalog
from tests.test_threat_draft_store import _world_create_request
from tests.test_world_statblock_inventory import _generated


@pytest.fixture
def claimed(tmp_path, application_state_dsn, monkeypatch, request):
    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path))
    _save_reviewed_world(reserved=getattr(request, "param", False))
    draft = _generated(tmp_path, "reviewed")
    store.create_threat_draft(tmp_path, _world_create_request(world_id="reviewed"))
    other = store.create_threat_draft(tmp_path, _world_create_request(world_id="other"))
    args, files = _claim_files(tmp_path, application_state_dsn)
    assert len(files) == 4
    return args, files, other, draft


def _save_reviewed_world(*, reserved):
    record = _catalog().records[-1]
    binding = _catalog().records[3].native_graph_binding if reserved else record.native_graph_binding
    service.save_world(record.model_copy(update={
        "access_grants": [], "owner_subject": "owner", "native_graph_binding": binding,
    }), expected_revision=0)


def _claim_files(tmp_path, application_state_dsn, *, stale_manifest=None):
    review = review_world_statblocks(tmp_path, {"reviewed"})["reviewed"]
    with locked_world_review(actor_subject="owner", world_id="reviewed") as (_, binding):
        manifest = statblock_manifest(binding, review)
    if stale_manifest:
        manifest["binding"].update(stale_manifest)
    operation = uuid4()
    request = dict(operation_id=str(operation), owner_subject="owner", managed_world_id="reviewed",
                   space_id=binding.space_id, target_kind="world")
    if isinstance(binding, ProvisioningReservation):
        request.update(target_id=binding.space_id, absent_provisioning_id=binding.provisioning_id,
                       catalog_revision=binding.catalog_revision, binding_version=binding.binding_version)
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        conn.execute("""INSERT INTO workspace.purge_operation
            (operation_id, owner_subject, world_id, space_id, request, native_preview, owner_preview,
             confirmation, request_sha256, preview_sha256, purge_id)
            VALUES (%s,'owner','reviewed',%s,%s,'{"version":1}',%s,'{"confirmed":true}',%s,%s,%s)""",
            (operation, binding.space_id, Jsonb(request), Jsonb(dict(statblock_files=manifest)),
             "a"*64, "b"*64, "purge:"+uuid4().hex*2))
        conn.execute("UPDATE workspace.purge_operation SET acknowledgement_sha256=repeat('a',64)")
        receipt = conn.execute("""UPDATE workspace.purge_operation SET receipt=jsonb_build_object(
            'request_sha256',request_sha256,'preview_sha256',preview_sha256,'purge_id',purge_id)
            RETURNING receipt""").fetchone()[0]
    args = dict(actor_subject="owner", world_id="reviewed", operation_id=operation, verified_receipt=receipt)
    files = [tmp_path / name for name, _ in manifest["files"]]
    return args, files


@pytest.mark.parametrize("stop", [1, 2, 3])
def test_retry_statblock_erasure_after_each_boundary(tmp_path, claimed, monkeypatch, stop):
    args, files, other, _ = claimed
    original = Path.unlink

    def interrupt(path, *a, **kw):
        if path == files[stop]:
            raise OSError("simulated interruption")
        return original(path, *a, **kw)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "unlink", interrupt)
        with pytest.raises(store.ThreatDraftStoreError):
            erase_world_statblock_files(**args)
    assert [path.exists() for path in files] == [i >= stop for i in range(4)]
    erase_world_statblock_files(**args)
    erase_world_statblock_files(**args)
    assert not any(path.exists() for path in files)
    assert store.get_threat_draft(tmp_path, other.draft_id) == other
    assert store._load_index(tmp_path).draft_ids == [other.draft_id]


def test_statblock_erasure_rechecks_receipt_owner_and_contents(tmp_path, claimed):
    args, files, _, _ = claimed
    with pytest.raises(ApplicationStateNotFoundError):
        erase_world_statblock_files(**(args | dict(actor_subject="other")))
    for wrong in [dict(operation_id=uuid4()), dict(verified_receipt={})]:
        with pytest.raises(ApplicationStateConflictError, match="receipt"):
            erase_world_statblock_files(**(args | wrong))
    with generation._reconciliation_lock(tmp_path):
        with pytest.raises(ApplicationStateConflictError, match="busy"):
            erase_world_statblock_files(**args)
    files[-1].write_bytes(files[-1].read_bytes() + b" ")
    with pytest.raises(ApplicationStateConflictError, match="changed"):
        erase_world_statblock_files(**args)
    assert all(path.is_file() for path in files)


def test_statblock_erasure_rechecks_new_foreign_reference(tmp_path, claimed):
    args, files, other, draft = claimed
    ref, = store.get_threat_draft(tmp_path, draft.draft_id).candidate_refs
    store.append_candidate_ref(tmp_path, draft_id=other.draft_id, expected_version=1, candidate_ref=ref)
    with pytest.raises(ApplicationStateConflictError, match="unresolved"):
        erase_world_statblock_files(**args)
    assert all(path.is_file() for path in files)


@pytest.mark.parametrize("populated", [False, True])
def test_statblock_erasure_rejects_missing_store(tmp_path, claimed, monkeypatch, populated):
    args, files, _, _ = claimed
    empty = tmp_path / "empty"
    empty.mkdir()
    if populated:
        other = store.create_threat_draft(empty, _world_create_request(world_id="unrelated"))
        review_world_statblocks(empty, {"unrelated"})
    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(empty))
    with pytest.raises(ApplicationStateConflictError, match="changed"):
        erase_world_statblock_files(**args)
    assert all(path.is_file() for path in files)
    if populated:
        assert store.get_threat_draft(empty, other.draft_id) == other


def test_statblock_erasure_stops_before_saved_provider_data(tmp_path):
    from application_state.world_catalog.purge import PurgeBinding
    from apps.live_control_server.models.statblock_mechanics_acceptance import AcceptedMechanicsRefV1
    from tests.test_statblock_acceptance_reconciliation import _locator

    draft = store.create_threat_draft(tmp_path, _world_create_request(world_id="reviewed"))
    store.attach_accepted_mechanics_ref(
        tmp_path, draft_id=draft.draft_id, expected_version=1,
        locator=AcceptedMechanicsRefV1.from_locator(
            _locator(), accepted_from_draft_version=1, accepted_at=draft.created_at, accepted_from_candidate_id=None,
        ),
    )
    review = review_world_statblocks(tmp_path, {"reviewed"})["reviewed"]
    with pytest.raises(ApplicationStateConflictError, match="provider cleanup"):
        statblock_manifest(PurgeBinding("owner", "reviewed", "space", 1, 1), review)


def test_world_provider_plan_empty_world_still_checks_detached_data(tmp_path, application_state_dsn):
    from application_state.unit_of_work import checked_unit_of_work
    from apps.live_control_server.services.world_statblock_inventory import plan_world_statblocks

    review = review_world_statblocks(tmp_path, {"reviewed"})["reviewed"]
    with checked_unit_of_work() as conn:
        assert plan_world_statblocks(conn, review) == ()
        conn.execute("""INSERT INTO mechanics_revision.pdf_portrait
            (world_id, draft_id, statblock_id, review_id, jpeg) VALUES ('reviewed',%s,'sb_other',%s,%s)""",
            (uuid4(), uuid4(), b"jpeg"))
        with pytest.raises(ApplicationStateConflictError, match="detached"):
            plan_world_statblocks(conn, review)


def test_world_provider_plan_rejects_foreign_association(application_state_dsn):
    from application_state.mechanics_revisions.service import world_purge_history
    from application_state.unit_of_work import checked_unit_of_work
    from application_state.world_mechanics.service import append_verified
    from tests.application_state.test_world_mechanics_associations_postgres import request, proof

    body = request()
    append_verified(request=body, proof=proof(), actor="gm")
    with checked_unit_of_work() as conn:
        keys = {body.draft_id: body.locator.statblock_id}
        assert world_purge_history(conn, world_id="elderwyld", targets=keys) == {body.draft_id: []}
        with pytest.raises(ApplicationStateConflictError, match="shared"):
            world_purge_history(conn, world_id="other", targets=keys)


def test_world_provider_plan_distinguishes_individual_purge_receipts(application_state_dsn):
    from application_state.mechanics_revisions.service import world_purge_history
    from application_state.unit_of_work import checked_unit_of_work

    draft = uuid4()
    with checked_unit_of_work() as conn:
        conn.execute("""INSERT INTO mechanics_revision.purge
            (statblock_id, world_id, draft_id, draft_version, expected_revision_id)
            VALUES ('sb_saved','reviewed',%s,1,'rev_first')""", (draft,))
        with pytest.raises(ApplicationStateConflictError, match="being removed"):
            world_purge_history(conn, world_id="reviewed", targets={})
        assert conn.execute("""SELECT mechanics_revision.complete_statblock_purge(
            'sb_saved','reviewed',%s,1,'rev_first')""", (draft,)).fetchone() == (True,)
        assert world_purge_history(conn, world_id="reviewed", targets={}) == {}
        for targets in ({draft: "sb_other"}, {uuid4(): "sb_saved"}):
            with pytest.raises(ApplicationStateConflictError, match="being removed"):
                world_purge_history(conn, world_id="reviewed", targets=targets)


@pytest.mark.parametrize("targets", [[], ["sb_one"]])
def test_world_provider_plan_rejects_old_snapshot(application_state_dsn, targets):
    from application_state.mechanics_revisions.purge import lock_world_statblocks
    from application_state.unit_of_work import unit_of_work

    with unit_of_work(application_state_dsn) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        conn.execute("SELECT count(*) FROM mechanics_revision.operation")
        with pytest.raises(RuntimeError, match="READ COMMITTED"):
            lock_world_statblocks(conn, targets)


def _reserve(conn, targets, files=None, *, evidence=None):
    from application_state.mechanics_revisions.purge import world_statblock_manifest

    operation = uuid4()
    request = dict(operation_id=str(operation), owner_subject="owner", managed_world_id="elderwyld",
                   space_id="native:eldyrwild", target_kind="world", target_id="native:eldyrwild",
                   binding_version=7, catalog_revision=1, expected_revision_id="rev:head")
    if files and "provisioning_id" in files["binding"]:
        request.pop("expected_revision_id")
        binding = files["binding"]
        request.update(space_id=binding["space_id"], target_id=binding["space_id"],
                       absent_provisioning_id=binding["provisioning_id"], catalog_revision=binding["catalog_revision"],
                       binding_version=binding["binding_version"])
    manifest = world_statblock_manifest("elderwyld", targets)
    conn.execute("""INSERT INTO workspace.purge_operation
        (operation_id, owner_subject, world_id, space_id, request, native_preview, owner_preview,
         confirmation, request_sha256, preview_sha256, purge_id)
        VALUES (%s,'owner','elderwyld',%s,%s,'{"version":1}',%s,'{"confirmed":true}',%s,%s,%s)""",
        (operation, request["space_id"], Jsonb(request), Jsonb(evidence or dict(statblock_targets=manifest, statblock_files=files)),
         "a"*64, "b"*64, "purge:"+uuid4().hex*2))
    return operation


def test_world_statblock_reservation_restart_and_rollback(application_state_dsn):
    from application_state.mechanics_revisions import purge
    from tests.application_state.test_world_mechanics_associations_postgres import _managed_world

    _managed_world()
    target = purge.PurgeTarget("sb_one", "elderwyld", uuid4(), 2, "rev_exact")
    other = purge.PurgeTarget("sb_two", "elderwyld", uuid4(), 3, "rev_two")
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        with pytest.raises(psycopg.errors.UniqueViolation):
            _reserve(conn, [target, other, target])
        assert conn.execute("SELECT count(*) FROM mechanics_revision.purge").fetchone() == (0,)
        assert conn.execute("SELECT count(*) FROM workspace.purge_operation").fetchone() == (0,)
        with conn.transaction(force_rollback=True):
            conn.execute("CREATE ROLE test_statblock_claim NOLOGIN")
            for schema in ("workspace", "media"):
                conn.execute(f"GRANT USAGE ON SCHEMA {schema} TO test_statblock_claim")
                conn.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA {schema} TO test_statblock_claim")
            conn.execute("GRANT INSERT ON workspace.purge_operation TO test_statblock_claim")
            conn.execute("SET LOCAL ROLE test_statblock_claim")
            _reserve(conn, [target, other])
        operation = _reserve(conn, [target, other])
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        assert conn.execute("""SELECT statblock_id,world_id,draft_id,draft_version,expected_revision_id
            FROM mechanics_revision.purge WHERE world_operation_id=%s AND NOT complete
            ORDER BY statblock_id""", (operation,)).fetchall() == [target.key(), other.key()]
        with pytest.raises(ApplicationStateConflictError, match="World deletion"):
            purge.find_receipt(world_id=target.world_id, draft_id=target.draft_id)
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            conn.execute("SELECT mechanics_revision.complete_statblock_purge(%s,%s,%s,%s,%s)", target.key())
        conn.execute("UPDATE workspace.purge_operation SET acknowledgement_sha256=repeat('a',64)")
        conn.execute("""UPDATE workspace.purge_operation SET receipt=jsonb_build_object(
            'request_sha256',request_sha256,'preview_sha256',preview_sha256,'purge_id',purge_id)""")
        with pytest.raises(psycopg.errors.CheckViolation, match="provider"):
            conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")


def test_world_statblock_reservation_requires_complete_coverage(application_state_dsn):
    from application_state.mechanics_revisions import purge
    from tests.application_state.test_world_mechanics_associations_postgres import _managed_world

    _managed_world()
    target = purge.PurgeTarget("sb_one", "elderwyld", uuid4(), 2, "rev_exact")
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        conn.execute("""INSERT INTO mechanics_revision.pdf_portrait
            (statblock_id,world_id,draft_id,review_id,jpeg)
            VALUES ('sb_two','elderwyld',gen_random_uuid(),gen_random_uuid(),%s)""", (b'jpeg',))
        with pytest.raises(psycopg.errors.CheckViolation, match="provider"):
            _reserve(conn, [target])
        assert conn.execute("SELECT count(*) FROM mechanics_revision.purge").fetchone() == (0,)


def test_world_statblock_reservation_foreign_link_rolls_back_batch(application_state_dsn):
    from application_state.mechanics_revisions import purge
    from application_state.world_mechanics.service import append_verified
    from tests.application_state.test_world_mechanics_associations_postgres import _managed_world, proof, request

    _managed_world()
    body = request()
    foreign = body.target.model_copy(update={"managed_world_id": "other"})
    append_verified(request=request(target=foreign), proof=proof(), actor="gm")
    targets = [purge.PurgeTarget(key, "elderwyld", uuid4(), 2, "rev_exact") for key in ("sb_two", "sb_one")]
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        with pytest.raises(psycopg.errors.CheckViolation, match="shared"):
            _reserve(conn, targets)
        assert conn.execute("SELECT count(*) FROM mechanics_revision.purge").fetchone() == (0,)
        assert conn.execute("SELECT count(*) FROM workspace.purge_operation").fetchone() == (0,)


@pytest.mark.anyio
@pytest.mark.parametrize("claimed", [False, True], indirect=True, ids=["active", "reserved"])
async def test_local_cleanup_replays_after_catalog_removal(tmp_path, claimed, application_state_dsn, monkeypatch):
    from apps.live_control_server.services import world_local_cleanup as cleanup

    args, files, other, _ = claimed
    for change in (dict(actor_subject="other"), dict(operation_id=uuid4()), dict(world_id="other"),
                   dict(verified_receipt={})):
        with pytest.raises(ApplicationStateConflictError, match="verified World"):
            await cleanup.finish_local_world(**(args | change))
    assert all(path.exists() for path in files)

    def unexpected(*args, **kwargs):
        pytest.fail("unexpected provider call or repeated local unlink")

    monkeypatch.setattr(cleanup, "erase_world_provider_statblocks", unexpected)
    monkeypatch.setattr(cleanup, "erase_world_images", unexpected)
    with monkeypatch.context() as patch:
        patch.setattr(cleanup, "finish_world_conversation_erasure", lambda **kw: False)
        assert not await cleanup.finish_local_world(**args)
    assert not any(path.exists() for path in files)
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT FROM workspace.managed_world WHERE world_id='reviewed'").fetchone() is None
    monkeypatch.setattr(cleanup, "erase_world_statblock_files", unexpected)
    assert await cleanup.finish_local_world(**args)
    assert await cleanup.finish_local_world(**args)
    assert store.get_threat_draft(tmp_path, other.draft_id) == other


@pytest.mark.anyio
@pytest.mark.parametrize("stale", [{"provisioning_id": "provision:" + "e"*32}, {"binding_version": True}])
async def test_changed_reservation_manifest_stops_before_file_cleanup(
    tmp_path, application_state_dsn, monkeypatch, stale,
):
    from apps.live_control_server.services.world_local_cleanup import finish_local_world

    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path))
    _save_reviewed_world(reserved=True)
    _generated(tmp_path, "reviewed")
    args, files = _claim_files(tmp_path, application_state_dsn, stale_manifest=stale)
    with pytest.raises(ApplicationStateConflictError, match="reservation changed"):
        await finish_local_world(**args)
    assert files and all(path.exists() for path in files)
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT cleaned_at FROM workspace.purge_operation").fetchone() == (None,)
        assert conn.execute("SELECT world_id FROM workspace.managed_world").fetchall() == [("reviewed",)]
