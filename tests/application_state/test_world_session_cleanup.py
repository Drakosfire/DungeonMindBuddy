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
