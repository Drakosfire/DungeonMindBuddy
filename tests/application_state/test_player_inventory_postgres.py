from uuid import uuid4
import pytest

from application_state import player_inventory as db, player_sheets as sheets
from application_state.errors import ApplicationStateConflictError
from tests.application_state.test_graph_support import _seed_worlds


def test_inventory_reload_and_scope(application_state_dsn):
    _seed_worlds()
    scope = sheets.Scope(world_id="harbor", native_world_id="native:harbor")

    def save(expected):
        sheets.append(
            scope,
            pc_id="pc",
            expected=expected,
            operation_id=uuid4(),
            sheet=sheets.Sheet(name="Scout", level=1, extraction="manual"),
            pdf=b"%PDF-a",
        )

    save(0)
    args = (scope, 3, "pc", "a")
    write = dict(
        revision=1,
        graph="r",
        expected=0,
        operation=uuid4(),
        payload=dict(key="graph:i", observation={"quantity": 2}),
    )
    db.append(*args, **write)
    (first,) = db.history(*args)
    assert first["observation"] == {"quantity": 2} and first["version"] == 1
    for other in ((scope, 4, "pc", "a"), (scope, 3, "pc", "b"), (scope, 3, "j", "a")):
        assert db.history(*other) == []
    for extra in ({}, {"expected": 1}, {"operation": uuid4()}):
        with pytest.raises(ApplicationStateConflictError):
            db.append(*args, **(write | extra))
    save(1)
    with pytest.raises(ApplicationStateConflictError):
        db.append(*args, **(write | dict(expected=1, operation=uuid4())))
    with pytest.raises(ApplicationStateConflictError):
        db.append(scope, 4, "pc", "a", **(write | dict(revision=2)))
    assert db.history(*args) == [first]


def test_graph_review_and_later_evidence(application_state_dsn, monkeypatch):
    from fastapi import HTTPException
    from types import SimpleNamespace as Object
    from dungeonmind.application.vnext.builder import _parse_assertion_rows
    from apps.live_control_server.services.player_inventory import service
    from tests.test_player_inventory import assertion, world

    _seed_worlds()
    scope = sheets.Scope(world_id="harbor", native_world_id="native:harbor")
    sheets.append(
        scope,
        pc_id="pc",
        expected=0,
        operation_id=uuid4(),
        sheet=sheets.Sheet(name="Scout", level=1, extraction="manual"),
        pdf=b"%PDF-a",
    )
    rows = world()
    pin = Object(
        managed_world_id="harbor",
        native_world_id="native:harbor",
        binding_version=3,
        revision_id="r",
    )
    listing = Object(
        identity=Object(space_id=pin.native_world_id, revision_id="r"),
        completeness=Object(status="complete"),
    )

    def present(*args, **kwargs):
        values = _parse_assertion_rows(
            rows,
            {"pc", "i", "chest"},
            {ref: None for a in rows for ref in a.metadata.evidence_ref_ids},
            audience_schema=False,
        )
        return {}, pin, listing, values.values(), None

    monkeypatch.setattr(service.inspection, "presentation_records", present)
    monkeypatch.setattr(service.inspection.native, "binding", lambda _: {})

    def read(**kwargs):
        return service.read(scope, 3, None, "pc", "native:harbor", 3, 1, "a", **kwargs)

    data = read()
    body = service.Correction(
        pc_id="pc",
        native_world_id="native:harbor",
        binding_version=3,
        revision=1,
        campaign="a",
        graph_revision="r",
        expected=0,
        operation_id=uuid4(),
        key=data["items"][0]["key"],
        observation=dict(session=7, state="carried", quantity=3, note="GM counted"),
    )
    read(correction=body)
    assert read()["items"][0]["quantity"] == 3
    assert read(through=6)["items"][0]["quantity"] is None
    with pytest.raises(HTTPException) as stale:
        read(correction=body)
    assert stale.value.status_code == 409
    rows.append(assertion("new", "i", "located_in", "chest", 9, "a"))
    pin.revision_id = listing.identity.revision_id = "next"
    (item,) = read()["items"]
    assert item["stale"] and item["place"] == "chest" and len(item["reviews"]) == 1
    with pytest.raises(HTTPException) as graph_change:
        read(correction=body.model_copy(update={"expected": 1}))
    assert graph_change.value.status_code == 409
    rows[:] = world()[:-1]
    (retired,) = read()["items"]
    assert retired["stale"] and not retired["available"] and retired["reviews"]
    assert not db.campaigns(scope, 3, "other")
    assert not db.campaigns(scope, 4, "pc")
    listing.completeness.status = "partial"
    with pytest.raises(HTTPException) as partial:
        read()
    assert partial.value.status_code == 503


def test_private_grants(application_state_dsn):
    from importlib import import_module
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine
    import psycopg

    migration = import_module(
        "application_state.migrations.versions.20261228_0303_player_inventory"
    )
    engine = create_engine(
        "postgresql+psycopg://", creator=lambda: psycopg.connect(application_state_dsn)
    )
    try:
        with (
            engine.connect() as conn,
            Operations.context(MigrationContext.configure(conn)),
        ):
            conn.exec_driver_sql(
                "ALTER TABLE public.player_inventory_observation RENAME TO previous_observation"
            )
            if not conn.exec_driver_sql(
                "SELECT 1 FROM pg_roles WHERE rolname='dmb_app_runtime'"
            ).scalar():
                conn.exec_driver_sql("CREATE ROLE dmb_app_runtime NOLOGIN")
            conn.exec_driver_sql(
                "ALTER DEFAULT PRIVILEGES GRANT ALL ON TABLES TO dmb_app_runtime, PUBLIC"
            )
            migration.upgrade()
            conn.exec_driver_sql("SET LOCAL ROLE dmb_app_runtime")
            conn.exec_driver_sql("SELECT * FROM public.player_inventory_observation")
            assert not conn.exec_driver_sql("""SELECT has_table_privilege(current_user,
                'public.player_inventory_observation', 'UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')""").scalar_one()
    finally:
        engine.dispose()
