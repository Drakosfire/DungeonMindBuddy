from hashlib import sha256

import psycopg
import pytest

from application_state.world_catalog.service import save_world
from apps.live_control_server.services import retained_graph_display as cache
from tests.application_state.test_world_catalog_postgres import _world


@pytest.fixture(autouse=True)
def backend_stamp(monkeypatch):
    monkeypatch.setattr(cache, "_backend_stamp", lambda: "1" * 64)


def test_retained_graph_display_is_scoped_ordered_and_cascades(application_state_dsn, monkeypatch):
    world, owner = "cache-fixture", "subject:owner"
    scope = (f"hosted_dms:{owner}", "hosted_owner", "gm", world, "current")
    token, proof = "a" * 64, "b" * 64
    first = cache.StoredDisplay(sha256(b"first").hexdigest(), proof, b"first")
    second = cache.StoredDisplay(sha256(b"second").hexdigest(), proof, b"second")
    save_world(_world(world, owner=owner).model_copy(update={"access_grants": []}), expected_revision=0)

    cache.save(scope, world, owner, token, 10, first)
    assert cache.load(scope, world, owner, token) == first
    assert cache.load(scope, world, "subject:other", token) is None
    assert cache.load(scope, world, owner, "c" * 64) is None
    assert cache.load((*scope, "other"), world, owner, token) is None
    with monkeypatch.context() as different_build:
        different_build.setattr(cache, "_backend_stamp", lambda: "2" * 64)
        assert cache.load(scope, world, owner, token) is None


    # Losing a write lock or completing out of start order does not undo the latest slot.
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("SELECT slot FROM workspace.graph_display_cache WHERE world_id=%s FOR UPDATE", (world,))
        cache.save(scope, world, owner, token, 11, second)
    assert cache.load(scope, world, owner, token) == first
    cache.save(scope, world, owner, token, 12, second)
    cache.save(scope, world, owner, token, 11, first)
    cache.save(scope, world, "subject:other", token, 13, first)
    assert cache.load(scope, world, owner, token) == second

    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("UPDATE workspace.graph_display_cache SET body=%s WHERE world_id=%s", (b"corrupted", world))
    assert cache.load(scope, world, owner, token) is None
    cache.save(scope, world, owner, token, 14, second)

    for nonce in range(20):
        cache.save((*scope, str(nonce)), world, owner, token, 15 + nonce, first)
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT count(*) FROM workspace.graph_display_cache").fetchone() == (4,)
        conn.execute("DELETE FROM workspace.managed_world WHERE world_id=%s", (world,))
        assert conn.execute("SELECT count(*) FROM workspace.graph_display_cache").fetchone() == (0,)
    assert cache.load(scope, world, owner, token) is None


def test_retained_graph_display_is_optional_before_migration(application_state_dsn):
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("ALTER TABLE workspace.graph_display_cache RENAME TO offline_graph_display_cache")
    scope = ("hosted_dms:owner", "hosted_owner", "gm", "world", "current")
    assert cache.load(scope, "world", "owner", "a" * 64) is None
    cache.save(scope, "world", "owner", "a" * 64, 1, cache.StoredDisplay("b" * 64, "c" * 64, b"optional"))
