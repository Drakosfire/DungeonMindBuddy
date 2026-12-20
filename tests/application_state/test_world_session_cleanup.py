"""World removal must serialize with session and encounter history writes."""

from uuid import uuid4

import psycopg
import pytest

from application_state.combat_encounters import scene_templates
from application_state.combat_encounters.scene_template_types import CreateSceneTemplateRequest
from tests.application_state.test_play_runtime_world_runs_postgres import _create_world_run
from tests.application_state.test_purge_journal import _insert
from tests.test_combat_scene_templates import scene_case


def test_world_claim_blocks_session_and_combat_writes(scene_case):
    scene_templates.create(world_id="elderwyld", request=CreateSceneTemplateRequest.model_validate(scene_case.body))
    _create_world_run(world_id="elderwyld")
    _create_world_run(world_id="other", run_id=str(uuid4()))
    with psycopg.connect(scene_case.dsn, autocommit=True) as conn:
        _insert(conn, "elderwyld", target_kind="world")
        for sql in (
            "UPDATE play.run SET updated_at=now() WHERE world_id='elderwyld'",
            "UPDATE play.run_manifest SET sealed_at=now() WHERE run_id IN "
            "(SELECT run_id FROM play.run WHERE world_id='elderwyld')",
            "UPDATE combat.encounter SET updated_at=now()",
            "UPDATE combat.scene_template_version SET saved_at=now()",
            "INSERT INTO play.prepared_table_receipt SELECT run_id,2,gen_random_uuid(),repeat('a',64),'{}' "
            "FROM play.run WHERE world_id='elderwyld'",
        ):
            with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
                conn.execute(sql)
        assert conn.execute("UPDATE play.run SET updated_at=now() WHERE world_id='other'").rowcount == 1


def test_active_history_writer_excludes_world_claim(scene_case):
    scene_templates.create(world_id="elderwyld", request=CreateSceneTemplateRequest.model_validate(scene_case.body))
    with psycopg.connect(scene_case.dsn) as writer, psycopg.connect(scene_case.dsn, autocommit=True) as claimant:
        assert writer.execute("UPDATE combat.scene_template_version SET saved_at=now()").rowcount == 1
        claimant.execute("SET lock_timeout='1s'")
        with pytest.raises(psycopg.errors.LockNotAvailable, match="concurrent writer"):
            _insert(claimant, "elderwyld", target_kind="world")
        writer.commit()
        _insert(claimant, "elderwyld", target_kind="world")


def test_claim_checks_edition_owner_even_with_campaign_parent(application_state_dsn):
    from tests.application_state.test_play_run_editions_postgres import WORLD, create_source_run, read, request_for, save

    _, _, aggregate = create_source_run()
    run_id = aggregate.run.run_id
    save(run_id, request_for(read(run_id)))
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        conn.execute("UPDATE play.run SET world_id=NULL,campaign_id='outside' WHERE run_id=%s", (run_id,))
        _insert(conn, WORLD, target_kind="world")
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            conn.execute("UPDATE play.run_edition_revision SET committed_at=now() WHERE run_id=%s", (run_id,))


def _session_fixture(case):
    from application_state.world_catalog import service
    from tests.application_state.test_world_catalog_postgres import _catalog

    world = _catalog().records[0].model_copy(update={"access_grants": [], "owner_subject": "owner"})
    service.save_world(world, expected_revision=0)
    scene_templates.create(world_id="elderwyld", request=CreateSceneTemplateRequest.model_validate(case.body))
    _create_world_run(world_id="elderwyld")
    _create_world_run(world_id="other", run_id=str(uuid4()))
    with psycopg.connect(case.dsn) as conn:
        conn.execute("""INSERT INTO play.prepared_table_receipt
                        SELECT run_id,2,gen_random_uuid(),repeat('a',64),'{}' FROM play.run""")
        conn.execute("REVOKE EXECUTE ON FUNCTION workspace.private_conversation_stamp(text,text,text) FROM PUBLIC")
        conn.execute("REVOKE EXECUTE ON FUNCTION workspace.guest_graph_blocked(text,text,text) FROM PUBLIC")


def _claim(dsn, world="elderwyld"):
    with psycopg.connect(dsn, autocommit=True) as conn:
        _insert(conn, world, "native:eldyrwild", target_kind="world")
        conn.execute("UPDATE workspace.purge_operation SET acknowledgement_sha256=repeat('a',64)")
        return conn.execute("""UPDATE workspace.purge_operation SET receipt=jsonb_build_object(
            'request_sha256',request_sha256,'preview_sha256',preview_sha256,'purge_id',purge_id)
            RETURNING operation_id""").fetchone()[0]


def test_session_cleanup_preserves_unrelated_roll_and_rolls_back(scene_case):
    from application_state.world_catalog.purge import locked_purge_binding
    from application_state.world_catalog.purge_content import world_content_stamp
    from application_state.world_catalog.purge_saved_work import remove_saved_work

    _session_fixture(scene_case)
    with locked_purge_binding(actor_subject="owner", world_id="elderwyld") as (conn, binding):
        assert world_content_stamp(conn, binding)
    operation = _claim(scene_case.dsn)
    rolls = "SELECT world_id FROM play.prepared_table_receipt JOIN play.run USING (run_id) ORDER BY world_id"
    with locked_purge_binding(actor_subject="owner", world_id="elderwyld") as (conn, binding):
        with pytest.raises(psycopg.errors.RaiseException, match="append-only"), conn.transaction():
            conn.execute("DELETE FROM play.prepared_table_receipt")
        with conn.transaction(force_rollback=True):
            conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
            with pytest.raises(psycopg.errors.RaiseException, match="append-only"), conn.transaction():
                conn.execute("DELETE FROM play.prepared_table_receipt")
            remove_saved_work(conn, binding, operation)
            assert conn.execute(rolls).fetchall() == [("other",)]
        assert conn.execute(rolls).fetchall() == [("elderwyld",), ("other",)]
        conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
        remove_saved_work(conn, binding, operation)
    with psycopg.connect(scene_case.dsn) as conn:
        assert conn.execute(rolls).fetchall() == [("other",)]
        for table in ("encounter", "scene_template", "scene_template_version"):
            assert conn.execute(f"SELECT FROM combat.{table}").fetchone() is None


def test_foreign_session_pin_blocks_preview_and_cleanup(scene_case):
    from application_state.errors import ApplicationStateConflictError
    from application_state.world_catalog.purge import locked_purge_binding
    from application_state.world_catalog.purge_content import world_content_stamp
    from application_state.world_catalog.purge_saved_work import remove_saved_work

    _session_fixture(scene_case)
    with psycopg.connect(scene_case.dsn) as conn:
        conn.execute("""UPDATE play.run_manifest SET playable_work_revision_id=%s
                        WHERE run_id IN (SELECT run_id FROM play.run WHERE world_id='other')""",
                     (scene_case.rev.work_revision_id,))
    with locked_purge_binding(actor_subject="owner", world_id="elderwyld") as (conn, binding):
        with pytest.raises(ApplicationStateConflictError, match="crosses World"):
            world_content_stamp(conn, binding)
    operation = _claim(scene_case.dsn)
    with pytest.raises(ApplicationStateConflictError, match="crosses World"):
        with locked_purge_binding(actor_subject="owner", world_id="elderwyld") as (conn, binding):
            conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
            remove_saved_work(conn, binding, operation)


def test_foreign_pin_writer_cannot_race_terminal_check(scene_case):
    from application_state.world_catalog.purge import locked_purge_binding
    from application_state.world_catalog.purge_saved_work import remove_saved_work

    _session_fixture(scene_case)
    operation = _claim(scene_case.dsn)
    with psycopg.connect(scene_case.dsn) as writer:
        assert writer.execute("""UPDATE play.run_manifest SET playable_work_revision_id=%s
            WHERE run_id IN (SELECT run_id FROM play.run WHERE world_id='other')""",
            (scene_case.rev.work_revision_id,)).rowcount == 1
        with pytest.raises(psycopg.errors.LockNotAvailable):
            with locked_purge_binding(actor_subject="owner", world_id="elderwyld") as (conn, binding):
                conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
                remove_saved_work(conn, binding, operation)
        assert writer.execute("SELECT cleaned_at FROM workspace.purge_operation").fetchone() == (None,)


def test_cancellation_alone_prevents_premature_completion(application_state_dsn):
    from application_state.world_catalog import service
    from tests.application_state.test_world_catalog_postgres import _catalog

    world = _catalog().records[0].model_copy(update={"access_grants": [], "owner_subject": "owner"})
    service.save_world(world, expected_revision=0)
    run_id = uuid4()
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("""INSERT INTO play.session_creation_cancellation(run_id,world_id,request_digest,request)
                        VALUES (%s,'elderwyld',repeat('a',64),'{}')""", (run_id,))
    _claim(application_state_dsn)
    with pytest.raises(psycopg.errors.CheckViolation, match="World session or encounter remains"):
        with psycopg.connect(application_state_dsn) as conn:
            conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT cleaned_at FROM workspace.purge_operation").fetchone() == (None,)
        assert conn.execute("SELECT run_id FROM play.session_creation_cancellation").fetchall() == [(run_id,)]
