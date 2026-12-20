from __future__ import annotations

from uuid import uuid4

import psycopg
import pytest
from alembic import command
from sqlalchemy.exc import ProgrammingError

from application_state.cli import _current_and_head, alembic_config, upgrade_to_head
from tests.application_state.database_fixture import empty_app_state

CAMPAIGN_ONLY = "20260929_0008"
WORLD_OWNERSHIP = "20260930_0009"


def _insert_run(
    dsn: str,
    *,
    run_id: str,
    campaign_id: str | None,
    world_id: str | None = None,
) -> None:
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute(
            """
            INSERT INTO play.run (
                run_id, campaign_id, world_id, playable_work_object_id,
                playable_revision_n, playable_work_revision_id,
                playable_content_sha256, run_revision, progress,
                rebased_from_run_revision, created_at, updated_at
            ) VALUES (
                %s, %s, %s, %s, 1, %s, %s, 1, '{}'::jsonb, NULL,
                now(), now()
            )
            """,
            (run_id, campaign_id, world_id, str(uuid4()), str(uuid4()), "a" * 64),
        )


def test_upgrade_preserves_unbound_campaign_rows_and_downgrade_is_guarded(
    application_state_dsn: str, application_state_database,
) -> None:
    with empty_app_state(application_state_database) as dsn:
        assert dsn == application_state_dsn
        _exercise_world_ownership(dsn)


def _exercise_world_ownership(dsn: str) -> None:
    config = alembic_config()
    command.upgrade(config, CAMPAIGN_ONLY)
    legacy_run_id = str(uuid4())
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute(
            """
            INSERT INTO play.run (
                run_id, campaign_id, playable_work_object_id,
                playable_revision_n, playable_work_revision_id,
                playable_content_sha256, run_revision, progress,
                rebased_from_run_revision, created_at, updated_at
            ) VALUES (%s, %s, %s, 1, %s, %s, 1, '{}'::jsonb, NULL, now(), now())
            """,
            (
                legacy_run_id,
                "demo-world-a",
                str(uuid4()),
                str(uuid4()),
                "b" * 64,
            ),
        )

    command.upgrade(config, WORLD_OWNERSHIP)
    with psycopg.connect(dsn, autocommit=True) as conn:
        legacy = conn.execute(
            "SELECT campaign_id, world_id FROM play.run WHERE run_id = %s",
            (legacy_run_id,),
        ).fetchone()
    assert legacy == ("demo-world-a", None)

    for campaign, world in ((None, None), ("campaign", "world"), (" ", None), (None, " ")):
        with pytest.raises(psycopg.errors.CheckViolation) as invalid:
            _insert_run(dsn, run_id=str(uuid4()), campaign_id=campaign, world_id=world)
        assert invalid.value.diag.constraint_name == "play_run_exactly_one_owner_check"

    world_run_id = str(uuid4())
    _insert_run(
        dsn,
        run_id=world_run_id,
        campaign_id=None,
        world_id="demo-world-a",
    )
    with pytest.raises(
        ProgrammingError,
        match="cannot downgrade while World-owned Play Runs exist",
    ):
        command.downgrade(config, CAMPAIGN_ONLY)
    assert _current_and_head(dsn)[0] == WORLD_OWNERSHIP

    with psycopg.connect(dsn, autocommit=True) as conn:
        assert conn.execute(
            """
            SELECT campaign_id, world_id FROM play.run WHERE run_id = %s
            """,
            (world_run_id,),
        ).fetchone() == (None, "demo-world-a")
        conn.execute("DELETE FROM play.run WHERE run_id = %s", (world_run_id,))

    command.downgrade(config, CAMPAIGN_ONLY)
    with psycopg.connect(dsn, autocommit=True) as conn:
        legacy_after_downgrade = conn.execute(
            "SELECT campaign_id FROM play.run WHERE run_id = %s",
            (legacy_run_id,),
        ).fetchone()
        world_column = conn.execute(
            """
            SELECT count(*) FROM information_schema.columns
            WHERE table_schema = 'play' AND table_name = 'run'
              AND column_name = 'world_id'
            """
        ).fetchone()[0]
    assert legacy_after_downgrade == ("demo-world-a",)
    assert world_column == 0
    command.upgrade(config, WORLD_OWNERSHIP)
    _insert_run(dsn, run_id=world_run_id, campaign_id=None, world_id="demo-world-a")
    upgrade_to_head(dsn=dsn)
    with psycopg.connect(dsn) as conn:
        owners = conn.execute(
            "SELECT run_id::text, campaign_id, world_id FROM play.run WHERE run_id IN (%s, %s)",
            (legacy_run_id, world_run_id),
        ).fetchall()
    assert set(owners) == {
        (legacy_run_id, "demo-world-a", None),
        (world_run_id, None, "demo-world-a"),
    }
