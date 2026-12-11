"""C1 scheduling at the real Buddy document commit and PostgreSQL boundaries."""

import subprocess
import sys

import psycopg
import pytest

from application_state.content import pages
from application_state.ingest.document_work import complete_document_work, pending_document_work
from application_state.world_catalog.service import create_world


def _page():
    world = create_world(name="C1 corpus", owner_subject="subject:document-owner").record.world_id
    return world, pages.create_page(world_id=world, title="Corpus notes")


def _save(world, page, markdown):
    document = str(page.page.work_object_id)
    snapshot = pages.snapshot_page(document, world_id=world)
    return pages.commit_page(
        document, markdown, world_id=world, expected_revision=page.page.object_revision,
        expected_working_copy_revision=snapshot.working_copy_revision,
    )


def test_committed_text_and_tag_changes_schedule_once_and_fence_older_work(application_state_dsn):
    world, page = _page()
    assert pending_document_work() == []
    text = "Lantern notes.\n"
    saved, first = _save(world, page, text)
    old, = pending_document_work()
    assert (old.world_id, old.source_id, old.revision_id, old.content_sha256) == (
        world, page.page.work_object_id, first.work_revision_id, first.content_sha256,
    )
    assert old.reader_version == "buddy-document-markdown-v1"

    tagged = text + "\nRelevant: [Lantern](#dmb-ref:graph-node:ent:lantern)\n"
    saved, second = _save(world, saved, tagged)
    new, = pending_document_work()
    assert new.revision_id == second.work_revision_id
    assert new.context_sha256 != old.context_sha256

    _, replay = _save(world, saved, tagged)
    assert replay == second
    assert pending_document_work() == [new]

    applied = []
    assert complete_document_work(new, lambda conn, work: applied.append(work.revision_id))
    assert not complete_document_work(old, lambda *_: pytest.fail("stale result applied"))
    assert not complete_document_work(new, lambda *_: pytest.fail("duplicate result applied"))
    assert applied == [second.work_revision_id]
    assert pending_document_work() == []


def test_document_work_reconciles_missing_save_after_restart_and_retries_failed_completion(application_state_dsn):
    world, page = _page()
    _save(world, page, "First save.\n")
    job, = pending_document_work()
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("DELETE FROM ingest.document_revision_work WHERE work_id = %s", (job.work_id,))

    result = subprocess.run(
        [sys.executable, "-c",
         "from application_state.ingest.document_work import reconcile_document_work;"
         "print(reconcile_document_work()); print(reconcile_document_work())"],
        check=True, capture_output=True, text=True,
    )
    assert result.stdout.splitlines() == ["1", "0"]
    recovered, = pending_document_work()
    assert (recovered.revision_id, recovered.context_sha256) == (job.revision_id, job.context_sha256)

    def fail(conn, work):
        raise RuntimeError("interrupted consumer")

    with pytest.raises(RuntimeError, match="interrupted consumer"):
        complete_document_work(recovered, fail)
    assert pending_document_work() == [recovered]
    assert complete_document_work(recovered, lambda *_: None)
    assert pending_document_work() == []
