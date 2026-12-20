"""Final-transaction saved work cleanup. Native receipt verification is upstream."""

from dataclasses import replace
from uuid import uuid4

import psycopg
import pytest

from application_state.content import pages
from application_state.errors import ApplicationStateConflictError
from application_state.world_catalog import service
from application_state.world_catalog.purge import locked_purge_binding
from application_state.world_catalog.purge_saved_work import remove_saved_work
from tests.application_state.test_authored_pages_postgres import PLAN_PRESENTATION_MARKDOWN, _presentation
from tests.application_state.test_play_runtime_world_runs_postgres import _create_world_plan, _create_world_runbook
from tests.application_state.test_purge_journal import _insert
from tests.application_state.test_world_catalog_postgres import _catalog


@pytest.fixture
def work(application_state_dsn):
    world = _catalog().records[-1].model_copy(update={"access_grants": [], "owner_subject": "owner"})
    service.save_world(world, expected_revision=0)
    page = pages.create_page(world_id="reviewed", title="Arrival")
    doc = str(page.page.work_object_id)
    markdown = PLAN_PRESENTATION_MARKDOWN + "\n"
    saved, rev = pages.commit_page(
        doc, markdown, world_id="reviewed", expected_revision=page.page.object_revision,
        expected_working_copy_revision=None, page_presentation=_presentation(markdown),
    )
    draft = pages.create_page(world_id="reviewed", title="Draft")
    pages.save_draft(str(draft.page.work_object_id), "not committed", world_id="reviewed",
                     expected_revision=draft.page.object_revision, expected_working_copy_revision=None)
    _create_world_plan("reviewed")
    _create_world_runbook("reviewed")
    other, _ = _create_world_plan("other")
    return application_state_dsn, saved.page.work_object_id, rev.work_revision_id, other.work_object_id


def _receipt(dsn, kind="world"):
    with psycopg.connect(dsn, autocommit=True) as conn:
        _insert(conn, "reviewed", "native:reviewed", target_kind=kind)
        conn.execute("UPDATE workspace.purge_operation SET acknowledgement_sha256=repeat('a',64)")
        return conn.execute("""UPDATE workspace.purge_operation SET receipt=jsonb_build_object(
            'request_sha256',request_sha256,'preview_sha256',preview_sha256,'purge_id',purge_id)
            RETURNING operation_id""").fetchone()[0]


def _guard():
    return locked_purge_binding(actor_subject="owner", world_id="reviewed")


def test_remove_saved_work_in_terminal_transaction(work):
    dsn, doc, _, other = work
    operation = _receipt(dsn)
    with _guard() as (conn, binding):
        conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
        remove_saved_work(conn, binding, operation)
        assert conn.execute("SELECT work_object_id FROM content.work_object").fetchall() == [(other,)]
        assert conn.execute("SELECT work_object_id FROM content.work_revision").fetchall() == [(other,)]
        assert conn.execute("SELECT work_object_id FROM content.working_copy").fetchall() == [(other,)]
        for table in ("page_layout_writer_profile", "page_metadata", "page_presentation"):
            assert not conn.execute(f"SELECT 1 FROM content.{table}").fetchone()
        assert conn.execute("SELECT FROM ingest.document_revision_work WHERE world_id='reviewed'").fetchone() is None
    with psycopg.connect(dsn) as conn:
        assert not conn.execute("SELECT 1 FROM ingest.document_support_work WHERE source_id=%s", (doc,)).fetchone()
    with _guard() as (conn, binding):
        with pytest.raises(ApplicationStateConflictError):
            remove_saved_work(conn, binding, operation)


def test_remove_saved_work_rolls_back_with_outer_failure(work):
    dsn, doc, revision, _ = work
    operation = _receipt(dsn)
    with pytest.raises(RuntimeError, match="later failure"):
        with _guard() as (conn, binding):
            conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
            remove_saved_work(conn, binding, operation)
            conn.execute("SET CONSTRAINTS workspace.finish_world_support IMMEDIATE")
            assert not conn.execute("SELECT 1 FROM ingest.document_support_work WHERE world_id='reviewed'").fetchone()
            raise RuntimeError("later failure")
    with psycopg.connect(dsn) as conn:
        assert conn.execute("SELECT cleaned_at FROM workspace.purge_operation").fetchone() == (None,)
        assert conn.execute("SELECT status, revision_id FROM ingest.document_support_work WHERE source_id=%s",
                            (doc,)).fetchone() == ("active", revision)
        assert conn.execute("SELECT current_revision_id FROM content.work_object WHERE work_object_id=%s",
                            (doc,)).fetchone() == (revision,)
        assert conn.execute("SELECT FROM content.page_presentation WHERE work_revision_id=%s", (revision,)).fetchone() is not None
        assert conn.execute("""SELECT markdown FROM content.working_copy JOIN content.work_object USING (work_object_id)
                               WHERE world_id='reviewed' AND title='Draft'""").fetchone() == ("not committed",)


def test_remove_saved_work_requires_exact_final_phase(work):
    operation = _receipt(work[0])
    with pytest.raises(psycopg.errors.CheckViolation, match="Saved World work remains"), _guard() as (conn, binding):
        with pytest.raises(ApplicationStateConflictError):
            remove_saved_work(conn, binding, operation)
        conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
        with pytest.raises(ApplicationStateConflictError):
            remove_saved_work(conn, binding, uuid4())
        with pytest.raises(ApplicationStateConflictError):
            remove_saved_work(conn, replace(binding, owner_subject="other"), operation)
    with _guard() as (conn, binding):
        with pytest.raises(ApplicationStateConflictError):
            remove_saved_work(conn, binding, operation)


def test_remove_saved_work_refuses_pdf_receipt(work):
    operation = _receipt(work[0], "pdf_revision")
    with _guard() as (conn, binding):
        conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
        with pytest.raises(ApplicationStateConflictError):
            remove_saved_work(conn, binding, operation)


def test_remove_saved_work_rechecks_cascades(work):
    dsn, doc, revision, _ = work
    operation = _receipt(dsn)
    with psycopg.connect(dsn) as conn:
        conn.execute("""INSERT INTO ingest.document_revision_work
                (world_id, source_id, revision_id, content_sha256, context_sha256, reader_version)
                VALUES ('other',%s,%s,repeat('a',64),repeat('b',64),'test')""", (doc, revision))
    with pytest.raises(ApplicationStateConflictError, match="crosses World boundaries"):
        with _guard() as (conn, binding):
            conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
            remove_saved_work(conn, binding, operation)
    with psycopg.connect(dsn) as conn:
        assert conn.execute("SELECT count(*) FROM ingest.document_revision_work WHERE world_id='other'").fetchone() == (1,)


@pytest.mark.parametrize("linked_world", ["reviewed", "other"])
def test_remove_saved_work_respects_connected_page_scope(work, linked_world):
    from psycopg.types.json import Jsonb

    dsn, doc, _, _ = work
    key = uuid4()
    payload = {"intent": {"world_id": linked_world, "operation_id": str(key)}, "page_id": str(doc), "phase": "complete"}
    with psycopg.connect(dsn) as conn:
        conn.execute("INSERT INTO content.connected_page_operation VALUES (%s,%s,%s,%s)",
                     (key, linked_world, doc, Jsonb(payload)))
    operation = _receipt(dsn)
    with _guard() as (conn, binding):
        with conn.transaction(force_rollback=True):
            conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
            if linked_world == "reviewed":
                remove_saved_work(conn, binding, operation)
                assert not conn.execute("SELECT 1 FROM content.connected_page_operation").fetchone()
            else:
                with pytest.raises(ApplicationStateConflictError, match="dependency remains"):
                    remove_saved_work(conn, binding, operation)
                assert conn.execute("SELECT operation_id FROM content.connected_page_operation").fetchone() == (key,)


@pytest.mark.parametrize("journal_world,page_world", [("reviewed", "other"), ("other", "reviewed")])
def test_cleanup_blocks_cross_world_operation_id_even_when_page_ids_differ(work, journal_world, page_world):
    from psycopg.types.json import Jsonb

    dsn = work[0]
    template = _catalog().records[0]
    service.save_world(template.model_copy(update={"world_id": "other", "source_root_relpath": "corpus/other-markdown",
                                                  "access_grants": []}), expected_revision=0)
    key, reserved = uuid4(), uuid4()
    pages.create_page(world_id=page_world, title="Connected", document_id=str(uuid4()),
                      metadata=pages.PageMetadata(connected_page_operation_id=key))
    payload = {"intent": {"world_id": journal_world, "operation_id": str(key)},
               "page_id": str(reserved), "phase": "reserved"}
    with psycopg.connect(dsn) as conn:
        conn.execute("INSERT INTO content.connected_page_operation VALUES (%s,%s,%s,%s)",
                     (key, journal_world, reserved, Jsonb(payload)))
    operation = _receipt(dsn)
    with pytest.raises(ApplicationStateConflictError, match="dependency remains"):
        with _guard() as (conn, binding):
            conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
            remove_saved_work(conn, binding, operation)
    with psycopg.connect(dsn) as conn:
        assert conn.execute("SELECT operation_id FROM content.connected_page_operation").fetchone() == (key,)
        assert conn.execute("SELECT cleaned_at FROM workspace.purge_operation").fetchone() == (None,)


def test_claim_excludes_dispatched_and_queued_support_work(work):
    from application_state.ingest.document_support_work import complete_document_support_work, pending_document_support_work

    dsn, doc, _, _ = work
    pending, = pending_document_support_work()
    assert pending.source_id == doc
    with psycopg.connect(dsn) as conn:
        conn.execute("""INSERT INTO ingest.document_support_work(world_id,source_id,status)
                        VALUES ('other',gen_random_uuid(),'deleted')""")
    operation = _receipt(dsn)
    assert not complete_document_support_work(pending, lambda *_: pytest.fail("late native callback"))
    other, = pending_document_support_work()
    assert other.world_id == "other"
    with _guard() as (conn, binding):
        conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
        remove_saved_work(conn, binding, operation)
    assert pending_document_support_work() == [other]
    with psycopg.connect(dsn, autocommit=True) as conn:
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            conn.execute("""INSERT INTO ingest.document_support_work(world_id,source_id,status)
                            VALUES ('reviewed',%s,'deleted')""", (doc,))
        assert conn.execute("SELECT world_id FROM ingest.document_support_work").fetchall() == [("other",)]


def test_partial_pdf_purge_keeps_page_support_available(work):
    from application_state.ingest.document_support_work import complete_document_support_work, pending_document_support_work

    _receipt(work[0], "pdf_revision")
    pending, = pending_document_support_work()
    calls = []
    assert complete_document_support_work(pending, lambda _, item: calls.append(item.source_id))
    assert calls == [work[1]]


def test_support_callback_excludes_claim_until_commit(work):
    from application_state.ingest.document_support_work import complete_document_support_work, pending_document_support_work

    pending, = pending_document_support_work()
    with psycopg.connect(work[0], autocommit=True) as claimant:
        claimant.execute("SET lock_timeout='1s'")

        def attempt_claim(*_):
            with pytest.raises(psycopg.errors.LockNotAvailable, match="concurrent writer"):
                _insert(claimant, "reviewed", "native:reviewed", target_kind="world")

        assert complete_document_support_work(pending, attempt_claim)
        _insert(claimant, "reviewed", "native:reviewed", target_kind="world")
        assert claimant.execute("SELECT count(*) FROM workspace.purge_operation").fetchone() == (1,)


@pytest.mark.parametrize("kind", ["world", "pdf_revision"])
def test_ingest_dispatch_and_callback_during_purge(work, kind):
    from application_state.ingest.document_work import (
        complete_document_work, pending_document_work, reconcile_document_work,
    )

    dsn, doc, _, _ = work
    pending, = pending_document_work()
    assert pending.source_id == doc
    _receipt(dsn, kind)
    from tests.application_state.test_document_ingest_work_postgres import _page, _save

    other, page = _page()
    _save(other, page, "Keep reading this Page.")
    assert reconcile_document_work() == 0
    callbacks = []
    assert complete_document_work(pending, lambda _, item: callbacks.append(item)) == (kind == "pdf_revision")
    assert callbacks == ([replace(pending, completed=True)] if kind == "pdf_revision" else [])
    if kind == "world":
        remaining, = pending_document_work()
        assert remaining.world_id == other
        with psycopg.connect(dsn) as conn, pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            conn.execute("UPDATE ingest.document_revision_work SET completed_at=now() WHERE work_id=%s",
                         (pending.work_id,))


def test_publication_journals_exclude_claim_and_retire_with_parent(work):
    from application_state.ingest.document_publication import (
        PublicationCandidate, save_publication_assessment, save_publication_candidate,
    )
    from application_state.ingest.document_work import pending_document_work
    from application_state.ingest.processing_operation import reserve

    dsn, *_ = work
    pending, = pending_document_work()
    key = pending.work_id
    saved = save_publication_candidate(PublicationCandidate(
        key, "node", "tower", "run", "Tideglass", "deferred", 0, {}, 1,
    ))
    save_publication_assessment(key, "a" * 64, {})
    with psycopg.connect(dsn) as conn:
        reserve(conn, pending, 1, 1, uuid4(), "owner", "binding", "profile")
    with psycopg.connect(dsn) as writer, psycopg.connect(dsn, autocommit=True) as claimant:
        writer.execute("UPDATE ingest.processing_operation SET updated_at=now() WHERE work_id=%s", (key,))
        claimant.execute("SET lock_timeout='1s'")
        with pytest.raises(psycopg.errors.LockNotAvailable, match="concurrent writer"):
            _insert(claimant, "reviewed", "native:reviewed", target_kind="world")
    operation = _receipt(dsn)
    with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
        save_publication_candidate(replace(saved, state="prepared"))
    with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
        save_publication_assessment(key, "b" * 64, {})
    tables = ("document_publication_assessment", "document_publication_candidate",
              "processing_operation", "processing_request")
    with psycopg.connect(dsn, autocommit=True) as conn:
        for table in tables:
            with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
                conn.execute(f"DELETE FROM ingest.{table} WHERE work_id=%s", (key,))
    with _guard() as (conn, binding):
        conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
        remove_saved_work(conn, binding, operation)
    with psycopg.connect(dsn) as conn:
        for table in tables:
            assert conn.execute(f"SELECT FROM ingest.{table} WHERE work_id=%s", (key,)).fetchone() is None


def test_statement_proposals_follow_world_cleanup_and_rollback(work):
    dsn, *_ = work
    with psycopg.connect(dsn) as conn:
        conn.execute("""
            INSERT INTO ingest.statement_proposal_operation(operation_id,owner,world_id,payload)
            SELECT id,'owner',world,jsonb_build_object('operation_id',id,'owner','owner',
                'intent',jsonb_build_object('managed_world_id',world))
            FROM (VALUES (gen_random_uuid(),'reviewed'), (gen_random_uuid(),'other')) AS p(id,world)
        """)
    operation = _receipt(dsn)
    with psycopg.connect(dsn) as conn, pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
        conn.execute("""UPDATE ingest.statement_proposal_operation
                        SET payload=payload || '{"state":"completed"}' WHERE world_id='reviewed'""")
    query = "SELECT world_id FROM ingest.statement_proposal_operation ORDER BY world_id"
    with _guard() as (conn, binding):
        with conn.transaction(force_rollback=True):
            conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
            remove_saved_work(conn, binding, operation)
            assert conn.execute(query).fetchall() == [("other",)]
        assert conn.execute(query).fetchall() == [("other",), ("reviewed",)]
        conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
        remove_saved_work(conn, binding, operation)
    with psycopg.connect(dsn) as conn:
        assert conn.execute(query).fetchall() == [("other",)]


def test_statement_proposal_alone_blocks_false_completion(application_state_dsn):
    world = _catalog().records[-1].model_copy(update={"access_grants": [], "owner_subject": "owner"})
    service.save_world(world, expected_revision=0)
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("""
            INSERT INTO ingest.statement_proposal_operation(operation_id,owner,world_id,payload)
            SELECT id,'owner','reviewed',jsonb_build_object('operation_id',id,'owner','owner',
                'intent',jsonb_build_object('managed_world_id','reviewed'))
            FROM (SELECT gen_random_uuid() AS id) p
        """)
    _receipt(application_state_dsn)
    with pytest.raises(psycopg.errors.CheckViolation, match="Saved World work remains"):
        with psycopg.connect(application_state_dsn) as conn:
            conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT cleaned_at FROM workspace.purge_operation").fetchone() == (None,)


def test_world_source_cleanup_and_late_writes(application_state_dsn):
    dsn = application_state_dsn
    world = _catalog().records[-1].model_copy(update={"access_grants": [], "owner_subject": "owner"})
    service.save_world(world, expected_revision=0)
    insert = """INSERT INTO ingest.run (run_id, schema_version, record_version, source_artifact_id,
        source_domain, status, revision, campaign_id, components, diagnostics, lineage)
        VALUES (%s,'1','1',%s,'worldbuilding','draft',1,'campaign','{}','[]','{}')"""
    terminal = "UPDATE workspace.purge_operation SET cleaned_at=now()"
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute("""
            INSERT INTO source.artifact (source_artifact_id, source_domain, campaign_id,
                world_id, input_descriptor, created_at, updated_at)
            VALUES ('a','worldbuilding','campaign','reviewed','{}',now(),now()),
                   ('b','worldbuilding','campaign','other','{}',now(),now());
            INSERT INTO source.revision SELECT gen_random_uuid(),source_artifact_id,
                repeat('a',64),'text/plain','utf8','same','{}',now() FROM source.artifact
        """)
        for key in ('a', 'b'):
            conn.execute(insert, (key, key))
        conn.execute("""
            INSERT INTO ingest.component_payload (run_id, kind, content_sha256, payload)
            SELECT run_id,'candidate_graph',repeat('a',64),'x' FROM ingest.run
        """)
        conn.execute("UPDATE ingest.run SET supersedes_run_id='a' WHERE run_id='b'")
        with pytest.raises(psycopg.errors.CheckViolation, match="Extraction history"):
            _receipt(dsn)
        conn.execute("UPDATE ingest.run SET supersedes_run_id=NULL WHERE run_id='b'")
        with conn.transaction():
            conn.execute("UPDATE ingest.component_payload SET payload='y' WHERE run_id='a'")
            with pytest.raises(psycopg.errors.LockNotAvailable):
                _receipt(dsn)
        _receipt(dsn)
        for change in (
            "UPDATE source.artifact SET world_id='other' WHERE source_artifact_id='a'",
            "UPDATE source.revision SET markdown='late' WHERE source_artifact_id='a'",
            "UPDATE ingest.run SET source_artifact_id='b' WHERE run_id='a'",
            "UPDATE ingest.run SET supersedes_run_id='a' WHERE run_id='b'",
            "DELETE FROM ingest.component_payload WHERE run_id='a'",
        ):
            with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
                conn.execute(change)
        with conn.transaction(force_rollback=True):
            conn.execute(terminal)
            assert conn.execute("SELECT count(*) FROM workspace.retired_source").fetchone() == (1,)
            with psycopg.connect(dsn, autocommit=True) as late:
                with pytest.raises(psycopg.errors.LockNotAvailable, match="Source is changing"):
                    late.execute(insert, ("late", "a"))
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState, match="pending removal"):
            conn.execute(insert, ("late", "a"))
        assert conn.execute("SELECT count(*) FROM workspace.retired_source").fetchone() == (0,)
        assert conn.execute("SELECT count(*) FROM ingest.component_payload").fetchone() == (2,)
        conn.execute(terminal)
        for table, key in [('source.artifact', 'source_artifact_id'), ('source.revision', 'source_artifact_id'),
                           ('ingest.run', 'run_id'), ('ingest.component_payload', 'run_id')]:
            assert conn.execute(f"SELECT {key} FROM {table}").fetchall() == [('b',)]
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState, match="Source has been removed"):
            conn.execute(insert, ('late', 'a'))
        conn.execute(insert, ('unrelated', 'standalone'))


def test_world_image_cleanup_requires_exact_ack_and_retains_other_owners(work):
    from psycopg.types.json import Jsonb
    from application_state import media
    from tests.integration.test_media_catalog_postgres import png, receipt

    dsn = work[0]
    owner = "hosted_world:reviewed"
    ready = media.stage_image(png(), owner, {}, read_visual_evidence=True, map_original=True)
    aid = ready["asset_id"]
    original = dict(receipt(ready), numeric_extra=1)
    media.complete_upload(aid, owner, media.claim_upload(aid, owner), original)
    media.stage_image(png(), owner, {})
    other = media.stage_image(png(), "owner", {})["asset_id"]
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute("""INSERT INTO media.graph_depiction
            (world_id,native_world_id,binding_version,entity_id,asset_id)
            VALUES ('reviewed','native:reviewed',7,'tower',%s)""", (other,))
        conn.execute("""INSERT INTO media.map_publication
            (world_id,native_world_id,binding_version,entity_id,asset_id,origin_id,
             content_sha256,region_id,state,parent_revision_id)
            VALUES ('reviewed','native:reviewed',7,'tower',%s,'origin',
                    repeat('a',64),repeat('b',64),'held','parent')""", (aid,))
        op = _receipt(dsn)
        terminal = "UPDATE workspace.purge_operation SET cleaned_at=now()"
        with pytest.raises(psycopg.errors.CheckViolation, match="image removal is incomplete"):
            # Direct media DELETE privileges cannot bypass the coordinator.
            with conn.transaction():
                conn.execute(terminal)
                conn.execute("DELETE FROM media.storage WHERE asset_id=%s", (aid,))
        ack = "SELECT workspace.ack_world_image(%s,%s,'reviewed',%s,%s)"
        for actor, asset, value in [
            ("foreign", aid, original), ("owner", other, original), ("owner", aid, dict(original, account_id="other")),
        ]:
            with pytest.raises(psycopg.errors.CheckViolation, match="exact image receipt"):
                conn.execute(ack, (op, actor, asset, Jsonb(value)))
        for value in (dict(original, numeric_extra=1.0), original):
            conn.execute(ack, (op, "owner", aid, Jsonb(value)))
        with pytest.raises(psycopg.errors.CheckViolation, match="terminal World"):
            conn.execute("SELECT workspace.remove_world_images(%s,'owner','reviewed')", (op,))
        with pytest.raises(RuntimeError, match="interrupt"):
            with _guard() as (tx, binding):
                tx.execute(terminal)
                remove_saved_work(tx, binding, op)
                assert tx.execute("SELECT asset_id FROM media.asset").fetchall() == [(other,)]
                raise RuntimeError("interrupt")
        assert conn.execute("SELECT asset_id FROM workspace.image_erasure_ack").fetchall() == [(aid,)]
        assert conn.execute("SELECT count(*) FROM media.storage").fetchone() == (3,)
        with _guard() as (tx, binding):
            tx.execute(terminal)
            remove_saved_work(tx, binding, op)
        for table in ("media.storage", "media.asset"):
            assert conn.execute(f"SELECT asset_id FROM {table}").fetchall() == [(other,)]
        for table in ("workspace.image_erasure_ack", "media.map_publication", "media.map_original",
                      "media.graph_depiction", "media.visual_reading"):
            assert conn.execute(f"SELECT count(*) FROM {table}").fetchone() == (0,)


@pytest.mark.parametrize("managed,native", [("reviewed", "native:old"), ("other", "native:reviewed")])
def test_world_explorer_claim_and_cleanup(application_state_dsn, managed, native):
    from datetime import UTC, datetime
    from application_state.native_graph_explorer import NativeGraphExplorerStore
    from application_state.native_graph_explorer.store import NativeGraphExplorerStoreUnavailable
    from application_state.world_catalog.purge_content import world_content_stamp
    from tests.test_native_graph_explorer_storage import _reserve

    dsn = application_state_dsn
    world = _catalog().records[-1].model_copy(update={"access_grants": [], "owner_subject": "owner"})
    service.save_world(world, expected_revision=0)
    store = NativeGraphExplorerStore("principal", managed)
    op = str(uuid4())
    try:
        with store.atomic():
            _reserve(store, op, native_world_id=native)
            store.mark_unknown(op, updated_at=datetime.now(UTC))
            with pytest.raises(psycopg.errors.LockNotAvailable):
                _receipt(dsn)
            store.checkpoint()
            with pytest.raises(psycopg.errors.CheckViolation, match="uncertain Explorer"):
                _receipt(dsn)
        with psycopg.connect(dsn) as conn:
            conn.execute("REVOKE EXECUTE ON FUNCTION workspace.private_conversation_stamp(text,text,text) FROM PUBLIC")
            conn.execute("REVOKE EXECUTE ON FUNCTION workspace.guest_graph_blocked(text,text,text) FROM PUBLIC")
        with pytest.raises(ApplicationStateConflictError, match="uncertain Explorer"):
            with _guard() as (conn, binding):
                world_content_stamp(conn, binding)
        with store.atomic():
            store.mark_rejected(op, code="declined", error="No changes", updated_at=datetime.now(UTC))
        _receipt(dsn)
        with pytest.raises(NativeGraphExplorerStoreUnavailable):
            with store.atomic():
                store.mark_unknown(op, updated_at=datetime.now(UTC))
        with pytest.raises(NativeGraphExplorerStoreUnavailable):
            with store.atomic():
                _reserve(store, str(uuid4()), native_world_id=native)
        with psycopg.connect(dsn, autocommit=True) as conn:
            terminal = "UPDATE workspace.purge_operation SET cleaned_at=now()"
            with conn.transaction(force_rollback=True):
                conn.execute(terminal)
            with store.atomic():
                assert store.get_operation(op)["status"] == "rejected"
            conn.execute(terminal)
        with store.atomic():
            assert (store.get_operation(op) is None) == (managed == "reviewed")
    finally:
        store.close()


def test_world_claim_protects_catalog_grants_and_native_aliases(application_state_dsn):
    from tests.application_state.test_hosted_world_creation_postgres import _enable

    dsn = application_state_dsn
    _enable(dsn)
    for record in (_catalog().records[-1], _catalog().records[2]):
        service.save_world(record.model_copy(update={"access_grants": [], "owner_subject": "owner"}), expected_revision=0)
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute("""INSERT INTO workspace.hosted_world_admission (world_id,creator_subject)
                        VALUES ('reviewed','owner')""")
        conn.execute("""INSERT INTO workspace.hosted_world_creation_receipt
            (world_id,creator_subject,request_key,request_sha256)
            VALUES ('reviewed','owner','request_key_0001',repeat('a',64))""")
        rename = "UPDATE workspace.managed_world SET name='Renamed' WHERE world_id='reviewed'"
        with conn.transaction():
            conn.execute(rename)
            with pytest.raises(psycopg.errors.LockNotAvailable):
                _receipt(dsn)
        _receipt(dsn)
        for change in (
            rename,
            "UPDATE workspace.managed_world SET owner_subject='other' WHERE world_id='reviewed'",
            "UPDATE workspace.world_native_binding SET binding_version=8 WHERE world_id='reviewed'",
            "DELETE FROM workspace.world_native_binding WHERE world_id='reviewed'",
            "UPDATE workspace.world_native_binding SET native_world_id='\u3000native:reviewed\t' WHERE world_id='inactive'",
            """INSERT INTO workspace.world_access_grant VALUES
               ('reviewed','reader','owner',0,true,false,false,false)""",
            "UPDATE workspace.hosted_world_creation_receipt SET world_id=NULL WHERE world_id='reviewed'",
        ):
            with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
                conn.execute(change)
        with pytest.raises(psycopg.errors.CheckViolation, match="replay key"):
            with conn.transaction():
                conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
                conn.execute("DELETE FROM workspace.hosted_world_creation_receipt WHERE world_id='reviewed'")
        conn.execute("UPDATE workspace.managed_world SET name='Available' WHERE world_id='inactive'")
        conn.execute("UPDATE workspace.hosted_world_admission SET revoked_at=now() WHERE world_id='reviewed'")
        from application_state.errors import ApplicationStateNotFoundError
        with pytest.raises(ApplicationStateNotFoundError):
            with _guard():
                pytest.fail("revoked admission remained usable")


def test_world_claim_guards_owner_generation_until_terminal_cascade(application_state_dsn):
    world = _catalog().records[-1].model_copy(update={"access_grants": [], "owner_subject": "owner"})
    service.save_world(world, expected_revision=0)
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        conn.execute("INSERT INTO workspace.guest_world_owner_generation VALUES ('reviewed',1)")
        _receipt(application_state_dsn)
        for change in (
            "UPDATE workspace.guest_world_owner_generation SET generation=2",
            "DELETE FROM workspace.guest_world_owner_generation",
        ):
            with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
                conn.execute(change)
        with conn.transaction():
            conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
            conn.execute("DELETE FROM workspace.world_native_binding WHERE world_id='reviewed'")
            conn.execute("DELETE FROM workspace.managed_world WHERE world_id='reviewed'")
        assert conn.execute("SELECT FROM workspace.guest_world_owner_generation").fetchone() is None


def test_finish_active_world_cleanup_rollback_and_replay(work, monkeypatch):
    from application_state.world_catalog.purge_saved_work import finish_active_world_cleanup

    dsn, doc, _, other = work
    operation = _receipt(dsn)
    with _guard() as (conn, binding):
        receipt, = conn.execute("SELECT receipt FROM workspace.purge_operation").fetchone()
    for stale in (replace(binding, owner_subject="wrong"), replace(binding, space_id="changed"),
                  replace(binding, binding_version=1), replace(binding, catalog_revision=0)):
        with pytest.raises(ApplicationStateConflictError):
            finish_active_world_cleanup(stale, operation, receipt)
    with pytest.raises(ApplicationStateConflictError):
        finish_active_world_cleanup(binding, operation, dict(receipt, purge_id="foreign"))
    execute = psycopg.Connection.execute

    def interrupted(conn, query, *args, **kwargs):
        result = execute(conn, query, *args, **kwargs)
        if "SELECT workspace.remove_world_catalog(" in str(query):
            raise RuntimeError("lost before commit")
        return result

    with monkeypatch.context() as patch:
        patch.setattr(psycopg.Connection, "execute", interrupted)
        with pytest.raises(RuntimeError, match="lost before commit"):
            finish_active_world_cleanup(binding, operation, receipt)
    assert service.get_world("reviewed") is not None
    with psycopg.connect(dsn) as conn:
        assert conn.execute("SELECT cleaned_at FROM workspace.purge_operation").fetchone() == (None,)
        assert conn.execute("SELECT 1 FROM content.work_object WHERE work_object_id=%s", (doc,)).fetchone()
    finish_active_world_cleanup(binding, operation, receipt)
    finish_active_world_cleanup(binding, operation, receipt)
    assert service.get_world("reviewed") is None
    with psycopg.connect(dsn) as conn:
        assert conn.execute("SELECT work_object_id FROM content.work_object").fetchall() == [(other,)]
    with pytest.raises(ApplicationStateConflictError):
        finish_active_world_cleanup(replace(binding, owner_subject="foreign"), operation, receipt)
