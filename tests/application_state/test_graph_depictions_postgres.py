"""Explicit Graph image links at the durable App ownership boundary."""

from dataclasses import replace

import pytest

from application_state import media
from application_state.errors import ApplicationStateConflictError, ApplicationStateNotFoundError
from application_state.graph_depictions import GraphDepictionTarget, list_graph_depictions, save_graph_depiction
from application_state.unit_of_work import unit_of_work
from application_state.world_catalog.service import create_world
from tests.integration.test_build_images_postgres import ready, saved_image


def test_depictions_reuse_saved_assets_and_fence_replacement(application_state_dsn):
    world = create_world(name="Depictions test", owner_subject="subject:owner").record.world_id
    with unit_of_work() as conn:
        native_world, version = conn.execute(
            """UPDATE workspace.world_native_binding
               SET status = 'active', validated_at = clock_timestamp(),
                   validated_head_revision_id = 'fixture', initialization_revision_id = 'fixture'
               WHERE world_id = %s
               RETURNING native_world_id, binding_version""",
            (world,),
        ).fetchone()
    target = GraphDepictionTarget(world, native_world, version, "ent:keeper")
    other = replace(target, entity_id="ent:tower")
    owner = f"hosted_world:{world}"
    first, replacement = (ready(saved_image(owner))["asset_id"] for _ in range(2))
    foreign = ready(saved_image("hosted_world:foreign"))["asset_id"]
    private = saved_image(owner)["asset_id"]
    unfinished = saved_image(owner)["asset_id"]
    media.claim_upload(unfinished, owner)

    def save(entity=target, *, asset_id=None, previous_asset_id=None):
        save_graph_depiction(
            entity, media_owner=owner, asset_id=asset_id, previous_asset_id=previous_asset_id,
            authorize=lambda _: None,
        )

    def links(entity=target, *, media_owner=owner):
        return [row.asset_id for row in list_graph_depictions(entity, media_owner=media_owner)]

    def reject_stale_head(conn):
        assert conn.execute(
            "SELECT EXISTS (SELECT 1 FROM pg_locks WHERE locktype = 'advisory' "
            "AND pid = pg_backend_pid() AND granted)",
        ).fetchone()[0]
        raise ApplicationStateConflictError("Graph changed.")

    with pytest.raises(ApplicationStateConflictError, match="Graph changed"):
        save_graph_depiction(target, media_owner=owner, asset_id=first, authorize=reject_stale_head)
    assert links() == []
    with pytest.raises(ApplicationStateNotFoundError):
        save(asset_id=foreign)
    with pytest.raises(ApplicationStateNotFoundError):
        save(asset_id=unfinished)
    save(other, asset_id=private)
    assert links(other) == [private]
    from application_state.visual_evidence import claim_visual_reading, settle_visual_reading

    reading = claim_visual_reading()
    assert reading.asset_id == private
    region = {"kind": "visible_text", "text": "Gate", "left": 1, "top": 35, "right": 5, "bottom": 70}
    assert settle_visual_reading(reading, {"width": 8, "height": 80, "regions": [region]})
    depiction, = list_graph_depictions(other, media_owner=owner)
    assert (depiction.visual_width, depiction.visual_height) == (8, 80)
    addressed, = depiction.visual_regions
    assert set(addressed) == {*region, "region_id"}
    assert {key: addressed[key] for key in region} == region
    assert len(addressed["region_id"]) == 64
    assert list_graph_depictions(other, media_owner=owner) == (depiction,)
    from application_state.map_publication import (
        pending_map_regions, map_origin_is_current, read_map_publication, retain_map_origin, save_map_publication,
    )

    with unit_of_work() as conn:
        retain_map_origin(conn, private)
    candidates, cursor = pending_map_regions()
    assert not cursor
    candidate, = candidates
    assert candidate.target == other and candidate.region_id == addressed["region_id"]
    save_map_publication(candidate, "held", "rev:one")
    assert not map_origin_is_current(candidate)
    assert pending_map_regions() == ([candidate], None)
    save_map_publication(candidate, "ready", "rev:one")
    assert map_origin_is_current(candidate)
    assert pending_map_regions() == ([candidate], None)
    save_map_publication(candidate, "prepared", "rev:two", {"prepared": "test"})
    assert read_map_publication(candidate) == ("prepared", "rev:two", {"prepared": "test"})
    save(other, previous_asset_id=private)
    assert not map_origin_is_current(candidate)
    assert links(other) == []
    save(asset_id=first)
    save(asset_id=first)
    save(other, asset_id=first)
    assert links() == links(other) == [first]
    assert links(media_owner="hosted_world:foreign") == []
    with pytest.raises(ApplicationStateNotFoundError):
        save(asset_id=foreign, previous_asset_id=first)
    assert links() == [first]
    save(asset_id=replacement, previous_asset_id=first)
    save(asset_id=replacement, previous_asset_id=first)
    assert links() == [replacement]
    assert links(other) == [first]
    save(previous_asset_id=replacement)
    save(previous_asset_id=replacement)
    assert links() == []
    with pytest.raises(ApplicationStateConflictError):
        save(replace(target, binding_version=version + 1), asset_id=first)

    with unit_of_work() as conn:
        count, = conn.execute(
            "SELECT count(*) FROM media.asset WHERE asset_id IN (%s, %s)",
            (first, replacement),
        ).fetchone()
        assert count == 2
        conn.execute(
            "UPDATE workspace.world_native_binding SET binding_version = binding_version + 1 WHERE world_id = %s",
            (world,),
        )
    assert links(other) == []


def test_map_sweep_skips_a_published_page_and_reaches_prepared_work(application_state_dsn, monkeypatch):
    from threading import Event

    from psycopg import Connection

    from application_state.map_publication import pending_map_regions, retain_map_origin, save_map_publication
    from application_state.visual_evidence import claim_visual_reading, settle_visual_reading
    from apps.live_control_server.services import automatic_map_publication as maps

    world = create_world(name="Map sweep test", owner_subject="subject:owner").record.world_id
    owner = f"hosted_world:{world}"
    asset = saved_image(owner)["asset_id"]
    with unit_of_work() as conn:
        native_world, version = conn.execute(
            """UPDATE workspace.world_native_binding
               SET status = 'active', validated_at = clock_timestamp(),
                   validated_head_revision_id = 'fixture', initialization_revision_id = 'fixture'
               WHERE world_id = %s
               RETURNING native_world_id, binding_version""",
            (world,),
        ).fetchone()
        retain_map_origin(conn, asset)
    for number in range(26):
        target = GraphDepictionTarget(world, native_world, version, f"ent:place-{number:02}")
        save_graph_depiction(target, media_owner=owner, asset_id=asset, authorize=lambda _: None)
    reading = claim_visual_reading()
    assert reading.asset_id == asset
    assert settle_visual_reading(reading, {
        "width": 8, "height": 80,
        "regions": [{"kind": "visible_text", "text": "Gate", "left": 1, "top": 35, "right": 5, "bottom": 70}],
    })

    first_page, cursor = pending_map_regions()
    assert cursor and len(first_page) == 25
    tail, end = pending_map_regions(cursor)
    prepared, = tail
    assert end is None
    for work in first_page:
        save_map_publication(work, "published", "rev:published", {"receipt": "fixture"})
    save_map_publication(prepared, "prepared", "rev:prepared", {"prepared": "fixture"})

    submitted = []
    queries = []
    execute = Connection.execute

    def record_query(conn, statement, *args, **kwargs):
        if isinstance(statement, str) and (
            "FROM media.graph_depiction AS d" in statement or "FROM media.map_publication" in statement
        ):
            queries.append(statement)
        return execute(conn, statement, *args, **kwargs)

    monkeypatch.setattr(Connection, "execute", record_query)
    monkeypatch.setattr(maps, "publish_map_label", submitted.append)
    maps.reconcile_map_publications(Event())

    assert submitted == [prepared]
    assert sum("FROM media.graph_depiction AS d" in query for query in queries) == 2
    assert sum("FROM media.map_publication" in query for query in queries) == 2


def test_visual_reading_reclaims_work_and_preserves_original(application_state_dsn):
    from application_state.visual_evidence import (
        READER_VERSION,
        admit_visual_reading,
        claim_visual_reading,
        renew_visual_reading,
        settle_visual_reading,
    )

    owner = "visual:owner"
    image = saved_image(owner)["asset_id"]
    original = media.read_staged_bytes(image, owner)
    with unit_of_work() as conn:
        admit_visual_reading(conn, image)
        admit_visual_reading(conn, image)
    first = claim_visual_reading()
    assert first.asset_id == image
    assert renew_visual_reading(first)
    assert claim_visual_reading() is None
    with unit_of_work() as conn:
        conn.execute(
            """UPDATE media.visual_reading SET due_at = clock_timestamp() - interval '1 minute'
               WHERE asset_id = %s AND reader_version = %s""",
            (image, READER_VERSION),
        )
    assert not renew_visual_reading(first)
    assert not settle_visual_reading(first, None)
    recovered = claim_visual_reading()
    assert recovered.asset_id == image
    assert recovered.attempt == 2
    assert not settle_visual_reading(first, {"regions": []})
    assert settle_visual_reading(recovered, None)
    assert claim_visual_reading() is None
    assert media.read_staged_bytes(image, owner) == original
    with unit_of_work() as conn:
        assert conn.execute(
            "SELECT state, attempts, reading FROM media.visual_reading WHERE asset_id = %s",
            (image,),
        ).fetchall() == [("failed", 2, None)]


def test_visual_diagnostics_retries_scoped_to_original_then_deleted(application_state_dsn):
    from application_state.media_deletion import removal
    from application_state.visual_evidence import (
        admit_visual_reading, claim_visual_reading, settle_visual_reading, visual_diagnostics,
    )
    owner = "visual:private"
    original = saved_image(owner)
    asset = original["asset_id"]
    with unit_of_work() as conn:
        admit_visual_reading(conn, asset)
    first = claim_visual_reading()
    assert settle_visual_reading(first, None, retryable=True, diagnostic={"first": "failed"})
    assert not settle_visual_reading(first, None, diagnostic={"late": "duplicate"})
    with unit_of_work() as conn:
        conn.execute("UPDATE media.visual_reading SET due_at=now() WHERE asset_id=%s", (asset,))
    second = claim_visual_reading()
    assert second.attempt == 2
    assert settle_visual_reading(second, {"regions":[]}, diagnostic={"second": "read"})
    assert claim_visual_reading() is None
    assert visual_diagnostics(asset, "other")["records"] == []
    assert visual_diagnostics(asset, owner) == {
        "state":"complete", "attempts":2, "records":[
            {"attempt":1,"trace":{"first":"failed"}},
            {"attempt":2,"trace":{"second":"read"}},
        ],
    }
    with removal(asset, owner, original["created_at"], "staged"):
        pass
    with unit_of_work() as conn:
        assert not conn.execute("SELECT 1 FROM media.visual_reading WHERE asset_id=%s", (asset,)).fetchall()


def test_visual_settlement_waits_for_concurrent_asset_removal(application_state_dsn):
    from concurrent.futures import ThreadPoolExecutor
    from application_state.visual_evidence import admit_visual_reading, claim_visual_reading, settle_visual_reading
    asset = saved_image("visual:race")["asset_id"]
    with unit_of_work() as conn:
        admit_visual_reading(conn, asset)
    work = claim_visual_reading()
    with ThreadPoolExecutor(1) as pool:
        with unit_of_work() as conn:
            conn.execute("SELECT 1 FROM media.storage WHERE asset_id=%s FOR UPDATE", (asset,))
            future = pool.submit(settle_visual_reading, work, None, diagnostic={"late": True})
            for _ in range(100):
                conn.execute("SELECT pg_stat_clear_snapshot()")
                if future.done() or conn.execute(
                    "SELECT EXISTS(SELECT FROM pg_stat_activity WHERE pg_backend_pid()=ANY(pg_blocking_pids(pid)))"
                ).fetchone()[0]:
                    break
                conn.execute("SELECT pg_sleep(0.01)")
            else:
                pytest.fail("settlement never waited on deletion")
            assert not future.done()
            for table in ("visual_reading", "map_original", "storage", "asset"):
                conn.execute(f"DELETE FROM media.{table} WHERE asset_id=%s", (asset,))
        assert future.result(timeout=5) is False
