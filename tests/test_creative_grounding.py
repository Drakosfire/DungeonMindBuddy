"""Verify the admitted passage again, without trusting a citation or title."""
import asyncio
from dataclasses import replace
from types import SimpleNamespace
from uuid import uuid4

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
        proof = grounding.resolve(scope, row.turn_id, execution, revision_readers(GM))
        assert proof and len(proof.pages) == len(pages)
        assert proof.pages[0][1].document_id == str(page.document_id)
        assert grounding.resolve(scope, row.turn_id, execution,
                                 revision_readers(SimpleNamespace(role="player"))) is None
        assert grounding.resolve(scope, row.turn_id, execution,
                                 revision_readers(SimpleNamespace(role="gm", managed_world_id="other"))) is None
        from application_state.agent_conversation.native_execution import NativeWriterAuthorizedV1
        writer = next(e for e in reversed(execution.events) if type(e) is NativeWriterAuthorizedV1)
        for invalid in (dict(included_assertion_ids=("other",)), dict(native_read_event_ids=()),
                        dict(discussion_saved="unavailable")):
            changed = tuple(e.model_copy(update=invalid) if e is writer else e for e in execution.events)
            mixed = execution.model_copy(update={"events": changed})
            assert grounding.resolve(scope, row.turn_id, mixed, revision_readers(GM)) is None
        with psycopg.connect(application_state_dsn) as conn:
            assert authorized_pair(conn, scope, row) is None
            if second:
                substituted = replace(proof, pages=((proof.pages[0][0], proof.pages[1][1]), proof.pages[1]))
                assert not grounding.current(conn, scope, row.turn_id, execution, substituted)
            altered = replace(proof, pages=(("0" * 64, proof.pages[0][1]),))
            assert not grounding.current(conn, scope, row.turn_id, execution, altered)
            with conn.transaction(force_rollback=True):
                conn.execute("UPDATE content.page_metadata SET visibility_state='player_safe' WHERE work_object_id=%s",
                             (page.document_id,))
                assert authorized_pair(conn, scope, row, grounding=proof) is None
            assert authorized_pair(conn, scope, row, grounding=proof)
            assert not grounding.current(conn, scope, uuid4(), execution, proof)
            assert not grounding.current(conn, scope.model_copy(update={"actor":"b"*64}), row.turn_id, execution, proof)
            assert not grounding.current(conn, scope.model_copy(update={"world":"other"}), row.turn_id, execution, proof)
        member = grounding._catalogs(execution, world)[0].source
        source_lane.repo.withdraw_native_source(space_id=source_lane.bound.native_world_id,
            source_artifact_id=member.artifact.source_artifact_id,
            source_revision_id=member.revision.source_revision_id)
        assert grounding.resolve(scope, row.turn_id, execution, revision_readers(GM)) is None
        save_page(tmp_path, page.document_id, "Changed after the grant.")
        with psycopg.connect(application_state_dsn) as conn:
            assert authorized_pair(conn, scope, row, grounding=proof) is None

    _world_discussion(application_state_dsn, monkeypatch, tmp_path, "workspace", "native_pages", request,
        native_pages=pages, first_read="read", review_move="read_source" if second else "finish", retry_probe=inspect,
        message_override="At the harbor festival, what did Névé hide?")
