"""A cached native graph must not outlive APP document and map support."""

from contextlib import contextmanager
from uuid import uuid4

import psycopg
import pytest
from alembic import command

from application_state import authority, cli, media
from application_state.content import pages
from application_state.graph_support import graph_support_generation
from application_state.ingest.document_support_work import current_document_support_policy
from application_state.map_publication import readable_map_origins
from application_state.world_catalog import service
from application_state.world_catalog.types import NativeGraphBindingRecord
from tests.application_state.database_fixture import empty_app_state
from tests.application_state.test_world_catalog_postgres import _world
from tests.integration.test_media_catalog_postgres import png


@pytest.fixture
def catalog(application_state_dsn):
    _seed_worlds()
    return application_state_dsn


def _seed_worlds():
    for name in ("harbor", "hill"):
        binding = NativeGraphBindingRecord(
            native_world_id=f"native:{name}", binding_version=3, status="active",
            validated_at="2026-10-20T04:05:06Z", validated_head_revision_id="rev:start",
        )
        service.save_world(_world(name, binding=binding), expected_revision=0)


def _read(world="harbor"):
    result = graph_support_generation(world, f"native:{world}", 3)
    assert result is not None
    return result


def test_binding_and_missing_tokens_fail_closed(catalog):
    original = _read()
    assert service.get_world_binding("harbor", include_graph_support=True).graph_support == original
    assert graph_support_generation("harbor", "native:hill", 3) is None
    assert graph_support_generation("harbor", "native:harbor", 4) is None
    with psycopg.connect(catalog, autocommit=True) as conn:
        conn.execute("UPDATE workspace.world_native_binding SET native_world_id=' native:harbor ' WHERE world_id='harbor'")
        stored = service.get_world_binding("harbor", include_graph_support=True)
        assert stored.native_graph_binding.native_world_id == "native:harbor" and stored.graph_support is None
        conn.execute("UPDATE workspace.world_native_binding SET native_world_id='native:harbor' WHERE world_id='harbor'")
        conn.execute("UPDATE workspace.world_native_binding SET status='inactive' WHERE world_id='harbor'")
        assert graph_support_generation("harbor", "native:harbor", 3) is None
        stored = service.get_world_binding("harbor", include_graph_support=True)
        assert stored.native_graph_binding.status == "inactive" and stored.graph_support is None
        conn.execute("UPDATE workspace.world_native_binding SET status='active' WHERE world_id='harbor'")
        assert _read() != original
        conn.execute("DELETE FROM workspace.graph_support_generation WHERE world_id='harbor'")
        assert graph_support_generation("harbor", "native:harbor", 3) is None
        stored = service.get_world_binding("harbor", include_graph_support=True)
        assert stored.native_graph_binding.status == "active" and stored.graph_support is None
        conn.execute("DELETE FROM workspace.graph_support_generation WHERE world_id IS NULL")
        assert graph_support_generation("hill", "native:hill", 3) is None


def test_purge_claim_disqualifies_recap_support_before_generations_change(catalog):
    from apps.live_control_server.services.native_graph_paths import _support
    from tests.application_state.test_purge_journal import _insert

    def bound(world):
        return {"managed_world_id": world, "native_world_id": f"native:{world}", "binding_version": 3}

    original = _read()
    other = _read("hill")
    assert _support(bound("harbor")) == original
    with psycopg.connect(catalog) as writer:
        _insert(writer, "harbor", "native:harbor", target_kind="world")
        assert _support(bound("harbor")) == original
        writer.commit()
        assert writer.execute(
            "SELECT cleaned_at, receipt FROM workspace.purge_operation WHERE world_id='harbor'",
        ).fetchone() == (None, None)

    assert _read() == original
    assert _support(bound("harbor")) is None
    assert _support(bound("hill")) == other


@pytest.mark.parametrize("failure", ["denied", "malformed"])
def test_optional_support_read_failure_retains_the_binding(catalog, monkeypatch, failure):
    read_binding = service._read_world_binding

    def reject_support(conn, world_id, *, include_graph_support):
        if include_graph_support and failure == "denied":
            raise psycopg.errors.InsufficientPrivilege("synthetic support read rejection")
        row = read_binding(conn, world_id, include_graph_support=include_graph_support)
        return (*row[:-1], "invalid generation") if include_graph_support else row

    monkeypatch.setattr(service, "_read_world_binding", reject_support)
    stored = service.get_world_binding("harbor", include_graph_support=True)
    assert stored.native_graph_binding.status == "active"
    assert stored.graph_support is None


def test_optional_support_failure_preserves_required_owner(catalog, monkeypatch):
    from application_state.errors import ApplicationStateError

    owner = service.get_world_owner("harbor")
    assert owner is not None
    read_binding = service._read_world_binding

    def unavailable(conn, world_id, *, include_graph_support, required_owner_subject=None):
        if include_graph_support:
            raise psycopg.errors.InsufficientPrivilege("synthetic support read rejection")
        return read_binding(
            conn, world_id, include_graph_support=False, required_owner_subject=required_owner_subject,
        )

    monkeypatch.setattr(service, "_read_world_binding", unavailable)
    stored = service.get_world_binding("harbor", required_owner_subject=owner, include_graph_support=True)
    assert stored.native_graph_binding.status == "active" and stored.graph_support is None
    with pytest.raises(ApplicationStateError) as denied:
        service.get_world_binding("harbor", required_owner_subject="different-owner", include_graph_support=True)
    assert denied.value.status_code == 403


def test_page_support_is_transactional_and_world_scoped(catalog):
    other = _read("hill")
    before = _read()
    page = pages.create_page(world_id="harbor", title="Port")
    item = page.page.work_object_id
    assert _read() != before
    before = _read()
    snapshot = pages.snapshot_page(str(item), world_id="harbor")
    pages.commit_page(
        str(item), "New facts", world_id="harbor", expected_revision=page.page.object_revision,
        expected_working_copy_revision=snapshot.working_copy_revision,
    )
    saved = _read()
    assert saved != before
    with psycopg.connect(catalog) as writer:
        writer.execute("UPDATE content.work_object SET title='Renamed' WHERE work_object_id=%s", (item,))
        writer.commit()
        assert _read() == saved
        for statement in (
            "UPDATE content.work_revision SET content_sha256=repeat('b',64)",
            "UPDATE content.page_metadata SET recap_source_revision_floor=1",
            "UPDATE content.page_metadata SET visibility_state='player_safe'",
            "UPDATE content.work_object SET status='discarded'",
        ):
            sql = statement + " WHERE work_object_id=%s"
            writer.execute(sql, (item,))
            assert _read() == saved
            writer.rollback()
            assert _read() == saved
            writer.execute(sql, (item,))
            writer.commit()
            new = _read()
            assert new.local != saved.local and new.shared == saved.shared
            saved = new
    assert _read("hill") == other


def test_document_policy_reuses_send_session_but_observes_each_commit(catalog, monkeypatch):
    from application_state.agent_conversation import service as turns

    page = pages.create_page(world_id="harbor", title="Beacon").page
    item = page.work_object_id
    snapshot = pages.snapshot_page(str(item), world_id="harbor")
    pages.commit_page(
        str(item), "Beacon", world_id="harbor", expected_revision=page.object_revision,
        expected_working_copy_revision=snapshot.working_copy_revision,
    )
    seen = []
    original = turns._turn_write

    @contextmanager
    def track(*args, **kwargs):
        with original(*args, **kwargs) as conn:
            if kwargs.get("catalog_read"):
                seen.append(conn)
            yield conn

    def policy():
        return current_document_support_policy("native:harbor", [item])

    monkeypatch.setattr(turns, "_turn_write", track)
    idle = turns.IdleTurnConnection(retain_catalog=True)
    try:
        with turns.reuse_turn_connection(idle=idle), psycopg.connect(catalog) as writer:
            with original() as session:
                session.row_factory = psycopg.rows.dict_row
            before = policy()
            (key, value), = before.items()
            assert value.visibility == "internal"
            writer.execute("UPDATE content.page_metadata SET visibility_state='player_safe' "
                           "WHERE work_object_id=%s", (item,))
            assert policy() == before
            writer.commit()
            assert policy()[key].visibility == "player_safe"
            writer.execute("UPDATE content.work_revision SET content_sha256=repeat('b',64) "
                           "WHERE work_object_id=%s", (item,))
            writer.commit()
            assert set(policy()) == {(item, "b" * 64)}
            with original() as nested:
                assert nested is session
                nested.execute("UPDATE content.work_object SET status='discarded' WHERE work_object_id=%s",
                               (item,))
                assert set(policy()) == {(item, "b" * 64)}
            assert policy() == {}
            assert session.info.transaction_status == psycopg.pq.TransactionStatus.IDLE
            assert len(seen) == 6
            assert seen[4] is not session
            assert all(conn is session for conn in seen[:4] + seen[5:])
    finally:
        idle.close()
    assert policy() == {}
    assert len(seen) == 6


def test_visibility_write_straddling_registration_invalidates_shared_support(catalog):
    # Seed a pre-catalog page. Normal creation requires a registered World.
    item, revision = uuid4(), uuid4()
    with psycopg.connect(catalog) as conn:
        pages._insert_page(conn, item, "bay", "Cove", None, pages.PageMetadata(visibility_state="player_safe"))
        conn.execute("""INSERT INTO content.work_revision
            (work_revision_id,work_object_id,world_id,revision_n,markdown,content_sha256,created_at)
            VALUES (%s,%s,'bay',1,'',repeat('a',64),now())""", (revision, item))
        conn.execute("UPDATE content.work_object SET current_revision_id=%s WHERE work_object_id=%s",
                     (revision, item))

    def visibility():
        return current_document_support_policy("native:bay", [item])[item, "a" * 64].visibility

    with psycopg.connect(catalog) as writer:
        writer.execute("UPDATE content.page_metadata SET visibility_state='internal' WHERE work_object_id=%s",
                       (item,))
        binding = NativeGraphBindingRecord(
            native_world_id="native:bay", binding_version=3, status="active",
            validated_at="2026-10-20T04:05:06Z", validated_head_revision_id="rev:start",
        )
        service.save_world(_world("bay", binding=binding), expected_revision=0)
        before = _read("bay")
        assert visibility() == "player_safe"
    after = _read("bay")
    assert before.local == after.local and before.shared != after.shared
    assert visibility() == "internal"


def test_map_display_checks_shared_asset_and_world_links(catalog):
    old, other = _read(), _read("hill")
    asset = media.stage_image(png(), "hosted_world:harbor", {})["asset_id"]
    current = _read()
    assert old.shared != current.shared == _read("hill").shared
    assert old.local == current.local
    with psycopg.connect(catalog, autocommit=True) as conn:
        conn.execute("""INSERT INTO media.graph_depiction
            (world_id,native_world_id,binding_version,entity_id,asset_id)
            VALUES ('harbor','native:harbor',3,'gate',%s)""", (asset,))
        depicted = _read()
        assert current.local != depicted.local
        conn.execute("""INSERT INTO media.map_publication
            (world_id,native_world_id,binding_version,entity_id,asset_id,origin_id,
             content_sha256,region_id,state,parent_revision_id)
            VALUES ('harbor','native:harbor',3,'gate',%s,'label',
                    repeat('a',64),repeat('b',64),'ready','parent')""", (asset,))
        published = _read()
        assert published.local != depicted.local
        assert _read("hill").local == other.local
        assert readable_map_origins("native:harbor", {"label"}) == {"label": "a" * 64}
        conn.execute("UPDATE media.storage SET state=state WHERE asset_id=%s", (asset,))
        assert _read() == published
        conn.execute("UPDATE media.storage SET state='unknown', fence=gen_random_uuid() WHERE asset_id=%s", (asset,))
        assert not readable_map_origins("native:harbor", {"label"})
        assert _read().shared != published.shared
        conn.execute("DELETE FROM media.graph_depiction WHERE asset_id=%s", (asset,))
        assert _read().local != published.local
        before = _read()
        conn.execute("TRUNCATE media.map_publication")
        assert _read().shared != before.shared


def test_purge_and_recreation_cannot_reuse_a_token(catalog):
    before = _read()
    record = service.get_world("harbor").record
    with psycopg.connect(catalog) as conn:
        conn.execute("DELETE FROM workspace.world_access_grant WHERE world_id='harbor'")
        conn.execute("DELETE FROM workspace.world_native_binding WHERE world_id='harbor'")
        conn.execute("DELETE FROM workspace.managed_world WHERE world_id='harbor'")
        assert not conn.execute(
            "SELECT FROM workspace.graph_support_generation WHERE world_id='harbor'"
        ).fetchall()
    service.save_world(record, expected_revision=0)
    assert _read().local != before.local


def test_world_catalog_truncate_resets_the_shared_token(catalog):
    old = _read()
    record = service.get_world("harbor").record
    with psycopg.connect(catalog) as conn:
        conn.execute("TRUNCATE workspace.managed_world CASCADE")
    service.save_world(record, expected_revision=0)
    current = _read()
    assert current.shared != old.shared and current.local != old.local


def test_upgrade_backfills_and_rollback_preserves_saved_work(
    application_state_dsn, application_state_database, monkeypatch,
):
    # 0295 requires forward recovery. Exercise 0294 at its own boundary.
    config = cli.alembic_config()
    with empty_app_state(application_state_database) as dsn:
        command.upgrade(config, "20261225_0294")
        with monkeypatch.context() as predecessor:
            predecessor.setattr(cli, "_alembic_head", lambda: "20261225_0294")
            _seed_worlds()
            page = pages.create_page(world_id="harbor", title="Retained port")
            old = _read()
        command.downgrade(config, "20261220_0293")
        with psycopg.connect(dsn) as conn:
            assert conn.execute("SELECT to_regclass('workspace.graph_support_generation')").fetchone() == (None,)
            assert conn.execute("SELECT title FROM content.work_object WHERE work_object_id=%s",
                                (page.page.work_object_id,)).fetchone() == ("Retained port",)
        command.upgrade(config, "head")
        assert _read().local != old.local
        assert _read().shared != old.shared
        assert service.get_world("harbor").record.name == "Elderwyld"
        with psycopg.connect(dsn) as conn:
            assert conn.execute("SELECT title FROM content.work_object WHERE work_object_id=%s",
                                (page.page.work_object_id,)).fetchone() == ("Retained port",)


def test_restore_retains_support_and_reinstalls_triggers(catalog, application_state_database, tmp_path):
    pages.create_page(world_id="harbor", title="Retained port")
    old = _read()
    backup = tmp_path / "support.dump"
    authority.backup_authority(source_dsn=catalog, out_path=backup)
    with empty_app_state(application_state_database) as target:
        report = authority.restore_authority(source_dsn=None, target_dsn=target, backup_path=backup)
        assert report.ready and not report.mismatches
        assert _read() == old
        with psycopg.connect(target) as conn:
            conn.execute(
                "UPDATE workspace.graph_support_generation SET generation=DEFAULT WHERE world_id IS NULL"
            )
        rotated = _read()
        assert rotated.shared != old.shared
        assert rotated.local == old.local
        assert authority.compute_fingerprint(target) == report.fingerprint
        pages.create_page(world_id="harbor", title="New page")
        assert _read().local != old.local


def test_restored_runtime_can_observe_but_not_forge_generations(catalog):
    from pathlib import Path

    grant = (Path(__file__).resolve().parents[2] / "deploy/production/grant-graph-support.sql").read_text()
    with psycopg.connect(catalog) as conn, conn.transaction(force_rollback=True):
        if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname='dmb_app_runtime'").fetchone():
            conn.execute("CREATE ROLE dmb_app_runtime NOLOGIN")
        conn.execute("GRANT USAGE ON SCHEMA workspace TO dmb_app_runtime")
        conn.execute("REVOKE ALL ON workspace.graph_support_generation FROM dmb_app_runtime")
        conn.execute(grant)
        conn.execute(grant)
        with conn.transaction(force_rollback=True):
            conn.execute("GRANT UPDATE(generation) ON workspace.graph_support_generation TO dmb_app_runtime")
            with pytest.raises(psycopg.errors.RaiseException, match="read-only"), conn.transaction():
                conn.execute(grant)
        conn.execute("GRANT SELECT, UPDATE(status) ON workspace.world_native_binding TO dmb_app_runtime")
        conn.execute("SET LOCAL ROLE dmb_app_runtime")
        assert conn.execute(
            "SELECT generation FROM workspace.graph_support_generation WHERE world_id='harbor'"
        ).fetchone() == (_read().local,)
        conn.execute("UPDATE workspace.world_native_binding SET status='inactive' WHERE world_id='harbor'")
        assert conn.execute(
            "SELECT generation FROM workspace.graph_support_generation WHERE world_id='harbor'"
        ).fetchone() != (_read().local,)
        with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
            conn.execute("UPDATE workspace.graph_support_generation SET generation=DEFAULT")
