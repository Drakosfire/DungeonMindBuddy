"""C1 scheduling at the real Buddy document commit and PostgreSQL boundaries."""

import asyncio
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import psycopg
import pytest
from psycopg.conninfo import make_conninfo

from application_state.cli import upgrade_to_head
from application_state.content import pages, service
from application_state.ingest import document_work
from application_state.ingest.document_publication import (
    PublicationCandidate, read_publication_candidates, save_publication_candidate, search_unresolved_document_mentions,
)
from application_state.ingest.document_work import complete_document_work, pending_document_work
from application_state.ingest.document_support_work import (
    complete_document_support_work,
    current_document_support_policy,
    current_document_support_visibility,
    pending_document_support_work,
)
from application_state.world_catalog.service import create_world
from tests.application_state.database_fixture import empty_app_state


def _page(*, enrolled=False):
    world = create_world(name="C1 corpus", owner_subject="subject:document-owner").record.world_id
    return world, pages.create_page(world_id=world, title="Corpus notes", require_processing_intent=enrolled)


def _save(world, page, markdown):
    document = str(page.page.work_object_id)
    snapshot = pages.snapshot_page(document, world_id=world)
    return pages.commit_page(
        document, markdown, world_id=world, expected_revision=page.page.object_revision,
        expected_working_copy_revision=snapshot.working_copy_revision,
    )


def test_search_retry_classifies_only_a_previously_indexed_binding(application_state_dsn):
    from application_state.ingest.document_search_work import (
        complete_document_search_work, document_search_publication_status, pending_document_search_work,
    )
    from application_state.unit_of_work import unit_of_work

    world, page = _page()
    with unit_of_work() as conn:
        conn.execute("""UPDATE workspace.world_native_binding SET status = 'active',
                     validated_at = '2026-12-11T00:00:00Z', validated_head_revision_id = 'fixture',
                     initialization_revision_id = 'fixture' WHERE world_id = %s""", (world,))
    assert document_search_publication_status(world) == "current"
    _save(world, page, "The ferry passed Tideglass.")
    assert document_search_publication_status(world) == "saved_changes"
    fresh, = pending_document_search_work(world_id=world)
    assert not fresh.binding_recheck
    assert complete_document_search_work(fresh)
    assert not pending_document_search_work(world_id=world)
    assert document_search_publication_status(world) == "current"

    with unit_of_work() as conn:
        conn.execute(
            "UPDATE workspace.world_native_binding SET binding_version = binding_version + 1 WHERE world_id = %s",
            (world,),
        )
    recheck, = pending_document_search_work(world_id=world)
    assert recheck.binding_recheck
    assert document_search_publication_status(world) == "binding_recheck"

    other = pages.create_page(world_id=world, title="Newly saved recap")
    _save(world, other, "A new ferry reached the harbor.")
    repair, new_save = pending_document_search_work(world_id=world)
    assert repair == recheck
    assert not new_save.binding_recheck
    assert document_search_publication_status(world) == "saved_changes"
    assert complete_document_search_work(new_save)
    assert document_search_publication_status(world) == "binding_recheck"
    assert recheck.generation == fresh.generation
    assert recheck.binding_version != fresh.binding_version

    saved = pages.get_page(str(page.page.work_object_id), world_id=world)
    _save(world, saved, "The second ferry passed Tideglass.")
    current, = pending_document_search_work(world_id=world)
    assert not current.binding_recheck
    assert current.generation > recheck.generation
    assert not complete_document_search_work(recheck)
    assert complete_document_search_work(current)
    assert document_search_publication_status(world) == "current"


def test_automatic_publication_journal_preserves_prepared_and_committed_records(application_state_dsn):
    world, page = _page()
    _save(world, page, "Tideglass lighthouse.\n")
    work, = pending_document_work()
    decision = PublicationCandidate(work.work_id, "node", "tower", "run", "Tideglass", "deferred", 0, {}, 1)

    saved = save_publication_candidate(decision)
    prepared = save_publication_candidate(replace(saved, state="prepared", payload={"packet": "original"}))
    assert read_publication_candidates(work.work_id) == {("node", "tower"): prepared}
    with pytest.raises(ValueError, match="generation changed"):
        save_publication_candidate(replace(saved, state="prepared", payload={"packet": "different"}))
    published = save_publication_candidate(replace(prepared, state="published", payload={"child": "committed"}))
    with pytest.raises(ValueError, match="generation changed"):
        save_publication_candidate(replace(published, state="deferred"))
    assert read_publication_candidates(work.work_id) == {("node", "tower"): published}
    next_world_binding = save_publication_candidate(replace(decision, binding_version=2))
    assert read_publication_candidates(work.work_id, binding_version=1) == {("node", "tower"): published}
    assert read_publication_candidates(work.work_id, binding_version=2) == {("node", "tower"): next_world_binding}


def test_unresolved_mentions_search_reads_only_current_authorized_world_sources(application_state_dsn):
    from application_state.unit_of_work import unit_of_work

    world, page = _page()
    with unit_of_work() as conn:
        conn.execute("""UPDATE workspace.world_native_binding SET status = 'active', validated_at = '2026-12-11T00:00:00Z',
                        validated_head_revision_id = 'fixture', initialization_revision_id = 'fixture' WHERE world_id = %s""", (world,))
    saved, _ = _save(world, page, "Élodie guarded Tideglass.\n")
    work, = pending_document_work()
    save_publication_candidate(PublicationCandidate(
        work.work_id, "node", "keeper", "run", "Élodie", "deferred", 0, {"reason": "ambiguous_identity"}, 1,
    ))
    assert search_unresolved_document_mentions(world, "lodie") == [{
        "document_id": str(work.source_id), "title": "Corpus notes", "label": "Élodie",
    }]
    assert search_unresolved_document_mentions("another-world", "lodie") == []
    with unit_of_work() as conn:
        conn.execute("UPDATE workspace.world_native_binding SET binding_version = 2 WHERE world_id = %s", (world,))
    assert search_unresolved_document_mentions(world, "lodie") == []
    save_publication_candidate(PublicationCandidate(
        work.work_id, "node", "keeper", "run", "Élodie", "deferred", 0, {"reason": "ambiguous_identity"}, 2,
    ))
    assert search_unresolved_document_mentions(world, "lodie")
    _save(world, saved, "Current source has no such mention.\n")
    assert search_unresolved_document_mentions(world, "lodie") == []


@pytest.mark.parametrize("enrolled", [False, True])
def test_recap_settings_replace_old_lore_support_without_a_body_edit(application_state_dsn, enrolled):
    from application_state.unit_of_work import unit_of_work

    world, page = _page(enrolled=enrolled)
    saved, revision = _save(world, page, "The party crossed the winter bridge.\n")
    if enrolled:
        saved = _classify_lore(saved)
        _process(saved, revision)
    lore, = pending_document_work()
    previous_support, = pending_document_support_work()
    candidate = save_publication_candidate(PublicationCandidate(
        lore.work_id, "node", "bridge", "run", "Winter bridge", "deferred", 0, {}, 1,
    ))
    prepared = save_publication_candidate(replace(candidate, state="prepared"))
    published = save_publication_candidate(replace(prepared, state="published"))
    assert complete_document_support_work(previous_support, lambda *_: None)

    with unit_of_work() as conn:
        native_world, = conn.execute(
            "SELECT native_world_id FROM workspace.world_native_binding WHERE world_id = %s", (world,),
        ).fetchone()
    document = str(saved.page.work_object_id)
    recap = pages.update_page(
        document, world_id=world, expected_revision=saved.page.object_revision,
        recap_campaign_id="winter-campaign", recap_session=8,
    )
    current_support, = pending_document_support_work()
    assert current_support.generation > previous_support.generation
    assert current_support.revision_id == revision.work_revision_id
    assert read_publication_candidates(lore.work_id)["node", "bridge"] == published
    policy = current_document_support_policy(native_world, [saved.page.work_object_id])[
        saved.page.work_object_id, revision.content_sha256
    ]
    assert policy.recap_source_revision_floor == recap.page.object_revision
    if enrolled:
        assert pending_document_work() == []
        assert not complete_document_work(lore, lambda *_: pytest.fail("old work applied"))
    renamed = pages.update_page(
        document, world_id=world, expected_revision=recap.page.object_revision, title="Renamed recap",
    )
    assert renamed.page.object_revision > recap.page.object_revision
    assert current_document_support_policy(native_world, [saved.page.work_object_id])[
        saved.page.work_object_id, revision.content_sha256
    ] == policy
    assert pending_document_support_work() == [current_support]


def test_recap_campaign_and_session_changes_replace_pending_work(application_state_dsn):
    world, page = _page()
    document = str(page.page.work_object_id)
    configured = pages.update_page(
        document, world_id=world, expected_revision=page.page.object_revision,
        recap_campaign_id="winter-campaign", recap_session=8,
    )
    assert pending_document_work() == []
    saved, revision = _save(world, configured, "The party crossed the winter bridge.\n")
    first, = pending_document_work()
    assert first.revision_id == revision.work_revision_id
    assert first.campaign_id == "winter-campaign"
    assert first.reader_version == "buddy-document-recap-v1"
    assert complete_document_work(first, lambda *_: None)

    updated = pages.update_page(
        document, world_id=world, expected_revision=saved.page.object_revision,
        recap_campaign_id="winter-campaign", recap_session=9,
    )
    second, = pending_document_work()
    assert second.revision_id == first.revision_id
    assert second.context_sha256 != first.context_sha256
    assert not complete_document_work(first, lambda *_: pytest.fail("older session applied"))

    replay = pages.update_page(
        document, world_id=world, expected_revision=updated.page.object_revision,
        recap_campaign_id="winter-campaign", recap_session=9,
    )
    assert replay == updated
    assert pending_document_work() == [second]
    assert complete_document_work(second, lambda *_: None)

    restored = pages.update_page(
        document, world_id=world, expected_revision=updated.page.object_revision,
        recap_campaign_id="winter-campaign", recap_session=8,
    )
    returned, = pending_document_work()
    assert restored.page.current_revision_id == first.revision_id == returned.revision_id
    assert returned.work_id not in {first.work_id, second.work_id}
    assert returned.context_sha256 not in {first.context_sha256, second.context_sha256}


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
    assert not old.markdown_import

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



def test_authored_saves_use_reader_queue_and_leave_tag_only_pages_deterministic(application_state_dsn, monkeypatch, tmp_path):
    from apps.live_control_server.services import automatic_markdown_reader as reader
    from apps.live_control_server.services.tagged_document_context import read_tagged_document_context

    world, page = _page()
    saved, _ = _save(world, page, "Related context: [Tideglass](#dmb-ref:graph-node:tower)\n")
    tags_only, = pending_document_work(automatic_reader_only=True)
    assert tags_only.authored_markdown and not tags_only.markdown_import
    monkeypatch.setattr(reader, "_recover", lambda *_: pytest.fail("Tag-only page dispatched extraction"))
    assert reader.read_markdown_import(tmp_path, tags_only)
    assert read_tagged_document_context(world, "tower") == [{"document_id": str(tags_only.source_id), "title": "Corpus notes"}]

    saved, revision = _save(world, saved, "[Tideglass](#dmb-ref:graph-node:tower) fell.\n")
    prose, = pending_document_work(automatic_reader_only=True)
    assert prose.revision_id == revision.work_revision_id
    assert prose.authored_markdown and not prose.markdown_import
    marker = object()
    def reserve(_root, body, *, automatic):
        assert automatic and body.document_id == prose.source_id and body.expected_content_sha256 == prose.content_sha256
        raise RuntimeError(marker)
    monkeypatch.setattr(reader, "_recover", lambda *_: None)
    monkeypatch.setattr(reader, "reserve_build_worldbuilding", reserve)
    with pytest.raises(RuntimeError) as caught:
        reader.read_markdown_import(tmp_path, prose)
    assert caught.value.args == (marker,)
    _, replay = _save(world, saved, "[Tideglass](#dmb-ref:graph-node:tower) fell.\n")
    assert replay == revision and pending_document_work(automatic_reader_only=True) == [prose]

def test_markdown_import_is_marked_on_exact_revision_and_replay(application_state_dsn, tmp_path):
    from apps.live_control_server.services import tiptap_markdown_write as writer

    world, page = _page()
    document = str(page.page.work_object_id)
    basis = {
        "document_id": document,
        "markdown": "Imported lore.\n",
        "expected_revision": page.page.object_revision,
        "write_mode": "source_import",
    }
    with pytest.raises(writer.TiptapMarkdownWriteError, match="Markdown text"):
        writer.prepare_tiptap_markdown_write(
            root=tmp_path,
            request=writer.TiptapMarkdownWritePrepareRequest(**{**basis, "markdown": "%PDF-1.7"}),
        )
    assert pending_document_work() == []
    prepared = writer.prepare_tiptap_markdown_write(
        root=tmp_path, request=writer.TiptapMarkdownWritePrepareRequest(**basis),
    )
    assert pending_document_work() == []
    request = writer.TiptapMarkdownWriteCommitRequest(
        **basis, writer_confirm_token=prepared.writer_confirm_token,
    )
    receipt = writer.commit_tiptap_markdown_write(root=tmp_path, request=request)
    saved = pages.snapshot_page(document, world_id=world)
    original, = pending_document_work()
    assert original.markdown_import
    assert document_work.current_markdown_reader_work(world, original.source_id) == original
    assert document_work.current_markdown_reader_work("world:other", original.source_id) is None
    assert original.revision_id == saved.committed_revision.work_revision_id
    assert pending_document_work(markdown_import_only=True) == [original]
    with document_work.claim_markdown_import_work(original) as claimed:
        assert claimed
        with document_work.claim_markdown_import_work(original) as duplicate:
            assert not duplicate
    with document_work.claim_markdown_import_work(original) as recovered:
        assert recovered
    assert writer.commit_tiptap_markdown_write(root=tmp_path, request=request) == receipt
    assert pending_document_work() == [original]
    _, edited = _save(world, saved, "Corrected lore.\n")
    replacement, = pending_document_work()
    assert replacement.revision_id == edited.work_revision_id
    assert not replacement.markdown_import
    edited_work = document_work.current_markdown_reader_work(world, original.source_id)
    assert edited_work.authored_markdown and not edited_work.markdown_import
    assert pending_document_work(markdown_import_only=True) == []
    assert not complete_document_work(original, lambda *_: pytest.fail("stale import applied"))

    competing = pages.create_page(world_id=world, title="Competing authorship")
    basis["document_id"] = str(competing.page.work_object_id)
    prepared = writer.prepare_tiptap_markdown_write(
        root=tmp_path, request=writer.TiptapMarkdownWritePrepareRequest(**basis),
    )
    _save(world, competing, basis["markdown"])
    with pytest.raises(writer.TiptapMarkdownWriteConflictError, match="authoring write"):
        writer.commit_tiptap_markdown_write(
            root=tmp_path,
            request=writer.TiptapMarkdownWriteCommitRequest(
                **basis, writer_confirm_token=prepared.writer_confirm_token,
            ),
        )
    assert all(not row.markdown_import for row in pending_document_work())


def test_locked_document_completion_defers_without_consuming_work(application_state_dsn):
    world, page = _page()
    _save(world, page, "Current lore.")
    work, = pending_document_work()
    with psycopg.connect(application_state_dsn) as locker:
        locker.execute(
            "SELECT 1 FROM content.work_object WHERE work_object_id = %s FOR UPDATE",
            (work.source_id,),
        )
        with pytest.raises(psycopg.errors.LockNotAvailable):
            complete_document_work(work, lambda *_: pytest.fail("locked revision applied"))
    assert pending_document_work() == [work]
    assert complete_document_work(work, lambda *_: None)


@pytest.mark.parametrize("enrolled", [False, True])
def test_support_work_tracks_saved_access_and_deletion_with_a_retry_fence(application_state_dsn, enrolled):
    world, page = _page(enrolled=enrolled)
    document_id = str(page.page.work_object_id)
    with psycopg.connect(application_state_dsn) as conn:
        native_world, = conn.execute(
            "SELECT native_world_id FROM workspace.world_native_binding WHERE world_id = %s",
            (world,),
        ).fetchone()

    def current_visibility():
        return current_document_support_visibility(native_world, [page.page.work_object_id])

    assert pending_document_support_work() == []
    assert current_visibility() == {}

    saved, revision = _save(world, page, "The lantern is in the north tower.\n")
    initial, = pending_document_support_work()
    assert (initial.world_id, initial.source_id, initial.revision_id, initial.status, initial.visibility) == (
        world, page.page.work_object_id, revision.work_revision_id, "active", "internal",
    )
    saved, replay = _save(world, saved, revision.markdown)
    assert replay == revision
    assert pending_document_support_work() == [initial]
    initial_support = (page.page.work_object_id, revision.content_sha256)
    assert current_visibility() == {initial_support: "internal"}
    assert current_document_support_visibility("world:other", [page.page.work_object_id]) == {}
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute(
            """UPDATE workspace.world_native_binding
               SET status = 'active', validated_at = 'test', validated_head_revision_id = 'rev:test',
                   initialization_revision_id = 'rev:test'
               WHERE world_id = %s""",
            (world,),
        )
    assert current_visibility() == {initial_support: "internal"}

    def update(state, **patch):
        return pages.update_page(
            document_id, world_id=world, expected_revision=state.page.object_revision, **patch,
        )

    saved = update(saved, metadata=saved.metadata.model_copy(update={"visibility_state": "player_safe"}))
    visible, = pending_document_support_work()
    assert (visible.revision_id, visible.visibility) == (initial.revision_id, "player_safe")
    assert visible.generation > initial.generation
    assert current_visibility() == {initial_support: "player_safe"}
    saved = update(saved, metadata=saved.metadata.model_copy(update={"visibility_state": "internal"}))
    restricted, = pending_document_support_work()
    assert restricted.generation > visible.generation
    assert restricted.visibility == "internal"
    assert current_visibility() == {initial_support: "internal"}
    assert not complete_document_support_work(visible, lambda *_: pytest.fail("old visibility applied"))
    assert not complete_document_support_work(initial, lambda *_: pytest.fail("initial generation replayed"))

    with pytest.raises(RuntimeError, match="interrupted"):
        def interrupt(conn, work):
            raise RuntimeError("interrupted")
        complete_document_support_work(restricted, interrupt)
    assert pending_document_support_work() == [restricted]
    assert complete_document_support_work(restricted, lambda *_: None)
    assert not complete_document_support_work(restricted, lambda *_: pytest.fail("duplicate completion"))

    saved, newer = _save(world, saved, "The lantern has moved to the west tower.\n")
    changed, = pending_document_support_work()
    assert changed.revision_id == newer.work_revision_id
    newer_support = (page.page.work_object_id, newer.content_sha256)
    assert current_visibility() == {newer_support: "internal"}
    archived = update(saved, status="discarded")
    discarded, = pending_document_support_work()
    assert discarded.status == "discarded"
    assert current_visibility() == {}
    assert not complete_document_support_work(changed, lambda *_: pytest.fail("archived source reapplied"))

    restored = update(archived, status="active")
    revived, = pending_document_support_work()
    assert revived.generation > discarded.generation
    assert revived.status == "active"
    if enrolled:
        assert pending_document_work() == []
    assert current_visibility() == {newer_support: "internal"}
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute(
            """WITH owned AS (SELECT %s::uuid AS id),
                remove_working_copy AS (
                    DELETE FROM content.working_copy WHERE work_object_id = (SELECT id FROM owned)
                ),
                remove_metadata AS (
                    DELETE FROM content.page_metadata WHERE work_object_id = (SELECT id FROM owned)
                ),
                remove_presentation AS (
                    DELETE FROM content.page_presentation WHERE work_revision_id IN (
                        SELECT work_revision_id FROM content.work_revision WHERE work_object_id = (SELECT id FROM owned)
                    )
                ),
                remove_revisions AS (
                    DELETE FROM content.work_revision WHERE work_object_id = (SELECT id FROM owned)
                )
                DELETE FROM content.work_object WHERE work_object_id = (SELECT id FROM owned)""",
            (restored.page.work_object_id,),
        )
    removed, = pending_document_support_work()
    assert current_visibility() == {}
    assert (removed.status, removed.revision_id, removed.visibility) == ("deleted", None, None)
    assert not complete_document_support_work(revived, lambda *_: pytest.fail("deleted support reapplied"))
    assert complete_document_support_work(removed, lambda *_: None)
    assert pending_document_support_work() == []


def test_support_worker_retries_after_remote_commit_without_reapplying(application_state_dsn, monkeypatch):
    from types import SimpleNamespace

    from apps.live_control_server.services import document_support_reconciliation as service

    world, page = _page()
    saved, _ = _save(world, page, "First revision.\n")
    older, = pending_document_support_work()
    _save(world, saved, "Current revision.\n")
    current, = pending_document_support_work()
    retired = set()
    admission = SimpleNamespace(source_artifact_id="artifact:retired", source_revision_id="revision:retired")
    with psycopg.connect(application_state_dsn) as conn:
        native_world, = conn.execute(
            "SELECT native_world_id FROM workspace.world_native_binding WHERE world_id = %s",
            (world,),
        ).fetchone()

    def withdraw(**identity):
        assert identity == dict(
            space_id=native_world, source_artifact_id="artifact:retired", source_revision_id="revision:retired",
        )
        assert not retired
        retired.add(identity["source_revision_id"])
        raise RuntimeError("reply lost after withdrawal")

    def plan(repository, *, native_world_id, work, saved_content_sha256, recap_source_revision_floor):
        assert native_world_id == native_world
        assert work == current
        if not retired:
            yield service.DocumentSupportChange(admission, "edited")

    monkeypatch.setattr(service, "_repository", lambda: SimpleNamespace(withdraw_native_source=withdraw))
    monkeypatch.setattr(service, "plan_document_support_changes", plan)
    assert not service.reconcile_retired_document_support(older)
    with pytest.raises(RuntimeError, match="reply lost"):
        service.reconcile_retired_document_support(current)
    assert pending_document_support_work() == [current]
    assert service.reconcile_retired_document_support(current)
    assert not service.reconcile_retired_document_support(current)
    assert retired == {"revision:retired"}
    assert pending_document_support_work() == []


def test_support_work_lock_timeout_leaves_generation_pending(application_state_dsn):
    world, page = _page()
    _save(world, page, "A source with a busy World lock.\n")
    work, = pending_document_support_work()
    with psycopg.connect(application_state_dsn) as holder:
        holder.execute("SELECT 1 FROM workspace.managed_world WHERE world_id = %s FOR UPDATE", (world,))
        with pytest.raises(psycopg.errors.LockNotAvailable):
            complete_document_support_work(work, lambda *_: pytest.fail("locked work reached publication"))
    assert pending_document_support_work() == [work]
    assert complete_document_support_work(work, lambda *_: None)


def test_support_work_insert_and_update_under_runtime_role(application_state_dsn, application_state_database):
    with psycopg.connect(application_state_dsn) as conn:
        if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname = 'dmb_app_runtime'").fetchone():
            pytest.skip("fixture does not provision the production App State role")

    # The standard test snapshot is restored without grants between tests.
    with empty_app_state(application_state_database) as dsn:
        upgrade_to_head(dsn=dsn)
        _exercise_support_work_as_runtime(dsn)


def _exercise_support_work_as_runtime(dsn):
    world, page = _page()
    _, revision = _save(world, page, "Notes with governed access.\n")
    document_id = page.page.work_object_id
    with psycopg.connect(dsn) as conn:
        # Establish only the existing permissions needed to reach the trigger.
        # All grants on document_support_work come from the migration.
        conn.execute("GRANT USAGE ON SCHEMA content, ingest, workspace TO dmb_app_runtime")
        conn.execute("GRANT SELECT ON content.work_object, content.page_metadata TO dmb_app_runtime")
        conn.execute("GRANT UPDATE (visibility_state) ON content.page_metadata TO dmb_app_runtime")
        conn.execute("DELETE FROM ingest.document_support_work WHERE source_id = %s", (document_id,))
        conn.execute("SET LOCAL ROLE dmb_app_runtime")
        inputs = []
        for visibility in ("player_safe", "internal"):
            conn.execute(
                "UPDATE content.page_metadata SET visibility_state = %s WHERE work_object_id = %s",
                (visibility, document_id),
            )
            inputs.append(conn.execute(
                """SELECT generation, revision_id, visibility FROM ingest.document_support_work
                   WHERE source_id = %s""",
                (document_id,),
            ).fetchone())
        conn.rollback()

    first, second = inputs
    assert first[0] < second[0]
    assert first[1:] == (revision.work_revision_id, "player_safe")
    assert second[1:] == (revision.work_revision_id, "internal")


def test_document_work_reconciles_missing_save_after_restart_and_retries_failed_completion(application_state_dsn):
    world, page = _page()
    _save(world, page, "First save.\n")
    job, = pending_document_work()
    child = (
        "from application_state.ingest.document_work import pending_document_work,reconcile_document_work;"
        "print(len(pending_document_work())); print(reconcile_document_work());"
        "print(reconcile_document_work())"
    )
    args = [sys.executable, "-c", child]
    result = subprocess.run(args, check=True, capture_output=True, text=True)
    assert result.stdout.splitlines() == ["1", "0", "0"]
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("DELETE FROM ingest.document_revision_work WHERE work_id = %s", (job.work_id,))
    result = subprocess.run(args, check=True, capture_output=True, text=True)
    assert result.stdout.splitlines() == ["0", "1", "0"]
    recovered, = pending_document_work()
    assert (recovered.revision_id, recovered.context_sha256) == (job.revision_id, job.context_sha256)

    def fail(conn, work):
        raise RuntimeError("interrupted consumer")

    with pytest.raises(RuntimeError, match="interrupted consumer"):
        complete_document_work(recovered, fail)
    assert pending_document_work() == [recovered]
    assert complete_document_work(recovered, lambda *_: None)
    assert pending_document_work() == []


def test_stale_completion_waiting_for_a_newer_save_never_applies(application_state_dsn, monkeypatch):
    world, page = _page()
    saved, _ = _save(world, page, "First save.\n")
    work, = pending_document_work()
    worker_dsn = make_conninfo(application_state_dsn, application_name="c1-stale-completion")
    monkeypatch.setattr(document_work, "load_runtime_dsn", lambda: worker_dsn)
    with ThreadPoolExecutor(max_workers=1) as workers:
        with psycopg.connect(application_state_dsn) as author, psycopg.connect(
            application_state_dsn, autocommit=True,
        ) as monitor:
            service._commit_in_connection(
                author, str(saved.page.work_object_id), "Second save.\n",
                kind="worldbuilding_source", expected_revision=saved.page.object_revision,
            )
            result = workers.submit(
                complete_document_work, work, lambda *_: pytest.fail("stale result applied"),
            )
            deadline = time.monotonic() + 5
            while not monitor.execute(
                "SELECT EXISTS (SELECT FROM pg_stat_activity WHERE application_name=%s AND wait_event_type='Lock')",
                ("c1-stale-completion",),
            ).fetchone()[0]:
                assert not result.done()
                assert time.monotonic() < deadline, "completion never reached the document lock"
                time.sleep(0.01)
        assert result.result(timeout=5) is False


def test_startup_reconciliation_retries_transient_database_failure(monkeypatch):
    attempts = []

    def reconcile():
        attempts.append(None)
        if len(attempts) == 1:
            raise psycopg.OperationalError("database temporarily unavailable")
        return 1

    monkeypatch.setattr(document_work, "reconcile_document_work", reconcile)

    async def run():
        await asyncio.wait_for(
            document_work.reconcile_document_work_on_startup(asyncio.Event(), retry_seconds=0.001),
            timeout=1,
        )

    asyncio.run(run())
    assert len(attempts) == 2


def _classify_lore(saved):
    return pages.update_page(
        str(saved.page.work_object_id), world_id=saved.page.world_id,
        expected_revision=saved.page.object_revision,
        metadata=saved.metadata.model_copy(update={"document_class": "lore"}),
    )


def _process(saved, revision, **overrides):
    from apps.live_control_server.services.document_readiness import request_processing

    return request_processing(**{
        "world_id": saved.page.world_id, "document_id": str(saved.page.work_object_id),
        "expected_revision": saved.page.object_revision, "expected_content_sha256": revision.content_sha256,
        "kind": "worldbuilding", **overrides,
    })


def test_enrolled_reader_requires_operation_in_saved_snapshot(application_state_dsn, monkeypatch, tmp_path):
    from application_state.ingest import processing_operation
    from apps.live_control_server.services import automatic_markdown_reader as reader

    world, page = _page(enrolled=True)
    saved, revision = _save(world, page, "A lantern hangs here.\n")
    work = _process(_classify_lore(saved), revision)
    seen = []

    def missing(work_id, conn):
        assert conn.execute("SHOW transaction_isolation").fetchone() == ("repeatable read",)
        assert conn.execute("SHOW transaction_read_only").fetchone() == ("on",)
        seen.append(work_id)
        return None

    monkeypatch.setattr(processing_operation, "get_operation", missing)
    monkeypatch.setattr(reader, "_recover", lambda *_: pytest.fail("Enrolled work ran automatically"))
    assert not reader.read_markdown_import(tmp_path, work)
    assert seen == [work.work_id]
    assert pending_document_work(automatic_reader_only=True) == [work]


def test_enrolled_saves_and_restarts_require_fresh_intent(application_state_dsn):
    from application_state.errors import ApplicationStateConflictError

    world, saved = _page(enrolled=True)
    source_id = saved.page.work_object_id
    for n in range(20):
        saved, revision = _save(world, saved, f"Lantern account {n}.\n")
        saved = pages.update_page(
            str(source_id), world_id=world, expected_revision=saved.page.object_revision,
            title=f"Revision {n}",
        )
        assert pending_document_work() == []
    assert document_work.reconcile_document_work() == 0
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT count(*) FROM ingest.document_revision_work").fetchone() == (0,)
    with pytest.raises(ApplicationStateConflictError):
        _process(saved, revision, expected_content_sha256="0" * 64)
    with pytest.raises(ApplicationStateConflictError):
        _process(saved, revision, expected_revision=saved.page.object_revision - 1)
    assert pending_document_work() == []
    saved = _classify_lore(saved)
    assert pending_document_work() == []
    with ThreadPoolExecutor(max_workers=2) as pool:
        first, retry = pool.map(lambda _: _process(saved, revision), range(2))
    assert first == retry and first.authored_markdown and not first.is_recap
    assert pending_document_work(automatic_reader_only=True) == [first]
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("DELETE FROM ingest.document_revision_work WHERE work_id = %s", (first.work_id,))
    assert document_work.reconcile_document_work() == 1
    recovered, = pending_document_work(automatic_reader_only=True)
    assert recovered == _process(saved, revision)
    renamed = pages.update_page(
        str(source_id), world_id=world, expected_revision=saved.page.object_revision, title="Final",
    )
    assert document_work.current_markdown_reader_input(world, source_id, pending=recovered) is None
    current = _process(renamed, revision)
    assert current.work_id != recovered.work_id
    assert not complete_document_work(recovered, lambda *_: pytest.fail("stale context applied"))
    assert complete_document_work(current, lambda *_: None)
    assert _process(renamed, revision) == replace(current, completed=True)
    _save(world, renamed, "Another draft.\n")
    assert document_work.reconcile_document_work() == 0
    assert pending_document_work() == []


def test_enrolled_recap_only_runs_for_current_verified_membership(application_state_dsn, monkeypatch):
    from types import SimpleNamespace
    from application_state.errors import ApplicationStateConflictError
    from apps.live_control_server.services import recap_ingest_context as context

    world, page = _page(enrolled=True)
    saved, revision = _save(world, page, "The tower fell.\n")
    doc = str(saved.page.work_object_id)
    recap = pages.update_page(
        doc, world_id=world, expected_revision=saved.page.object_revision,
        recap_campaign_id="winter", recap_session=8,
    )
    assert document_work.reconcile_document_work() == 0
    assert pending_document_work() == []
    with pytest.raises(ApplicationStateConflictError):
        _process(recap, revision)
    with psycopg.connect(application_state_dsn) as conn:
        native, version = conn.execute(
            """UPDATE workspace.world_native_binding SET status='active', validated_at='test',
               validated_head_revision_id='rev', initialization_revision_id='rev'
               WHERE world_id=%s RETURNING native_world_id, binding_version""", (world,),
        ).fetchone()

    def verify(*, managed_world_id, campaign_id):
        assert managed_world_id == world
        if campaign_id != "winter":
            raise context.RecapIngestContextError("Not a member", code="absent")
        return SimpleNamespace(native_world_id=native, binding_version=version)

    monkeypatch.setattr(context, "resolve_verified_recap_campaign", verify)
    target = dict(kind="recap", campaign_id="winter", session=8)
    with pytest.raises(context.RecapIngestContextError):
        _process(recap, revision, **(target | {"campaign_id": "unknown"}))
    with pytest.raises(ApplicationStateConflictError):
        _process(recap, revision, **(target | {"session": 9}))
    assert pending_document_work() == []
    work = _process(recap, revision, **target)
    assert work.is_recap and work == _process(recap, revision, **target)
    assert pending_document_work(automatic_reader_only=True) == [work]
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("UPDATE workspace.world_native_binding SET binding_version=binding_version+1 WHERE world_id=%s", (world,))
    assert pending_document_work() == []
    with pytest.raises(ApplicationStateConflictError, match="World changed"):
        _process(recap, revision, **target)
    version += 1
    current = _process(recap, revision, **target)
    assert current.work_id != work.work_id
    pages.update_page(
        doc, world_id=world, expected_revision=recap.page.object_revision,
        recap_campaign_id="summer", recap_session=9,
    )
    assert not complete_document_work(current, lambda *_: pytest.fail("old campaign applied"))
    assert pending_document_work() == []


def test_enrolled_pages_reject_manual_extraction(application_state_dsn, tmp_path, monkeypatch):
    from uuid import uuid4
    from fastapi import HTTPException
    from apps.live_control_server.routes import build_extraction
    from apps.live_control_server.services import build_recap_launch, build_worldbuilding_launch
    from apps.live_control_server.services.source_artifact_registry import SourceArtifactRegistryError

    world, page = _page(enrolled=True)
    saved, revision = _save(world, page, "A tower stands.\n")
    body = dict(
        document_id=str(saved.page.work_object_id), expected_revision=saved.page.object_revision,
        expected_content_sha256=revision.content_sha256,
    )
    with pytest.raises(HTTPException, match="saved document") as denied:
        build_extraction.post_extraction_run(body)
    assert denied.value.status_code == 409
    launch = dict(body, managed_world_id=world, request_id=uuid4())
    with pytest.raises(build_worldbuilding_launch.GraphRunRegistryError, match="saved document"):
        build_worldbuilding_launch.launch_build_worldbuilding(
            tmp_path, build_worldbuilding_launch.BuildWorldbuildingLaunchRequest(
                **launch, profile_id="worldbuilding_gazetteer_v1", profile_version="1.10",
            ),
        )
    from graph_memory.ingestion.native_recap_source import SourceScope
    scope = SourceScope(managed_world_id=world, native_world_id="native", binding_version=1, campaign_id="winter")
    monkeypatch.setattr(build_recap_launch, "resolve_recap_source_scope", lambda **_: scope)
    assert not document_work.requires_processing_intent("other", saved.page.work_object_id)
    with pytest.raises(SourceArtifactRegistryError, match="saved document"):
        build_recap_launch.launch_build_recap(
            tmp_path, build_recap_launch.BuildRecapLaunchRequest(**launch, campaign_id="winter", session=1),
        )
    assert pending_document_work() == []


def test_readiness_upgrade_preserves_legacy_work_and_does_not_replay_drafts(
    application_state_dsn, application_state_database, monkeypatch,
):
    from uuid import uuid4
    from alembic import command
    from application_state import cli
    from application_state.config import APPLICATION_STATE_DSN_ENV
    from application_state.content import repository as repo
    from application_state.content.types import AuthoredPageObject

    with empty_app_state(application_state_database) as dsn:
        monkeypatch.setenv(APPLICATION_STATE_DSN_ENV, dsn)
        previous = "20261216_0250"
        command.upgrade(cli.alembic_config(), previous)
        with monkeypatch.context() as old:
            old.setattr(cli, "_alembic_head", lambda: previous)
            world = create_world(name="Legacy", owner_subject="subject:writer").record.world_id
            ident = uuid4()
            now = repo.now_utc()
            with psycopg.connect(dsn) as conn:
                repo.insert_work_object(conn, AuthoredPageObject(
                    work_object_id=ident, world_id=world, campaign_id=None, title="Notes",
                    object_revision=1, created_at=now, updated_at=now,
                ))
                conn.execute(
                    """INSERT INTO content.page_metadata (work_object_id, authority_state, visibility_state)
                       VALUES (%s, 'draft', 'internal')""", (ident,),
                )
            _save(world, pages.get_page(str(ident), world_id=world), "Legacy notes.\n")
            original, = pending_document_work()
        upgrade_to_head(dsn=dsn)
        assert pending_document_work() == [original]
        assert not document_work.requires_processing_intent(world, ident)
        draft = pages.create_page(world_id=world, title="Draft", require_processing_intent=True)
        _save(world, draft, "Unclassified prose.\n")
        legacy = pages.create_page(world_id=world, title="After disabling enrolment")
        _save(world, legacy, "Automatic processing.\n")
        assert document_work.reconcile_document_work() == 0
        assert [w.source_id for w in pending_document_work()] == [ident, legacy.page.work_object_id]


@pytest.mark.parametrize("enrolled", [False, True])
def test_search_checkpoint_follows_committed_page_independently(application_state_dsn, enrolled):
    from application_state.ingest.document_search_work import (
        complete_document_search_work as complete,
        pending_document_search_work as pending,
    )

    world, page = _page(enrolled=enrolled)
    assert pending() == []
    saved, rev = _save(world, page, "The river flows north.")
    first, = pending(world_id=world)
    assert first.content_sha256 == rev.content_sha256
    retirement, = pending_document_support_work()
    assert complete_document_support_work(retirement, lambda *_: None)
    assert pending() == [first]
    assert complete(first) and not complete(first)
    saved, _ = _save(world, saved, rev.markdown)
    assert pending() == []

    def update(state, **patch):
        return pages.update_page(
            str(first.source_id), world_id=world, expected_revision=state.page.object_revision, **patch,
        )

    renamed = update(saved, title="North river")
    second, = pending()
    assert second.revision_id == first.revision_id
    assert not complete(first)
    edited, _ = _save(world, renamed, "The river flows south.")
    third, = pending()
    assert not complete(second)
    visible = update(edited, metadata=edited.metadata.model_copy(update={"visibility_state": "player_safe"}))
    fourth, = pending()
    assert fourth.visibility == "player_safe" and not complete(third)
    archived = update(visible, status="discarded")
    assert pending() == [] and not complete(fourth)
    update(archived, status="active")
    restored, = pending()
    other = create_world(name="Other corpus", owner_subject="subject:document-owner").record.world_id
    assert other != world
    blank = pages.create_page(world_id=other, title="Other notes")
    _save(other, blank, "Elsewhere")
    assert pending(limit=1) == pending(world_id=world) == [restored]
    assert pending(after_generation=restored.generation) == pending(world_id=other)
    assert not complete(fourth) and complete(restored)
    assert pending(world_id=world) == []
    assert len(pending_document_support_work()) == 2


def test_search_checkpoint_cannot_follow_rebinding_or_purge(application_state_dsn):
    from application_state.ingest.document_search_work import (
        complete_document_search_work as complete,
        pending_document_search_work as pending,
    )
    from tests.application_state.test_purge_journal import _insert

    world, page = _page()
    _save(world, page, "A river runs through it.")
    original, = pending()
    assert complete(original)
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute(
            """UPDATE workspace.world_native_binding
               SET status = 'active', validated_at = 'test', validated_head_revision_id = 'rev:test',
                   initialization_revision_id = 'rev:test', binding_version = binding_version + 1
               WHERE world_id = %s""",
            (world,),
        )
    rebound, = pending()
    assert rebound.binding_version > original.binding_version
    assert not complete(original)
    with psycopg.connect(application_state_dsn) as conn:
        _insert(conn, world, rebound.native_world_id, target_kind="world")
    assert not pending()
    assert not complete(rebound)


@pytest.mark.parametrize("previous", ["20261228_0303", "20261228_0304"])
def test_search_upgrade_queues_saved_recaps_and_pages_without_graph(
    application_state_dsn, application_state_database, monkeypatch, previous,
):
    from alembic import command
    from application_state import cli
    from application_state.config import APPLICATION_STATE_DSN_ENV
    from application_state.ingest.document_search_work import (
        complete_document_search_work, pending_document_search_work,
    )

    with empty_app_state(application_state_database) as dsn:
        monkeypatch.setenv(APPLICATION_STATE_DSN_ENV, dsn)
        command.upgrade(cli.alembic_config(), previous)
        with monkeypatch.context() as old:
            old.setattr(cli, "_alembic_head", lambda: previous)
            world, page = _page(enrolled=True)
            saved, revision = _save(world, page, "The party crossed the winter bridge.")
            recap = pages.update_page(
                str(saved.page.work_object_id), world_id=world, expected_revision=saved.page.object_revision,
                recap_campaign_id="winter-campaign", recap_session=8,
            )
            plain = pages.create_page(world_id=world, title="Clues", require_processing_intent=True)
            _, note = _save(world, plain, "Tracks under the bridge.")
            removed = pages.create_page(world_id=world, title="Retired")
            removed, _ = _save(world, removed, "An older account.")
            removed = pages.update_page(
                str(removed.page.work_object_id), world_id=world, expected_revision=removed.page.object_revision,
                recap_campaign_id="winter-campaign", recap_session=7,
            )
            pages.update_page(str(removed.page.work_object_id), world_id=world,
                              expected_revision=removed.page.object_revision, status="discarded")
            for item in pending_document_support_work():
                assert complete_document_support_work(item, lambda *_: None)
            assert not pending_document_support_work()
            prior = pending_document_work()
            if previous == "20261228_0304":
                original = pending_document_search_work(world_id=world)
                assert len(original) == 2
                for task in original:
                    assert complete_document_search_work(task)
                assert not pending_document_search_work()

        upgrade_to_head(dsn=dsn)
        tasks = {item.source_id: item for item in pending_document_search_work(world_id=world)}
        if previous == "20261228_0304":
            assert list(tasks.values()) == [task for task in original if task.recap_session == 8]
        else:
            assert set(tasks) == {recap.page.work_object_id, plain.page.work_object_id}
            assert tasks[plain.page.work_object_id].content_sha256 == note.content_sha256
        actual = tasks[recap.page.work_object_id]
        assert (actual.recap_campaign_id, actual.recap_session) == ("winter-campaign", 8)
        assert actual.content_sha256 == revision.content_sha256
        assert complete_document_search_work(actual)
        upgrade_to_head(dsn=dsn)
        assert pending_document_search_work() == (
            [tasks[plain.page.work_object_id]] if previous == "20261228_0303" else []
        )
        assert pending_document_work() == prior
        assert not pending_document_support_work()


def test_recap_refresh_leaves_purge_claimed_checkpoint_intact(
    application_state_dsn, application_state_database, monkeypatch,
):
    from alembic import command
    from application_state import cli
    from application_state.config import APPLICATION_STATE_DSN_ENV
    from application_state.ingest.document_search_work import (
        complete_document_search_work, pending_document_search_work,
    )
    from tests.application_state.test_purge_journal import _insert

    def checkpoint(conn, work):
        return conn.execute(
            """SELECT indexed_generation, indexed_object_revision, indexed_native_world_id, indexed_binding_version
                 FROM ingest.document_support_work WHERE world_id = %s AND source_id = %s""",
            (work.world_id, work.source_id),
        ).fetchone()

    with empty_app_state(application_state_database) as dsn:
        monkeypatch.setenv(APPLICATION_STATE_DSN_ENV, dsn)
        command.upgrade(cli.alembic_config(), "20261228_0304")
        with monkeypatch.context() as old:
            old.setattr(cli, "_alembic_head", lambda: "20261228_0304")
            world, page = _page()
            saved, _ = _save(world, page, "The party crossed the river.")
            pages.update_page(
                str(saved.page.work_object_id), world_id=world, expected_revision=saved.page.object_revision,
                recap_campaign_id="river-campaign", recap_session=8,
            )
            with psycopg.connect(dsn) as conn:
                conn.execute(
                    """UPDATE workspace.world_native_binding
                       SET status = 'active', validated_at = 'test', validated_head_revision_id = 'rev:test',
                           initialization_revision_id = 'rev:test', binding_version = binding_version + 1
                       WHERE world_id = %s""", (world,),
                )
            work, = pending_document_search_work()
            assert complete_document_search_work(work)
            with psycopg.connect(dsn) as conn:
                _insert(conn, world, work.native_world_id, target_kind="world")
                before = checkpoint(conn, work)
                assert before == (work.generation, work.object_revision, work.native_world_id, work.binding_version)

        upgrade_to_head(dsn=dsn)
        with psycopg.connect(dsn) as conn:
            assert checkpoint(conn, work) == before
