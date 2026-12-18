from uuid import uuid4

import pytest
from pydantic import ValidationError

from application_state.errors import (
    ApplicationStateConflictError,
    ApplicationStateValidationError,
)
from application_state.player_sheets import Scope, Sheet, append, history, source


def test_private_revision_lineage(application_state_dsn):
    scope = Scope(world_id="test", native_world_id="one")
    sheet = Sheet(name="Scout", level=4, extraction="widgets", current_hp=0)
    request = dict(
        pc_id="pc1", expected=0, operation_id=uuid4(), sheet=sheet, pdf=b"%PDF-first"
    )
    first = append(scope, **request)
    assert first.sheet.current_hp == 0 and first.sheet.max_hp is None
    correction = append(
        scope,
        **(
            request
            | dict(
                expected=1,
                operation_id=uuid4(),
                sheet=sheet.model_copy(update={"max_hp": 31}),
            )
        ),
    )
    latest = append(
        scope,
        **(
            request
            | dict(
                expected=2,
                operation_id=uuid4(),
                pdf=b"%PDF-next",
                sheet=sheet.model_copy(update={"level": 5, "max_hp": 39}),
            )
        ),
    )
    assert history(scope) == [latest]
    assert history(scope, "pc1") == [latest, correction, first]
    assert append(scope, **request) == first
    assert source(scope, "pc1", 1) == source(scope, "pc1", 2) == request["pdf"]
    assert source(scope, "pc1", 3) == b"%PDF-next"
    assert source(scope, "pc2", 1) is None
    for other in [
        Scope(world_id="other", native_world_id="one"),
        Scope(world_id="test", native_world_id="two"),
    ]:
        assert history(other) == [] and source(other, "pc1", 1) is None
    for changed in [
        dict(operation_id=uuid4()),
        dict(pdf=b"%PDF-other"),
        dict(sheet=correction.sheet),
        dict(pc_id="pc2"),
    ]:
        with pytest.raises(ApplicationStateConflictError):
            append(scope, **(request | changed))
    with pytest.raises(ApplicationStateValidationError):
        append(scope, **(request | dict(pdf=b"invalid")))
    assert history(scope) == [latest]


@pytest.mark.parametrize(
    "override",
    [
        {"name": " "},
        {"level": 0},
        {"current_hp": False},
        {"abilities": {"foo": 10}},
        {"extra": "unknown"},
    ],
)
def test_closed_snapshot(override):
    with pytest.raises(ValidationError):
        Sheet.model_validate(
            dict(name="Scout", level=4, extraction="manual") | override
        )


def test_two_writers_cannot_fork_history(application_state_dsn):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    scope = Scope(world_id="test", native_world_id="one")
    ready = Barrier(2, timeout=10)

    def save(hp):
        ready.wait()
        try:
            return append(
                scope, pc_id="pc1", expected=0, operation_id=uuid4(),
                sheet=Sheet(name="Scout", level=1, extraction="manual", max_hp=hp),
                pdf=b"%PDF-example",
            )
        except ApplicationStateConflictError:
            return None

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(save, [10, 11]))
    assert results.count(None) == 1
    assert history(scope, "pc1") == [result for result in results if result]


def test_reservation_precedes_graph_dispatch(application_state_dsn):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from application_state.player_sheets import reserve

    scope = Scope(world_id="test", native_world_id="one")
    key = uuid4()
    ready = Barrier(2, timeout=10)

    def attempt(digest):
        ready.wait()
        try:
            reserve(scope, key, digest)
            return digest
        except ApplicationStateConflictError:
            return None

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(attempt, ["create", "link"]))
    assert results.count(None) == 1
    reserve(scope, key, next(result for result in results if result))


def test_player_runtime_grants(application_state_dsn, application_state_database):
    import psycopg
    from psycopg import sql
    from application_state.cli import upgrade_to_head
    from tests.application_state.database_fixture import empty_app_state

    with psycopg.connect(application_state_dsn) as conn:
        if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname='dmb_app_runtime'").fetchone():
            pytest.skip("Isolated database does not provision the hosted App role")

    # The pristine fixture is restored without ACLs. Exercise the real migration.
    with empty_app_state(application_state_database) as dsn:
        upgrade_to_head(dsn=dsn)
        with psycopg.connect(dsn) as conn:
            conn.execute("SET LOCAL ROLE dmb_app_runtime")
            for table in ("player_sheet_source", "player_sheet_save", "player_sheet_revision", "character_draft", "character_decision"):
                name = sql.Identifier("public", table)
                conn.execute(sql.SQL("INSERT INTO {} SELECT * FROM {} WHERE false").format(name, name))
                for denied in ("DELETE FROM {} WHERE false", "UPDATE {} SET world_id=world_id WHERE false"):
                    with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                        conn.execute(sql.SQL(denied).format(name))


def test_level_free_history_and_mixed_roster(application_state_dsn):
    scope = Scope(world_id="pilot-test", native_world_id="one")
    for pc, level in (("Scout", 4), ("Pilot", None)):
        append(scope, pc_id=pc, expected=0, operation_id=uuid4(),
               sheet=Sheet(name=pc, level=level, extraction="manual"), pdf=b"%PDF-test")
    assert {row.pc_id: row.sheet.level for row in history(scope)} == {
        "Scout": 4, "Pilot": None,
    }
    assert history(scope, "Pilot")[0].sheet.level is None
