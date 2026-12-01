"""Scope navigation is reversible and independent of source/fact authority."""
import pytest
from apps.live_control_server.services.native_source_candidate_scope import post_cutoff_source_pairs, preferred_source_pairs
from tests.test_native_corpus_source_access import lane as lane  # noqa: F401


def display(campaign='longmont-c1', session='session-8', **changes):
    return dict(kind='recap', status='available', origin_matches_current_metadata=True,
        campaign_id=campaign, session_id=session, label=f'{campaign} {session}', **changes)


@pytest.mark.parametrize('question,expected', [
    ('campaign 1 and C2S20', {'a', 'b'}),
    ('C2S20', {'b'}),
    ('session 20', {'b', 'c'}),
    ('longmont-c2', {'b', 'd'}),
    ('campaign 3', None),
    ('What happened to Edge?', None),
    ('not campaign 1', None),
    ('without session 8', None),
    ('no session 8', None),
    ("don't include session 8", None),
    ('don’t include session 8', None),
    ('session8', {'a'}),
    ('exclude campaign 1', None),
    ('outside C2S20', None),
    ('session 20 except longmont-c2', None),
    ('session 8 and session 9', {'a', 'd'}),
])
def test_explicit_hint_union_and_no_match_remains_broad(question, expected):
    rows = {'a':display(), 'b':display('longmont-c2','session-20'),
        'c':display('other-c4','session-20'), 'd':display('longmont-c2','session-9')}
    assert preferred_source_pairs(question, rows) == (frozenset(expected) if expected else None)


@pytest.mark.parametrize('changes', [
    {'status':'unavailable'}, {'origin_matches_current_metadata':False},
    {'origin_matches_current_metadata':None}, {'campaign_id':'opaque'},
    {'campaign_id':None}, {'session_id':None}, {'session_id':'unknown'},
    {'kind':'worldbuilding'}, {'kind':'other'},
])
def test_unknown_stale_and_other_material_stays_reachable(changes):
    unknown = display('longmont-c2', 'session-9')
    unknown.update(changes)
    assert preferred_source_pairs('C2S20', {'match':display('longmont-c2','session-20'),
        'unknown':unknown}) == frozenset({'match','unknown'})


def test_names_only_add_and_identical_ordinals_do_not_guess_campaign_identity():
    first = display()
    first['label'] = 'Winter recap'
    rows = {'a':first, 'b':display('other-c1','session-8'), 'c':display('longmont-c2','session-20')}
    assert preferred_source_pairs('Winter recap', rows) is None
    assert preferred_source_pairs('C2S20 and Winter recap', rows) == frozenset({'a','c'})
    assert preferred_source_pairs('campaign 1', rows) == frozenset({'a','b'})


def test_session16_shorthand_is_a_positive_navigation_hint():
    assert preferred_source_pairs('What happened in session16?', {
        'a':display(session='session-16'), 'b':display(session='session-17')}) == frozenset({'a'})


@pytest.mark.parametrize('question,expected', [
    ('What does the selected recap establish?', {'selected','unknown'}),
    ('What repairs that central mass after it is burned? Cite the selected recap. Discuss only; do not edit or save.', {'selected','unknown'}),
    ('Compare it with C2S20. Do not save.', {'other','unknown'}),
    ('Outside C2S20. Do not edit or save.', None),
    ('Compare it with C2S20', {'other','unknown'}),
    ('Look outside the selected recap', None),
    ('Do not limit this to the selected recap', None),
    ('What does Winter recap add?', None),
    ('I do not publish.', None),
    ("We don't save.", None),
    ('The source says: do not publish.', None),
    ("What does the selected recap establish? Don't save.", {'selected','unknown'}),
])
def test_opened_reference_hint_preserves_explicit_scope_and_broad_requests(question,expected):
    rows={'selected':display(session='session-16'),
        'other':display('longmont-c2','session-20'),
        'unknown':dict(display(),status='unavailable')}
    rows['other']['label']='Winter recap'
    actual=preferred_source_pairs(question,rows,opened_reference_pairs={('absent','revision'),'selected'})
    assert actual==(None if expected is None else frozenset(expected))


@pytest.mark.parametrize('reference', [set(),{'missing'}, {'unknown'}])
def test_missing_or_unavailable_reference_metadata_does_not_narrow(reference):
    rows={'other':display(), 'unknown':dict(display(),status='unavailable')}
    assert preferred_source_pairs('What happened?',rows,opened_reference_pairs=reference) is None

def test_event_backed_cutoff_retains_earlier_and_other_campaign_sources():
    from application_state.agent_conversation.native_plan_assertions import NativeNamedRecapBoundV1
    from apps.live_control_server.services.native_source_candidate_scope import post_named_recap_source_pairs

    bound = NativeNamedRecapBoundV1(event_id="event", source_artifact_id="artifact", source_revision_id="revision")
    stale = display("longmont-c2", "session-31")
    stale["origin_matches_current_metadata"] = False
    rows = {
        ("artifact", "revision"): display("longmont-c2", "session-27"),
        ("earlier", "rev"): display("longmont-c2", "session-25"),
        ("later", "rev"): display("longmont-c2", "session-29"),
        ("other", "rev"): display("longmont-c1", "session-29"),
        ("stale", "rev"): stale,
    }
    assert post_named_recap_source_pairs(bound, rows) == {("later", "rev")}
    assert post_named_recap_source_pairs(bound, {key: value for key, value in rows.items()
        if key != ("artifact", "revision")}) == set()
    assert post_named_recap_source_pairs(None, rows) == set()


@pytest.mark.parametrize(("request_text", "words"), [
    ("Was it done by the end of the warehouse-collapse recap?", ("warehouse", "collapse")),
    ("By the end of the Wandering Forest recap.", ("wandering", "forest")),
    ("What happened at the end of the Harvest recap?", ("harvest",)),
    ("At the end of Session 10, what did the party know?", ()),
])
def test_named_recap_endpoint_words(request_text, words):
    from apps.live_control_server.services.native_graph_reads import _named_recap_words

    assert _named_recap_words(request_text) == words


def test_named_recap_requires_ordered_close_event_name():
    from apps.live_control_server.services.native_graph_reads import _named_recap_matches

    assert _named_recap_matches(("warehouse", "collapse"), "Ironveil Warehouse wall collapse")
    assert _named_recap_matches(("wandering", "forest"), "Return to the Wandering Forest")
    assert not _named_recap_matches(("warehouse", "collapse"), "Collapse near the warehouse")
    assert not _named_recap_matches(("warehouse", "collapse"), "Warehouse evacuates after distant collapse")


def test_episode_focus_defers_only_other_verified_campaign_recaps():
    from apps.live_control_server.services.native_source_candidate_scope import episode_campaign_source_pairs
    from application_state.agent_conversation.native_plan_assertions import NativeEpisodeCampaignFocusV1

    focus = NativeEpisodeCampaignFocusV1(
        predecessor_id="before", successor_id="after", relationship_id="precedes",
        source_artifact_id="artifact", source_revision_id="revision",
    )
    anchor = ("artifact", "revision")
    rows = {
        anchor: display("longmont-c2", "session-27"),
        ("earlier", "rev"): display("longmont-c2", "session-25"),
        ("other", "rev"): display("longmont-c1", "session-8"),
        ("unknown", "rev"): display(None, "session-8"),
    }
    assert episode_campaign_source_pairs(focus, rows) == {("other", "rev")}
    assert episode_campaign_source_pairs(focus, {}) == set()
    rows[anchor]["origin_matches_current_metadata"] = False
    assert episode_campaign_source_pairs(focus, rows) == set()


def test_episode_request_requires_arrival_without_explicit_campaign_scope():
    from apps.live_control_server.services.native_graph_reads import _episode_request

    shape = "What did they hear before taking shelter, and what did they see when they reached Old Ferry?"
    assert _episode_request(shape)[1] == ("old", "ferry")
    assert _episode_request("Compare Campaign 1 and Campaign 2. " + shape) is None
    assert _episode_request("At the end of Session 10, what did they know?") is None


@pytest.mark.parametrize("fault", [None, "authored_edge", "self_edge", "ambiguous", "missing_support", "different_recap"])
def test_episode_resolver_requires_one_observed_edge_with_shared_exact_support(fault):
    from types import SimpleNamespace as Row
    from apps.live_control_server.services.native_graph_reads import _resolve_episode_campaign_focus

    edge_kind = "dungeonbuddy.custom:precedes"
    observed = "dungeonbuddy.claim:observed_event"
    anchor = Row(schema_term="dungeonbuddy.time:fictional_anchor_v1")
    actual = Row(claim_mode=observed, temporal_scope=anchor)
    start = Row(subject_entity_id="start", assertion_id="name-a", metadata=actual,
                predicate="dnd5e:name", value=Row(value="Group hears fighting west"))
    finish = Row(subject_entity_id="finish", assertion_id="name-b", metadata=actual,
                 predicate="dnd5e:name", value=Row(value="Group reaches Old Ferry"))
    edge = Row(subject_entity_id="start", assertion_id="edge", predicate=edge_kind,
               value=Row(entity_id="start" if fault == "self_edge" else "finish"),
               metadata=Row(claim_mode="dungeonbuddy.claim:plan", temporal_scope=anchor)
               if fault == "authored_edge" else actual)
    complete = Row(status="complete")
    support = Row(source_artifact_id="recap", source_revision_id="rev", evidence_role="support")

    class Core:
        def get_entity_claims(self, entities):
            rows = {"start": (edge, start), "finish": (finish,)}
            return tuple(Row(found=True, completeness=complete, assertions=rows[entity]) for entity in entities)

        def get_assertions_evidence(self, ids):
            assert ids == ("name-a", "edge", "name-b")
            edge_support = (support,)
            if fault == "missing_support":
                edge_support = ()
            elif fault == "different_recap":
                edge_support = (Row(source_artifact_id="unrelated", source_revision_id="rev", evidence_role="support"),)
            return tuple(Row(available=True, completeness=complete, evidence=refs)
                         for refs in ((support,), edge_support, (support,)))

    objects = [Row(entity_id="start", label=start.value.value)]
    rows = [Row(subject_entity_id="start", label=f"{start.value.value} · {edge_kind}")]
    if fault == "ambiguous":
        objects.append(Row(entity_id="other", label=start.value.value))
        rows.append(Row(subject_entity_id="other", label=f"{start.value.value} · {edge_kind}"))
    result = _resolve_episode_campaign_focus(
        ({"fighting", "west"}, ("old", "ferry")), objects, rows, None, selective=Core(),
    )
    if fault is None:
        assert (result.predecessor_id, result.successor_id, result.relationship_id) == ("start", "finish", "edge")
        assert (result.source_artifact_id, result.source_revision_id) == ("recap", "rev")
    else:
        assert result is None


@pytest.mark.parametrize("mode", ["episode_focus", "controller_selected", "shared_opening", "possessive_only", "literal_s"])
def test_episode_navigation_stays_focused_until_existing_expansion(monkeypatch, mode):
    controller_selected = mode != "episode_focus"
    from types import SimpleNamespace as Row
    from application_state.agent_conversation import native_corpus
    from application_state.agent_conversation.jev_retrieval_contract import RetrievalCandidate
    from application_state.agent_conversation.native_context import SurfaceNativeContextReceiptV1
    from application_state.agent_conversation.native_execution import NativePlanActionV2
    from application_state.agent_conversation.native_plan_assertions import NativeEpisodeCampaignFocusV1
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation

    anchor = ("artifact-a", "revision-a")
    other = ("artifact-b", "revision-b")
    focus = NativeEpisodeCampaignFocusV1(
        predecessor_id="before", successor_id="after", relationship_id="edge",
        source_artifact_id=anchor[0], source_revision_id=anchor[1],
    )
    receipt = SurfaceNativeContextReceiptV1.model_construct(native_query=Row(episode_campaign_focus=focus))
    turn = Row(graph_context_receipt=receipt, user_text="What happened?", graph_context_execution=Row(events=(), policy=Row(action=NativePlanActionV2.model_construct(
        source_discovery_mode="controller_selection_v1" if controller_selected else None,
    ))))
    nav = NativeBodyNavigation.__new__(NativeBodyNavigation)
    nav.adapter = Row(fence=Row(turn=turn))
    nav._source_display = {anchor: display("first", "session-2"), other: display("second", "session-3")}
    nav._direct_sources = {}
    nav._source_choices = lambda: {}
    nav.expansion_handle = lambda: "expand"
    nav._expanded = lambda: False
    nav._selected_keywords = lambda: set()
    monkeypatch.setattr(native_corpus, "request_source_discovery_enabled", lambda *_: True)

    catalogs, matches, candidates = [], [], []
    for index, pair in enumerate((anchor, other)):
        digest, section = str(index) * 64, "a" * 64
        catalogs.append(Row(catalog_sha256=digest, sections=(Row(section_id=section),),
            source=Row(artifact=Row(source_artifact_id=pair[0]), revision=Row(source_revision_id=pair[1]))))
        matches.append(Row(catalog_sha256=digest, section_id=section, matched_terms=("happened",), distinctiveness_rank=1))
        candidates.append(RetrievalCandidate(handle=native_corpus.native_body_handle(digest, section),
            label=pair[0], kind="Exact source section"))
    search = Row(catalogs=catalogs, matches=matches)
    if mode in {"shared_opening", "possessive_only", "literal_s"}:
        monkeypatch.setattr(native_corpus, "settled_source_discovery_owner", lambda *_: object())
        matches[0].matched_terms = ("happened", "specific")
        matches[1].matched_terms = ("different",)
        matches[1].distinctiveness_rank = 74
    if mode in {"possessive_only", "literal_s"}:
        matches[1].matched_terms = ("s",)
        turn.user_text = ("What happened to the party’s S?"
                          if mode == "literal_s" else "What happened to the party’s ward?")
    if controller_selected:
        turn.graph_context_receipt = receipt.model_copy(update={"native_query": None})
        document = RetrievalCandidate(
            handle=native_corpus.native_full_document_handle(catalogs[0].catalog_sha256),
            label="Full recap", kind="Explicit full-document read",
        )
        offered = [*candidates, document]
        monkeypatch.setattr(native_corpus, "request_source_discovery_enabled", lambda *_: False)
        assert nav._scoped_offers(offered, None) == tuple(offered)
        ranked = nav._scoped_offers(offered, search)
        assert ranked[:-1] == tuple(candidates[:1] if mode == "possessive_only" else candidates)
        assert ranked[-1].handle == "expand"
        nav._expanded = lambda: True
        assert nav._scoped_offers(offered, search) == tuple(offered)
        return
    expected = {candidates[0].handle, "expand"}
    assert {row.handle for row in nav._scoped_offers(candidates, search)} == expected
    monkeypatch.setattr(native_corpus, "request_source_discovery_enabled", lambda *_: False)
    assert {row.handle for row in nav._scoped_offers(candidates, search)} == expected
    nav._selected_keywords = lambda: {"unmatched"}
    assert {row.handle for row in nav._scoped_offers(candidates, search)} == expected
    nav._expanded = lambda: True
    assert nav._scoped_offers(candidates, search) == tuple(candidates)


def test_expansion_resolves_exact_scope_only_when_an_expansion_was_selected(monkeypatch):
    from types import SimpleNamespace
    from application_state.agent_conversation import native_retrieval

    selected = native_retrieval.NativeRetrievalSelectedV2.model_construct(
        operation="select_candidates", selected_handles=["native-body:section"],
    )
    turn = SimpleNamespace(graph_context_execution=SimpleNamespace(events=[selected]))
    seen = []

    def exact_handle(value):
        seen.append(value)
        return "native-corpus-expand:current"

    monkeypatch.setattr(native_retrieval, "source_expansion_handle", exact_handle)
    assert not native_retrieval.source_expansion_selected(turn)
    assert not seen
    selected.selected_handles = ["native-corpus-expand:stale"]
    assert not native_retrieval.source_expansion_selected(turn)
    selected.selected_handles = ["native-corpus-expand:current"]
    assert native_retrieval.source_expansion_selected(turn)
    assert seen == [turn, turn]


@pytest.mark.parametrize("question,preferred", [
    ("This page is going to be a timeline of the player character Stafl, retrieve the first several session and summarize Stafl's impact", {"three", "five", "stale", "unknown"}),
    ("Summarize the first three sessions", {"three", "stale", "unknown"}),
    ("Compare the first several sessions with later ones", None),
    ("Summarize the first several sessions and session 29", {"three", "five", "later", "stale", "unknown"}),
    ("Summarize the first three sessions and tell me what Stafl is doing now", None),
    ("What happened to Stafl?", None),
])
def test_opening_session_scope_is_a_reversible_hint(question, preferred):
    rows = {
        "three": display(session="session-3"),
        "five": display(session="session-5"),
        "six": display(session="session-6"),
        "later": display(campaign="longmont-c2", session="session-29"),
        "stale": display(session="session-29"),
        "unknown": display(session=None),
    }
    rows["stale"]["origin_matches_current_metadata"] = False
    assert preferred_source_pairs(question, rows) == preferred
    assert post_cutoff_source_pairs(question, rows) == set()
    assert post_cutoff_source_pairs("As of session 5, what did we know?", rows) == {"six", "later"}


@pytest.mark.parametrize('mode', ['ordinary', 'named', 'opened', 'cutoff'])
@pytest.mark.parametrize('selected_keyword', [False, True])
def test_opening_session_navigation_offers_early_recaps_and_expands_to_later(monkeypatch, mode, selected_keyword):
    """Exercise the source navigator's real offer boundary, not only its hint helper."""
    from types import SimpleNamespace as Row
    from application_state.agent_conversation import native_corpus
    from application_state.agent_conversation.jev_retrieval_contract import RetrievalCandidate
    from application_state.agent_conversation.native_context import SurfaceNativeContextReceiptV1
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation

    pairs = [(f'artifact-{number}',f'revision-{number}') for number in (1,3,5,12,29)]
    receipt = SurfaceNativeContextReceiptV1.model_construct(native_query=Row(episode_campaign_focus=None,named_recap_bound=None))
    turn = Row(graph_context_receipt=receipt, user_text='Summarize the first several session for the player character.',
        graph_context_execution=Row(events=(), policy=Row(action=None)))
    nav = NativeBodyNavigation.__new__(NativeBodyNavigation)
    nav.adapter = Row(fence=Row(turn=turn))
    nav._source_display = {pair:display('campaign-c1',f'session-{number}') for pair,number in zip(pairs,(1,3,5,12,29))}
    if mode in {'named','cutoff'}:
        nav._source_display[pairs[3]]['label']='The Siege of Amber'
        turn.user_text+=' Include The Siege of Amber.'
    if mode=='cutoff':turn.user_text='As of session 5, '+turn.user_text
    if mode=='opened':
        source=Row(artifact=Row(source_artifact_id=pairs[3][0]),revision=Row(source_revision_id=pairs[3][1]))
        turn.graph_context_execution.events=(native_corpus.NativeAuthoredSourceReadV1.model_construct(catalog=Row(source=source)),)
    nav._direct_sources = {}; nav._source_choices = lambda: {}; nav.expansion_handle = lambda:'expand'
    nav._expanded = lambda:False; nav._selected_keywords = lambda:{'player'} if selected_keyword else set()
    monkeypatch.setattr(native_corpus,'request_source_discovery_enabled',lambda *_:True)
    catalogs,matches,candidates=[],[],[]
    for index,pair in enumerate(pairs):
        digest,section=str(index)*64,'a'*64
        catalogs.append(Row(catalog_sha256=digest,sections=(Row(section_id=section),),
            source=Row(artifact=Row(source_artifact_id=pair[0]),revision=Row(source_revision_id=pair[1]))))
        matches.append(Row(catalog_sha256=digest,section_id=section,matched_terms=('siege',) if index==3 else ('player','character'),distinctiveness_rank=1))
        candidates.append(RetrievalCandidate(handle=native_corpus.native_body_handle(digest,section),label=pair[0],kind='Exact source section'))
    search=Row(catalogs=catalogs,matches=matches)
    expected={row.handle for row in candidates[:3]}
    if mode!='cutoff':expected.add('expand')
    if mode in {'named','opened'}:expected.add(candidates[3].handle)
    assert {row.handle for row in nav._scoped_offers(candidates,search)}==expected
    nav._expanded=lambda:True
    assert nav._scoped_offers(candidates,search)==tuple(candidates[:3] if mode=='cutoff' else candidates)


@pytest.mark.parametrize('question,opened,expected', [
    ('Summarize the first three sessions and The Siege of Amber',set(),{'early','named'}),
    ('Summarize the first three sessions',{'named'},{'early','named'}),
    ('Summarize the first three sessions and session 2',{'named'},{'early','named'}),
])
def test_opening_scope_preserves_explicit_named_or_opened_later_sources(question,opened,expected):
    rows={'early':display(session='session-2'),'named':display(session='session-12'),'other':display(session='session-29')}
    rows['named']['label']='The Siege of Amber'
    assert preferred_source_pairs(question,rows,opened_reference_pairs=opened)==expected


@pytest.mark.parametrize('mode',['no-early-named','focus-named','focus-opened'])
def test_opening_navigation_keeps_explicit_source_through_all_heuristic_narrowing(monkeypatch,mode):
    from types import SimpleNamespace as Row
    from application_state.agent_conversation import native_corpus
    from application_state.agent_conversation.jev_retrieval_contract import RetrievalCandidate
    from application_state.agent_conversation.native_context import SurfaceNativeContextReceiptV1
    from application_state.agent_conversation.native_plan_assertions import NativeEpisodeCampaignFocusV1
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation

    early=('early','rev-early'); later=('later','rev-later'); other=('other','rev-other')
    focus=(NativeEpisodeCampaignFocusV1(predecessor_id='before',successor_id='after',relationship_id='edge',
        source_artifact_id=early[0],source_revision_id=early[1]) if mode.startswith('focus') else None)
    receipt=SurfaceNativeContextReceiptV1.model_construct(native_query=Row(episode_campaign_focus=focus,named_recap_bound=None))
    question='Summarize the first three sessions'
    if mode.endswith('named'):question+=' and the siege of amber'
    events=()
    if mode=='focus-opened':
        source=Row(artifact=Row(source_artifact_id=later[0]),revision=Row(source_revision_id=later[1]))
        events=(native_corpus.NativeAuthoredSourceReadV1.model_construct(catalog=Row(source=source)),)
    turn=Row(graph_context_receipt=receipt,user_text=question,graph_context_execution=Row(events=events, policy=Row(action=None)))
    nav=NativeBodyNavigation.__new__(NativeBodyNavigation);nav.adapter=Row(fence=Row(turn=turn))
    early_display=display('campaign-c1','session-2')
    if mode=='no-early-named':early_display['status']='unavailable'
    later_display=display('campaign-c2','session-12');later_display['label']='The Siege of Amber'
    nav._source_display={early:early_display,later:later_display,other:display('campaign-c1','session-20')}
    nav._direct_sources={};nav._source_choices=lambda:{};nav.expansion_handle=lambda:'expand'
    nav._expanded=lambda:False;nav._selected_keywords=lambda:set()
    monkeypatch.setattr(native_corpus,'request_source_discovery_enabled',lambda *_:True)
    catalogs=[];matches=[];candidates=[]
    for index,pair in enumerate((early,later,other)):
        digest,section=str(index)*64,'a'*64
        catalogs.append(Row(catalog_sha256=digest,sections=(Row(section_id=section),),
            source=Row(artifact=Row(source_artifact_id=pair[0]),revision=Row(source_revision_id=pair[1]))))
        matches.append(Row(catalog_sha256=digest,section_id=section,matched_terms=('unrelated',) if pair==later else ('first','three','sessions'),distinctiveness_rank=3))
        candidates.append(RetrievalCandidate(handle=native_corpus.native_body_handle(digest,section),label=pair[0],kind='Exact source section'))
    offers=nav._scoped_offers(candidates,Row(catalogs=catalogs,matches=matches))
    assert candidates[1].handle in {row.handle for row in offers}


def test_opening_sessions_reach_actual_offered_navigation_with_admitted_sources(lane, monkeypatch):
    """Catalog membership and ordinary offers retain opening recaps before later ones."""
    from types import SimpleNamespace as Row
    from uuid import uuid4

    from application_state.agent_conversation import native_corpus as bodies
    from application_state.agent_conversation.native_context import SurfaceNativeContextReceiptV1
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import prepare_native_source_context
    from apps.live_control_server.services import native_source_display
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation
    from tests.test_native_corpus_source_access import GM, admit, capture

    source_lane = lane
    body = '# Introduction\nThe party arrives.\n# Session notes\nStafl helps the party.\n'
    source_numbers = {}
    for number in (1, 3, 5, 12, 29):
        admitted = admit(source_lane, f'session-{number}', body=body)
        source_numbers[admitted.source_artifact_id] = number

    def metadata(items, world_id):
        assert world_id == 'managed'
        return [display(session=item.origin.object_id) for item in items]

    monkeypatch.setattr(native_source_display, 'source_display_metadata', metadata)
    snapshot = capture(source_lane)
    catalogs = tuple(bodies.build_native_body_catalog(snapshot.authority, member, body)
        for member in snapshot.members)
    grant = bodies.NativeBodySearchAuthorizedV1(event_id=uuid4(), sequence=0,
        provider_attempt_id=uuid4(), context_receipt_sha256='a'*64,
        execution_policy_sha256='b'*64, authority=snapshot.authority, query_sha256='c'*64)
    observed = bodies.NativeBodySearchObservedV1(event_id=uuid4(), sequence=1,
        authorization_event_id=grant.event_id, catalogs=catalogs,
        matches=tuple(bodies.NativeBodySectionMatchV1(catalog_sha256=catalog.catalog_sha256,
            section_id=section.section_id, matched_terms=('stafl',))
            for catalog in catalogs for section in catalog.sections), unavailable_source_count=0)
    receipt = SurfaceNativeContextReceiptV1.model_construct(source_authority=snapshot.authority,
        assembled_input=None, native_query=Row(episode_campaign_focus=None, named_recap_bound=None))
    turn = Row(user_text="This page is going to be a timeline of the player character Stafl, retrieve the first several session and summarize Stafl's impact",
        graph_context_receipt=receipt, graph_context_execution=Row(events=(grant, observed), policy=Row(action=None)))
    context = prepare_native_source_context(managed_world_id='managed', principal=GM,
        repository=source_lane.repo, resolve_identity=lambda _: source_lane.bound)
    nav = NativeBodyNavigation(Row(fence=Row(turn=turn), native_corpus_context=context))
    monkeypatch.setattr(nav, 'expansion_handle', lambda: 'expand')
    monkeypatch.setattr(nav, '_expanded', lambda: False)
    early = {bodies.native_body_handle(catalog.catalog_sha256, section.section_id)
        for catalog in catalogs if source_numbers[catalog.source.artifact.source_artifact_id] in (1, 3, 5)
        for section in catalog.sections}
    late = {bodies.native_body_handle(catalog.catalog_sha256, section.section_id)
        for catalog in catalogs if source_numbers[catalog.source.artifact.source_artifact_id] in (12, 29)
        for section in catalog.sections}
    offered = {row.handle for row in nav.offered()}
    assert early and early <= offered
    assert late and late.isdisjoint(offered)
    assert 'expand' in offered
    monkeypatch.setattr(nav, '_expanded', lambda: True)
    assert late <= {row.handle for row in nav.offered()}
