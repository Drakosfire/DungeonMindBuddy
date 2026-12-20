"""Real APP admission, concurrent keys, immutable outcomes and reopen."""
from datetime import UTC,datetime
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4
import pytest
from application_state.pdf_statblock_review import LockedPdfInventory
from application_state.errors import ApplicationStateConflictError
from application_state.unit_of_work import unit_of_work
from application_state.mechanics_revisions import service
from application_state.mechanics_revisions.types import RevisionOperation,digest
from application_state.world_mechanics.types import MechanicsLocator


def intent():
    origin=MechanicsLocator(provider='dungeonmind',statblock_id='sb_one',revision_id='rev_original',
        contract='dungeonmind.dungeonbuddy-statblocks',contract_version='1.0.0',definition_digest='sha256:'+'a'*64)
    key=uuid4();draft=uuid4();body=dict(idempotency_key=str(key),parent_revision_id=origin.revision_id,definition={},change_summary='Edited',
        accepted_through={'buddy_manual_revision':str(key)})
    submitted=dict(operation_id=str(key),world_id='elderwyld',base=origin.model_dump(mode='json'),definition={},change_summary='Edited')
    now=datetime.now(UTC)
    return RevisionOperation(operation_id=key,world_id='elderwyld',draft_id=draft,origin=origin,base=origin,
        origin_acceptance_operation_id=str(uuid4()),input_digest=digest(submitted),request_body=body,request_digest=digest(body),
        definition_digest='sha256:'+'b'*64,created_at=now,updated_at=now)


def test_claim_replay_key_fence_unknown_terminal_and_reopen(application_state_dsn):
    record=intent();claimed,fresh=service.claim(record);assert fresh
    assert service.claim(record)==(claimed,False)
    body=record.request_body|dict(change_summary='Changed')
    submitted=dict(operation_id=str(record.operation_id),world_id=record.world_id,base=record.base.model_dump(mode='json'),definition={},change_summary='Changed')
    changed=record.model_copy(update={'request_body':body,'request_digest':digest(body),'input_digest':digest(submitted)})
    with pytest.raises(ApplicationStateConflictError):service.claim(changed)
    with pytest.raises(ApplicationStateConflictError):service.read(world_id='other',draft_id=record.draft_id,operation_id=record.operation_id)
    unknown=service.settle(record,state='outcome_unknown')
    assert service.unresolved(world_id=record.world_id,draft_id=record.draft_id).operation_id==unknown.operation_id
    result=record.origin.model_copy(update={'revision_id':'rev_second','definition_digest':record.definition_digest})
    committed=service.settle(unknown,state='committed',result=result)
    assert service.settle(unknown,state='committed',result=result)==committed
    assert service.read(world_id=record.world_id,draft_id=record.draft_id,operation_id=record.operation_id)==committed
    page=service.list_operations(world_id=record.world_id,draft_id=record.draft_id)
    assert page[0].operation_id==committed.operation_id and 'request_body' not in page[0].model_dump()
    with pytest.raises(ApplicationStateConflictError):service.settle(record,state='refused',refusal_code='stale_parent_revision')


@pytest.mark.parametrize('same_key',[True,False])
def test_two_writers_have_one_active_intent(application_state_dsn,same_key):
    first=intent();second=first if same_key else intent();barrier=Barrier(2)
    def write(record):
        barrier.wait(timeout=5)
        try:return service.claim(record)
        except ApplicationStateConflictError:return None
    with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(write,[first,second]))
    if same_key:assert sorted(result[1] for result in results)==[False,True]
    else:assert sum(result is not None for result in results)==1


def test_populated_downgrade_refuses_discarding_recovery(application_state_dsn):
    from importlib import import_module
    from sqlalchemy import create_engine
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    service.claim(intent())
    engine=create_engine(application_state_dsn.replace('postgresql://','postgresql+psycopg://'))
    try:
        with engine.begin() as conn:
            with Operations.context(MigrationContext.configure(conn)):
                with pytest.raises(RuntimeError,match='retained mechanics revision'):
                    import_module('application_state.migrations.versions.20261022_0049_mechanics_revision_operations').downgrade()
    finally:engine.dispose()


def test_absent_recovery_fences_a_later_preflight_claim(application_state_dsn):
    record=intent()
    assert service.cancel_if_absent(world_id=record.world_id,draft_id=record.draft_id,operation_id=record.operation_id) is None
    with pytest.raises(ApplicationStateConflictError,match='canceled before dispatch'):service.claim(record)
    assert service.cancel_if_absent(world_id=record.world_id,draft_id=record.draft_id,operation_id=record.operation_id) is None


def test_recovery_does_not_cancel_a_committed_claim(application_state_dsn):
    record=intent();service.claim(record)
    assert service.cancel_if_absent(world_id=record.world_id,draft_id=record.draft_id,operation_id=record.operation_id)==record


def test_sql_rejects_null_discriminator_without_corrupting_the_operation(application_state_dsn):
    import psycopg
    record=intent();service.claim(record)
    with pytest.raises(psycopg.errors.CheckViolation):
        with psycopg.connect(application_state_dsn) as conn:
            conn.execute("UPDATE mechanics_revision.operation SET payload=jsonb_set(payload,'{schema}','null'::jsonb) WHERE operation_id=%s",(record.operation_id,))
    assert service.read(world_id=record.world_id,draft_id=record.draft_id,operation_id=record.operation_id)==record



@pytest.mark.parametrize('change',['missing','changed','extra','invalid_portrait'])
def test_resealed_acceptance_metadata_cannot_change_operation_authority(application_state_dsn,change):
    from copy import deepcopy
    record=intent();body=deepcopy(record.request_body);through=body['accepted_through']
    if change=='missing':through.clear()
    elif change=='changed':through['buddy_manual_revision']=str(uuid4())
    elif change=='extra':through['unrequested']='foreign proof'
    else:through['buddy_portrait_asset_id']=None
    changed=record.model_copy(update={'request_body':body,'request_digest':digest(body)})
    with pytest.raises(ValueError):service.claim(changed)
    assert service.read(world_id=record.world_id,draft_id=record.draft_id,operation_id=record.operation_id) is None


def test_purge_receipt_serializes_with_revision_writes_and_erases_request_copy(application_state_dsn):
    from application_state.mechanics_revisions import purge

    record = intent()
    result = record.origin.model_copy(update={
        "revision_id": "rev_second", "definition_digest": record.definition_digest,
    })
    target = purge.PurgeTarget(
        record.base.statblock_id, record.world_id, record.draft_id, 2, result.revision_id,
    )
    authorize = lambda: None
    service.claim(record)
    with pytest.raises(ApplicationStateConflictError, match="pending mechanics save"):
        purge.claim(target, authorize=authorize)
    unknown = service.settle(record, state="outcome_unknown")
    service.settle(unknown, state="committed", result=result)

    stale_target = purge.PurgeTarget(
        target.statblock_id, target.world_id, target.draft_id,
        target.draft_version, record.base.revision_id,
    )
    with pytest.raises(ApplicationStateConflictError, match="changed before deletion"):
        purge.claim(stale_target, authorize=authorize)

    assert purge.find_receipt(world_id=target.world_id, draft_id=target.draft_id) is None
    assert purge.claim(target, authorize=authorize) is False
    assert purge.find_receipt(world_id=target.world_id, draft_id=target.draft_id) == (target, False)
    assert purge.find_receipt(world_id="other", draft_id=target.draft_id) is None
    assert purge.claim(target, authorize=authorize) is False
    with pytest.raises(ApplicationStateConflictError, match="being deleted"):
        service.claim(intent())
    assert service.read(
        world_id=record.world_id, draft_id=record.draft_id, operation_id=record.operation_id,
    ) is not None

    purge.settle_after_cleanup(target, authorize=authorize)
    purge.settle_after_cleanup(target, authorize=authorize)
    assert purge.claim(target, authorize=authorize) is True
    assert purge.find_receipt(world_id=target.world_id, draft_id=target.draft_id) == (target, True)
    assert service.read(
        world_id=record.world_id, draft_id=record.draft_id, operation_id=record.operation_id,
    ) is None
    with pytest.raises(ApplicationStateConflictError, match="different saved statblock"):
        purge.claim(
            purge.PurgeTarget(target.statblock_id, "other", target.draft_id, 2, result.revision_id),
            authorize=authorize,
        )


def test_hosted_purge_role_cannot_delete_without_exact_receipt(application_state_dsn):
    import psycopg

    with psycopg.connect(application_state_dsn) as conn:
        if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname='dmb_app_runtime'").fetchone():
            pytest.skip("Hosted runtime role is not installed in this disposable cluster")
        privileges = conn.execute("""
            SELECT has_table_privilege('dmb_app_runtime', 'mechanics_revision.operation', 'DELETE'),
                   has_column_privilege('dmb_app_runtime', 'mechanics_revision.purge', 'complete', 'INSERT'),
                   has_function_privilege('dmb_app_runtime',
                    'mechanics_revision.complete_statblock_purge(text,text,uuid,integer,text)', 'EXECUTE')
        """).fetchone()
        assert privileges == (False, False, True)


def test_purge_receipt_blocks_draft_edits_and_recreation(application_state_dsn, tmp_path, monkeypatch):
    from application_state.mechanics_revisions import purge
    from apps.live_control_server.models.statblock_mechanics_acceptance import AcceptedMechanicsRefV1
    from apps.live_control_server.services import threat_draft_store as drafts
    from tests.test_threat_draft_store import _update_request, _world_create_request

    record = intent()
    request = _world_create_request(world_id=record.world_id)
    draft = drafts.create_threat_draft(tmp_path, request, stable_id=record.draft_id)
    saved = drafts.attach_accepted_mechanics_ref(
        tmp_path,
        draft_id=draft.draft_id,
        expected_version=draft.version,
        locator=AcceptedMechanicsRefV1.from_locator(
            record.origin, accepted_from_draft_version=draft.version,
            accepted_at=datetime.now(UTC).isoformat(), accepted_from_candidate_id=None,
        ),
    )
    owned = dict(
        world_id=saved.world_id, draft_id=saved.draft_id, expected_version=saved.version,
        statblock_id=record.origin.statblock_id,
    )
    target = purge.PurgeTarget(
        record.origin.statblock_id, saved.world_id, record.draft_id, saved.version, record.origin.revision_id,
    )
    with pytest.raises(ApplicationStateConflictError, match="stale claim"):
        with drafts.locked_statblock_purge_owner(tmp_path, **owned) as persist_fence:
            persist_fence()
            raise ApplicationStateConflictError("stale claim")
    assert drafts.create_threat_draft(tmp_path, request, stable_id=record.draft_id) == saved

    with drafts.locked_statblock_purge_owner(tmp_path, **owned) as persist_fence:
        persist_fence()
        assert purge.claim(target, authorize=lambda: None) is False

    with pytest.raises(drafts.ThreatDraftStoreError, match="being deleted"):
        drafts.update_threat_draft(
            tmp_path, saved.draft_id, _update_request(saved, description="Edit", expected_version=saved.version),
        )
    with pytest.raises(drafts.ThreatDraftStoreError, match="being deleted"):
        drafts.create_threat_draft(tmp_path, request, stable_id=record.draft_id)

    with monkeypatch.context() as missing_app:
        from application_state.config import APPLICATION_STATE_DSN_ENV

        missing_app.delenv(APPLICATION_STATE_DSN_ENV)
        with pytest.raises(drafts.ThreatDraftStoreError, match="being deleted"):
            drafts.update_threat_draft(
                tmp_path, saved.draft_id, _update_request(saved, description="Edit", expected_version=saved.version),
            )
        with pytest.raises(drafts.ThreatDraftStoreError, match="being deleted"):
            drafts.create_threat_draft(tmp_path, request, stable_id=record.draft_id)

    drafts.remove_purged_threat_draft(tmp_path, **owned)
    with pytest.raises(drafts.ThreatDraftStoreError, match="being deleted"):
        drafts.create_threat_draft(tmp_path, request, stable_id=record.draft_id)
    other = drafts.create_threat_draft(tmp_path, request)
    assert drafts.get_threat_draft(tmp_path, other.draft_id) == other
    with pytest.raises(drafts.ThreatDraftStoreError, match="being deleted"):
        drafts.attach_accepted_mechanics_ref(
            tmp_path, draft_id=other.draft_id, expected_version=other.version,
            locator=saved.accepted_mechanics_ref,
        )


def test_statblock_purge_physically_removes_only_its_published_portrait(application_state_dsn):
    from base64 import b64encode

    from application_state.mechanics_revisions import pdf_portraits, purge
    from application_state.pdf_statblock_review import read_review, save_review

    record = intent()
    review_id = uuid4()
    jpeg = b"\xff\xd8fixture\xff\xd9"
    artwork = b64encode(jpeg).decode("ascii")
    review = save_review(
        world_id=record.world_id, review_id=review_id, expected_revision=0,
        definition={}, regions=[{"source_revision_id": "one"}], artwork={"jpeg_base64": artwork},
    )
    key = dict(statblock_id=record.origin.statblock_id, world_id=record.world_id,
               draft_id=record.draft_id, review_id=review_id)
    other = {**key, "statblock_id": "sb_other", "draft_id": uuid4()}
    pdf_portraits.retain(**key, artwork=artwork, regions=review["regions"])
    pdf_portraits.retain(**key, artwork=artwork, regions=review["regions"])
    pdf_portraits.retain(**other, artwork=artwork, regions=review["regions"])
    assert pdf_portraits.read(**key) == jpeg
    assert pdf_portraits.read(**{**key, "world_id": "foreign"}) is None

    target = purge.PurgeTarget(
        key["statblock_id"], record.world_id, record.draft_id, 2, record.origin.revision_id,
    )
    assert purge.claim(target, authorize=lambda: None) is False
    with pytest.raises(ApplicationStateConflictError, match="being deleted"):
        pdf_portraits.retain(**key, artwork=artwork, regions=review["regions"])
    purge.settle_after_cleanup(target, authorize=lambda: None)
    assert pdf_portraits.read(**key) is None
    assert pdf_portraits.read(**other) == jpeg
    assert read_review(world_id=record.world_id, review_id=review_id) == review


def test_statblock_batch_respects_shared_and_exclusive_locks(application_state_dsn):
    from application_state.mechanics_revisions import purge

    ids = ["sb_two", "sb_one", "sb_two"]
    with unit_of_work(application_state_dsn) as reader:
        purge.require_available_statblocks(reader, iter(ids), wait=False)
        with unit_of_work(application_state_dsn) as other:
            purge.require_available_statblocks(other, ids, wait=False)
            for key in set(ids):
                assert not other.execute(
                    "SELECT pg_try_advisory_xact_lock(hashtextextended(%s,0))",
                    (f"mechanics-revision:{key}",),
                ).fetchone()[0]
    with unit_of_work(application_state_dsn) as writer:
        purge.require_available_statblocks(writer, ids)
        with unit_of_work(application_state_dsn) as reader:
            for key in set(ids):
                with pytest.raises(ApplicationStateConflictError, match="changing"):
                    purge.require_available_statblocks(reader, ["sb_another", key], wait=False)


def test_statblock_batch_sees_claim_committed_while_waiting(application_state_dsn):
    from time import monotonic
    from application_state.mechanics_revisions import purge

    with ThreadPoolExecutor(max_workers=1) as pool, unit_of_work(application_state_dsn) as reader:
        reader.execute("SET LOCAL lock_timeout = '10s'")
        with unit_of_work(application_state_dsn) as writer:
            purge._lock(writer, "sb_two")
            writer.execute(
                """INSERT INTO mechanics_revision.purge
                   (statblock_id, world_id, draft_id, draft_version, expected_revision_id)
                   VALUES ('sb_two','elderwyld',%s,1,'rev_original')""", (uuid4(),),
            )
            reader_pid = reader.info.backend_pid
            pending = pool.submit(purge.require_available_statblocks, reader, ["sb_two", "sb_one"])
            deadline = monotonic() + 5
            while not writer.execute(
                "SELECT pg_backend_pid() = ANY(pg_blocking_pids(%s))", (reader_pid,),
            ).fetchone()[0]:
                assert monotonic() < deadline
            # Reversed input must still acquire sb_one before waiting for sb_two.
            assert not writer.execute(
                "SELECT pg_try_advisory_xact_lock(hashtextextended('mechanics-revision:sb_one',0))"
            ).fetchone()[0]
        with pytest.raises(ApplicationStateConflictError, match="deleted"):
            pending.result(timeout=10)


def pdf_intent(source="one"):
    from application_state.mechanics_revisions.types import PDF_REVIEW_PROVENANCE

    record = intent()
    review = dict(world_id=record.world_id, review_id=str(uuid4()), revision=2,
                  regions=[dict(source_revision_id=source, page=page) for page in (1, 2)])
    body = record.request_body
    body["accepted_through"][PDF_REVIEW_PROVENANCE] = review
    submitted = dict(operation_id=str(record.operation_id), world_id=record.world_id,
                     base=record.base.model_dump(mode="json"), definition={}, change_summary="Edited",
                     pdf_review=review)
    return record.model_copy(update=dict(input_digest=digest(submitted), request_digest=digest(body)))


def test_pdf_inventory_fences_append_and_preserves_recovery(application_state_dsn):
    import psycopg
    from tests.application_state.test_purge_journal import _insert

    record = pdf_intent()
    world = record.world_id
    with psycopg.connect(application_state_dsn) as conn:
        assert service.locked_pdf_operations(LockedPdfInventory(conn, world)) == []
        with pytest.raises(ApplicationStateConflictError, match="busy"):
            service.claim(record)
    service.claim(record)
    with psycopg.connect(application_state_dsn) as conn:
        assert service.locked_pdf_operations(LockedPdfInventory(conn, "other")) == []
        assert service.locked_pdf_operations(LockedPdfInventory(conn, world, "two")) == []
        expected = [(str(record.operation_id), record.request_digest)]
        assert service.locked_pdf_operations(LockedPdfInventory(conn, world, "one")) == expected
        assert service.claim(record) == (record, False)
        unknown = service.settle(record, state="outcome_unknown")
        service.settle(unknown, state="committed", result=record.origin.model_copy(update={
            "revision_id": "rev_next", "definition_digest": record.definition_digest,
        }))
        assert service.locked_pdf_operations(LockedPdfInventory(conn, world)) == expected
        _insert(conn, world=world, target_kind="pdf_revision", target_id="one")
    with pytest.raises(ApplicationStateConflictError, match="being deleted"):
        service.claim(pdf_intent())
    # An unrelated manual edit has no PDF dependency.
    service.claim(intent())


def test_pdf_inventory_rejects_unresolved_history(application_state_dsn):
    import psycopg
    from application_state.errors import ApplicationStateIntegrityError

    with pytest.raises(ApplicationStateIntegrityError, match="Unresolved"):
        service.claim(pdf_intent("one "))
    record = pdf_intent()
    service.claim(record)
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("""UPDATE mechanics_revision.operation SET payload =
            payload #- '{request_body,accepted_through,buddy_pdf_statblock_review}'""")
        with pytest.raises(ApplicationStateIntegrityError, match="invalid"):
            service.locked_pdf_operations(LockedPdfInventory(conn, record.world_id))
        # A failed scan must release the connection for rollback and a fresh inventory.
        conn.rollback()
        assert service.locked_pdf_operations(LockedPdfInventory(conn, record.world_id)) == [
            (str(record.operation_id), record.request_digest)
        ]


def test_portrait_rolls_back_if_append_insert_fails(application_state_dsn, monkeypatch):
    from uuid import UUID
    from application_state.mechanics_revisions import pdf_portraits
    from application_state.mechanics_revisions.types import PDF_REVIEW_PROVENANCE

    record = pdf_intent()
    review = record.request_body["accepted_through"][PDF_REVIEW_PROVENANCE]
    key = dict(statblock_id=record.base.statblock_id, world_id=record.world_id,
               draft_id=record.draft_id, review_id=UUID(review["review_id"]))

    def fail_serialization(payload):
        raise RuntimeError("forced insert failure")

    monkeypatch.setattr(service, "Jsonb", fail_serialization)
    with pytest.raises(RuntimeError, match="forced insert failure"):
        service.claim(record, pdf_artwork="/9hwb3J0cmFpdP/Z")
    assert pdf_portraits.read(**key) is None


def test_history_page_stays_consistent_when_save_settles_between_reads(application_state_dsn, monkeypatch):
    record, _ = service.claim(intent())
    record = service.settle(record, state="outcome_unknown")
    scope = dict(world_id=record.world_id, draft_id=record.draft_id)
    read_rows = service._operation_rows

    def settle_after_read(*args):
        rows = read_rows(*args)
        service.settle(record, state="refused", refusal_code="stale_parent_revision")
        return rows

    monkeypatch.setattr(service, "_operation_rows", settle_after_read)
    rows, pending, more = service.history_page(**scope, limit=1, offset=0)
    assert rows == [pending]
    assert pending.state == "outcome_unknown"
    assert not more
    assert service.unresolved(**scope) is None


def test_revision_transactions_check_schema_on_their_own_connection(application_state_dsn, monkeypatch):
    from application_state import cli
    from application_state.errors import ApplicationStateMigrationError
    from application_state.mechanics_revisions import pdf_portraits, purge
    from application_state.storage_observation import observe_storage

    record = intent()
    scope = dict(world_id=record.world_id, draft_id=record.draft_id)
    with observe_storage() as metrics:
        assert purge.find_receipt(**scope) is None
        assert service.claim(record)[1]
        assert pdf_portraits.read(**scope, statblock_id=record.base.statblock_id, review_id=uuid4()) is None
    assert metrics["connection"].count == 3

    with monkeypatch.context() as patch:
        patch.setattr(cli, "_alembic_head", lambda: "newer_revision")
        with pytest.raises(ApplicationStateMigrationError):
            service.settle(record, state="outcome_unknown")
    assert service.read(**scope, operation_id=record.operation_id).state == "prepared"


def test_world_claim_excludes_draft_writes_through_index(application_state_dsn, tmp_path, monkeypatch):
    import psycopg
    from apps.live_control_server.models.statblock_mechanics_acceptance import AcceptedMechanicsRefV1
    from apps.live_control_server.services import threat_draft_store as drafts
    from tests.application_state.test_purge_journal import _insert
    from tests.test_threat_draft_store import _create_request, _update_request, _world_create_request

    record = intent()
    request = _world_create_request(world_id=record.world_id)
    with psycopg.connect(application_state_dsn, autocommit=True) as claimant:
        writes = []
        original = drafts.write_json

        def can_claim():
            return claimant.execute(
                "SELECT pg_try_advisory_xact_lock(hashtextextended('buddy-world:' || %s, 0))",
                (record.world_id,),
            ).fetchone()[0]

        def observe(path, payload):
            assert not can_claim()
            writes.append(path.name)
            original(path, payload)

        with monkeypatch.context() as patch:
            patch.setattr(drafts, "write_json", observe)
            draft = drafts.create_threat_draft(tmp_path, request, stable_id=record.draft_id)
            assert writes == [draft.draft_id + ".json", "index.json"]
            assert can_claim()
            saved = drafts.attach_accepted_mechanics_ref(
                tmp_path, draft_id=draft.draft_id, expected_version=draft.version,
                locator=AcceptedMechanicsRefV1.from_locator(
                    record.origin, accepted_from_draft_version=draft.version,
                    accepted_at=datetime.now(UTC).isoformat(), accepted_from_candidate_id=None,
                ),
            )
        with claimant.transaction():
            assert can_claim()
            with pytest.raises(drafts.ThreatDraftStoreError, match="World is being removed"):
                drafts.create_threat_draft(tmp_path, request)
            _insert(claimant, record.world_id, target_kind="world")

    for attempt in (
        lambda: drafts.create_threat_draft(tmp_path, request, stable_id=record.draft_id),
        lambda: drafts.create_threat_draft(tmp_path, _create_request(world_id=record.world_id)),
        lambda: drafts.update_threat_draft(
            tmp_path, saved.draft_id, _update_request(saved, description="Late", expected_version=saved.version),
        ),
        lambda: drafts.archive_saved_threat_draft(
            tmp_path, world_id=record.world_id, draft_id=saved.draft_id, expected_version=saved.version,
        ),
    ):
        with pytest.raises(drafts.ThreatDraftStoreError, match="World is being removed") as error:
            attempt()
        assert error.value.status_code == 409
    assert drafts.get_threat_draft(tmp_path, saved.draft_id) == saved
    assert drafts.list_threat_drafts(tmp_path, world_id=record.world_id)[1] == 1
    assert drafts.create_threat_draft(tmp_path, _world_create_request(world_id="other")).world_id == "other"


def test_world_claim_blocks_new_statblock_jobs(application_state_dsn, tmp_path):
    import psycopg
    from apps.live_control_server.services import statblock_acceptance_reconciliation as acceptance
    from apps.live_control_server.services import statblock_candidate_generation as generation
    from apps.live_control_server.services import statblock_revise_reconciliation as revise
    from apps.live_control_server.services.threat_draft_store import ThreatDraftStoreError
    from tests.application_state.test_purge_journal import _insert
    from tests.test_statblock_acceptance_reconciliation import _body
    from tests.test_statblock_candidate_revision import _create_draft, _service_request, _body_and_digests

    draft = _create_draft(tmp_path)
    operation = str(uuid4())
    body = _body(operation)
    request = _service_request(draft)
    revision, digest, source, instructions = _body_and_digests(request)
    keys = dict(draft_id=draft.draft_id, expected_draft_version=draft.version)
    with psycopg.connect(application_state_dsn) as conn:
        _insert(conn, draft.world_id, target_kind="world")

    with pytest.raises(acceptance.AcceptanceReconciliationError, match="World is being removed"):
        acceptance.claim_acceptance_operation(
            tmp_path, **keys, operation_id=operation, create_request_digest=acceptance.create_request_digest_for_body(body),
            request_body=body, validation_receipt_digest="sha256:" + "c" * 64, source_candidate_id=None,
        )
    with pytest.raises(ThreatDraftStoreError, match="World is being removed"):
        generation._admit_and_claim_new_generation(tmp_path, **keys, request_id="req-new")
    with pytest.raises(revise.ReviseReconciliationError, match="World is being removed"):
        revise.claim_revise_operation(
            tmp_path, **keys, request_id=request.request_id, request_digest=digest, request_body=revision,
            editor_state_revision=request.editor_state_revision, source_definition_digest=source,
            instruction_options_digest=instructions,
        )
    assert acceptance.get_acceptance_operation(tmp_path, draft_id=draft.draft_id, operation_id=operation) is None
    assert generation.read_reconciliation(
        tmp_path, draft_id=draft.draft_id, draft_version=draft.version, request_id="req-new",
    ) is None
    assert revise.get_revise_operation(tmp_path, draft_id=draft.draft_id, request_id=request.request_id) is None
    generated = generation.map_draft_to_generate_request(draft, request_id="req-new")
    with pytest.raises(ThreatDraftStoreError, match="World is being removed"):
        generation.claim_generation_request(
            tmp_path, draft_id=draft.draft_id, draft_version=draft.version, request_id="req-new",
            request_body=generated, request_digest=generation.request_digest_for_body(generated), ref_candidate_ids=set(),
        )
    assert generation.read_reconciliation(
        tmp_path, draft_id=draft.draft_id, draft_version=draft.version, request_id="req-new",
    ) is None


def test_pdf_acceptance_checks_world_and_holds_both_locks(application_state_dsn, tmp_path, monkeypatch):
    import psycopg
    from application_state.errors import ApplicationStateIntegrityError
    from apps.live_control_server.services import statblock_acceptance_reconciliation as acceptance
    from tests.test_statblock_acceptance_reconciliation import _body, _create_draft

    draft = _create_draft(tmp_path)
    operation = str(uuid4())

    def claim(world):
        review = dict(world_id=world, review_id=str(uuid4()), revision=1,
                      regions=[dict(source_revision_id="one", page=1)])
        body = _body(operation) | {"accepted_through": {acceptance.PDF_REVIEW_PROVENANCE: review}}
        return acceptance.claim_acceptance_operation(
            tmp_path, draft_id=draft.draft_id, expected_draft_version=draft.version, operation_id=operation,
            create_request_digest=acceptance.create_request_digest_for_body(body), request_body=body,
            validation_receipt_digest="sha256:" + "c" * 64, source_candidate_id=None,
        )

    with pytest.raises(ApplicationStateIntegrityError, match="Unverified PDF acceptance World"):
        claim("different")
    assert acceptance.get_acceptance_operation(tmp_path, draft_id=draft.draft_id, operation_id=operation) is None

    original = acceptance._write_operation_unlocked
    with psycopg.connect(application_state_dsn, autocommit=True) as observer:
        def available():
            return observer.execute(
                """SELECT pg_try_advisory_xact_lock(hashtextextended('buddy-world:' || %s, 0)),
                          pg_try_advisory_xact_lock(hashtextextended('pdf-reviews:' || %s, 0))""",
                (draft.world_id, draft.world_id),
            ).fetchone()

        def write(root, record):
            assert available() == (False, False)
            original(root, record)

        monkeypatch.setattr(acceptance, "_write_operation_unlocked", write)
        assert claim(draft.world_id)[0] == "claimed"
        assert available() == (True, True)
    assert acceptance.get_acceptance_operation(tmp_path, draft_id=draft.draft_id, operation_id=operation)
