from uuid import uuid4
from dataclasses import replace

import psycopg
import pytest

from application_state import player_sheets as sheets, player_inventory as inventory
from application_state.ingest.player_parity import (
    capture_players,
    require_player_parity,
)
from tests.test_role_decisions import seed


def test_private_player_history_requires_both_dimensions(application_state_dsn):
    seed(application_state_dsn)
    source = sheets.Scope(world_id="fixture", native_world_id="native")
    target = source.model_copy(update={"native_world_id": "replacement"})
    for rev in range(2):
        sheets.append(
            source,
            pc_id="pc-private",
            expected=rev,
            operation_id=uuid4(),
            pdf=b"%PDF-private",
            sheet=sheets.Sheet(name="Private", level=4 + rev, extraction="manual"),
        )
    inventory.append(
        source,
        1,
        "pc-private",
        "campaign",
        revision=2,
        graph="head",
        expected=0,
        operation=uuid4(),
        payload={"note": "private correction"},
    )

    def read(conn, scope, version):
        return capture_players(
            conn,
            world=scope.world_id,
            native_world=scope.native_world_id,
            version=version,
        )

    with psycopg.connect(application_state_dsn) as conn:
        before = read(conn, source, 1)
        assert before.counts()["player_sheet_revision"] == 2
        assert before.counts()["player_sheet_source"] == 1
        assert before.counts()["player_inventory_observation"] == 1
        assert "private" not in repr(before)
        conn.execute(
            "UPDATE workspace.world_native_binding SET binding_version=3 WHERE world_id='fixture'"
        )
        version_only = read(conn, source, 3)
        with pytest.raises(ValueError, match="Stale"):
            read(conn, source, 1)
        with pytest.raises(
            ValueError, match="Changed player history in player_inventory_observation$"
        ):
            require_player_parity(before, version_only, verified_pc_ids={"pc-private"})
        conn.execute(
            "UPDATE workspace.world_native_binding SET native_world_id='replacement',binding_version=5 WHERE world_id='fixture'"
        )
        moved = read(conn, target, 5)
        assert not moved.rows
        with pytest.raises(ValueError, match="player_sheet_revision"):
            require_player_parity(before, moved, verified_pc_ids={"pc-private"})
    assert len(sheets.history(source, "pc-private")) == 2
    assert not sheets.history(target, "pc-private")
    assert len(inventory.history(source, 1, "pc-private", "campaign")) == 1
    assert not inventory.history(source, 3, "pc-private", "campaign")
    # Synthetic target fixture only. No graph-backed observation is reauthorized.
    with psycopg.connect(application_state_dsn) as conn:
        for table in (
            "player_sheet_source",
            "player_sheet_revision",
            "player_inventory_observation",
        ):
            name = psycopg.sql.Identifier("public", table)
            conn.execute(
                psycopg.sql.SQL("""
                INSERT INTO {0}
                SELECT (jsonb_populate_record(NULL::{0},to_jsonb(t) ||
                        jsonb_build_object('native_world_id','replacement','binding_version',5))).*
                FROM {0} t WHERE world_id='fixture' AND native_world_id='native'
            """).format(name)
            )
        identical = read(conn, target, 5)
    assert sheets.history(target, "pc-private") == sheets.history(source, "pc-private")
    assert sheets.source(target, "pc-private", 2) == b"%PDF-private"
    assert inventory.history(target, 5, "pc-private", "campaign") == inventory.history(
        source, 1, "pc-private", "campaign"
    )
    with pytest.raises(ValueError, match="Unverified"):
        require_player_parity(before, identical, verified_pc_ids=set())
    require_player_parity(before, identical, verified_pc_ids={"pc-private"})
    edited = replace(identical, rows=tuple((t, b"changed") for t, d in identical.rows))
    with pytest.raises(ValueError, match="Changed"):
        require_player_parity(before, edited, verified_pc_ids={"pc-private"})
