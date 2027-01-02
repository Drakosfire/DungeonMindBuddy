"""Verify the admitted passage again, without trusting a citation or title."""
import asyncio
from dataclasses import replace
from types import SimpleNamespace

import psycopg
import pytest

from application_state.agent_conversation import creative_grounding as grounding
from application_state.agent_conversation.creative_capture import authorized_pair
from application_state.agent_conversation.creative_decisions import decision_scope
from application_state.agent_conversation.dialogue_projection import prior_base
from application_state.world_catalog.service import create_world
from apps.live_control_server.integrations.dungeonmind import native_corpus_source
from apps.live_control_server.services.native_statement_clause_reads import revision_readers
from tests.page_fixtures import create_page_fixture, save_page
from tests.test_native_corpus_source_access import GM, lane as source_lane  # noqa: F401
from tests.test_plan_jev_harness import _world_discussion


@pytest.mark.parametrize("second", [False, True])
def test_grounded_creative_offer(second, application_state_dsn, monkeypatch, tmp_path, request, source_lane):
    create_world(name="Managed")
    scope = decision_scope("managed", "a" * 64, hosted=False)
    page = create_page_fixture(tmp_path, world_id="managed", campaign_id="managed", title="Canals",
        kind="worldbuilding_source", source_domain="worldbuilding", document_class="lore",
        authority_state="draft", visibility_state="internal")
    text = "Névé hid the [silver bell](/build?documentId=22222222-2222-4222-8222-222222222222).\n\n" + "Other background. " * 20
    saved = save_page(tmp_path, page.document_id, text)
    pages = [(saved, text)]
    if second:
        ledger = create_page_fixture(tmp_path, world_id="managed", campaign_id="managed", title="Canals ledger",
            kind="worldbuilding_source", source_domain="worldbuilding", document_class="lore",
            authority_state="draft", visibility_state="internal")
        missed = "Névé left no clue. The unhelpful first read.\n\n" + "Irrelevant background. " * 20
        pages = [(save_page(tmp_path, page.document_id, missed), missed), (save_page(tmp_path, ledger.document_id, text), text)]
    monkeypatch.setattr(native_corpus_source, "turn_source_repository", lambda **kwargs: source_lane.repo)
    monkeypatch.setattr("apps.live_control_server.services.managed_world_graph_projection.resolve_managed_source_identity",
                        lambda world: source_lane.bound)

    def inspect(service, world, capture_pointer, post, **_):
        response = asyncio.run(post(stream=True, overrides=dict(conversation_baseline=capture_pointer())))
        assert response.status_code == 200, response.text[-400:]
        row, = service.list_turns(world, service.get_world_pointer(world).active_conversation_id)
        _, prior, _ = prior_base(row)
        execution = prior.graph_context_execution
        access = grounding.Grounding(scope, revision_readers(GM))
        assert len(grounding._catalogs(execution, world)) == len(pages)
        with psycopg.connect(application_state_dsn) as conn:
            for principal in (SimpleNamespace(role="player"), SimpleNamespace(role="gm", managed_world_id="other")):
                assert not grounding.current(conn, scope, execution, replace(access, readers=revision_readers(principal)))
        from application_state.agent_conversation.native_execution import NativeWriterAuthorizedV1
        writer = next(e for e in reversed(execution.events) if type(e) is NativeWriterAuthorizedV1)
        for invalid in (dict(included_assertion_ids=("other",)), dict(native_read_event_ids=()),
                        dict(discussion_saved="unavailable")):
            changed = tuple(e.model_copy(update=invalid) if e is writer else e for e in execution.events)
            mixed = execution.model_copy(update={"events": changed})
            assert not grounding.current(None, scope, mixed, access)
        duplicate = create_page_fixture(tmp_path, world_id="managed", campaign_id="managed", title="Copy",
            kind="worldbuilding_source", source_domain="worldbuilding", document_class="lore",
            authority_state="draft", visibility_state="internal")
        save_page(tmp_path, duplicate.document_id, pages[0][1])
        with psycopg.connect(application_state_dsn) as conn:
            assert authorized_pair(conn, scope, row) is None
            with conn.transaction(force_rollback=True):
                conn.execute("UPDATE content.page_metadata SET document_class=NULL WHERE work_object_id=%s",
                             (page.document_id,))
                assert authorized_pair(conn, scope, row, grounding=access)
            with conn.transaction(force_rollback=True):
                conn.execute("UPDATE content.page_metadata SET visibility_state='player_safe' WHERE work_object_id=%s",
                             (page.document_id,))
                assert authorized_pair(conn, scope, row, grounding=access) is None
            assert authorized_pair(conn, scope, row, grounding=access)
            assert authorized_pair(conn, scope, row, grounding=replace(access, lock_pages=True))
            for table in ("work_object", "page_metadata"):
                with psycopg.connect(application_state_dsn) as other, pytest.raises(psycopg.errors.LockNotAvailable):
                    other.execute(f"SELECT 1 FROM content.{table} WHERE work_object_id=%s FOR UPDATE NOWAIT",
                                  (page.document_id,))
            assert not grounding.current(conn, scope.model_copy(update={"actor":"b"*64}), execution, access)
            assert not grounding.current(conn, scope.model_copy(update={"world":"other"}), execution, access)
        with psycopg.connect(application_state_dsn) as conn, conn.transaction(force_rollback=True):
            conn.execute("UPDATE content.work_object SET object_revision=object_revision+1 WHERE work_object_id=%s",
                         (page.document_id,))
            assert authorized_pair(conn, scope, row, grounding=access) is None
        member = grounding._catalogs(execution, world)[0].source
        source_lane.repo.withdraw_native_source(space_id=source_lane.bound.native_world_id,
            source_artifact_id=member.artifact.source_artifact_id,
            source_revision_id=member.revision.source_revision_id)

        with psycopg.connect(application_state_dsn) as conn:
            assert authorized_pair(conn, scope, row, grounding=access) is None

    _world_discussion(application_state_dsn, monkeypatch, tmp_path, "workspace", "native_pages", request,
        native_pages=pages, first_read="read", review_move="read_source" if second else "finish", retry_probe=inspect,
        message_override="At the harbor festival, what did Névé hide?")


@pytest.mark.parametrize("build", [False, True])
def test_current_recap_requires_current_exact_source(build, application_state_dsn, tmp_path, monkeypatch):
    from hashlib import sha256
    from uuid import uuid4
    from application_state.source.repository import insert_source_markdown
    from application_state.ingest.recap_producer import binding_digest

    create_world(name="Managed")
    scope = decision_scope("managed", "a" * 64, hosted=False)
    page = create_page_fixture(tmp_path, world_id="managed", campaign_id="managed", title="Session 6",
        kind="worldbuilding_source", source_domain="worldbuilding", document_class="lore",
        authority_state="draft", visibility_state="internal")
    text = "A guard paid one copper button."
    saved = save_page(tmp_path, page.document_id, text)
    other = create_page_fixture(tmp_path, world_id="managed", campaign_id="managed", title="Street",
        kind="worldbuilding_source", source_domain="worldbuilding", document_class="lore",
        authority_state="draft", visibility_state="internal")
    street = save_page(tmp_path, other.document_id, text)
    digest = sha256(text.encode()).hexdigest()
    catalog = SimpleNamespace(authority=SimpleNamespace(native_world_id="managed"),
        source=SimpleNamespace(registered_campaign_id="winter", session_scope=6,
                               revision=SimpleNamespace(content_sha256=digest)))
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("""UPDATE content.page_metadata SET document_class='recap',
            recap_campaign_id='winter', recap_session=6 WHERE work_object_id=%s""", (page.document_id,))
        binding = dict(schema="dmb_build_recap_source_v1", mode="recap", document_id=str(page.document_id),
                       document_revision=saved.revision, content_sha256=digest, managed_world_id="managed",
                       native_world_id="managed", campaign_id="winter", session_id="session-6")
        producer = f"artifact:recap:build:{page.document_id}:r{saved.revision}:{binding_digest(binding)}"
        key = producer if build else "artifact:recap:original"
        source = insert_source_markdown(conn, source_artifact_id=key, source_domain="recap",
            campaign_id="winter", session_id="session-6", world_id="managed", content_sha256=digest,
            media_type="text/markdown", encoding="utf-8", markdown=text,
            lineage=dict(workspace_document_id=str(page.document_id), workspace_document_revision=saved.revision)
            if build else {})
        origin = (key, source.source_revision_id)
        def verify(binding=origin):
            return grounding._current_recap(conn, scope, catalog, binding, True)
        if not build:
            assert not verify()
            with conn.transaction(force_rollback=True):
                insert_source_markdown(conn, source_artifact_id="artifact:recap:build:link", source_domain="recap",
                    campaign_id="winter", session_id="session-6", world_id="managed", content_sha256=digest,
                    media_type="text/markdown", encoding="utf-8", markdown=text,
                    lineage=dict(workspace_document_id=str(page.document_id), workspace_document_revision=saved.revision))
                assert not verify()
            insert_source_markdown(conn, source_artifact_id=producer, source_domain="recap",
                campaign_id="winter", session_id="session-6", world_id="managed", content_sha256=digest,
                media_type="text/markdown", encoding="utf-8", markdown=text,
                lineage=dict(workspace_document_id=str(page.document_id), workspace_document_revision=saved.revision))
        assert verify()
        assert not verify((key, uuid4()))
        assert not verify(("artifact:recap:other", origin[1]))
        if not build:
            _mixed_reads(conn, scope, catalog, origin, digest, street, monkeypatch)
            with conn.transaction(force_rollback=True):
                # A copy remains visible after the actual producer becomes hidden.
                conn.execute("""UPDATE content.page_metadata SET document_class='recap',
                    recap_campaign_id='winter', recap_session=6 WHERE work_object_id=%s""", (other.document_id,))
                conn.execute("UPDATE content.page_metadata SET visibility_state='player_safe' WHERE work_object_id=%s",
                             (page.document_id,))
                assert not verify()
        for change in ("recap_campaign_id='summer'", "recap_session=7", "visibility_state='player_safe'"):
            with conn.transaction(force_rollback=True):
                conn.execute("UPDATE content.page_metadata SET " + change + " WHERE work_object_id=%s",
                             (page.document_id,))
                assert not verify()
        if build:
            with conn.transaction(force_rollback=True):
                conn.execute("UPDATE content.work_object SET object_revision=object_revision+1 WHERE work_object_id=%s",
                             (page.document_id,))
                assert not verify()
        catalog.source.revision.content_sha256 = "0"*64
        assert not verify()


def _mixed_reads(conn, scope, catalog, origin, digest, street, monkeypatch):
    """Exercise the post-replay check with a direct Page, missed read and uncited recap."""
    from uuid import uuid4
    from application_state.agent_conversation.native_corpus import (
        NativeBodySearchObservedV1, NativeBodyReadObservedV1, NativeDirectSourceObservedV1,
        NativePublishedRecapCatalogV1, NativePublishedPageCatalogV1,
    )
    from application_state.agent_conversation.native_execution import NativeWorldActionV1, NativeWriterAuthorizedV1

    authority = SimpleNamespace(managed_world_id=scope.world, native_world_id=scope.world)
    page = NativePublishedPageCatalogV1.model_construct(authority=authority, catalog_sha256="a"*64,
                                                        source=catalog.source)
    recap = NativePublishedRecapCatalogV1.model_construct(authority=authority, catalog_sha256="b"*64,
                                                          source=catalog.source)
    direct = NativeDirectSourceObservedV1.model_construct(event_id=uuid4(), catalog=page,
        excerpt=SimpleNamespace(catalog_sha256=page.catalog_sha256), failure_code=None)
    miss = NativeDirectSourceObservedV1.model_construct(event_id=uuid4(), catalog=None, excerpt=None,
                                                        failure_code="native_body_unavailable")
    search = NativeBodySearchObservedV1.model_construct(catalogs=(recap,))
    read = NativeBodyReadObservedV1.model_construct(event_id=uuid4(), failure_code=None,
        excerpt=SimpleNamespace(catalog_sha256=recap.catalog_sha256))
    writer = NativeWriterAuthorizedV1.model_construct(
        included_assertion_ids=(), included_relationship_ids=(), included_evidence_ref_ids=(),
        included_graph_event_ids=(), included_source_read_event_ids=(), discussion_saved=None,
        discussion_draft=None, adventure=None, build_suggestion=None,
        native_read_event_ids=tuple(sorted((direct.event_id, miss.event_id, read.event_id), key=str)))
    execution = SimpleNamespace(policy=SimpleNamespace(action=NativeWorldActionV1.model_construct()),
                                events=(direct, miss, search, read, writer))
    entry = SimpleNamespace(source_artifact=SimpleNamespace(
        source_classification="dungeonbuddy.source:session_recap", authority="primary"),
        origin=SimpleNamespace(namespace="dungeonbuddy.app-recap-source.v1",
                               object_id=origin[0], revision_id=str(origin[1])))
    def recheck(world, principal, member):
        assert world == scope.world and principal is GM and member is recap
        return entry

    monkeypatch.setattr(native_corpus_source, "_current_cited_entry", recheck)
    basis = grounding.NativePageBasis(str(street.document_id), street.revision, digest)
    readers = replace(revision_readers(GM), native_origin=lambda world, member: basis if member is page else None)
    access = grounding.Grounding(scope, readers, lock_pages=True)
    assert grounding.current(conn, scope, execution, access)
    broken = miss.model_copy(update={"failure_code": "native_body_integrity_error"})
    assert not grounding.current(conn, scope, SimpleNamespace(policy=execution.policy,
        events=(direct, broken, search, read, writer)), access)
    entry = None
    assert not grounding.current(conn, scope, execution, access)
