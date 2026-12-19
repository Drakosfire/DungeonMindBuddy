"""Disposable PostgreSQL proof of durable image identity and upload fencing."""

from __future__ import annotations

import io
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import psycopg
import pytest
from PIL import Image

from application_state import media
from application_state.authority import (
    backup_authority,
    compute_fingerprint,
    restore_authority,
)
from application_state.errors import (
    ApplicationStateConflictError,
    ApplicationStateIntegrityError,
    ApplicationStateNotFoundError,
    ApplicationStateValidationError,
)


@pytest.fixture
def database(application_state_dsn):
    return application_state_dsn



def png():
    out = io.BytesIO()
    Image.new("RGB", (3, 2), "green").save(out, format="PNG")
    return out.getvalue()


def receipt(row):
    return dict(
        backend="cloudflare_images",
        account_id="synthetic-account",
        object_id=str(row["asset_id"]),
        delivery_url="https://imagedelivery.net/synthetic/"
        + str(row["asset_id"])
        + "/public",
        original_sha256=row["content_sha256"],
        provenance_sha256=row["provenance_sha256"],
        asset_id=str(row["asset_id"]),
        owner_id=row["owner_id"],
        visibility="public",
    )


def test_durable_stage_owner_isolation_and_idempotency(database):
    content = png()
    row = media.stage_image(
        content,
        "owner-a",
        {"prompt": "Synthetic swamp", "model": "synthetic"},
        dsn=database,
    )
    aid = row["asset_id"]
    assert row["state"] == "staged" and row["width"] == 3 and row["height"] == 2
    assert media.read_staged_bytes(aid, "owner-a", dsn=database) == content
    assert (
        media.get_asset(aid, "owner-a", dsn=database)["provenance"]["prompt"]
        == "Synthetic swamp"
    )
    assert (
        media.stage_image(
            content, "owner-a", row["provenance"], asset_id=aid, dsn=database
        )["asset_id"]
        == aid
    )
    with pytest.raises(ApplicationStateConflictError):
        media.stage_image(
            content, "owner-a", {"prompt": "Different"}, asset_id=aid, dsn=database
        )
    for operation in [media.get_asset, media.read_staged_bytes, media.claim_upload]:
        with pytest.raises(ApplicationStateNotFoundError):
            operation(aid, "other-owner", dsn=database)
    assert not media.list_assets("other-owner", dsn=database)
    child = subprocess.run(
        [
            sys.executable,
            "-c",
            "from application_state.media import get_asset; import sys; print(get_asset(sys.argv[1], 'owner-a')['state'])",
            str(aid),
        ],
        env=os.environ | {"DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL": database},
        capture_output=True,
        text=True,
        check=True,
    )
    assert child.stdout.strip() == "staged"


def test_one_concurrent_upload_claim_and_unknown_is_not_retryable(database):
    row = media.stage_image(png(), "concurrent-owner", {}, dsn=database)
    aid = row["asset_id"]

    def claim():
        try:
            return media.claim_upload(aid, "concurrent-owner", dsn=database)
        except ApplicationStateConflictError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(lambda _: claim(), range(2)))
    fence = next(value for value in outcomes if value)
    assert sum(value is not None for value in outcomes) == 1
    with pytest.raises(ApplicationStateConflictError):
        media.mark_upload_unknown(aid, "concurrent-owner", uuid4(), dsn=database)
    media.mark_upload_unknown(aid, "concurrent-owner", fence, dsn=database)
    with pytest.raises(ApplicationStateConflictError):
        media.claim_upload(aid, "concurrent-owner", dsn=database)
    assert media.get_asset(aid, "concurrent-owner", dsn=database)["state"] == "unknown"
    for key in ["original_sha256", "provenance_sha256", "owner_id", "asset_id"]:
        bad = receipt(row) | {key: "incorrect"}
        with pytest.raises(ApplicationStateIntegrityError):
            media.complete_upload(aid, "concurrent-owner", fence, bad, dsn=database)
    ready = media.complete_upload(
        aid, "concurrent-owner", fence, receipt(row), dsn=database
    )
    assert ready["state"] == "ready"
    assert media.complete_upload(
        aid, "concurrent-owner", fence, receipt(row), dsn=database
    )["receipt"] == receipt(row)
    assert media.read_staged_bytes(aid, "concurrent-owner", dsn=database) == png()


def test_original_uses_one_owner_scoped_read(database, monkeypatch):
    owner = "hosted_world:one"
    content = png()
    asset = media.stage_image(content, owner, {}, dsn=database)["asset_id"]
    expected = media.get_asset(asset, owner, dsn=database)
    statements = []
    execute = psycopg.Cursor.execute

    def count(cursor, query, *args, **kwargs):
        if "media." in str(query):
            statements.append(query)
        return execute(cursor, query, *args, **kwargs)

    monkeypatch.setattr(psycopg.Cursor, "execute", count)
    assert media.read_original(asset, owner, dsn=database) == (expected, content)
    assert len(statements) == 1
    with pytest.raises(ApplicationStateNotFoundError):
        media.read_original(asset, "hosted_world:two", dsn=database)


@pytest.mark.parametrize("replacement", [b"not an image", bytes(len(png()))])
def test_corrupt_staging_fails_closed(database, replacement):
    row = media.stage_image(png(), "corrupt-owner", {}, dsn=database)
    with psycopg.connect(database) as conn:
        conn.execute(
            "UPDATE media.storage SET staged_bytes=%s WHERE asset_id=%s",
            (replacement, row["asset_id"]),
        )
    with pytest.raises(ApplicationStateIntegrityError):
        media.read_staged_bytes(row["asset_id"], "corrupt-owner", dsn=database)


def test_keyset_pagination_handles_tied_timestamps(database):
    for _ in range(4):
        media.stage_image(png(), "page-owner", {}, dsn=database)
    with psycopg.connect(database) as conn:
        conn.execute(
            "UPDATE media.asset SET created_at='2026-10-16T00:00:00Z' WHERE owner_id='page-owner'"
        )
    first = media.list_assets("page-owner", limit=2, dsn=database)
    second = media.list_assets(
        "page-owner",
        limit=2,
        before=(first[-1]["created_at"], first[-1]["asset_id"]),
        dsn=database,
    )
    assert len({row["asset_id"] for row in first + second}) == 4
    assert not media.list_assets(
        "page-owner",
        before=(second[-1]["created_at"], second[-1]["asset_id"]),
        dsn=database,
    )


def test_backup_fingerprint_covers_media_bytes(database):
    row = media.stage_image(png(), "backup-owner", {}, dsn=database)
    before = compute_fingerprint(database)
    domains = {item.name: item for item in before.domains}
    assert domains["media.asset"].row_count > 0
    assert domains["media.storage"].row_count > 0
    with psycopg.connect(database) as conn:
        conn.execute(
            "UPDATE media.storage SET staged_bytes=%s WHERE asset_id=%s",
            (b"changed", row["asset_id"]),
        )
    after = compute_fingerprint(database)
    assert before.digest != after.digest


def test_validation_rejects_nonimages_before_persistence(database):
    with pytest.raises(ApplicationStateValidationError):
        media.stage_image(b"not-image", "validation-owner", {}, dsn=database)
    with pytest.raises(ApplicationStateValidationError):
        media.stage_image(png(), "", {}, dsn=database)


def test_real_backup_restore_keeps_candidate_and_storage_receipt(database, application_state_database, tmp_path):
    row = media.stage_image(
        png(), "restore-owner", {"prompt": "Keep original"}, dsn=database
    )
    fence = media.claim_upload(row["asset_id"], "restore-owner", dsn=database)
    ready = media.complete_upload(
        row["asset_id"], "restore-owner", fence, receipt(row), dsn=database
    )
    dump = tmp_path / "media.dump"
    backup_authority(source_dsn=database, out_path=dump)
    expected = compute_fingerprint(database)
    from tests.application_state.conftest import empty_app_state
    with empty_app_state(application_state_database) as target:
        report = restore_authority(
            target_dsn=target,
            backup_path=dump,
            expect_fingerprint=expected,
        )
        assert report.ready and not report.mismatches
        assert media.get_asset(row["asset_id"], "restore-owner", dsn=target) == ready
        assert media.read_staged_bytes(row["asset_id"], "restore-owner", dsn=target) == png()


def test_known_rejection_can_retry_same_bytes_but_unknown_cannot(database):
    row = media.stage_image(png(), "rejected-owner", {}, dsn=database)
    first = media.claim_upload(row["asset_id"], "rejected-owner", dsn=database)
    media.mark_upload_rejected(row["asset_id"], "rejected-owner", first, dsn=database)
    second = media.claim_upload(row["asset_id"], "rejected-owner", dsn=database)
    assert second != first
    with pytest.raises(ApplicationStateConflictError):
        media.complete_upload(
            row["asset_id"], "rejected-owner", first, receipt(row), dsn=database
        )
    media.mark_upload_unknown(row["asset_id"], "rejected-owner", second, dsn=database)
    with pytest.raises(ApplicationStateConflictError):
        media.mark_upload_rejected(
            row["asset_id"], "rejected-owner", second, dsn=database
        )
    assert (
        media.read_staged_bytes(row["asset_id"], "rejected-owner", dsn=database)
        == png()
    )


def test_truncated_jpeg_cannot_enter_catalog(database):
    output = io.BytesIO()
    image = Image.new("RGB", (64, 64))
    image.putdata([(i % 256, (i * 17) % 256, (i * 31) % 256) for i in range(4096)])
    image.save(output, format="JPEG")
    truncated = output.getvalue()[:-30]
    with Image.open(io.BytesIO(truncated)) as image:
        assert image.format == "JPEG"
        with pytest.raises(OSError):
            image.load()
    with pytest.raises(ApplicationStateValidationError):
        media.stage_image(truncated, "truncated-owner", {}, dsn=database)
    assert not media.list_assets("truncated-owner", dsn=database)


def test_media_removal_blocks_current_card_and_concurrent_link(database):
    from application_state.media_deletion import guard_links, removal
    from application_state.unit_of_work import unit_of_work

    image = media.stage_image(png(), "hosted_world:managed", {})
    asset = image["asset_id"]
    args = asset, image["owner_id"], image["created_at"], "staged"
    markdown = f"![Map](dmb-media:{str(asset).replace(chr(45), '&#45;')})"
    doc = uuid4()
    with unit_of_work() as conn:
        conn.execute("""INSERT INTO workspace.managed_world
            (world_id, name, source_root_relpath, created_at, owner_subject, revision)
            VALUES ('managed', 'Managed', 'corpus/managed', 'fixture', 'owner', 1)""")
        conn.execute("""INSERT INTO content.work_object
            (work_object_id,kind,campaign_id,world_id,title,status,object_revision,created_at,updated_at)
            VALUES (%s,'plan',NULL,'managed','North door','active',1,now(),now())""", (doc,))
        conn.execute("""INSERT INTO content.working_copy
            (work_object_id,markdown,content_sha256,working_copy_revision,updated_at)
            VALUES (%s,%s,%s,1,now())""", (doc, markdown, "a"*64))
    with pytest.raises(ApplicationStateConflictError, match="North door"):
        with removal(*args):
            pytest.fail("Linked card allowed deletion")
    with unit_of_work() as conn:
        conn.execute("DELETE FROM content.working_copy WHERE work_object_id=%s", (doc,))
    from application_state.play.repository import update_run_binding
    from datetime import datetime, timezone
    revision = uuid4()
    with unit_of_work() as conn:
        conn.execute("""INSERT INTO content.work_revision
            (work_revision_id,work_object_id,world_id,revision_n,markdown,content_sha256,created_at)
            VALUES (%s,%s,'managed',1,%s,%s,now())""", (revision, doc, markdown, "a"*64))
    def rebase():
        with unit_of_work() as conn:
            update_run_binding(conn, run_id=uuid4(), expected_run_revision=1, playable_revision_n=1,
                               playable_work_revision_id=revision, playable_content_sha256="a"*64,
                               rebased_from_run_revision=1, updated_at=datetime.now(timezone.utc))

    from application_state.map_publication import MapRegionWork, save_map_publication
    from application_state.graph_depictions import GraphDepictionTarget
    work = MapRegionWork(GraphDepictionTarget("managed", "native", 1, "door"), asset, "a"*64, "b"*64, "door")
    with removal(*args):
        with pytest.raises(ApplicationStateConflictError, match="being deleted"):
            save_map_publication(work, "held", "parent")
        with pytest.raises(ApplicationStateConflictError, match="being deleted"):
            rebase()
        with unit_of_work() as conn:
            with pytest.raises(ApplicationStateConflictError, match="being deleted"):
                guard_links(conn, markdown)
    with pytest.raises(ApplicationStateConflictError, match="removed"):
        rebase()
    with unit_of_work() as conn, pytest.raises(ApplicationStateConflictError, match="removed"):
        guard_links(conn, markdown)


def test_world_claim_excludes_image_removal_and_link_writes(database):
    from application_state.media_deletion import guard_asset, removal
    from tests.application_state.test_purge_journal import _insert

    row = media.stage_image(png(), "hosted_world:managed", {})
    other = media.stage_image(png(), "hosted_world:managed-other", {})

    def remove(image):
        return removal(image["asset_id"], image["owner_id"], image["created_at"], "staged")

    with psycopg.connect(database, autocommit=True) as claim:
        with psycopg.connect(database) as writer:
            guard_asset(writer, row["asset_id"])
            with pytest.raises(psycopg.errors.LockNotAvailable):
                _insert(claim, "managed", target_kind="world")
        with pytest.raises(RuntimeError, match="cancel"):
            with remove(row):
                with pytest.raises(psycopg.errors.LockNotAvailable):
                    _insert(claim, "managed", target_kind="world")
                raise RuntimeError("cancel")
        with claim.transaction():
            _insert(claim, "managed", target_kind="world")
            with pytest.raises(ApplicationStateConflictError, match="World"):
                with remove(row):
                    pytest.fail("must stop before external deletion")
        with pytest.raises(ApplicationStateConflictError, match="World"):
            with remove(row):
                pytest.fail("must stop before external deletion")
        with pytest.raises(ApplicationStateConflictError, match="World"):
            with psycopg.connect(database) as writer:
                guard_asset(writer, row["asset_id"])
        with remove(other):
            pass
        assert media.get_asset(row["asset_id"], row["owner_id"])["state"] == "staged"


@pytest.mark.parametrize("attempts", [1, 3])
def test_world_claim_media_workers_and_owner_boundaries(database, attempts):
    from application_state.graph_depictions import GraphDepictionTarget
    from application_state.map_publication import MapRegionWork, lock_map_publication
    from application_state.visual_evidence import claim_visual_reading
    from tests.application_state.test_purge_journal import _insert

    row = media.stage_image(png(), "hosted_world:managed", {}, read_visual_evidence=True, map_original=True)
    asset = row["asset_id"]
    work = MapRegionWork(GraphDepictionTarget("managed", "native", 1, "tower"),
                         asset, row["content_sha256"], "region", "Tower")
    with psycopg.connect(database, autocommit=True) as conn:
        with lock_map_publication(work) as granted:
            assert granted
            with pytest.raises(psycopg.errors.LockNotAvailable):
                _insert(conn, "managed", target_kind="world")
        upload = media.claim_upload(asset, row["owner_id"])
        with pytest.raises(psycopg.errors.CheckViolation, match="World image"):
            _insert(conn, "managed", target_kind="world")
        media.mark_upload_rejected(asset, row["owner_id"], upload)
        assert claim_visual_reading().asset_id == asset
        with pytest.raises(psycopg.errors.CheckViolation, match="World image"):
            _insert(conn, "managed", target_kind="world")
        conn.execute("""UPDATE media.visual_reading SET due_at=now()-interval '1 hour', attempts=%s
                        WHERE asset_id=%s""", (attempts, asset))
        _insert(conn, "managed", target_kind="world")
        with lock_map_publication(work) as granted:
            assert not granted
        other = media.stage_image(png(), "hosted_world:other", {}, read_visual_evidence=True)
        assert claim_visual_reading().asset_id == other["asset_id"]
        assert conn.execute("SELECT state, attempts FROM media.visual_reading WHERE asset_id=%s",
                            (asset,)).fetchone() == ("running", attempts)
        for query in [
            "UPDATE media.asset SET owner_id='other' WHERE asset_id=%s",
            "UPDATE media.storage SET updated_at=now() WHERE asset_id=%s",
            "DELETE FROM media.map_original WHERE asset_id=%s",
            "DELETE FROM media.visual_reading WHERE asset_id=%s",
        ]:
            with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
                conn.execute(query, (asset,))
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            conn.execute("UPDATE media.asset SET owner_id='hosted_world:managed' WHERE asset_id=%s",
                         (other["asset_id"],))


def test_world_claim_blocks_map_links_from_either_side(database):
    from tests.application_state.test_purge_journal import _insert

    owned = media.stage_image(png(), "hosted_world:managed", {})["asset_id"]
    account = media.stage_image(png(), "account", {})["asset_id"]
    with psycopg.connect(database, autocommit=True) as conn:
        conn.execute("""INSERT INTO workspace.managed_world
            (world_id, name, source_root_relpath, created_at, owner_subject, revision)
            VALUES ('managed','Managed','corpus/managed','fixture','owner',1),
                   ('other','Other','corpus/other','fixture','owner',1)""")
        _insert(conn, "managed", target_kind="world")
        for world, asset in [('managed', account), ('other', owned)]:
            with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
                conn.execute("""INSERT INTO media.graph_depiction
                    (world_id,native_world_id,binding_version,entity_id,asset_id)
                    VALUES (%s,'native',1,'tower',%s)""", (world, asset))
            with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
                conn.execute("""INSERT INTO media.map_publication
                    (world_id,native_world_id,binding_version,entity_id,asset_id,origin_id,
                     content_sha256,region_id,state,parent_revision_id)
                    VALUES (%s,'native',1,'tower',%s,'origin',repeat('a',64),repeat('b',64),
                            'held','parent')""", (world, asset))
