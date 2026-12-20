from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import psycopg
import pytest

from application_state.errors import ApplicationStateConflictError
from application_state.world_mechanics import service
from application_state.world_mechanics.types import (
    SavedMechanicsProof, AssociateWorldMechanicsRequest, HistoricalAssociateWorldMechanicsRequest, AcceptedMechanicsProof, WorldMechanicsAssociation, WorldMechanicsTarget,
)


def request(**changes):
    body = dict(request_id=uuid4(), draft_id=uuid4(), expected_draft_version=3,
                expected_version=0, locator=proof().locator, target=WorldMechanicsTarget(
                    managed_world_id="elderwyld", native_world_id="world:opaque", binding_version=1,
                    graph_revision_id="rev:head", node_id="node:keeper", label="Keeper",
                    kind="npc", role="", campaign_scope=None))
    return AssociateWorldMechanicsRequest(**(body | changes))


def proof():
    locator=dict(provider="dungeonmind",statblock_id="sb_one",revision_id="rev_exact",
        contract="dungeonmind.dungeonbuddy-statblocks",contract_version="1.0.0",definition_digest="sha256:"+"a"*64)
    return SavedMechanicsProof(locator=locator,origin_locator=locator,
        origin_acceptance_operation_id=str(uuid4()),revision_operation_id=None)



def test_append_replay_replace_history_scope_and_reopen(application_state_dsn):
    body=request(); accepted=proof()
    first=service.append_verified(request=body,proof=accepted,actor="gm")
    assert first.replayed is False and first.association.version==1
    assert service.replay(body)==first.association
    assert service.append_verified(request=body,proof=proof(),actor="other-gm").association==first.association
    second_body=body.model_copy(update={"request_id":uuid4(),"expected_version":1})
    second=service.append_verified(request=second_body,proof=accepted,actor="gm")
    assert second.association.version==2
    assert second.association.previous_association_id==first.association.association_id
    assert service.list_current(world_id="elderwyld")==[second.association]
    assert service.list_current(world_id="other-world")==[]
    # Historical same-key acknowledgement does not claim current usability.
    assert service.replay(body)==first.association
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute('SELECT count(*) FROM world_mechanics.association').fetchone()[0]==2


def test_same_key_different_body_and_stale_slot_cannot_append(application_state_dsn):
    body=request();service.append_verified(request=body,proof=proof(),actor="gm")
    changed=body.model_copy(update={"expected_draft_version":4})
    with pytest.raises(ApplicationStateConflictError):service.replay(changed)
    with pytest.raises(ApplicationStateConflictError):service.append_verified(request=changed,proof=proof(),actor="gm")
    with pytest.raises(ApplicationStateConflictError):service.append_verified(request=request(),proof=proof(),actor="gm")
    assert len(service.list_current(world_id="elderwyld"))==1


@pytest.mark.parametrize("same_key",[False,True])
def test_concurrent_writes_have_one_durable_winner(application_state_dsn,same_key):
    first=request(); second=first if same_key else request(); barrier=Barrier(2)
    def write(body):
        barrier.wait(timeout=5)
        try:return service.append_verified(request=body,proof=proof(),actor="gm")
        except ApplicationStateConflictError:return None
    with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(write,[first,second]))
    if same_key:
        assert results[0].association==results[1].association
        assert sorted(r.replayed for r in results)==[False,True]
    else:assert sum(r is not None for r in results)==1
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute('SELECT count(*) FROM world_mechanics.association').fetchone()[0]==1


def test_reader_fence_preserves_retained_state_and_refuses_old_reader(application_state_dsn):
    from alembic.script import ScriptDirectory
    from application_state.cli import alembic_config, assert_at_head
    from application_state.combat_encounters.service import create_encounter,get_encounter
    from application_state.combat_encounters.types import CreateCombatEncounterRequest
    encounter=create_encounter(world_id="elderwyld",request=CreateCombatEncounterRequest(title="Retained fight"))
    record=service.append_verified(request=request(),proof=proof(),actor="gm").association
    with pytest.raises(RuntimeError,match="Older readers"):
        ScriptDirectory.from_config(alembic_config()).get_revision("20261108_0135").module.downgrade()
    assert_at_head(dsn=application_state_dsn)
    assert get_encounter(world_id="elderwyld",encounter_id=encounter.encounter_id)==encounter
    assert service.list_current(world_id="elderwyld")==[record]


def test_historical_payload_remains_readable_with_unchanged_digest_but_cannot_append(application_state_dsn):
    import hashlib,json
    from datetime import datetime,UTC
    from psycopg.types.json import Jsonb
    from application_state.errors import ApplicationStateIntegrityError
    body=request();old_body=body.model_dump(mode='json');old_body.pop('locator')
    old=HistoricalAssociateWorldMechanicsRequest.model_validate(old_body)
    old_digest=hashlib.sha256(json.dumps(old_body,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    original=AcceptedMechanicsProof(locator=body.locator,acceptance_operation_id='accept-old',
        accepted_from_draft_version=2,accepted_from_candidate_id=None,acceptance_request_digest='sha256:'+'b'*64)
    record=WorldMechanicsAssociation(association_id=uuid4(),request=old,request_digest=old_digest,
        version=1,previous_association_id=None,proof=original,actor='gm',created_at=datetime.now(UTC))
    raw=record.model_dump(mode='json')
    with psycopg.connect(application_state_dsn) as c:
        c.execute('INSERT INTO world_mechanics.association (association_id,world_id,node_id,version,request_id,previous_association_id,payload) VALUES(%s,%s,%s,%s,%s,%s,%s)',
            (record.association_id,'elderwyld',old.target.node_id,1,old.request_id,None,Jsonb(raw)))
    assert service.list_current(world_id='elderwyld')==[record]
    assert service.find_request(world_id='elderwyld',request_id=old.request_id).model_dump(mode='json')==raw
    assert record.request.digest==old_digest
    with pytest.raises(ApplicationStateIntegrityError):service.append_verified(request=old,proof=original,actor='gm')
    with pytest.raises(ApplicationStateConflictError):service.replay(body)
    assert service.find_request(world_id='foreign',request_id=old.request_id) is None


def _managed_world():
    from application_state.world_catalog import service as catalog
    from tests.application_state.test_world_catalog_postgres import _catalog

    world = _catalog().records[0].model_copy(update={"owner_subject": "owner", "access_grants": []})
    catalog.save_world(world, expected_revision=0)


def test_world_cleanup_removes_local_history_only(application_state_dsn):
    from tests.application_state.test_world_session_cleanup import _claim

    _managed_world()
    body = request()
    first = service.append_verified(request=body, proof=proof(), actor="gm").association
    service.append_verified(request=body.model_copy(update={"request_id": uuid4(), "expected_version": 1}),
                            proof=proof(), actor="gm")
    other = request(target=body.target.model_copy(update={"managed_world_id": "other"}))
    foreign = service.append_verified(request=other, proof=proof(), actor="gm").association
    with psycopg.connect(application_state_dsn) as conn:
        for world in ("elderwyld", "other"):
            conn.execute("INSERT INTO public.pdf_statblock_review VALUES (%s,gen_random_uuid(),1,'{}')", (world,))
            conn.execute("INSERT INTO mechanics_revision.cancellation(operation_id,world_id,draft_id) "
                         "VALUES (gen_random_uuid(),%s,gen_random_uuid())", (world,))
    operation = _claim(application_state_dsn)
    with psycopg.connect(application_state_dsn) as conn:
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState), conn.transaction():
            conn.execute("UPDATE public.pdf_statblock_review SET revision=2 WHERE world_id='elderwyld'")
        with pytest.raises(psycopg.errors.ForeignKeyViolation), conn.transaction():
            conn.execute("""UPDATE world_mechanics.association SET previous_association_id=%s,version=2,
                payload=payload || jsonb_build_object('version',2,'previous_association_id',%s::uuid)
                WHERE association_id=%s""", (first.association_id, first.association_id, foreign.association_id))
        mark = "UPDATE workspace.purge_operation SET cleaned_at=now() WHERE operation_id=%s"
        with conn.transaction(force_rollback=True):
            conn.execute(mark, (operation,))
            assert conn.execute("SELECT world_id FROM world_mechanics.association").fetchall() == [("other",)]
        assert conn.execute("SELECT count(*) FROM world_mechanics.association").fetchone() == (3,)
        conn.execute(mark, (operation,))
    with psycopg.connect(application_state_dsn) as conn:
        for table in ("world_mechanics.association", "public.pdf_statblock_review", "mechanics_revision.cancellation"):
            assert conn.execute(f"SELECT world_id FROM {table}").fetchall() == [("other",)]
    assert service.replay(other) == foreign


@pytest.mark.parametrize("state", ["prepared", "outcome_unknown", "purging", "portrait"])
def test_unsettled_mechanics_block_world_preview_and_claim(application_state_dsn, state):
    from application_state.mechanics_revisions import purge, service as revisions
    from application_state.world_catalog.purge import locked_purge_binding
    from application_state.world_catalog.purge_content import world_content_stamp
    from tests.application_state.test_mechanics_revisions_postgres import intent
    from tests.application_state.test_purge_journal import _insert

    _managed_world()
    record = intent()
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("REVOKE EXECUTE ON FUNCTION workspace.private_conversation_stamp(text,text,text) FROM PUBLIC")
        conn.execute("REVOKE EXECUTE ON FUNCTION workspace.guest_graph_blocked(text,text,text) FROM PUBLIC")
        if state == "portrait":
            conn.execute("""INSERT INTO mechanics_revision.pdf_portrait
                (statblock_id,world_id,draft_id,review_id,jpeg)
                VALUES ('sb_one','elderwyld',gen_random_uuid(),gen_random_uuid(),%s)""", (b'jpeg',))
    if state == "purging":
        purge.claim(purge.PurgeTarget("sb_one", "elderwyld", record.draft_id, 1, "rev_one"), authorize=lambda: None)
    elif state != "portrait":
        revisions.claim(record)
        if state == "outcome_unknown":
            revisions.settle(record, state=state)
    with locked_purge_binding(actor_subject="owner", world_id="elderwyld") as (conn, binding):
        with pytest.raises(ApplicationStateConflictError, match="pending|provider"):
            world_content_stamp(conn, binding)
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        with pytest.raises(psycopg.errors.CheckViolation, match="pending|provider"):
            _insert(conn, "elderwyld", target_kind="world")
        assert conn.execute("SELECT count(*) FROM workspace.purge_operation").fetchone() == (0,)


def test_world_claim_precedes_statblock_file_fence(application_state_dsn):
    from application_state.mechanics_revisions import purge
    from tests.application_state.test_purge_journal import _insert

    with psycopg.connect(application_state_dsn) as conn:
        _insert(conn, "elderwyld", target_kind="world")
    with pytest.raises(ApplicationStateConflictError, match="being removed"):
        purge.claim(purge.PurgeTarget("sb_one", "elderwyld", uuid4(), 1, "rev_one"),
                    authorize=lambda: pytest.fail("draft fence after World claim"))


def test_historical_foreign_association_blocks_both_worlds(application_state_dsn, application_state_database):
    from alembic import command
    from application_state import cli
    from application_state.world_catalog import service as catalog
    from application_state.world_catalog.purge import locked_purge_binding
    from application_state.world_catalog.purge_content import world_content_stamp
    from tests.application_state.database_fixture import empty_app_state
    from tests.application_state.test_purge_journal import _insert
    from tests.application_state.test_world_catalog_postgres import _catalog, _world

    with empty_app_state(application_state_database) as dsn:
        command.upgrade(cli.alembic_config(), "20261219_0274")
        previous, current = uuid4(), uuid4()
        with psycopg.connect(dsn) as conn:
            for key, world, version, parent in ((previous, "first", 1, None), (current, "second", 2, previous)):
                conn.execute("""INSERT INTO world_mechanics.association
                    (association_id,world_id,node_id,version,request_id,previous_association_id,payload)
                    VALUES (%s,%s,'npc',%s,gen_random_uuid(),%s,
                            jsonb_build_object('previous_association_id',%s::uuid))""",
                    (key, world, version, parent, parent))
        cli.upgrade_to_head(dsn=dsn)
        for world in ("first", "second"):
            space = "native:" + world
            binding = _catalog().records[0].native_graph_binding.model_copy(update={"native_world_id": space})
            row = _world(world, binding=binding, owner="owner").model_copy(update={"access_grants": []})
            catalog.save_world(row, expected_revision=0)
            with locked_purge_binding(actor_subject="owner", world_id=world) as (conn, bound):
                with pytest.raises(ApplicationStateConflictError, match="Mechanics history crosses"):
                    world_content_stamp(conn, bound)
            with psycopg.connect(dsn, autocommit=True) as conn:
                with pytest.raises(psycopg.errors.CheckViolation, match="Mechanics history crosses"):
                    _insert(conn, world, space, target_kind="world")
                assert conn.execute("SELECT association_id,previous_association_id FROM world_mechanics.association "
                                    "ORDER BY version").fetchall() == [(previous, None), (current, previous)]


def test_association_excludes_concurrent_and_retired_provider_targets(application_state_dsn):
    from application_state.mechanics_revisions.purge import _lock

    first = request()
    prior = service.append_verified(request=first, proof=proof(), actor="gm")
    update = request(expected_version=1)
    with psycopg.connect(application_state_dsn) as conn:
        _lock(conn, "sb_one")
        with pytest.raises(ApplicationStateConflictError, match="Retry linking"):
            service.append_verified(request=update, proof=proof(), actor="gm")
        conn.execute(
            """INSERT INTO mechanics_revision.purge
               (world_id, draft_id, draft_version, statblock_id, expected_revision_id)
               VALUES ('other', %s, 3, 'sb_one', 'rev_exact')""", (uuid4(),),
        )
    with pytest.raises(ApplicationStateConflictError, match="being deleted"):
        service.append_verified(request=update, proof=proof(), actor="gm")
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("UPDATE mechanics_revision.purge SET complete=true WHERE statblock_id='sb_one'")
    with pytest.raises(ApplicationStateConflictError, match="been deleted"):
        service.append_verified(request=update, proof=proof(), actor="gm")
    replay = service.append_verified(request=first, proof=proof(), actor="gm")
    assert replay.replayed and replay.association == prior.association
    assert service.list_current(world_id="elderwyld") == [prior.association]
