"""B02 development pages. Only the seven authored Markdown bodies enter Buddy."""

from hashlib import sha256
import json
from pathlib import Path

import psycopg
from application_state.content import pages
from evals.think_with_me.fixture import _database
from extraction_lab.campaign_memory_temporal_intent import (
    validate_campaign_memory_temporal_intent,
)

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = "1b83cdaff59c63ae36ce598ec94c63e16ef87777a2dc1a159764521ebcd048d4"
TIME = "660b5086b39b9433278917a35fc649d733f093bd2685fe403f447a184408c8e1"


def sources(root=ROOT):
    directory = root / "evals/campaign_memory_development"
    manifest = directory / "benchmark.json"
    temporal = directory / "temporal_expectations.json"
    raw = manifest.read_bytes()
    if (
        sha256(raw).hexdigest() != MANIFEST
        or sha256(temporal.read_bytes()).hexdigest() != TIME
    ):
        raise ValueError("Different campaign development contract")
    validate_campaign_memory_temporal_intent(
        benchmark_path=manifest, temporal_intent_path=temporal, repo_root=root
    )
    index = json.loads(raw)
    corpus = (root / index["corpus_root"]).resolve()
    result = {}
    for row in index["sources"]:
        source = (corpus / row["locator"]).resolve()
        source.relative_to(corpus)
        body = source.read_bytes()
        title = source.parent.name + " — " + source.stem
        if title in result or sha256(body).hexdigest() != row["sha256"]:
            raise ValueError("Duplicate title or changed campaign source")
        result[title] = body.decode("utf-8")
    return result


def verify(world, pins):
    expected = sources()
    inventory = pages.list_pages(world_id=world, status=None)
    if (
        set(pins) != expected.keys()
        or len(inventory) != len(expected)
        or any(p.page.status != "active" for p in inventory)
        or {str(p.page.work_object_id) for p in inventory}
        != {p["document_id"] for p in pins.values()}
    ):
        raise ValueError("Different campaign inventory")
    for title, text in expected.items():
        pin = pins[title]
        snap = pages.snapshot_page(pin["document_id"], world_id=world)
        page, rev = snap.page, snap.committed_revision
        digest = sha256(text.encode()).hexdigest()
        if (
            not rev
            or page.world_id != world
            or page.title != title
            or rev.world_id != world
            or rev.work_object_id != page.work_object_id
            or page.current_revision_id != rev.work_revision_id
            or snap.from_working_copy
            or snap.working_copy_revision != 1
            or rev.revision_n != 1
            or snap.metadata.authority_state != "reviewed"
            or snap.metadata.visibility_state != "internal"
            or rev.markdown != text
            or snap.markdown != text
            or rev.content_sha256 != digest
            or snap.content_sha256 != digest
            or pin
            != dict(
                document_id=str(page.work_object_id),
                revision=page.object_revision,
                revision_id=str(rev.work_revision_id),
                sha256=digest,
            )
        ):
            raise ValueError("Different saved campaign page")


def populate(app, world):
    """Only after opening the local disposable clone and before starting the UI."""
    dsn = _database(app)
    if pages.list_pages(world_id=world, status=None):
        raise ValueError("Campaign needs an empty World")
    pins = {}
    with psycopg.connect(dsn) as conn:
        for title, text in sources().items():
            state, rev = pages.create_committed_lore_page(
                conn, world_id=world, title=title, markdown=text
            )
            pins[title] = dict(
                document_id=str(state.page.work_object_id),
                revision=state.page.object_revision,
                revision_id=str(rev.work_revision_id),
                sha256=rev.content_sha256,
            )
    verify(world, pins)
    return pins
