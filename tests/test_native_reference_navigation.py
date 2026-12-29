"""Navigation adopts real Core catalogs; ordinary Plan tests cover APP/SDK authority."""
from hashlib import sha256
from types import SimpleNamespace
from uuid import uuid4

import pytest

from application_state.agent_conversation import native_corpus as bodies
from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation
from tests.test_native_corpus_source_access import lane as lane, admit, archived_capture, GM
from apps.live_control_server.integrations.dungeonmind.native_corpus_source import prepare_native_source_context

BODY = "# Opening\nA source-local opening.\n# Episode\nThe selected source-local episode. 🌿\n"


def navigation(lane, *, full=False, human=True, search=True, failure=False, pending=False, two_sources=False, body=BODY):
    admit(lane, 'first', body=body)
    if two_sources:
        admit(lane, 'second', body=body)
    snapshot = archived_capture(lane)
    catalogs = tuple(bodies.build_native_body_catalog(snapshot.authority, member, body)
        for member in snapshot.members)
    catalog = catalogs[0]
    excerpt = (bodies.select_native_full_document(catalog, body) if full else
        bodies.select_native_body_excerpt(catalog, body, catalog.sections[1].section_id))
    events = []
    if human:
        events.append(bodies.NativeAuthoredSourceReadV1(event_id=uuid4(), sequence=0,
            capture_event_id=uuid4(), reference_index=0, catalog=catalog, excerpt=excerpt))
    if search:
        grant = bodies.NativeBodySearchAuthorizedV1(event_id=uuid4(), sequence=len(events),
            provider_attempt_id=uuid4(), context_receipt_sha256='a'*64,
            execution_policy_sha256='b'*64, authority=snapshot.authority, query_sha256='c'*64)
        events.extend((grant, bodies.NativeBodySearchObservedV1(event_id=uuid4(), sequence=len(events)+1,
            authorization_event_id=grant.event_id, catalogs=catalogs,
            matches=tuple(bodies.NativeBodySectionMatchV1(catalog_sha256=c.catalog_sha256,
                section_id=s.section_id, matched_terms=('source',)) for c in catalogs for s in c.sections),
            unavailable_source_count=0)))
        if not human:
            auth = bodies.NativeBodyReadAuthorizedV1(event_id=uuid4(), sequence=len(events),
                provider_attempt_id=grant.provider_attempt_id, search_event_id=events[-1].event_id,
                catalog_sha256=catalog.catalog_sha256,
                retrieval_kind='full_document' if full else 'section',
                section_id=None if full else excerpt.section.section_id)
            events.append(auth)
            if not pending:
                events.append(bodies.NativeBodyReadObservedV1(event_id=uuid4(), sequence=len(events),
                    authorization_event_id=auth.event_id, excerpt=None if failure else excerpt,
                    failure_code='native_body_unavailable' if failure else None))
    turn = SimpleNamespace(user_text='What does the selected episode establish?',
        graph_context_receipt=SimpleNamespace(source_authority=snapshot.authority),
        graph_context_execution=SimpleNamespace(events=events))
    context = prepare_native_source_context(managed_world_id="managed", principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    nav = NativeBodyNavigation(SimpleNamespace(fence=SimpleNamespace(turn=turn), native_corpus_context=context))
    return nav, catalog, catalogs


@pytest.mark.parametrize('human', [False, True])
@pytest.mark.parametrize('nomination', ['lexical', 'event'])
def test_successful_section_is_examined_and_not_offered_again_but_other_context_remains(lane, human, nomination):
    nav, catalog, _ = navigation(lane, human=human)
    if nomination == 'event':
        events = nav.adapter.fence.turn.graph_context_execution.events
        search_index = next(i for i, event in enumerate(events) if isinstance(event, bodies.NativeBodySearchObservedV1))
        payload = events[search_index].model_dump(mode='json')
        raw = BODY.encode()
        payload['matches'] = ()
        payload['event_passage_projection'] = {
            'graph_revision_id': catalog.authority.revision_id, 'complete': False,
            'passages': [
                {'catalog_sha256': catalog.catalog_sha256, 'section_id': section.section_id,
                 'label': section.label, 'start_byte': section.byte_start, 'end_byte': section.byte_end,
                 'slice_sha256': sha256(raw[section.byte_start:section.byte_end]).hexdigest()}
                for section in catalog.sections
            ],
        }
        events[search_index] = bodies.NativeBodySearchObservedV1.model_validate(payload)
    offered = {row.handle for row in nav.offered()}
    assert bodies.native_body_handle(catalog.catalog_sha256, catalog.sections[1].section_id) not in offered
    assert bodies.native_body_handle(catalog.catalog_sha256, catalog.sections[0].section_id) in offered
    assert (bodies.native_full_document_handle(catalog.catalog_sha256) in offered) == (nomination == 'lexical')
    examined = [row for row in nav.examined() if 'Acquired' in row.kind]
    assert len(examined) == 1 and 'Episode' in examined[0].label and 'lines 3–4' in examined[0].label
    assert ('mandatory writer input' in examined[0].kind) == human
    assert 'selected source-local episode' not in examined[0].label


@pytest.mark.parametrize('human', [False, True])
@pytest.mark.parametrize('surface', ['build', 'plan', 'play'])
def test_full_acquisition_leaves_exact_passages_available_for_plan_and_play(lane, human, surface):
    nav, catalog, catalogs = navigation(lane, full=True, human=human, two_sources=True)
    turn = nav.adapter.fence.turn
    turn.graph_context_receipt.work_context = SimpleNamespace(surface_id=surface)
    if surface == "plan":
        from application_state.agent_conversation.native_execution import NativePlanActionV3
        turn.graph_context_execution.policy = SimpleNamespace(action=NativePlanActionV3.model_construct())
    offered = {row.handle for row in nav.offered()}
    assert bodies.native_full_document_handle(catalog.catalog_sha256) not in offered
    own_sections = {bodies.native_body_handle(catalog.catalog_sha256, s.section_id) for s in catalog.sections}
    assert own_sections & offered == (own_sections if surface in {'plan', 'play'} else set())
    other = next(c for c in catalogs if c.catalog_sha256 != catalog.catalog_sha256)
    assert bodies.native_full_document_handle(other.catalog_sha256) in offered
    assert all(bodies.native_body_handle(other.catalog_sha256, s.section_id) in offered for s in other.sections)


def test_a_new_acquired_section_updates_offers_without_combining_adjacent_extents(lane):
    nav, catalog, _ = navigation(lane)
    opening = catalog.sections[0]
    opening_handle = bodies.native_body_handle(catalog.catalog_sha256, opening.section_id)
    full_document = bodies.native_full_document_handle(catalog.catalog_sha256)
    assert {row.handle for row in nav.offered()} == {opening_handle, full_document}

    events = nav.adapter.fence.turn.graph_context_execution.events
    events.append(bodies.NativeAuthoredSourceReadV1(
        event_id=uuid4(), sequence=len(events), capture_event_id=uuid4(), reference_index=1,
        catalog=catalog, excerpt=bodies.select_native_body_excerpt(catalog, BODY, opening.section_id),
    ))

    assert {row.handle for row in nav.offered()} == {full_document}


def test_human_passage_is_visible_before_optional_search_without_claiming_global_coverage(lane):
    nav, _, _ = navigation(lane, search=False)
    assert len(nav.offered()) == 1 and nav.offered()[0].kind.startswith('Source lexical navigation')
    examined = nav.examined()
    assert len(examined) == 1 and examined[0].kind.startswith('Acquired user-selected source text')
    assert 'not an answer-sufficiency verdict' in examined[0].kind


@pytest.mark.parametrize('pending', [False, True])
def test_unavailable_and_unresolved_reads_never_become_acquired_navigation(lane, pending):
    nav, _, _ = navigation(lane, human=False, failure=True, pending=pending)
    assert not any('Acquired' in row.kind for row in nav.examined())
    assert any(row.kind == ('Unresolved source read' if pending else 'Unavailable source read') for row in nav.examined())
    if pending:
        with pytest.raises(ValueError, match='unresolved durable grant'):
            nav.offered()


def test_navigation_rehydrates_from_the_existing_retained_event_inventory(lane):
    nav, _, _ = navigation(lane)
    original = nav.offered(), nav.examined()
    turn = nav.adapter.fence.turn
    authority = turn.graph_context_receipt.source_authority
    events = [type(event).model_validate_json(event.model_dump_json())
        for event in turn.graph_context_execution.events]
    recovered = SimpleNamespace(user_text=turn.user_text,
        graph_context_receipt=SimpleNamespace(source_authority=type(authority).model_validate_json(authority.model_dump_json())),
        graph_context_execution=SimpleNamespace(events=events))
    reopened = NativeBodyNavigation(SimpleNamespace(fence=SimpleNamespace(turn=recovered),
        native_corpus_context=nav.adapter.native_corpus_context))
    assert (reopened.offered(), reopened.examined()) == original


def test_source_append_timing_includes_materializer_and_preserves_failure(lane):
    from apps.live_control_server.services.agent_turn_trace import AgentTurnTraceBuilder
    from apps.live_control_server.services.agent_turn_service import _ClaimFence
    nav, _, _ = navigation(lane)
    host = AgentTurnTraceBuilder(agent_thread_id=None, turn_id=None, runtime="test", backend="test", mode="test")
    adapter = nav.adapter
    adapter.trace = host
    turn = adapter.fence.turn
    turn.world_id, turn.conversation_id, turn.turn_id = "managed", uuid4(), uuid4()
    turn.revision, turn.attempt = 3, 1
    failure = ConnectionError("original source unavailable")
    def read(grant):
        assert grant == "original grant"
        raise failure
    def observe(*args, **kwargs):
        assert kwargs["expected_revision"] == 3 and kwargs["expected_attempt"] == 1
        return kwargs["read"]("original grant")
    adapter.service = SimpleNamespace(observe=observe)
    adapter.fence = _ClaimFence(adapter.service, turn)
    try:
        with pytest.raises(ConnectionError) as caught:
            nav._commit("observe", read=read)
    finally:
        adapter.fence.stop()
    assert caught.value is failure and adapter.fence.renewer._turn is turn
    spans = {span["name"]: span for span in host.spans}
    assert set(spans) == {"native_source_materialization", "native_source_append"}
    assert all(s["attributes"]["count"] == s["attributes"]["error_count"] == 1 for s in spans.values())


@pytest.mark.parametrize("body,has_match", [("A source at dawn.", True), ("source " * 80, False), (BODY, False)])
def test_direct_offer_retains_only_its_own_indivisible_hit(lane, body, has_match):
    from tests.test_surface_native_execution import component

    nav, _, catalogs = navigation(lane, full=True, two_sources=True, body=body)
    context, _ = component("plan", unavailable=True)
    turn = nav.adapter.fence.turn
    turn.graph_context_receipt = context.model_copy(update={"source_authority": nav.adapter.native_corpus_context.authority})
    events = turn.graph_context_execution.events
    search = events[-1]

    def offer():
        direct, = [c for c in nav.offered() if c.handle.startswith("native-direct-source:")]
        assert direct.reviewed_passage is None and "not evidence" in direct.kind
        return direct

    matched = offer()
    assert ("matched terms: source" in matched.label) == has_match
    assert body not in matched.label
    # Both pages have identical bytes. A hit on the already opened first
    # source must never decorate the second, still unread source.
    events[-1] = search.model_copy(update={"matches": tuple(
        hit for hit in search.matches if hit.catalog_sha256 == catalogs[0].catalog_sha256)})
    unmatched = offer()
    assert unmatched.handle == matched.handle and "matched terms:" not in unmatched.label
