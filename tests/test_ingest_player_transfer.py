from uuid import uuid4
import psycopg
import pytest
from application_state import player_sheets as sheets, player_inventory as inventory
from application_state.ingest import player_parity as parity
from apps.live_control_server.services.player_inventory.continuity import (
    transfer_verified_players,
)
from tests.test_player_inventory import world, read, Observation, assertion
from tests.test_role_decisions import seed


@pytest.mark.parametrize("native", ["native", "replacement"])
def test_preserve_effective_review(application_state_dsn, monkeypatch, native):
    seed(application_state_dsn)
    source = sheets.Scope(world_id="fixture", native_world_id="native")
    target = source.model_copy(update={"native_world_id": native})
    original = sheets.append(
        source,
        pc_id="pc",
        expected=0,
        operation_id=uuid4(),
        pdf=b"%PDF-testing",
        sheet=sheets.Sheet(name="Scout", level=4, extraction="manual"),
    )
    (item,) = read(world())
    observation = Observation(
        session=6, state="carried", quantity=2, note="Exact GM count"
    )
    inventory.append(
        source,
        1,
        "pc",
        "a",
        revision=1,
        graph="head",
        expected=0,
        operation=uuid4(),
        payload=dict(
            key=item["key"],
            basis=item["basis"],
            name=item["name"],
            observation=observation.model_dump(),
        ),
    )
    with psycopg.connect(application_state_dsn) as conn:
        older = parity.capture_players(
            conn, world="fixture", native_world="native", version=1
        )
        conn.execute(
            """INSERT INTO public.player_sheet_save
            (world_id,native_world_id,operation_id,request_hash) VALUES ('fixture','native',%s,'hash')""",
            (uuid4(),),
        )
        before = parity.capture_players(
            conn, world="fixture", native_world="native", version=1
        )
        assert sum(before.counts().values()) == 4
        conn.execute(
            "UPDATE workspace.world_native_binding SET native_world_id=%s,binding_version=3 WHERE world_id='fixture'",
            (native,),
        )
    dest = dict(world="fixture", native_world=native, version=3)

    def run(conn, rows, ids=frozenset({"pc"})):
        return transfer_verified_players(
            conn,
            before,
            **dest,
            previous=world(),
            replacement=rows,
            campaigns={"a"},
            verified_pc_ids=ids,
        )

    with psycopg.connect(application_state_dsn) as conn:
        with pytest.raises(ValueError, match="Source player history changed"):
            transfer_verified_players(
                conn,
                older,
                **dest,
                previous=world(),
                replacement=world(),
                campaigns={"a"},
                verified_pc_ids={"pc"},
            )
        with pytest.raises(ValueError, match="Missing player graph dependencies"):
            transfer_verified_players(
                conn,
                before,
                **dest,
                previous=world() + [assertion("old-name", "pc", "name", "Scout")],
                replacement=world() + [assertion("new-name", "pc", "name", "Scout")],
                campaigns={"a"},
                verified_pc_ids={"pc"},
            )
        empty = parity.capture_players(conn, **dest)
        with pytest.raises(ValueError, match="custody"):
            run(conn, world()[:-1])
        with pytest.raises(ValueError, match="Unverified"):
            run(conn, world(), set())

        def interrupt(*args, **kwargs):
            raise RuntimeError("interrupted after writes")

        with monkeypatch.context() as patch:
            patch.setattr(parity, "require_player_parity", interrupt)
            with pytest.raises(RuntimeError, match="interrupted"):
                run(conn, world())
        assert parity.capture_players(conn, **dest) == empty
        after = run(conn, world())
    with psycopg.connect(application_state_dsn) as conn:
        assert run(conn, world()) == after
    assert sheets.history(target, "pc") == sheets.history(source, "pc") == [original]
    assert sheets.source(target, "pc", 1) == b"%PDF-testing"
    old = inventory.history(source, 1, "pc", "a")
    new = inventory.history(target, 3, "pc", "a")
    assert old == new
    for session, quantity in ((5, None), (6, 2), (None, 2)):
        (current,) = read(world(), session, new, original)
        assert current["quantity"] == quantity and not current["stale"]
    inventory.append(
        target,
        3,
        "pc",
        "a",
        revision=1,
        graph="next",
        expected=1,
        operation=uuid4(),
        payload=dict(
            key=item["key"],
            basis=item["basis"],
            name=item["name"],
            observation=observation.model_dump(),
        ),
    )
    with psycopg.connect(application_state_dsn) as conn:
        with pytest.raises(ValueError, match="Conflicting"):
            run(conn, world())
    assert len(inventory.history(target, 3, "pc", "a")) == 2
    assert inventory.history(source, 1, "pc", "a") == old


def test_accepted_reading_requires_stable_native_world(application_state_dsn):
    from tests.application_state.test_character_readings import fixture, allowed, stage, publish, load

    _, pin, original = fixture()
    base = stage(pin, original, recheck=allowed)
    accepted = publish(pin, base=base, expected=None, changes=(), operation_id=uuid4(), recheck=allowed)
    assert load(pin)[1] == accepted
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("""INSERT INTO workspace.managed_world
            (world_id,name,source_root_relpath,created_at,revision)
            VALUES ('m','Fixture','corpus/m','fixture',1)""")
        conn.execute("""INSERT INTO workspace.world_native_binding
            (world_id,native_world_id,binding_version,status,validated_at,validated_head_revision_id)
            VALUES ('m','w',1,'active','fixture','head')""")
        before = parity.capture_players(conn, world="m", native_world="w", version=1)
        conn.execute("UPDATE workspace.world_native_binding SET native_world_id='other',binding_version=3 WHERE world_id='m'")
        with pytest.raises(ValueError, match="original native World"):
            parity.restore_player_history(conn, before, world="m", native_world="other",
                                          version=3, verified_pc_ids={"a"})
        assert not parity.capture_players(conn, world="m", native_world="other", version=3).rows
        conn.execute("UPDATE workspace.world_native_binding SET native_world_id='w',binding_version=5 WHERE world_id='m'")
        parity.restore_player_history(conn, before, world="m", native_world="w",
                                      version=5, verified_pc_ids={"a"})
    assert load(pin)[1] == accepted
