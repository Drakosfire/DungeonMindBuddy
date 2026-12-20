"""Mock CDN, real World journal and immutable APP assets."""

from uuid import UUID, uuid4

import httpx
import psycopg
import pytest

from application_state import media
from application_state.errors import ApplicationStateConflictError, ApplicationStateNotFoundError
from application_state.world_catalog import service
from apps.live_control_server.services import media_storage
from apps.live_control_server.services.world_image_erasure import erase_world_images
from tests.application_state.test_world_catalog_postgres import _catalog
from tests.application_state.test_world_saved_work_cleanup import _receipt
from tests.integration.test_media_catalog_postgres import png


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def images(application_state_dsn, monkeypatch):
    service.save_world(_catalog().records[-1].model_copy(update={"access_grants": [], "owner_subject": "owner"}),
                       expected_revision=0)
    return _stage_images(monkeypatch, "reviewed")


def _stage_images(monkeypatch, world):
    account = "a"*32
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", account)
    monkeypatch.setenv("CLOUDFLARE_IMAGES_API_TOKEN", "synthetic")
    copies = {}
    for n in (1, 2, 3):
        owner = f"hosted_world:{world}" if n < 3 else "other"
        row = media.stage_image(png(), owner, {}, asset_id=UUID(int=n))
        key = media_storage._object_id(row)
        body = {"success": True, "result": {"id": key, "meta": media_storage._metadata(row),
                "requireSignedURLs": False, "variants": [f"https://imagedelivery.net/test/{key}/public"]}}
        response = httpx.Response(200, json=body, request=httpx.Request("GET", "https://test"))
        media.complete_upload(row["asset_id"], owner, media.claim_upload(row["asset_id"], owner),
                              media_storage._verified_receipt(response, row, account))
        copies[key] = body
    media.stage_image(png(), f"hosted_world:{world}", {})
    return copies


def _lose_first_image_ack(application_state_dsn, images, calls):
    first, second, _ = images

    def provider(request):
        key = request.url.path.split("/")[-1]
        calls.append((request.method, key))
        assert key in (first, second)
        with psycopg.connect(application_state_dsn) as conn:
            conn.execute("LOCK TABLE workspace.world_native_binding IN ROW EXCLUSIVE MODE NOWAIT")
        if request.method == "GET":
            if key not in images:
                return httpx.Response(404, json={"errors": [{"code": 5404}]})
            return httpx.Response(200, json=images[key])
        del images[key]
        if key == first:
            raise httpx.ReadTimeout("lost response")
        return httpx.Response(200, json={"success": True})

    return httpx.MockTransport(provider)


@pytest.mark.anyio
async def test_retry_only_unconfirmed_public_images(application_state_dsn, images):
    first, second, other = images
    calls = []
    op = _receipt(application_state_dsn)

    async with httpx.AsyncClient(transport=_lose_first_image_ack(application_state_dsn, images, calls)) as client:
        async def retry():
            return await erase_world_images(actor_subject="owner", world_id="reviewed", operation_id=op, client=client)

        assert not await retry()
        assert calls == [("GET", first), ("DELETE", first), ("GET", second), ("DELETE", second)]
        calls.clear()
        assert await retry()
        assert calls == [("GET", first)]
        calls.clear()
        assert await retry()
        assert not calls
        assert list(images) == [other]
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT count(*) FROM workspace.image_erasure_ack").fetchone() == (2,)
        assert conn.execute("SELECT count(*) FROM media.storage").fetchone() == (4,)


@pytest.mark.anyio
async def test_no_dispatch_without_exact_authority(application_state_dsn, images):
    def unexpected(request):
        pytest.fail("Unexpected provider call")

    async with httpx.AsyncClient(transport=httpx.MockTransport(unexpected)) as client:
        async def attempt(op, actor="owner"):
            return await erase_world_images(actor_subject=actor, world_id="reviewed", operation_id=op, client=client)

        with pytest.raises(ApplicationStateConflictError):
            await attempt(uuid4())
        op = _receipt(application_state_dsn)
        with pytest.raises(ApplicationStateNotFoundError):
            await attempt(op, "foreign")
        with pytest.raises(ApplicationStateConflictError):
            await attempt(uuid4())
        with psycopg.connect(application_state_dsn) as conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended('world-image-erasure:reviewed',0))")
            assert not await attempt(op)


@pytest.mark.anyio
@pytest.mark.parametrize("damage", ["missing", "owner", "digest", "url"])
async def test_invalid_receipt_skips_only_affected_copy(application_state_dsn, images, damage):
    from psycopg.types.json import Jsonb

    _, second, _ = images
    with psycopg.connect(application_state_dsn) as conn:
        stored, = conn.execute("SELECT receipt FROM media.storage WHERE asset_id=%s", (UUID(int=1),)).fetchone()
        if damage == "missing":
            del stored["object_id"]
        else:
            key = {"owner": "owner_id", "digest": "original_sha256", "url": "delivery_url"}[damage]
            stored[key] = "https://[" if damage == "url" else "foreign"
        conn.execute("UPDATE media.storage SET receipt=%s WHERE asset_id=%s", (Jsonb(stored), UUID(int=1)))
    op = _receipt(application_state_dsn)
    calls = []

    def missing(request):
        calls.append(request.url.path.split("/")[-1])
        return httpx.Response(404, json={"errors": [{"code": 5404}]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(missing)) as client:
        assert not await erase_world_images(actor_subject="owner", world_id="reviewed", operation_id=op, client=client)
    assert calls == [second]
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT asset_id FROM workspace.image_erasure_ack").fetchall() == [(UUID(int=2),)]


@pytest.mark.anyio
async def test_local_cleanup_waits_for_public_images(application_state_dsn, images, tmp_path, monkeypatch):
    from apps.live_control_server.services import world_local_cleanup as cleanup
    from tests.application_state.test_world_statblock_erasure import _claim_files
    from tests.test_world_statblock_inventory import _generated

    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path))
    _generated(tmp_path, "reviewed")
    args, files = _claim_files(tmp_path, application_state_dsn)
    attempts = []

    async def drain(**scope):
        attempts.append(scope)
        if len(attempts) == 1:
            return False
        with psycopg.connect(application_state_dsn) as conn:
            for n in (1, 2):
                conn.execute("""SELECT workspace.ack_world_image(%s,'owner','reviewed',asset_id,receipt)
                    FROM media.storage WHERE asset_id=%s""", (args["operation_id"], UUID(int=n)))
        return True

    monkeypatch.setattr(cleanup, "erase_world_images", drain)
    assert not await cleanup.finish_local_world(**args)
    assert files and all(path.exists() for path in files)
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT cleaned_at FROM workspace.purge_operation").fetchone() == (None,)
    assert await cleanup.finish_local_world(**args)
    assert await cleanup.finish_local_world(**args)
    assert len(attempts) == 2 and attempts[0] == attempts[1]
    assert not any(path.exists() for path in files)
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT asset_id FROM media.asset").fetchall() == [(UUID(int=3),)]


@pytest.mark.anyio
async def test_reserved_world_resumes_after_image_ack_loss(application_state_dsn, tmp_path, monkeypatch):
    from apps.live_control_server.services import world_local_cleanup as cleanup
    from tests.application_state.test_world_statblock_erasure import _claim_files, _save_reviewed_world
    from tests.test_world_statblock_inventory import _generated

    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path))
    _save_reviewed_world(reserved=True)
    images = _stage_images(monkeypatch, "reviewed")
    first, second, other = images
    _generated(tmp_path, "reviewed")
    args, files = _claim_files(tmp_path, application_state_dsn)
    calls = []
    transport = _lose_first_image_ack(application_state_dsn, images, calls)
    async with httpx.AsyncClient(transport=transport) as client:
        async def drain(**scope):
            return await erase_world_images(**scope, client=client)

        monkeypatch.setattr(cleanup, "erase_world_images", drain)
        assert not await cleanup.finish_local_world(**args)
        assert files and all(path.exists() for path in files)
        assert await cleanup.finish_local_world(**args)
        assert await cleanup.finish_local_world(**args)
    assert not any(path.exists() for path in files)
    assert [key for method, key in calls if method == "DELETE"] == [first, second]
    assert list(images) == [other]
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT asset_id FROM media.asset").fetchall() == [(UUID(int=3),)]
