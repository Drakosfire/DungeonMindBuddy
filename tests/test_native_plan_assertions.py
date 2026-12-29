"""Real Core/WK and ordinary Plan HTTP, with provider-free transport boundaries."""
from dataclasses import replace
from types import SimpleNamespace
from uuid import uuid4
import json
from hashlib import sha256
from dungeonmind.application.vnext import publish_native_text_source_evidence, publish_native_source_evidence_extension, open_admitted_native_text
from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1, NativeSourceEvidenceExtensionV1
import pytest

from tests.test_source_statements import make_lane, GM, BODY, wk, transport, NOW
from tests.test_native_plan_statements import bound
from tests.application_state.test_native_plan_statements import native_read_admission_probes as native_read_admission_probes
from graph_memory.vnext.domain_runtime import dungeonbuddy_world_domain_contract, dungeonbuddy_dnd5e_custom_predicate_profile
from apps.live_control_server.services.native_graph_reads import prepare_query, read_selected
from application_state.agent_conversation.native_plan_assertions import NativePlanAssertionReadAuthorizedV1
from application_state.agent_conversation.native_plan_assertions import POLICY as NATIVE_ANSWER_POLICY


@pytest.fixture
def lane(application_state_dsn, tmp_path, monkeypatch):
    return make_lane(tmp_path, monkeypatch, narrow=True)


def publish(lane, *, qualified=False, extra_name=None):
    meta = replace(lane.meta, claim_mode='dungeonbuddy.claim:belief', epistemic_basis='speculative', standing='provisional') if qualified else lane.meta
    runtime = transport.runtime(lane.repo, dungeonbuddy_world_domain_contract(),
        dungeonbuddy_dnd5e_custom_predicate_profile(), now=NOW, operation_id='ordinary-native-assertion-test')
    return runtime.commit_prepared_change(runtime.prepare_change(wk.WorldChangeIntent(lane.world.world_id, 'fixture', (
        wk.UseExisting(lane.ids['B'], (wk.CreateFact('account', 'dnd5e:summary', wk.LiteralFactValue('A reports that B fled; uncertain.'), meta),)
            + (() if extra_name is None else (wk.CreateFact('alternative-name','dnd5e:name',wk.LiteralFactValue(extra_name),meta),))),
    ))), confirmed_by=GM.subject)


def admit_unrelated(lane, identity, *, evidence_role="context", passage="An unrelated later session.", rest=""):
    body = passage + rest
    raw = body.encode()
    spans = [dict(client_ref="context", evidence_role=evidence_role, start_byte=0,
                  end_byte=len(passage.encode()), expected_slice_sha256=sha256(passage.encode()).hexdigest())]
    if rest:
        from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import _recap_source_spans
        spans.append(_recap_source_spans(body, raw, sha256(raw).hexdigest())[0])
    return publish_native_text_source_evidence(
        repository=lane.repo, domain_contract=dungeonbuddy_world_domain_contract(),
        semantic_profile=dungeonbuddy_dnd5e_custom_predicate_profile(),
        request=NativeTextSourceAdmissionV1(
            space_id=lane.world.world_id, admission_id=identity,
            expected_parent_revision_id=lane.repo.get_head(lane.world.world_id).head_revision_id,
            created_at=NOW, body_text=body, expected_body_sha256=sha256(raw).hexdigest(),
            source_classification="dungeonbuddy.source:session_recap", authority="primary",
            visibility={"kind":"labels_any", "labels":["dungeonbuddy.visibility:gm"]},
            spans=spans,
        ),
    )


def select_extension_support(lane, *, passage=BODY):
    root = lane.repo.get_native_source_admission_receipt(
        lane.world.world_id, lane.selection.source_admission_id)
    raw = BODY.encode()
    result = publish_native_source_evidence_extension(
        repository=lane.repo, domain_contract=dungeonbuddy_world_domain_contract(),
        semantic_profile=dungeonbuddy_dnd5e_custom_predicate_profile(),
        audience_labels=("dungeonbuddy.visibility:gm",),
        request=NativeSourceEvidenceExtensionV1(
            space_id=lane.world.world_id, extension_id="later-support-span",
            original_admission_id=root.admission_id, source_artifact_id=root.source_artifact_id,
            source_revision_id=root.source_revision_id, expected_body_sha256=sha256(raw).hexdigest(),
            expected_parent_revision_id=lane.repo.get_head(lane.world.world_id).head_revision_id,
            expected_source_authority_epoch=lane.repo.open_native_source_view(lane.world.world_id).epoch,
            created_at=NOW, spans=[dict(client_ref="full-clause", evidence_role="support",
                start_byte=0, end_byte=len(passage.encode()), expected_slice_sha256=sha256(passage.encode()).hexdigest())],
        ),
    )
    lane.meta = replace(lane.meta, evidence_ref_ids=(result.bindings[0].evidence_ref_id,))


def query(lane):
    return prepare_query(lane.world.world_id, 'What did B do?', GM, repository=lane.repo,
        resolve_binding=lambda _: bound(lane), scope_mode='campaign', campaign_id='c1')


def _object_catalog_query():
    from application_state.agent_conversation.native_plan_assertions import (
        NativeGraphQueryV4, NativeObjectMatchV1, NativePlanAssertionMatchV1,
    )
    from application_state.agent_conversation.native_plan_statements import (
        NativePlanQueryAuthorityV1, NativePlanStatementMatchV1,
    )
    authority = NativePlanQueryAuthorityV1(managed_world_id='world', native_world_id='native',
        binding_version=1, revision_id='revision', acquisition_epoch=1,
        domain_ref=dict(authority_id='domain', revision='1', descriptor_sha256='a' * 64),
        profile_ref=dict(authority_id='profile', revision='1', descriptor_sha256='b' * 64),
        scope_mode='world', campaign_id=None)
    membership = (('b', ('B',)), ('shared', ('A', 'B', 'A')), ('a', ('A',)))
    return NativeGraphQueryV4(authority=authority, question='What happened?',
        search_result_sha256='c' * 64, discovered_entity_ids=('A', 'B', 'empty'),
        matches=tuple(NativePlanStatementMatchV1(statement_id='ent:' + name,
            discovered_entity_ids=witnesses, discovery_assertion_ids=('discovery',),
            campaign_id='campaign', logical_source={'kind': 'recap'}, episode='session', label=name)
            for name, witnesses in membership),
        assertion_matches=tuple(NativePlanAssertionMatchV1(assertion_id='assertion:' + name,
            subject_entity_id=witnesses[0], discovered_entity_ids=witnesses,
            assertion_sha256='d' * 64, label=name) for name, witnesses in membership),
        object_matches=tuple(NativeObjectMatchV1(entity_id=identity, label=identity)
            for identity in ('A', 'B', 'empty')), authored_targets=(), status='complete', gap_codes=())


def test_graph_offer_digests_reuse_only_exact_admitted_revision_records(lane, monkeypatch):
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import prepare_native_source_context
    from apps.live_control_server.services import native_graph_reads as graph

    world = lane.world.world_id
    binding = bound(lane)
    source_binding = SimpleNamespace(**vars(binding), provisioning_id=None)

    def prepared_query():
        source = prepare_native_source_context(managed_world_id=world, principal=GM,
            repository=lane.repo, resolve_identity=lambda _: source_binding)
        return source, graph.prepare_query(world, 'What did B do?', GM, source_context=source,
            resolve_binding=lambda _: binding, scope_mode='campaign', campaign_id='c1')[1]

    publish(lane)
    baseline = query(lane)[1]
    calls = []
    contract = graph.assertion_contract
    monkeypatch.setattr(graph, 'assertion_contract', lambda assertion: calls.append(assertion) or contract(assertion))
    graph._revision_offer_digests.cache_clear()

    source, cold = prepared_query()
    assert baseline.model_dump_json() == cold.model_dump_json()
    assert len(calls) == len(cold.assertion_matches) > 0
    calls.clear()
    _, warm = prepared_query()
    assert warm.model_dump_json() == cold.model_dump_json() and not calls

    parsed = source.access.parsed
    record = parsed.get_assertion(cold.assertion_matches[0].assertion_id)
    changed = replace(record, predicate='dnd5e:changed')
    assert graph._offer_digest_for_revision(parsed)(changed) != cold.assertion_matches[0].assertion_sha256
    assert calls == [changed]

    calls.clear()
    admit_unrelated(lane, 'new-revision-graph-offer')
    _, current = prepared_query()
    assert current.authority.revision_id != cold.authority.revision_id
    assert len(calls) == len(current.assertion_matches) > 0


def test_selective_graph_offers_reuse_only_current_admitted_records(lane, monkeypatch):
    from dungeonmind.application.vnext import EntityReadService, SearchReadService
    from graph_memory.vnext.domain_runtime import DungeonBuddyVNextProjectionInput, build_dungeonbuddy_read_context
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import prepare_native_source_context
    from apps.live_control_server.services import native_graph_reads as graph

    publish(lane, qualified=True)
    world = lane.world.world_id
    binding = bound(lane)
    source_binding = SimpleNamespace(**vars(binding), provisioning_id=None)
    source = prepare_native_source_context(managed_world_id=world, principal=GM,
        repository=lane.repo, resolve_identity=lambda _: source_binding)
    read = build_dungeonbuddy_read_context(parsed_revision=source.access.parsed, source_reader=source.access.source_view,
        projection_input=DungeonBuddyVNextProjectionInput(
            world_id=world, revision_id=source.authority.revision_id, role='gm', scope_mode='world',
        ))

    def prepare(source_context):
        return graph.prepare_query(world, 'What did B do?', GM, source_context=source_context,
            resolve_binding=lambda _: binding)[1]

    opened, converted = [], []
    original = graph.assertion_contract

    def convert(assertion):
        converted.append(assertion)
        return original(assertion)

    def get_claims(entity_ids):
        opened.append(tuple(entity_ids))
        return EntityReadService().get_entity_claims(read, entity_ids)

    def selective_source():
        return replace(source, selective_query=SimpleNamespace(
            search_entities=lambda question: SearchReadService().search_entities(read, question),
            get_entity_claims=get_claims, retain_complete_facts=lambda: read,
        ))

    baseline = prepare(source)
    graph._selective_offer_digest.cache_clear()
    monkeypatch.setattr(graph, 'assertion_contract', convert)
    cold = prepare(selective_source())
    assert baseline.model_dump_json() == cold.model_dump_json()
    assert len(converted) == len(cold.assertion_matches) > 0
    initial_records = tuple(converted)
    first_claims = list(opened)
    converted.clear()
    opened.clear()
    warm = prepare(selective_source())
    assert warm.model_dump_json() == cold.model_dump_json()
    assert opened and opened == first_claims
    assert not converted

    record = initial_records[0]
    identity = source.access.parsed.identity
    changed = replace(record, predicate='dnd5e:changed')
    assert graph._selective_offer_digest(identity)(changed) == graph.digest(original(changed))
    assert converted == [changed]
    assert graph._selective_offer_digest(replace(identity, revision_id='rev:next'))(record) == graph.digest(original(record))
    assert converted == [changed, record]
    graph._selective_offer_digest.cache_clear()


@pytest.mark.parametrize('assertion,prefix', [(False, 'ent:'), (True, 'assertion:')])
def test_object_catalog_preserves_global_order_overlap_attempts_and_unknowns(assertion, prefix):
    from application_state.agent_conversation.native_plan_assertions import (
        object_record_catalog, object_record_ids, object_selection_handle,
    )
    q = _object_catalog_query()
    catalog = object_record_catalog(q)
    a, b, empty = (object_selection_handle(q, identity) for identity in ('A', 'B', 'empty'))
    assert tuple(unit.handle for unit in catalog.units) == (a, b, empty)
    assert catalog.record_ids((a,), assertion=assertion) == (prefix + 'shared', prefix + 'a')
    assert catalog.record_ids((b,), assertion=assertion) == (prefix + 'b', prefix + 'shared')
    assert catalog.record_ids((a, b, a), assertion=assertion) == tuple(prefix + n for n in ('b', 'shared', 'a'))
    assert catalog.record_ids((a, b), assertion=assertion, attempted=(prefix + 'shared',)) == (prefix + 'b', prefix + 'a')
    for handles in ((), (empty,), ('native-object:unknown',), ('native-body:unrelated',)):
        assert catalog.record_ids(handles, assertion=assertion) == ()
        assert object_record_ids(q, handles, assertion=assertion) == ()
    assert object_record_ids(q, (a, b), assertion=assertion) == catalog.record_ids((a, b), assertion=assertion)


def test_object_catalog_hashes_once_and_does_not_cache_mutable_query_state(monkeypatch):
    from application_state.agent_conversation.native_plan_assertions import object_record_catalog
    from application_state.agent_conversation.native_plan_statements import NativePlanQueryV1
    q, calls = _object_catalog_query(), []
    original = NativePlanQueryV1.sha256.fget
    monkeypatch.setattr(NativePlanQueryV1, 'sha256', property(lambda value: calls.append(value) or original(value)))
    first = object_record_catalog(q)
    assert len(calls) == 1
    q.matches[0].logical_source['detail'] = 'changed nested value'
    second = object_record_catalog(q)
    assert len(calls) == 2 and second.query_sha256 != first.query_sha256
    assert tuple(unit.statement_ids for unit in first.units) == (('ent:shared', 'ent:a'), ('ent:b', 'ent:shared'), ())


def test_nonobject_selection_does_not_build_or_hash_an_object_catalog(monkeypatch):
    from application_state.agent_conversation.native_plan_assertions import object_record_ids
    from application_state.agent_conversation.native_plan_statements import NativePlanQueryV1
    q = _object_catalog_query()
    monkeypatch.setattr(NativePlanQueryV1, 'sha256', property(lambda _: pytest.fail('Unselected query was hashed')))
    assert object_record_ids(q, ('native-body:section', 'rules:read'), assertion=True) == ()


def test_bulk_object_navigation_keeps_attempted_and_opened_status():
    from application_state.agent_conversation.native_plan_assertions import object_record_catalog
    from apps.live_control_server.services.plan_jev_driver import PlanJevDriver
    q = _object_catalog_query()
    driver = object.__new__(PlanJevDriver)
    driver.adapter = SimpleNamespace(native_query=q)
    driver.native_statement_attempts = set()
    driver.native_assertion_attempts = set()
    units = object_record_catalog(q).units
    assert tuple(c.handle for c in driver._native_object_candidates()) == tuple(u.handle for u in units[:2])
    assert driver._native_object_candidates(examined=True) == ()
    driver.native_statement_attempts = {m.statement_id for m in q.matches}
    driver.native_assertion_attempts = {m.assertion_id for m in q.assertion_matches}
    assert driver._native_object_candidates() == ()
    opened = tuple((family, identity) for family, ids in ((False, units[0].statement_ids), (True, units[0].assertion_ids)) for identity in ids)
    examined = driver._native_object_candidates(examined=True, opened=opened)
    assert tuple(c.handle for c in examined) == tuple(u.handle for u in units[:2])
    assert ': opened;' in examined[0].kind and ': partial;' in examined[1].kind


def grant(context, ids=None):
    return NativePlanAssertionReadAuthorizedV1(event_id=uuid4(), sequence=0, provider_attempt_id=uuid4(),
        query_sha256=context.query.sha256, assertion_ids=ids or tuple(m.assertion_id for m in context.query.assertion_matches))


def test_core_assertions_keep_metadata_and_exact_support_without_summary_wrapper(lane, monkeypatch):
    lane.meta = replace(lane.meta, temporal_scope=wk.TemporalScope(
        kind='domain_ref', schema_term='dungeonbuddy.time:fictional_anchor_v1',
        payload={'episode': 'session-29', 'qualified': True, '_sample': {'_saved': [1, None]}},
    ), domain_metadata=(wk.DomainMetadata.from_json(
        'dungeonbuddy.domain_metadata:world_context_v1', {'uncertain': ['who reported it']}
    ),))
    publish(lane, qualified=True)
    from apps.live_control_server.services import native_graph_reads as native
    original = native.open_admitted_native_text
    def forbidden(*_args):
        pytest.fail('Source opened before selection')
    monkeypatch.setattr(native, 'open_admitted_native_text', forbidden)
    context, result = query(lane)
    assert result.schema_ == 'dmb_native_graph_query_v4' and result.assertion_matches and not result.matches
    assert BODY not in result.model_dump_json() and 'A reports' not in result.model_dump_json()
    monkeypatch.setattr(native, 'open_admitted_native_text', original)
    reads, unavailable = read_selected(context, grant(context), GM)
    assert not unavailable
    account = next(r for r in reads if r.assertion.predicate == 'dnd5e:summary')
    assert account.assertion.metadata.claim_mode == 'dungeonbuddy.claim:belief'
    assert account.assertion.metadata.epistemic_basis == 'speculative'
    assert account.assertion.metadata.standing == 'provisional'
    assert account.assertion.metadata.temporal_scope.payload == {'episode': 'session-29', 'qualified': True, '_sample': {'_saved': [1, None]}}
    assert account.assertion.metadata.domain_metadata[0].payload == {'uncertain': ['who reported it']}
    assert account.spans[0].text == BODY.splitlines(keepends=True)[0]
    assert account.spans[0].start_byte == 0
    with pytest.raises(ValueError, match='not discovered'):
        read_selected(context, grant(context, ('asrt:foreign',)), GM)
    with pytest.raises(ValueError, match='GM authority'):
        read_selected(context, grant(context), replace(GM, role='player'))
    changed = replace(context, resolve_binding=lambda _: SimpleNamespace(binding_version=99))
    with pytest.raises(ValueError, match='binding changed'):
        read_selected(changed, grant(context), GM)
    _, other_campaign = prepare_query(lane.world.world_id, 'B', GM, repository=lane.repo,
        resolve_binding=lambda _: bound(lane), scope_mode='campaign', campaign_id='c2')
    assert not other_campaign.assertion_matches and not other_campaign.universal_absence_claimed


def test_context_only_evidence_is_not_support(application_state_dsn, tmp_path, monkeypatch):
    lane = make_lane(tmp_path, monkeypatch)  # Existing admission is whole-source context.
    publish(lane)
    context, _ = query(lane)
    reads, unavailable = read_selected(context, grant(context), GM)
    assert not reads and set(unavailable) == {m.assertion_id for m in context.query.assertion_matches}


def test_support_materialization_is_once_per_exact_ref_and_never_crosses_invocations(lane, monkeypatch):
    from collections import Counter
    from pydantic import ValidationError
    from apps.live_control_server.services import native_graph_reads as native
    publish(lane, qualified=True)
    context, _ = query(lane)
    original = native.open_admitted_native_text
    opens = Counter()
    def counted(access, ref):
        opens[ref] += 1
        return original(access, ref)
    monkeypatch.setattr(native, 'open_admitted_native_text', counted)
    first, missing = read_selected(context, grant(context), GM)
    assert first and not missing
    refs = [span.evidence_ref_id for row in first for span in row.spans]
    assert len(refs) > len(set(refs))  # Real shared support, not a vacuous fixture.
    assert opens == Counter({ref: 1 for ref in refs})
    assert first[0].spans[0].model_config['frozen'] is True
    with pytest.raises(ValidationError):
        first[0].spans[0].text = 'Changed through an aliased response'
    second, missing = read_selected(context, grant(context), GM)
    assert not missing and second == first
    assert opens == Counter({ref: 2 for ref in refs})
    admit_unrelated(lane, 'new-source-between-batches')
    newer, _ = query(lane)
    assert newer.pinned[1].source_view.epoch > context.pinned[1].source_view.epoch
    third, missing = read_selected(newer, grant(newer), GM)
    assert not missing and third == first
    assert opens == Counter({ref: 3 for ref in refs})
    with pytest.raises(ValueError, match='GM authority'):
        read_selected(newer, grant(newer), replace(GM, role='player'))
    assert opens == Counter({ref: 3 for ref in refs})


def install_passage_reader(monkeypatch, view_type, requested):
    import re
    from types import SimpleNamespace
    from dungeonmind.application.vnext.ports import StoredNativeSpanTerms, StoredNativeTextSpan

    def load(view, keys, allow, reserve_transfer=None, reuse_transfer=None):
        passages = []
        complete = True
        for key in keys:
            artifact, revision, span = key
            source = view.get_native_text_source(
                source_artifact_id=artifact, source_revision_id=revision, span_id=span,
            )
            if source is None:
                complete = False
                continue
            proof = source.span_proof
            if not allow(key, source.source_artifact, source.source_revision, proof):
                continue
            body = source.body_bytes
            if proof.start_byte == 0 and proof.end_byte == len(body):
                complete = False
                continue
            retained = reuse_transfer(source.source_artifact, source.source_revision, proof, len(body)) if reuse_transfer else None
            if retained is None and reserve_transfer is not None and not reserve_transfer(
                    source.source_artifact, source.source_revision, proof, len(body)):
                complete = False
                continue
            passages.append(StoredNativeTextSpan(
                source.source_revision.content_sha256,
                retained if retained is not None else body[proof.start_byte:proof.end_byte],
                proof, source.authority_epoch, len(body),
            ))
        return tuple(passages), complete

    def batch(view, keys, *, allow, transfer_waves, reserve_transfer=None, reuse_transfer=None):
        assert transfer_waves == 4
        requested.append(keys)
        return load(view, keys, allow, reserve_transfer, reuse_transfer)

    def match_terms(view, keys, *, allow, terms, transfer_waves):
        assert transfer_waves in (1, 4)
        passages, complete = load(view, keys, allow)
        requested_terms = set(terms)
        return tuple(
            StoredNativeSpanTerms(
                passage.content_sha256, passage.span_proof, passage.authority_epoch,
                passage.body_size, tuple(sorted(requested_terms.intersection(
                    word.casefold() for word in re.findall(r'\w+', passage.span_bytes.decode())
                ))),
            )
            for passage in passages
        ), complete

    monkeypatch.setattr(view_type, 'read_native_evidence_spans', batch, raising=False)
    monkeypatch.setattr(view_type, 'read_native_evidence_terms', match_terms, raising=False)

    def span_metadata(view, keys):
        rows = []
        for artifact, revision, span in keys:
            source = view.get_native_text_source(
                source_artifact_id=artifact, source_revision_id=revision, span_id=span,
            )
            rows.append(None if source is None else SimpleNamespace(
                artifact=source.source_artifact, revision=source.source_revision, epoch=source.authority_epoch,
                proof=source.span_proof, body_size=len(source.body_bytes),
            ))
        return tuple(rows)

    monkeypatch.setattr(view_type, 'get_native_span_metadata', span_metadata, raising=False)


def test_graph_first_page_assertion_keeps_coverage_after_reclaim(lane, monkeypatch):
    from application_state.agent_conversation.native_plan_assertions import NativePlanAssertionReadObservedV1
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import NativeRecapTransferBudget

    publish(lane, qualified=True)
    context, _ = query(lane)
    access = context.pinned[1]
    install_passage_reader(monkeypatch, type(access.source_view), [])
    budget = NativeRecapTransferBudget(lambda: access)
    auth = grant(context)
    reads, missing = read_selected(context, auth, GM, reserve_transfer=budget)
    assert reads and not missing
    before = dict(budget._charged)
    assert before and read_selected(context, auth, GM, reserve_transfer=budget) == (reads, missing)
    assert budget._charged == before
    event = NativePlanAssertionReadObservedV1(event_id=uuid4(), sequence=1, authorization_event_id=auth.event_id,
        reads=reads, unavailable_assertion_ids=(), status="complete")
    reclaimed = NativeRecapTransferBudget(lambda: access)
    reclaimed.restore_checkpoint(SimpleNamespace(events=(event,)))
    span = reads[0].spans[0]
    ref = access.parsed.get_evidence(span.evidence_ref_id)
    source = access.source_view.get_native_text_source(source_artifact_id=span.source_artifact_id,
        source_revision_id=span.source_revision_id, span_id=ref.source_span_ref_id)
    remainder = SimpleNamespace(start_byte=span.end_byte, end_byte=len(source.body_bytes))
    assert 0 < remainder.start_byte < remainder.end_byte
    assert reclaimed.reuse_transfer is None
    for allowance in (budget, reclaimed):
        assert not allowance.reserve(source.source_artifact, source.source_revision, remainder, remainder.end_byte)


def test_exact_text_batch_opens_one_ordered_unique_set_per_grant(lane, monkeypatch):
    from apps.live_control_server.services import native_graph_reads as native

    publish(lane, qualified=True)
    context, _ = query(lane)
    authorization = grant(context)
    expected, unavailable = read_selected(context, authorization, GM)
    assert expected and not unavailable
    requested = []
    install_passage_reader(monkeypatch, type(context.pinned[1].source_view), requested)

    def unexpected_single(*args):
        raise AssertionError('available spans must come from the batch')

    monkeypatch.setattr(native, 'open_admitted_native_text', unexpected_single)
    assert read_selected(context, authorization, GM) == (expected, unavailable)
    assert len(requested) == 1
    assert [key[2] for key in requested[0]] == list(dict.fromkeys(
        context.pinned[1].parsed.get_evidence(span.evidence_ref_id).source_span_ref_id
        for row in expected for span in row.spans
    ))


def test_exact_batch_failure_refuses_without_reopening_individual_supports(lane, monkeypatch):
    from apps.live_control_server.services import native_graph_reads as native
    from dungeonmind.domain.errors import PersistenceUnavailableError

    original_ref = lane.meta.evidence_ref_ids[0]
    select_extension_support(lane)
    lane.meta = replace(lane.meta, evidence_ref_ids=(original_ref, lane.meta.evidence_ref_ids[0]))
    publish(lane, qualified=True)
    context, _ = query(lane)
    reads, _ = read_selected(context, grant(context), GM)
    account = next(row for row in reads if row.assertion.predicate == 'dnd5e:summary')
    authorization = grant(context, ids=(account.assertion.assertion_id,))
    first, later = (item.evidence_ref_id for item in account.spans)
    attempts = []

    def failed_batch(access, identities, *, transfer_waves, reserve_transfer):
        assert identities == (first, later) and transfer_waves == 4
        assert reserve_transfer is None
        attempts.append(identities)
        raise PersistenceUnavailableError('later span source failed')

    monkeypatch.setattr(type(context.pinned[1].source_view), 'read_native_evidence_spans',
                        lambda *_: None, raising=False)
    monkeypatch.setattr(native, 'open_admitted_native_evidence_spans', failed_batch)
    monkeypatch.setattr(native, 'open_admitted_native_text',
                        lambda *_: pytest.fail('a refused batch must not reopen full sources'))
    with pytest.raises(PersistenceUnavailableError, match='later span source failed'):
        read_selected(context, authorization, GM)
    assert len(attempts) == 1


@pytest.mark.parametrize('recap', [False, True])
@pytest.mark.parametrize('bounded', [False, True])
def test_refused_whole_support_only_reopens_for_history(lane, monkeypatch, recap, bounded):
    from apps.live_control_server.services import native_graph_reads as native

    if recap:
        receipt = admit_unrelated(lane, 'fixture:whole-recap', evidence_role='support')
        lane.meta = replace(lane.meta, evidence_ref_ids=(receipt.bindings[0].evidence_ref_id,))
    else:
        select_extension_support(lane)
    publish(lane)
    context, result = query(lane)
    account, = [m for m in result.assertion_matches if m.label.endswith('dnd5e:summary')]
    if bounded:
        install_passage_reader(monkeypatch, type(context.pinned[1].source_view), [])
    original = native.open_admitted_native_text
    fallback = []

    def record_full(access, identity):
        fallback.append(identity)
        return original(access, identity)

    monkeypatch.setattr(native, 'open_admitted_native_text', record_full)
    reads, unavailable = read_selected(
        context, grant(context, ids=(account.assertion_id,)), GM,
        reserve_transfer=None if bounded else lambda *_: False,
    )
    assert not reads and unavailable == (account.assertion_id,)
    assert not fallback
    from apps.live_control_server.services.native_statement_clause_reads import _reopen_record
    historical = _reopen_record(
        context, grant(context, ids=(account.assertion_id,)), account.assertion_id, GM,
        assertion=True,
    )
    assert historical.spans[0].text
    assert fallback == list(lane.meta.evidence_ref_ids)


def test_omitted_proper_nonrecap_support_cannot_reopen_a_body(lane, monkeypatch):
    from apps.live_control_server.services import native_graph_reads as native
    from dungeonmind.application.vnext import NativeTextPassageBatch, list_admitted_native_text_sources

    publish(lane, qualified=True)
    context, _ = query(lane)
    authorization = grant(context)
    install_passage_reader(monkeypatch, type(context.pinned[1].source_view), [])
    accepted, unavailable = read_selected(context, authorization, GM)
    assert accepted and not unavailable
    ids = tuple(dict.fromkeys(span.evidence_ref_id for row in accepted for span in row.spans))
    catalog = list_admitted_native_text_sources(context.pinned[1], evidence_ref_ids=ids)
    assert catalog.complete and catalog.sources
    assert all(source.source_artifact.source_classification != 'dungeonbuddy.source:session_recap'
               for source in catalog.sources)
    monkeypatch.setattr(native, 'open_admitted_native_evidence_spans',
                        lambda _, ids, **kwargs: NativeTextPassageBatch((None,) * len(ids), False))
    monkeypatch.setattr(native, 'open_admitted_native_text',
                        lambda *_: pytest.fail('Omitted proper span reached a whole-body open'))
    assert read_selected(context, authorization, GM) == ((), authorization.assertion_ids)


def test_support_materialization_keeps_distinct_spans_from_the_same_source(lane, monkeypatch):
    from collections import Counter
    from apps.live_control_server.services import native_graph_reads as native
    original_ref = lane.meta.evidence_ref_ids[0]
    select_extension_support(lane)
    lane.meta = replace(lane.meta, evidence_ref_ids=(original_ref, lane.meta.evidence_ref_ids[0]))
    publish(lane, qualified=True)
    context, _ = query(lane)
    original = native.open_admitted_native_text
    opens = Counter()
    def counted(access, ref):
        opens[ref] += 1
        return original(access, ref)
    monkeypatch.setattr(native, 'open_admitted_native_text', counted)
    reads, missing = read_selected(context, grant(context), GM)
    assert reads and not missing
    account = next(row for row in reads if row.assertion.predicate == 'dnd5e:summary')
    assert len(account.spans) == 2
    assert len({span.source_artifact_id for span in account.spans}) == 1
    assert {span.text for span in account.spans} == {BODY, BODY.splitlines(keepends=True)[0]}
    assert all(count == 1 for count in opens.values())


def test_support_materialization_retries_unavailable_without_skipping_assertion_checks(lane, monkeypatch):
    from collections import Counter
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceAccessV1
    from apps.live_control_server.services import native_graph_reads as native
    publish(lane)
    context, _ = query(lane)
    target = lane.meta.evidence_ref_ids[0]
    original = native.open_admitted_native_text
    check = native.EvidenceReadService.get_assertions_evidence
    opens = Counter()
    checked = []
    def unavailable_once(access, ref):
        opens[ref] += 1
        if ref == target and opens[ref] == 1:
            return NativeTextSourceAccessV1(status='unavailable')
        return original(access, ref)
    def checked_assertions(service, read_context, identities):
        checked.append(tuple(identities))
        return check(service, read_context, identities)
    monkeypatch.setattr(native, 'open_admitted_native_text', unavailable_once)
    monkeypatch.setattr(native.EvidenceReadService, 'get_assertions_evidence', checked_assertions)
    authorization = grant(context)
    reads, missing = read_selected(context, authorization, GM)
    assert checked == [tuple(authorization.assertion_ids)]
    assert len(missing) == 1 and reads and opens[target] == 2
    assert tuple(row.assertion.assertion_id for row in reads) == tuple(
        identity for identity in authorization.assertion_ids if identity not in missing)


def test_support_materialization_propagates_integrity_failure_and_next_batch_reopens(lane, monkeypatch):
    from dungeonmind.application.vnext.errors import NativeTextSourceAccessIntegrityError
    from apps.live_control_server.services import native_graph_reads as native
    publish(lane)
    context, _ = query(lane)
    original = native.open_admitted_native_text
    calls = []
    def fail_once(access, ref):
        calls.append(ref)
        if len(calls) == 1:
            raise NativeTextSourceAccessIntegrityError('synthetic immutable body corruption')
        return original(access, ref)
    monkeypatch.setattr(native, 'open_admitted_native_text', fail_once)
    with pytest.raises(NativeTextSourceAccessIntegrityError):
        read_selected(context, grant(context), GM)
    assert len(calls) == 1
    reads, missing = read_selected(context, grant(context), GM)
    assert reads and not missing and calls[0] in calls[1:]


def test_support_materialization_does_not_authorize_a_later_changed_assertion(lane, monkeypatch):
    from apps.live_control_server.services import native_graph_reads as native
    publish(lane)
    context, _ = query(lane)
    original = native.assertion_contract
    source_open = native.open_admitted_native_text
    contracts = []
    opened = []
    before_fault = []
    def open_support(access, ref):
        opened.append(ref)
        return source_open(access, ref)
    def changed_assertion(value):
        parsed = original(value)
        contracts.append(parsed.assertion_id)
        if len(contracts) == 2:
            before_fault.extend(opened)
            return parsed.model_copy(update={'subject_entity_id': 'foreign-subject'})
        return parsed
    monkeypatch.setattr(native, 'open_admitted_native_text', open_support)
    monkeypatch.setattr(native, 'assertion_contract', changed_assertion)
    with pytest.raises(ValueError, match='changed after discovery'):
        read_selected(context, grant(context), GM)
    assert len(contracts) == 2
    assert before_fault and opened == before_fault


def _ordinary_native_case(
        lane, tmp_path, monkeypatch, qualified, unavailable, advancement, failure, mixed, native_read_admission_probes, authoring=False, authored=False, authored_source=None, plan_operation=None, extra_name=None, related_page=False, connected_review=False, connected_mutation=None, prospective=False, opening_accounting_probe=False, pdf_region=None, synthetic_guest=False, recovery_dsn=None, saved_page_only=False, different_saved_source=None, anchored=None, two_saved_pages=False, writer_interruption=None, cite_review=False, repeated_gap=False):
    import httpx2
    from hashlib import sha256
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from apps.live_control_server.routes import agent
    from apps.live_control_server.services import native_graph_reads as native_query
    from apps.live_control_server.services import native_graph_reads as native_reads
    from apps.live_control_server.services import managed_world_graph_projection as managed, plan_jev_harness
    from apps.live_control_server.services.plan_jev_harness import PlanJevHarness
    from tests.test_agent_turn_service import _pinned_plan_request, _pinned_plan_work
    from tests.test_plan_jev_writer import WriterWire
    from application_state.agent_conversation import AgentConversationService, types as t
    from application_state.agent_conversation.native_execution import NativeWriterAuthorizedV1
    opening_dispatches = []
    if plan_operation is not None:
        from apps.live_control_server.services.plan_jev_dispatch import PlanJevDispatch
        requested_work = PlanJevDispatch.requested_work
        def retain_opening(cls, *args, **kwargs):
            dispatch = requested_work(*args, **kwargs)
            opening_dispatches.append(dispatch)
            return dispatch
        monkeypatch.setattr(PlanJevDispatch, 'requested_work', classmethod(retain_opening))
    opening_accounting_checked = []
    opening_entry_checked = []
    if opening_accounting_probe:
        from application_state.agent_conversation import plan_jev_decision
        from application_state.agent_conversation.native_retrieval import NativePlanOpeningAuthorizedV1
        verify_input_records = plan_jev_decision.verify_input_records
        def verify_accounting(receipt, execution, auth, proof, **kwargs):
            if type(auth) is NativePlanOpeningAuthorizedV1:
                for changed in ({'input_tokens': 1}, {'input_accounting_kind': 'exact_token_count'}):
                    with pytest.raises(ValueError, match='Opening SDK accounting'):
                        verify_input_records(receipt, execution, auth.model_copy(update=changed), proof, **kwargs)
                opening_accounting_checked.append(auth.provider_attempt_id)
            return verify_input_records(receipt, execution, auth, proof, **kwargs)
        monkeypatch.setattr(plan_jev_decision, 'verify_input_records', verify_accounting)
        original_outcome = AgentConversationService.record_provider_outcome
        def guarded_entry(service, world_id, conversation_id, turn_id, **kwargs):
            expected = kwargs.get('opening_authorization')
            if expected is not None:
                from application_state.errors import ApplicationStateValidationError
                # The opening now lives in the append-only checkpoint. Challenge
                # the SDK side of the exact binding without modifying its root.
                for field, changed in (('input_tokens', 1), ('envelope_sha256', 'f' * 64)):
                    forged = expected.model_copy(update={field: changed})
                    with pytest.raises(ApplicationStateValidationError, match='Opening SDK entry'):
                        original_outcome(service, world_id, conversation_id, turn_id,
                                         **dict(kwargs, opening_authorization=forged))
                missing = dict(kwargs)
                missing.pop('opening_authorization')
                with pytest.raises(ApplicationStateValidationError, match='Opening SDK entry'):
                    original_outcome(service, world_id, conversation_id, turn_id, **missing)
                opening_entry_checked.append(type(expected))
            return original_outcome(service, world_id, conversation_id, turn_id, **kwargs)
        monkeypatch.setattr(AgentConversationService, 'record_provider_outcome', guarded_entry)
    view = type(lane.repo.open_native_source_view(lane.world.world_id))
    if not hasattr(view, "read_native_evidence_spans"):
        from tests.test_native_direct_source_selection import install_recap_passage_reader
        install_recap_passage_reader(monkeypatch, view, [])
    if advancement == 'extension':
        select_extension_support(lane, passage=BODY.splitlines()[0])
    publish(lane, qualified=qualified, extra_name=extra_name)
    if advancement:
        admit_unrelated(lane, 'before-query')
    world = lane.world.world_id
    if synthetic_guest:
        from apps.live_control_server.services import hosted_native_graph_access as access
        principal = access.HostedGuestGraphPrincipal(subject='hosted_guest', role='gm', auth_method='hosted_guest',
            managed_world_id=world, session_id='synthetic', request=SimpleNamespace())
        guarded = []
        guest_service = AgentConversationService(authorize_transaction=lambda conn, *, read_only: guarded.append(read_only))
        monkeypatch.setattr(agent, '_conversation_service', lambda _request: guest_service)
        monkeypatch.setattr(access, 'conversation_graph_principal', lambda _request, world_id, **_kw: principal if world_id == world else pytest.fail('foreign World'))
        monkeypatch.setattr(access, 'require_explorer_access', lambda _principal, world_id: None if world_id == world else pytest.fail('foreign World'))
        monkeypatch.setattr(access, 'require_guest_read_access', lambda _principal, world_id: None if world_id == world else pytest.fail('foreign World'))
    binding = SimpleNamespace(managed_world_id=world,native_world_id=world,binding_version=1,provisioning_id=None)
    monkeypatch.setattr(managed, 'resolve_managed_source_identity', lambda _: binding)
    monkeypatch.setattr(native_query, 'resolve_managed_world_binding', lambda _: binding)
    monkeypatch.setattr('apps.live_control_server.services.agent_graph_policy.resolve_agent_graph_openai_inference',
        lambda **_: ('openai-api','gpt-6-luna','https://api.openai.com/v1'))
    related_page = related_page or connected_review
    source_quote = 'B fled through the south gate before dawn.'
    if two_saved_pages:
        body = f'# South gate\n\n{source_quote}\n\n# East stair\n\nThe lantern was out.\n'
        raw = body.encode()
        publish_native_text_source_evidence(
            repository=lane.repo, domain_contract=dungeonbuddy_world_domain_contract(),
            semantic_profile=dungeonbuddy_dnd5e_custom_predicate_profile(),
            request=NativeTextSourceAdmissionV1(
                space_id=world, admission_id='plan-mixed-saved-page-source',
                expected_parent_revision_id=lane.repo.get_head(world).head_revision_id,
                created_at=NOW, body_text=body, expected_body_sha256=sha256(raw).hexdigest(),
                source_classification='dungeonbuddy.source:worldbuilding', authority='primary',
                visibility={'kind': 'labels_any', 'labels': ['dungeonbuddy.visibility:gm']},
                spans=[dict(client_ref='mixed-source', evidence_role='context', start_byte=0,
                            end_byte=len(raw), expected_slice_sha256=sha256(raw).hexdigest())],
            ),
        )
    related_title = 'Saved Edge page'
    related_body = ('# Edge\n\nA fort town stands at the edge of the swamp. 🌿\n' if connected_review else '# Edge\n\nThe old bath house stands by the east gate. 🌿\n')
    related_quote = 'The old bath house stands by the east gate. 🌿'
    related_answer = 'The saved Edge page places the bath house by the east gate.'
    saved_pages = {}
    if related_page:
        from application_state.content import pages
        records = ([{'title': 'Saved Alpha page', 'body': '# Alpha\n\nAlpha evidence.\n'},
                    {'title': 'Saved Beta page', 'body': '# Beta\n\nBeta evidence.\n'}] if two_saved_pages else different_saved_source['related_pages'] if different_saved_source else
            [{'title': related_title, 'body': related_body}])
        for record in records:
            saved = pages.create_page(world_id=world,title=record['title'],
                metadata=pages.PageMetadata(document_class='location'))
            saved,_ = pages.commit_page(str(saved.page.work_object_id),record['body'],world_id=world,
                expected_revision=saved.page.object_revision,expected_working_copy_revision=None)
            saved_pages[record['title']] = saved
        if two_saved_pages:
            related_title, related_body = records[0]['title'], records[0]['body']
        if different_saved_source:
            first, second, _ = records
            related_title, related_body = first['title'], first['body']
            related_quote = related_body
            related_answer = different_saved_source['history'][1]['content']
        saved = saved_pages[related_title]
    markdown = '# Query Plan\n\nA proposed visit.\n'
    work = _pinned_plan_work(markdown)
    work = replace(work, world_id=world, owner_id=world, content_basis=work.content_basis.model_copy(update={
        'world_id':world, 'content_sha256':sha256(markdown.encode()).hexdigest(), 'work_revision_id':str(uuid4())}))
    capture=None
    if authoring or connected_review:
        from application_state.content.service import create_world_plan,commit_plan
        from application_state.agent_conversation.plan_authoring import PlanAuthoringCaptureV1
        from application_state.agent_conversation.plan_placement import PlanPlacementCatalogV1
        from tests.application_state.test_plan_authoring import capture_payload
        obj=create_world_plan(title='Native authoring evidence',world_id=world)
        obj,revision=commit_plan(str(obj.work_object_id),markdown,expected_revision=obj.object_revision,expected_world_id=world)
        work=replace(work,object_id=str(obj.work_object_id),revision=obj.object_revision,content_basis=work.content_basis.model_copy(update={
            'document_id':str(obj.work_object_id),'object_revision':obj.object_revision,'work_revision_id':str(revision.work_revision_id),
            'revision_n':revision.revision_n,'content_sha256':revision.content_sha256}))
        if authoring:
            service=AgentConversationService()
            service.new_conversation(t.ConversationCommand(world_id=world,command_id=uuid4(),expected_pointer_revision=0,expected_active_conversation_id=None))
            pointer=service.get_world_pointer(world)
            capture=PlanAuthoringCaptureV1.model_validate(capture_payload()|dict(world_id=world,document_id=str(obj.work_object_id),
                base_revision=obj.object_revision,base_content_sha256=revision.content_sha256,conversation_id=str(pointer.active_conversation_id),expected_pointer_revision=pointer.revision))
            catalog=PlanPlacementCatalogV1(original_capture_sha256=capture.sha256,editor_sha256=capture.editor_sha256,
                entries=({'selector':'captured','kind':'captured_target','label':'Captured caret','root_boundary':None,'position':None,'target_capture_sha256':capture.sha256},))
    selected_references=None
    if authored:
        from application_state.agent_conversation.authored_graph_references import AuthoredGraphReferenceV1, AuthoredReferencesV2
        selected_references=AuthoredReferencesV2(references=(AuthoredGraphReferenceV1(
            managed_world_id=world,native_world_id=world,binding_version=1,
            graph_revision=lane.repo.get_head(world).head_revision_id,node_id=lane.ids['B'],label='DISPLAY ONLY Plan selection'),))
    if authored_source:
        from dungeonmind.application.vnext import list_admitted_native_text_sources
        from apps.live_control_server.integrations.dungeonmind.native_corpus_source import prepare_native_source_context
        from application_state.agent_conversation.authored_graph_references import AuthoredSourceReferenceV1, AuthoredReferencesV2
        from application_state.agent_conversation.native_source_catalog import section_catalog
        human_text='# Opening\nA proposed note.\n# Episode\nThe source describes a source-local episode. 🌿\n'
        raw=human_text.encode()
        admission=publish_native_text_source_evidence(repository=lane.repo,domain_contract=dungeonbuddy_world_domain_contract(),
            semantic_profile=dungeonbuddy_dnd5e_custom_predicate_profile(),request=NativeTextSourceAdmissionV1(
                space_id=world,admission_id='plan-human-source',expected_parent_revision_id=lane.repo.get_head(world).head_revision_id,
                created_at=NOW,body_text=human_text,expected_body_sha256=sha256(raw).hexdigest(),source_classification='dungeonbuddy.source:session_recap',authority='primary',
                visibility={'kind':'labels_any','labels':['dungeonbuddy.visibility:gm']},spans=[dict(client_ref='opening',evidence_role='context',start_byte=0,end_byte=len(raw),expected_slice_sha256=sha256(raw).hexdigest())]))
        source_context=prepare_native_source_context(managed_world_id=world,principal=GM,repository=lane.repo,resolve_identity=lambda _:binding)
        meta=next(row for row in list_admitted_native_text_sources(source_context.access).sources if row.source_artifact.source_artifact_id==admission.source_artifact_id)
        sections=section_catalog(human_text,source_artifact_id=admission.source_artifact_id,native_source_revision_id=admission.source_revision_id,content_sha256=sha256(raw).hexdigest())
        source_ref=AuthoredSourceReferenceV1(managed_world_id=world,native_world_id=world,binding_version=1,knowledge_revision=source_context.authority.revision_id,
            source_artifact_id=admission.source_artifact_id,source_revision_id=admission.source_revision_id,evidence_ref_id=meta.evidence_ref_ids[0],content_sha256=sha256(raw).hexdigest(),
            selection_kind='full_document' if authored_source=='full_document' else 'section',section_id=None if authored_source=='full_document' else sections[1].section_id,label='DISPLAY ONLY Plan source')
        selected_references=AuthoredReferencesV2(references=(() if authored_source=='source_only' else selected_references.references)+(source_ref,))
        if authored_source=='source_only':
            from apps.live_control_server.services.world_graph_projection import WorldGraphProjectionServiceError
            def no_object_binding(_):
                raise WorldGraphProjectionServiceError('No object Graph',code='native_graph_binding_missing',status_code=409)
            monkeypatch.setattr(native_query,'resolve_managed_world_binding',no_object_binding)
    request = _pinned_plan_request()
    request = type(request).model_validate(request.model_dump(mode='json',by_alias=True) | {
        **({'plan_requested_operation':plan_operation} if plan_operation is not None else {}),
        **({'authored_references':selected_references.model_dump(mode='json',by_alias=True)} if selected_references else {}),
        'turn_id':str(uuid4()),'message':('What did B do when he fled through the south gate?' if two_saved_pages else anchored if anchored else 'Create a page for The Old Bath House. We will develop it later.' if connected_review else 'Describe the source-local episode.' if authored_source=='source_only' else 'Write a Plan note about what B did.' if authoring else different_saved_source['request'] if different_saved_source else 'What does the saved Edge page say about the bath house?' if saved_page_only else 'What did B do?'),'owner_scope':{'kind':'world','world_id':world},
        'primary_work':request.primary_work.model_dump(mode='json',by_alias=True) | {'object_id':work.object_id,'expected_revision':work.revision,'expected_revision_n':work.content_basis.revision_n,'expected_content_sha256':work.content_basis.content_sha256},
        'plan_context_policy':{'schema':'dmb_plan_context_policy_v2','policy':'auto_plan_world','graph_source':'reviewed_native_graph'},
        'graph_request':{'mode':'none'},**({'plan_authoring_capture':capture.model_dump(mode='json',by_alias=True),'plan_placement_catalog':catalog.model_dump(mode='json',by_alias=True)} if capture is not None else {})})
    monkeypatch.setenv('DMB_AGENT_GRAPH_AUTH_MODE','local_operator')
    monkeypatch.setenv('DMB_AGENT_GRAPH_AUTH_ENVIRONMENT','local')
    token='synthetic-native-assertions-test-token-1234567890'
    monkeypatch.setenv('DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN',token)
    monkeypatch.setattr(agent,'repo_root',lambda:tmp_path)
    monkeypatch.setattr(agent,'session_dir',lambda:tmp_path/'sessions')
    monkeypatch.setattr(agent,'_owner_resolver',lambda _: {'kind':'world','id':world,'name':'Synthetic World'})
    monkeypatch.setattr(agent,'_verified_world_id',lambda value:value)
    monkeypatch.setattr(agent,'_work_resolver',lambda *_:work)
    monkeypatch.setattr(agent,'_historical_work_resolver',lambda *_args,**_kwargs:work)
    monkeypatch.setattr(agent,'_graph_resolver',lambda *_:pytest.fail('Classic Graph fallback'))
    # Ordinary native selection must not read classic via the deeper Plan resolver.
    monkeypatch.setattr('apps.live_control_server.integrations.dungeonmind.world_graph_reads.direct_services_from_config',
        lambda *_:pytest.fail('Classic Plan resolver used for explicit native question'))
    if anchored:
        from apps.live_control_server.integrations.dungeonmind import native_corpus_source
        from apps.live_control_server.services import build_related_pages, plan_graph_need_dispatch

        def unexpected_preparation(*args, **kwargs):
            pytest.fail('Anchored Plan discussion attempted fresh preparation')

        monkeypatch.setattr(build_related_pages, 'discover', unexpected_preparation)
        monkeypatch.setattr(native_corpus_source, 'capture_native_sources', unexpected_preparation)
        monkeypatch.setattr(plan_graph_need_dispatch.PlanGraphNeedDispatch, 'run', unexpected_preparation)
    if unavailable:
        from dungeonmind.application.vnext import NativeTextPassageBatch
        monkeypatch.setattr(native_reads, 'open_admitted_native_evidence_spans',
                            lambda _, ids, **kwargs: NativeTextPassageBatch((None,) * len(ids), False))
    seen_name_requests=[]
    decision_requests=[]
    class Decisions(httpx2.AsyncBaseTransport):
        async def handle_async_request(self, req):
            decision_requests.append(req)
            if failure == 'opening_timeout':
                raise httpx2.ReadTimeout('synthetic opening response unknown', request=req)
            body=json.loads(req.content)
            if body["state"].get("surface") == "plan":
                from application_state.agent_conversation.surface_action_catalog import opening_action_menu

                assert len(decision_requests) == 1
                assert set(body["questions"]) in ({"requested_work"}, {"requested_work", "source_use"})
                criteria = body["questions"]["requested_work"]["criteria"]
                assert criteria == opening_action_menu("plan", plan_operation=plan_operation)
                choice = "review_connected_page" if connected_review else "write_current_page" if authoring else "discuss"
                answers = {"requested_work": {"type": "choice", "choice": choice, "confidence": 1,
                    "probabilities": {key: float(key == choice) for key in criteria}}}
                if "source_use" in body["questions"]:
                    source_use = "conversation_only" if anchored else "saved_page_only" if saved_page_only else "source_needed"
                    answers["source_use"] = {"type": "choice", "choice": source_use, "confidence": 1,
                        "probabilities": {key: float(key == source_use)
                                          for key in body["questions"]["source_use"]["criteria"]}}
                return httpx2.Response(200, request=req, json={
                    "model": body["model"], "usage": {"input_tokens": 37, "output_tokens": 9},
                    "answers": answers,
                })
            if anchored:
                pytest.fail('Anchored Plan discussion dispatched a second decision')
            if set(body["questions"]) == {"graph_need"}:
                assert not saved_page_only
                assert len(decision_requests) == 2
                graph_choice = "no_graph" if saved_page_only else "require_graph"
                return httpx2.Response(200, request=req, json={
                    "model": body["model"], "usage": {"input_tokens": 37, "output_tokens": 9},
                    "answers": {"graph_need": {"type": "choice", "choice": graph_choice, "confidence": 1,
                        "probabilities": {key: float(key == graph_choice) for key in body["questions"]["graph_need"]["criteria"]}}},
                })
            if prospective:
                fence = wire.adapter.fence
                turn = fence.turn
                assert fence.matches_verified_plan_execution(turn.graph_context_receipt, turn.graph_context_execution)
            candidates=body.get('state',{}).get('candidates',[])
            if saved_page_only:
                assert all(row['kind'].startswith('Saved authored Worldbuilding page') for row in candidates)
                if not different_saved_source and not two_saved_pages and not anchored:
                    for edge in candidates:
                        if edge['label'] == related_title:
                            assert 'bath' in edge['kind'] and 'house' in edge['kind']
                    assert 'east gate' not in json.dumps(candidates)
                if different_saved_source and not page_reads:
                    assert set(saved_pages) <= {row['label'] for row in candidates}
                    if related_title == second['title']:
                        assert different_saved_source['history'][1]['content'] in req.content.decode()
            if extra_name is not None and any(c['kind'].startswith('Native Graph object') for c in candidates):
                encoded=json.dumps(candidates,ensure_ascii=False)
                assert 'Multiple recorded names' in encoded and extra_name in encoded
                assert lane.ids['B'] not in req.content.decode()
                seen_name_requests.append(sha256(req.content).hexdigest())
            native={i for i,c in enumerate(candidates) if c['kind'].startswith('Native Graph object') or mixed and c['kind']=='public_rules_lookup' or related_page and c['kind'].startswith('Saved authored Worldbuilding page') and (c['label'] in saved_pages if two_saved_pages else c['label']==related_title)}
            if two_saved_pages:
                has_pages = any(c['label'] in saved_pages for c in candidates)
                source_indexes = {i for i, c in enumerate(candidates)
                                  if c['kind'] == 'Exact source section' and 'South gate' in c['label']}
                if has_pages and any(c['kind'].startswith('Native Graph object') for c in candidates):
                    native = {i for i, c in enumerate(candidates) if c['kind'].startswith('Native Graph object')}
                elif has_pages:
                    native = {i for i, c in enumerate(candidates) if c['label'] in saved_pages}
                    assert len(source_indexes) == 1
                    native.update(source_indexes)
            if selected_references is not None and 'requested_work' in body['questions']:
                rows=body['state']['author_selected_references']
                assert len(rows)==len(selected_references.references)
                for row,ref in zip(rows,selected_references.references,strict=True):
                    if hasattr(ref,'selection_kind'):
                        assert row=={'kind':'source','label':ref.label,'selection_kind':ref.selection_kind}
                        assert json.dumps(ref.source_artifact_id) not in req.content.decode()
                        assert json.dumps(ref.content_sha256) not in req.content.decode()
                    else:
                        assert row=={'kind':'graph_object','label':ref.label}
                        assert json.dumps(ref.node_id) not in req.content.decode()
            if authored:
                native=set()  # Explicit human inclusion cannot depend on a model relevance vote.
            if authored_source == 'full_document' and 'operation' in body['questions']:
                already_read = any(
                    row['kind'].startswith('Acquired exact source text') and 'Episode' in row['label']
                    for row in body['state'].get('examined_subjects', ())
                )
                if not already_read:
                    native.update(i for i, row in enumerate(candidates)
                        if row['kind'] in {'Exact source section', 'Select passage from inspected source'} and 'Episode' in row['label'])
            if authored_source and 'operation' in body['questions']:
                examined = body['state']['examined_subjects']
                assert any(c['kind'].startswith('Acquired user-selected source text; mandatory writer input')
                    and ('Full document' if authored_source == 'full_document' else 'Episode') in c['label'] for c in examined)
                assert human_text not in req.content.decode()
            assert BODY not in req.content.decode()
            answers={}
            for name,entry in body['questions'].items():
                choice=(('finish_if_selected_reads_succeed' if prospective else 'review_after_reads') if name=='post_read_plan' else ('review_connected_page' if connected_review else 'write:captured' if authoring else 'discuss') if name=='requested_work' else 'finish_retrieval' if name=='operation' else
                    'include' if name.startswith('candidate_') and int(name.split('_')[-1]) in native else 'exclude')
                answers[name]={'type':'choice','choice':choice,'confidence':1,
                    'probabilities':{key:float(key==choice) for key in entry['criteria']}}
            return httpx2.Response(200,request=req,json={'model':'jev-1.14.0','answers':answers,'usage':{'input_tokens':37,'output_tokens':9}})
    class Writer(WriterWire):
        async def handle_async_request(self, req):
            body = json.loads(req.content)
            if anchored:
                from re import search, MULTILINE

                excerpt = search(r'^\[([^\]]+)\] A proposed visit\.$', body['input'][-1]['content'], MULTILINE)
                assert excerpt is not None
                self.text = json.dumps({
                    'schema': NATIVE_ANSWER_POLICY,
                    'answer_segments': [{'kind': 'authored_excerpt', 'selection_id': excerpt[1]}],
                    'limitations': ['missing_requested_details'] if repeated_gap else [],
                    'requested_detail_gaps': [{'question_phrase': 'the gate'}] if repeated_gap else [],
                })
                return await super().handle_async_request(req)
            messages = [item['content'] for item in body['input'] if item['content'] != 'Return JSON.']
            prose = messages[-1] if messages[-1].startswith('# Plan evidence\n\n') else None
            if prose is None:
                frames = [json.loads(message) for message in messages]
                frame = next(item for item in frames if set(item) == {
                    'input_status', 'user_question', 'native_body_evidence', 'native_statements', 'native_assertions',
                })
                assert len(frames) == 3
                assert frames[0 if authoring else -1] == frame
            else:
                assert not authoring
                assert len(messages) == (2 if mixed else 1)
                assert all(message.startswith('# Rules evidence\n\n') for message in messages[:-1])
            output_format = body['text']['format']
            assert output_format['type'] == 'json_schema' and output_format['strict'] is True
            output_schema = output_format['schema']
            base_schema = output_schema.get('$defs', {}).get('Base', output_schema)
            assert base_schema['properties']['schema']['const'] == NATIVE_ANSWER_POLICY
            instructions = ' '.join(body['instructions'].split())
            if authoring:
                assert 'copy all Markdown outside the requested change verbatim' in instructions
                assert 'existing callout titles and bodies, prose, tables, and artwork references' in instructions
                assert 'requested material as a separate block' in instructions
            elif not connected_review:
                assert NATIVE_ANSWER_POLICY not in instructions
                assert 'copy all Markdown outside the requested change verbatim' not in instructions
            assert 'dmb_surface_evidence_answer_v6' not in json.loads(req.content)['instructions']
            assert BODY not in req.content.decode() and 'span.text' not in req.content.decode()
            if prose is not None:
                import re

                summary = re.search(r'^\[(assertion\d+)\] .+ · summary · .+$', prose, re.MULTILINE)
                segments = []
                limitations = []
                if authored_source == 'source_only' or unavailable or saved_page_only:
                    assert summary is None
                    if unavailable:
                        assert 'Some evidence was unavailable.' in prose
                        limitations = ['partial_retrieval', 'missing_requested_details']
                else:
                    assert summary is not None
                    mode = 'belief' if qualified else 'fact'
                    assert f'claim mode: {mode};' in prose
                    segments.append(dict(kind='native_assertion_claim', text='A reports that B fled; uncertain.',
                        assertion_handles=[summary[1]]))
                if authored:
                    assert '## Selected references' in prose
                    for ref in selected_references.references:
                        assert ref.label in prose
                if authored_source:
                    excerpt = re.search(r'^\[(body\d+)\] [^\n]+$', prose, re.MULTILINE)
                    assert excerpt is not None
                    assert 'source-local episode' in prose
                    assert 'DISPLAY ONLY Plan source' not in excerpt[0]
                    segments.append(dict(kind='native_body_claim', text='The source describes a source-local episode.',
                        excerpt_handles=[excerpt[1]]))
                if two_saved_pages:
                    excerpt = re.search(r'^\[(body\d+)\] [^\n]+$', prose, re.MULTILINE)
                    assert excerpt is not None and source_quote in prose
                    segments.append(dict(kind='native_body_claim', text=source_quote, excerpt_handles=[excerpt[1]]))
                if related_page:
                    if two_saved_pages:
                        offers = re.findall(r'## Saved reference · \[(page\d+)\] ([^\n]+)\n', prose)
                        assert len(offers) == 2
                        bodies = {record['title']: record['body'] for record in records}
                        for number, (alias, title) in enumerate(offers, 1):
                            assert f'## Saved reference · [{alias}] {title}\n[p{number}.1] {bodies[title].splitlines()[0]}' in prose
                            quote = bodies[title].split('\n\n', 1)[1].strip()
                            segments.append(dict(kind='related_page_claim', text=quote,
                                passage_id=f'p{number}.3'))
                    else:
                        assert f'## Saved reference · [page0] {related_title}\n[p1.1] ' in prose
                        if connected_review:
                            assert '[p1.3] A fort town stands at the edge of the swamp.' in prose
                            assert 'page0/p1.3:' in prose
                        assert str(saved.page.work_object_id) not in prose
                        if not connected_review:
                            segments.append(dict(kind='related_page_claim',text=related_answer,
                                passage_id='p1.1' if different_saved_source else 'p1.3'))
            else:
                rows=frame['native_assertions']['assertions'] if frame['native_assertions'] else []
                if authored:
                    from application_state.agent_conversation.native_plan_work_view import is_semantic_frame
                    work_frame=next(item for item in frames if is_semantic_frame(item))
                    expected=[]
                    for i,ref in enumerate(selected_references.references):
                        source=hasattr(ref,'selection_kind')
                        expected.append(dict(reference=f'reference{i}',label=ref.label,
                            kind='source' if source else 'object',
                            read_status='partial' if unavailable and not source else 'complete',
                            **({'extent':ref.selection_kind} if source else {})))
                    assert work_frame['selected_references']==expected
                    assert 'authored_references' not in work_frame
                if authored_source=='source_only' or saved_page_only:
                    assert not rows
                    segments=[]
                    limitations=[]
                elif unavailable:
                    assert not rows and frame['native_assertions']['status']=='partial'
                    segments=[]
                    limitations=['partial_retrieval','missing_requested_details']
                else:
                    row=next(r for r in rows if r['assertion']['predicate']=='dnd5e:summary')
                    metadata=frame['native_assertions']['qualifications'][row['assertion']['qualification']]
                    assert metadata['claim_mode']==('dungeonbuddy.claim:belief' if qualified else 'dungeonbuddy.claim:fact')
                    assert all('evidence' not in r and 'supporting_sources' not in r for r in rows)
                    segments=[{'kind':'native_assertion_claim','text':'A reports that B fled; uncertain.',
                        'assertion_handles':[row['assertion_handle']]}]
                    limitations=[]
                if authored_source:
                    exposed=frame['native_body_evidence']['excerpts']
                    assert len(exposed)==1 and 'source-local episode' in exposed[0]['text']
                    assert 'DISPLAY ONLY Plan source' not in json.dumps(frame)  # Display selection is not evidence.
                    segments.append({'kind':'native_body_claim','text':'The source describes a source-local episode.',
                        'excerpt_handles':[exposed[0]['excerpt_handle']]})
                if two_saved_pages:
                    [excerpt] = frame['native_body_evidence']['excerpts']
                    assert source_quote in excerpt['text']
                    segments.append(dict(kind='native_body_claim', text=source_quote,
                        excerpt_handles=[excerpt['excerpt_handle']]))
                if related_page:
                    from application_state.agent_conversation.native_plan_work_view import is_semantic_frame
                    work_frame=next(item for item in frames if is_semantic_frame(item))
                    offered_pages = work_frame['related_authored_pages']['pages']
                    if two_saved_pages:
                        assert len(offered_pages) == 2
                        assert {page['title'] for page in offered_pages} == {r['title'] for r in records}
                        for number, page in enumerate(offered_pages, 1):
                            key = f'p{number}.3'
                            quote = page['passages'][key]
                            assert quote in next(r['body'] for r in records if r['title'] == page['title'])
                            segments.append(dict(kind='related_page_claim', text=quote, passage_id=key))
                    else:
                        assert offered_pages[0]['read_id'] == 'page0'
                        assert offered_pages[0]['title'] == related_title
                        assert offered_pages[0]['passages']['p1.1'] == related_body.splitlines()[0]
                        assert str(saved.page.work_object_id) not in json.dumps(work_frame)
                        if not connected_review:
                            segments.append(dict(kind='related_page_claim',text=related_answer,
                                passage_id='p1.1' if different_saved_source else 'p1.3'))
            if cite_review:
                import re
                note = re.search(r"^\[([^\]]+)\] Visit the old quay\.$", prose, re.MULTILINE)
                assert note is not None, prose
                segments.append(dict(kind="session_summary", text="A visit to the old quay was suggested.",
                                     selection_ids=[note[1]]))
            candidate={'schema':NATIVE_ANSWER_POLICY,'answer_segments':segments,
                'limitations':limitations,'requested_detail_gaps':[]}
            if connected_review:
                candidate['answer_segments']=[dict(kind='related_page_claim',text='The saved Edge page describes a fort town by the swamp.',passage_id='p1.3')] if mixed else []
                candidate['collaboration']=dict(kind='connected_page',title='The Old Bath House',passage_id='page0/p1.3',
                    person_label=None,
                    relationships=[],instructions='Scaffold only. Develop the details later.')
            if connected_mutation=='alias':candidate['collaboration']['read_id']='page1'
            elif connected_mutation=='quote':candidate['collaboration']['quote']='A fabricated source passage.'
            elif connected_mutation=='kind':candidate['collaboration']['kind']='relationship'
            if mixed:
                candidate={'kind':'rules_answer' ,'base_output':candidate,
                    'rules_segments':[{'kind':'rules_context','text':'No additional applicable rule is established.','category':'gap'}],
                    'ordered_refs':[{'domain':'base','segment_index':None},{'domain':'rules','segment_index':0}]}
            self.text='not-json' if failure=='malformed' else json.dumps(candidate)
            if failure=='incomplete':
                self.status='incomplete'
            if failure=='timeout':
                import httpx
                self.calls.append(req)
                raise httpx.ReadTimeout('synthetic selected writer timeout',request=req)
            return await super().handle_async_request(req)
    wire=Writer(None,'')
    interrupted = None

    class WorkerLost(Exception):
        pass

    class Harness(PlanJevHarness):
        def execute_response(self, adapter, *, owner, trace, dialogue=(), retained_navigation=()):
            nonlocal interrupted
            if recovery_dsn and writer_interruption is None and interrupted is None:
                import psycopg

                adapter.claim_native_plan_request(dialogue=dialogue)
                observation = self._interpret_opening_intent(adapter, dialogue, [])
                if anchored:
                    adapter.fence.renewer.stop_and_join()
                else:
                    adapter.stop()
                interrupted = adapter.fence.turn
                assert observation == interrupted.graph_context_execution.events[-1]
                with psycopg.connect(recovery_dsn) as conn:
                    if anchored:
                        assert conn.execute(
                            "SELECT event_count FROM agent.plan_execution_checkpoint WHERE turn_id=%s",
                            (interrupted.turn_id,),
                        ).fetchone() == (4,)
                    conn.execute(
                        "UPDATE agent.turn SET claim_expires_at=clock_timestamp()-interval '1 second' "
                        "WHERE world_id=%s AND turn_id=%s", (interrupted.world_id, interrupted.turn_id),
                    )
                raise WorkerLost()
            return super().execute_response(adapter, owner=owner, trace=trace, dialogue=dialogue,
                retained_navigation=retained_navigation)
        def execute(self, adapter, **kwargs):
            wire.adapter=adapter
            try:
                return super().execute(adapter,**kwargs)
            except BaseException:
                import traceback
                wire.failure=traceback.format_exc()
                raise
    monkeypatch.setattr(plan_jev_harness,'default_plan_jev_runtime',lambda:Harness(decision_transport=Decisions(),
        writer_transport=wire,decision_api_key='synthetic-not-secret',writer_api_key='synthetic-not-secret'))
    app=FastAPI()
    app.include_router(agent.router,prefix='/api/live')
    if connected_review:
        from apps.live_control_server.routes import workspace_documents
        from apps.live_control_server.integrations.dungeonmind import native_registry_source as native, native_world_source_admission as admission
        from apps.live_control_server.services.managed_world_graph_projection import ManagedWorldSourceIdentity
        from dataclasses import asdict
        native_binding=ManagedWorldSourceIdentity(world,world,1,None)
        bound=asdict(native_binding);bound.pop('provisioning_id')
        monkeypatch.setattr(native,'binding',lambda identity:dict(bound) if identity==world else pytest.fail('Foreign native binding'))
        monkeypatch.setattr(native,'repository',lambda *, verification_cache=None:lane.repo)
        monkeypatch.setattr(native,'read_repository',lambda:lane.repo)
        monkeypatch.setattr(admission,'_repository',lambda:lane.repo)
        monkeypatch.setattr(admission,'_source_world_binding',lambda root,identity:native_binding if identity==world else pytest.fail('Foreign source binding'))
        monkeypatch.setattr(workspace_documents,'_managed_world_root',lambda:tmp_path)
        app.include_router(workspace_documents.router)
    client=TestClient(app,client=('127.0.0.1',42000),headers={'Authorization':'Bearer '+token})
    original_open=native_reads.open_admitted_native_text
    original_batch=native_reads.open_admitted_native_evidence_spans
    opened_with_grant=[]
    def assert_source_grant():
        current=AgentConversationService().inspect_turn(world_id=world,turn_id=wire.adapter.turn.turn_id)
        from application_state.agent_conversation.rules_authority_reads import MixedCompletedTurnV1
        if isinstance(current,MixedCompletedTurnV1):
            current=current.base_projection.turn
        if authored:
            from application_state.agent_conversation.authored_graph_references import BuildAuthoredReferenceAuthorizedV2
            grants=[e for e in current.graph_context_execution.events if isinstance(e,BuildAuthoredReferenceAuthorizedV2)]
            assert grants and grants[-1].node_id==lane.ids['B']
        else:
            grants=[e for e in current.graph_context_execution.events if isinstance(e,t.NativePlanAssertionReadAuthorizedV1)]
            assert any(e.kind=='provider_outcome' and e.provider_attempt_id==grants[-1].provider_attempt_id
                and e.outcome=='response_received' for e in current.graph_context_execution.events)
        from application_state.agent_conversation.native_execution import effective_native_query
        query = effective_native_query(current.graph_context_receipt, current.graph_context_execution)
        assert grants and query.sha256 == grants[-1].query_sha256
    def source_after_grant(access,identity):
        assert_source_grant()
        opened_with_grant.append(identity)
        return original_open(access,identity)
    def batch_after_grant(access,identities,**kwargs):
        assert_source_grant()
        opened_with_grant.extend(identities)
        return original_batch(access,identities,**kwargs)
    monkeypatch.setattr(native_reads,'open_admitted_native_text',source_after_grant)
    monkeypatch.setattr(native_reads,'open_admitted_native_evidence_spans',batch_after_grant)
    original_head=lane.repo.get_head(world)
    if failure=='query_missing':
        prepare_query=native_query.prepare_query
        def missing_query(*args,**kwargs):
            context,_=prepare_query(*args,**kwargs)
            return context,None
        monkeypatch.setattr(native_query,'prepare_query',missing_query)
    wire_request=request.model_dump(mode='json',by_alias=True)
    wire_request["conversation_baseline"] = dict(expected_active_conversation_id=None,
        expected_pointer_revision=0, observed_reply_id=None)
    if different_saved_source:
        from apps.live_control_server.integrations.dungeonmind import native_corpus_source
        from apps.live_control_server.services import build_related_pages

        page_reads, discoveries = [], []
        materialize = build_related_pages.materialize
        discover = build_related_pages.discover

        def observe_discovery(request):
            discoveries.append(request.message)
            return discover(request)

        def observe_materialization(pointer):
            page_reads.append(pointer.title)
            return materialize(pointer)
        monkeypatch.setattr(build_related_pages, 'materialize', observe_materialization)
        monkeypatch.setattr(build_related_pages, 'discover', observe_discovery)
        monkeypatch.setattr(native_corpus_source, 'capture_native_sources',
            lambda **_kwargs: pytest.fail('Saved-page scope attempted a corpus search'))
    if two_saved_pages:
        from application_state.content import pages

        read_body = pages.read_selected_page_body_in_transaction
        page_reads = []

        def observe_materialization(conn, document_id, **kwargs):
            page_reads.append(kwargs['title'])
            if failure == 'second_page_unavailable' and len(page_reads) == 2:
                pages.update_page(str(document_id), world_id=kwargs['world_id'],
                    expected_revision=kwargs['object_revision'], title=f"{kwargs['title']} (edited)")
            return read_body(conn, document_id, **kwargs)

        monkeypatch.setattr(pages, 'read_selected_page_body_in_transaction', observe_materialization)
    if different_saved_source:
        prior_question = different_saved_source['history'][0]['content']
        first_response = client.post('/api/live/agent/turn', json=wire_request | {
            'turn_id': str(uuid4()), 'message': prior_question,
        })
        assert first_response.status_code == 200, first_response.text + getattr(wire, 'failure', '')
        pointer = AgentConversationService().get_world_pointer(world)
        wire_request["conversation_baseline"] = dict(
            expected_active_conversation_id=str(pointer.active_conversation_id),
            expected_pointer_revision=pointer.revision, observed_reply_id=str(wire.adapter.turn.turn_id))
        assert set(page_reads) == {first['title']}
        page_reads.clear()
        decision_requests.clear()
        related_title, related_body = second['title'], second['body']
        related_quote = related_answer = related_body
        saved = saved_pages[related_title]
    if failure=='legacy_policy':
        wire_request['plan_context_policy']={'policy':'auto_plan_world'}
    if failure and failure.startswith('selected_source_'):
        field=failure.removeprefix('selected_source_')
        wire_request['authored_references']['references'][-1][field]='f'*64 if field in ('content_sha256','section_id') else 'unavailable-source-revision'
        selected_references=AuthoredReferencesV2.model_validate(wire_request['authored_references'])
    if failure=='context_capture':
        from evals.buddy_benchmark.workflow import capture_case
        directory=tmp_path/'context-benchmark'
        fields={'schema','surface','owner_scope','primary_work','client_work_state',
            'graph_request','graph_selection','plan_context_policy'}
        response=capture_case(client,world,{k:v for k,v in wire_request.items() if k in fields},
            {'id':'ordinary-context','question':wire_request['message']},directory,context_only=True)
        wire_request=json.loads((directory/'request.json').read_text())
    else:
        if writer_interruption is not None:
            from tests.test_plan_jev_writer import interrupt_unstarted_writer

            interrupted = interrupt_unstarted_writer(monkeypatch, recovery_dsn,
                lambda: client.post('/api/live/agent/turn', json=wire_request),
                lose_commit_ack=writer_interruption == 'lost_ack')
            assert len(decision_requests) == 1 and not wire.calls
        elif recovery_dsn:
            with pytest.raises(WorkerLost):
                client.post('/api/live/agent/turn', json=wire_request)
            assert interrupted is not None and len(decision_requests) == 1 and not wire.calls
        response=client.post('/api/live/agent/turn',json=wire_request)
        if recovery_dsn:
            assert response.status_code == 200, response.text + getattr(wire, 'failure', '')
            assert wire.adapter.turn.attempt == interrupted.attempt + (0 if anchored else 1)
            assert wire.adapter.turn.graph_context_execution.events[:len(interrupted.graph_context_execution.events)] == interrupted.graph_context_execution.events
            assert sum(json.loads(req.content)['state'].get('surface') == 'plan' for req in decision_requests) == 1
            if writer_interruption is not None:
                sdk_request, = wire.calls
                assert sha256(sdk_request.content).hexdigest() == interrupted.graph_context_execution.events[-1].envelope_sha256
    if failure == 'pi_read_lost':
        assert response.status_code == 503, response.text
        assert not opened_with_grant and not wire.calls
        assert len([r for r in decision_requests if "operation" in json.loads(r.content)["questions"]]) <= 1
        return
    if failure == 'pi_missing':
        assert response.status_code == 503, response.text
        assert not decision_requests and not wire.calls
        failed = AgentConversationService().inspect_turn(world_id=world, turn_id=wire.adapter.turn.turn_id)
        assert failed.status == 'interrupted' and failed.completion is None
        assert not any(isinstance(e, NativeWriterAuthorizedV1) for e in failed.graph_context_execution.events)
        return
    if anchored:
        assert response.status_code == 200, response.text + getattr(wire, 'failure', '')
        assert len(decision_requests) == len(wire.calls) == 1
        turn = AgentConversationService().inspect_turn(world_id=world, turn_id=wire.adapter.turn.turn_id)
        assert turn.status == 'completed'
        if repeated_gap:
            segment, notice = turn.completion.answer_segments
            assert notice.code == 'missing_requested_details'
            assert notice.question_phrase is None
        else:
            segment, = turn.completion.answer_segments
        assert segment.text.strip() == 'A proposed visit.'
        from application_state.agent_conversation.native_plan_opening import anchored_discussion
        execution = turn.graph_context_execution
        intent = anchored_discussion(execution)
        assert intent is not None
        from application_state.agent_conversation.revision_offer import DIALOGUE_FORMAT, FORMAT, offer_version, verified_plan_dialogue
        prior = {"dialogue_reference": [{"role": "user", "content": "Suppose we visited."}]}
        assert offer_version({}, execution) == 12
        assert offer_version(prior, execution) == 13
        from application_state.agent_conversation.revision_output import producing_writer
        writer = producing_writer(execution)
        assert writer.plan_dialogue is None
        assert offer_version(prior, execution, resumed=writer) == 12
        admitted = writer.model_copy(update={"plan_dialogue": True})
        assert offer_version(prior, execution, resumed=admitted) == 13
        action = execution.policy.action.model_copy(update={"prior_graph_save_sha256": "a" * 64})
        with_save = execution.model_copy(update={"policy": execution.policy.model_copy(update={"action": action})})
        assert offer_version(prior, with_save) == 12
        assert not verified_plan_dialogue(FORMAT, prior, execution)
        assert verified_plan_dialogue(DIALOGUE_FORMAT, prior, execution)
        for work, opening in (({}, execution), (prior, with_save)):
            with pytest.raises(ValueError, match="conversation-only"):
                verified_plan_dialogue(DIALOGUE_FORMAT, work, opening)
        assert not any(isinstance(event, t.PlanRequestedWorkSelectedV1) for event in execution.events)
        authorization, entry, outcome, _ = execution.events[:4]
        wrong_scope = intent.scope_observation.model_copy(update={'source_use': 'saved_page_only'})
        for prefix in (
            [authorization, entry, outcome, intent.model_copy(update={'scope_observation': wrong_scope})],
            [authorization, entry, outcome.model_copy(update={'outcome': 'outcome_unknown'}), intent],
        ):
            assert anchored_discussion(execution.model_copy(update={'events': prefix})) is None
            assert offer_version(prior, execution.model_copy(update={"events": prefix})) == 12
        monkeypatch.setattr(plan_jev_harness, 'default_plan_jev_runtime',
                            lambda: pytest.fail('Replay must skip runtime construction'))
        replay = client.post('/api/live/agent/turn', json=wire_request)
        assert replay.status_code == 200, replay.text
        assert replay.json()['plan_context']['completion'] == response.json()['plan_context']['completion']
        assert len(decision_requests) == len(wire.calls) == 1
        return
    if synthetic_guest:
        assert guarded
    if connected_mutation:
        assert response.status_code==503,response.text
        failed=AgentConversationService().inspect_turn(world_id=world,turn_id=wire.adapter.turn.turn_id)
        assert failed.status!='complete' and failed.completion is None
        assert lane.repo.get_head(world)==original_head
        from application_state.content.service import snapshot_content
        assert snapshot_content(work.object_id).markdown==markdown
        return
    if failure and failure.startswith('selected_source_'):
        assert response.status_code==409,response.text+getattr(wire,'failure','')
        assert response.json()['detail']['code']=='authored_source_unavailable'
        assert not wire.calls
        retained=AgentConversationService().inspect_turn(world_id=world,turn_id=wire.adapter.turn.turn_id)
        assert retained.failure_code=='authored_source_unavailable'
        assert not any(e.kind=='native_writer_authorized_v1' for e in retained.graph_context_execution.events)
        assert retained.graph_context_execution.policy.action.intent.authored_references.model_dump(mode='json',by_alias=True)==wire_request['authored_references']
        assert lane.repo.get_head(world)==original_head
        return
    if failure=='legacy_policy':
        assert response.status_code==409,response.text
        assert response.json()['detail']['code']=='plan_execution_contract_retired'
        assert not wire.calls and not opened_with_grant
        assert AgentConversationService().get_active_conversation(world) is None
        return
    if failure == 'page_passage_interrupted':
        assert response.status_code == 503, response.text
        failed = AgentConversationService().inspect_turn(world_id=world, turn_id=wire.adapter.turn.turn_id)
        assert failed.status == 'interrupted' and failed.completion is None
        assert not wire.calls
        call_count = len(decision_requests)
        replay = client.post('/api/live/agent/turn', json=wire_request)
        assert replay.status_code == 409, replay.text
        assert len(decision_requests) == call_count and not wire.calls
        assert AgentConversationService().inspect_turn(world_id=world, turn_id=failed.turn_id) == failed
        return failed
    if failure == 'second_page_unavailable':
        from application_state.agent_conversation.build_related_pages import RelatedPageRead
        from application_state.agent_conversation.native_retrieval import NativeRetrievalSelectedV1
        assert response.status_code != 200, response.text
        assert len(page_reads) == 2 and not wire.calls
        failed = AgentConversationService().inspect_turn(world_id=world, turn_id=wire.adapter.turn.turn_id)
        reads = [e for e in failed.graph_context_execution.events if isinstance(e, RelatedPageRead)]
        assert len(reads) == 1 and reads[0].page.document_id == saved_pages[page_reads[0]].page.work_object_id
        selection = next(e for e in failed.graph_context_execution.events
            if isinstance(e, NativeRetrievalSelectedV1) and e.event_id == reads[0].selection_event_id)
        assert [handle for handle in selection.selected_handles if handle.startswith('saved-authored-page:')] == [
            f'saved-authored-page:{saved_pages[title].page.work_object_id}' for title in page_reads]
        assert reads[0].markdown == next(record['body'] for record in records if record['title'] == page_reads[0])
        from application_state.agent_conversation.native_corpus import NativeBodyReadAuthorizedV1
        assert not any(type(e) in (NativeWriterAuthorizedV1, NativeBodyReadAuthorizedV1)
                       for e in failed.graph_context_execution.events)
        replay = client.post('/api/live/agent/turn', json=wire_request)
        assert replay.status_code == 409, replay.text
        reopened = AgentConversationService().inspect_turn(world_id=world, turn_id=failed.turn_id)
        assert reopened.graph_context_execution.events == failed.graph_context_execution.events
        assert len(page_reads) == 2 and not wire.calls
        return
    if failure is not None:
        assert response.status_code==503,response.text
        if failure=='query_missing':
            assert wire.adapter.fence is None and not wire.calls
            assert AgentConversationService().get_active_conversation(world) is None
            return
        failed=AgentConversationService().inspect_turn(world_id=world,turn_id=wire.adapter.turn.turn_id)
        assert failed.status=='interrupted' and failed.completion is None
        if failure == 'opening_timeout':
            from application_state.agent_conversation.native_retrieval import NativePlanAuthorScopeAuthorizedV1
            from application_state.agent_conversation.native_plan_opening import NativePlanAuthorScopeObservedV1
            events = failed.graph_context_execution.events
            assert len(decision_requests) == 1 and not wire.calls
            opening, = (e for e in events if type(e) is NativePlanAuthorScopeAuthorizedV1)
            assert opening.intent_opening
            assert not any(type(e) in (NativePlanAuthorScopeObservedV1, NativeWriterAuthorizedV1) for e in events)
            replay = client.post('/api/live/agent/turn', json=wire_request)
            assert replay.status_code == 409
            assert len(decision_requests) == 1 and not wire.calls
            assert AgentConversationService().inspect_turn(world_id=world, turn_id=failed.turn_id) == failed
            assert lane.repo.get_head(world) == original_head
            return
        writer=next(e for e in failed.graph_context_execution.events if type(e) is NativeWriterAuthorizedV1)
        assert not any(type(e) is t.ProviderOutcomeEventV1 and e.provider_attempt_id==writer.provider_attempt_id
            and e.outcome=='response_received' for e in failed.graph_context_execution.events)
        if failure=='context_capture':
            assert not wire.calls and failed.claim_expires_at is None
            assert [e.outcome for e in failed.graph_context_execution.events
                if type(e) is t.ProviderOutcomeEventV1 and e.provider_attempt_id==writer.provider_attempt_id] == ['known_not_sent']
            assert lane.repo.get_head(world)==original_head
            return dict(turn=failed, response=response, client=client, request=wire_request, world=world)
        before_replay_reads=len(opened_with_grant)
        replay=client.post('/api/live/agent/turn',json=wire_request)
        assert replay.status_code==409,replay.text+getattr(wire,'failure','')
        assert replay.json()['detail']['code']=='turn_already_authorized'
        assert len(wire.calls)==1 and len(opened_with_grant)==before_replay_reads
        assert AgentConversationService().inspect_turn(world_id=world,turn_id=failed.turn_id)==failed
        assert lane.repo.get_head(world)==original_head
        return
    assert response.status_code==200,response.text+getattr(wire,'failure','')
    if opening_accounting_probe:
        assert opening_accounting_checked
        assert opening_entry_checked.count(NativePlanOpeningAuthorizedV1) == 1
    assert authored_source=='source_only' or saved_page_only or opened_with_grant
    assert authored or saved_page_only or native_read_admission_probes
    data=response.json()
    if connected_review:
        from application_state.content.service import snapshot_content
        from apps.live_control_server.services.workspace_document_registry import get_committed_page_snapshot
        completion=(data['rules_context']['base_context'] if mixed else data['plan_context'])['completion']
        assert completion['collaboration']['kind']=='connected_page'
        assert completion['collaboration']['title']=='The Old Bath House'
        assert bool(completion['answer_segments'])==mixed and completion['answer_context_status']==('authored_grounded' if mixed else 'discussion')
        retained=AgentConversationService().inspect_turn(world_id=world,turn_id=wire.adapter.turn.turn_id)
        turn=retained.base_projection.turn if mixed else retained
        from application_state.agent_conversation import library
        pointer=AgentConversationService().get_world_pointer(world)
        light=library.read_active_messages(world)
        assert light['schema']=='dmb_active_conversation_messages_v4'
        descriptor=light['messages'][-1]['reply_object']
        assert descriptor==dict(kind='page_object',object_kind='connected_page',source=dict(
            world_id=world,conversation_id=str(turn.conversation_id),turn_id=str(turn.turn_id),
            document_id=str(work.object_id),surface_id='plan'))
        assert 'graph_context_receipt' not in light['messages'][-1] and 'graph_context_execution' not in light['messages'][-1]
        assert library.read_turns(world,turn.conversation_id)['turns'][-1]['reply_object']==descriptor
        if mixed:
            from copy import deepcopy
            row=dict(status='completed',answer_composition_kind='rules_mixed_v1',completion=turn.completion.model_dump(mode='json',by_alias=True),
                rules_summary=dict(state='accepted',oversized=False,revision=1,binding=retained.accepted_binding.model_dump(mode='json',by_alias=True),seal=retained.accepted_binding_sha256),
                world_id=world,turn_id=turn.turn_id,attempt=turn.attempt,revision=turn.revision,assistant_text=retained.assistant_text)
            assert library._message_reply_object(row,turn.provenance,turn.conversation_id)==descriptor
            for mutation in ('seal','world','turn','attempt','revision','text','unclaimed'):
                changed=deepcopy(row)
                if mutation=='seal':changed['rules_summary']['seal']='0'*64
                elif mutation=='world':changed['world_id']='foreign'
                elif mutation=='turn':changed['turn_id']=uuid4()
                elif mutation in {'attempt','revision'}:changed[mutation]+=1
                elif mutation=='text':changed['assistant_text']+=' Changed'
                else:changed['rules_summary']['binding']['base_disposition']='unclaimed'
                assert library._message_reply_object(changed,turn.provenance,turn.conversation_id) is None
        assert AgentConversationService().get_world_pointer(world)==pointer
        original_plan=snapshot_content(work.object_id)
        assert original_plan.markdown==markdown
        before_source=get_committed_page_snapshot(tmp_path,str(saved.page.work_object_id))
        origin=client.get(f'/api/live/agent/worlds/{world}/conversation/turns/{turn.turn_id}/connected-page-origin')
        assert origin.status_code==200,origin.text
        assert origin.json()['origin']['document_id']==str(saved.page.work_object_id)
        request_page=dict(operation_id=str(uuid4()),world_id=world,title='The Old Bath House',
            origin=origin.json()['origin'],place=dict(label='The Old Bath House',kind='location',node_id=None),
            person=None,relationships=[],mode='scaffold',instructions='Scaffold only. Develop the details later.')
        prepared=client.post('/api/live/connected-pages/prepare',json=request_page)
        assert prepared.status_code==200,prepared.text
        prepared=prepared.json()
        confirm_body=dict(operation_id=prepared['operation_id'],world_id=world,confirm_token=prepared['prepared']['confirm_token'])
        confirmed=client.post('/api/live/connected-pages/confirm',json=confirm_body)
        assert confirmed.status_code==200,confirmed.text
        confirmed=confirmed.json()
        assert confirmed['phase']=='complete' and confirmed['page']['title']=='The Old Bath House'
        published=lane.repo.get_head(world)
        again=client.post('/api/live/connected-pages/confirm',json=confirm_body)
        assert again.status_code==200 and again.json()['page']==confirmed['page']
        assert lane.repo.get_head(world)==published
        assert snapshot_content(work.object_id)==original_plan
        assert get_committed_page_snapshot(tmp_path,str(saved.page.work_object_id))==before_source
        before_calls=len(wire.calls)
        replay=client.post('/api/live/agent/turn',json=wire_request)
        assert replay.status_code==200 and len(wire.calls)==before_calls
        assert AgentConversationService().inspect_turn(world_id=world,turn_id=turn.turn_id)==retained
        return dict(reply=data,origin=origin.json(),request=request_page,prepared=prepared,confirmed=confirmed)
    if extra_name is not None:
        assert seen_name_requests
    # Native evidence belongs to its own receipt. No legacy Graph request was
    # made; its delivery descriptor must remain wholly not-requested.
    expected_graph = {'status': 'not_requested', **{key: None for key in (
        'world_id', 'campaign_id', 'scope_mode', 'revision_id', 'focus',
        'selection_node_id', 'selection_found', 'head_revision_id', 'is_head')}}
    assert data['graph'] == expected_graph
    context=data['rules_context']['base_context'] if mixed else data['plan_context']
    completion=context['completion']
    assert completion['schema']=='dmb_surface_native_completion_v1'
    if authored_source=='source_only' or saved_page_only:
        assert not data['answer']['graph_grounded']
    else:
        assert completion['answer_context_status']==('insufficient_evidence' if unavailable else 'graph_grounded')
    retained=AgentConversationService().inspect_turn(world_id=world,turn_id=wire.adapter.turn.turn_id)
    turn=retained.base_projection.turn if mixed else retained
    assert type(turn.completion) is t.SurfaceNativeCompletionV1
    from application_state.agent_conversation.native_plan_graph_need import NativePlanGraphQuerySettledV1
    settlement = next((event for event in turn.graph_context_execution.events
                       if type(event) is NativePlanGraphQuerySettledV1), None)
    if settlement is not None and isinstance(settlement.query, t.NativePlanQueryV2):
        projection = context['settled_world_graph']
        assert projection['context_receipt_sha256'] == context['receipt']['context_receipt_sha256']
        assert projection['producing_provider_attempt_id'] == completion['producing_provider_attempt_id']
        assert projection['managed_world_id'] == world
        assert projection['native_world_id'] == settlement.query.authority.native_world_id
        assert projection['settled_revision_id'] == settlement.query.authority.revision_id
        assert projection['assertions'] == [list(pair) for pair in sorted({(c['assertion_id'], c['assertion_sha256'])
            for c in completion['native_assertion_citations']})]
    from application_state.agent_conversation.native_context import NativePlanRequestAdmissionV1
    from application_state.agent_conversation.native_execution import NativePlanOpeningSelectedV1
    from application_state.agent_conversation.native_retrieval import NativePlanOpeningAuthorizedV1
    from application_state.agent_conversation.native_corpus import NativePlanRequestSearchAuthorizedV1, NativeBodySearchObservedV1
    assert type(turn.graph_context_receipt.assembled_input) is NativePlanRequestAdmissionV1
    opening_auths = [e for e in turn.graph_context_execution.events if type(e) is NativePlanOpeningAuthorizedV1]
    opening_choices = [e for e in turn.graph_context_execution.events if type(e) is NativePlanOpeningSelectedV1]
    assert len(opening_auths) == len(opening_choices) == 1
    assert opening_auths[0].provider_attempt_id == opening_choices[0].controller_attempt_id
    request_grants = [e for e in turn.graph_context_execution.events if type(e) is NativePlanRequestSearchAuthorizedV1]
    if saved_page_only:
        from application_state.agent_conversation.native_plan_graph_need import NativePlanGraphQueryStartedV1

        assert not request_grants
        assert not any(type(event) is NativePlanGraphQueryStartedV1 for event in turn.graph_context_execution.events)
    else:
        assert len(request_grants) == 1
        grant = request_grants[0]
        search = next(e for e in turn.graph_context_execution.events if type(e) is NativeBodySearchObservedV1
            and e.authorization_event_id == grant.event_id)
        from application_state.agent_conversation.native_plan_opening import NativePlanAuthorScopeObservedV1

        intent, = [event for event in turn.graph_context_execution.events
                   if type(event) is NativePlanAuthorScopeObservedV1 and event.scope_observation.requested_work]
        assert intent.sequence < grant.sequence < search.sequence < opening_auths[0].sequence < opening_choices[0].sequence
    if related_page and not saved_page_only:
        from application_state.agent_conversation.build_related_pages import PlanPageCatalogObservedV1
        from application_state.agent_conversation.native_plan_graph_need import NativePlanGraphQueryStartedV1
        from application_state.agent_conversation.native_plan_graph_producer import safe_reclaimable_graph_need_prefix

        execution = turn.graph_context_execution
        started = next(event for event in execution.events if type(event) is NativePlanGraphQueryStartedV1)
        catalog = next(event for event in execution.events if type(event) is PlanPageCatalogObservedV1)

        def reclaimable(end):
            prefix = execution.model_copy(update={'events': execution.events[:end]})
            running = turn.model_copy(update={'status': 'running', 'graph_context_execution': prefix})
            return safe_reclaimable_graph_need_prefix(running)

        assert reclaimable(intent.sequence + 1)
        assert not reclaimable(intent.sequence)
        assert not reclaimable(started.sequence + 1)
        assert reclaimable(catalog.sequence + 1)
        assert not reclaimable(grant.sequence + 1)
    if not saved_page_only:
        assert grant.request_manifest_sha256 == turn.graph_context_receipt.assembled_input.manifest_sha256
    if selected_references is not None:
        assert turn.graph_context_execution.events[0].kind == 'build_authored_references_captured_v1'
    if authoring:
        assert opening_choices[0].operation is None
        assert opening_choices[0].selected_handles == []
        assert opening_choices[0].post_read_plan is None
    if related_page:
        from application_state.agent_conversation.build_related_pages import RelatedPageRead
        from application_state.agent_conversation.native_execution import NativePlanActionV2
        assert type(turn.graph_context_execution.policy.action) is NativePlanActionV2
        from application_state import cli
        from application_state.agent_conversation.service import _ready_dsn
        from application_state.errors import ApplicationStateMigrationError
        with monkeypatch.context() as old_reader:
            old_reader.setattr(cli,'_alembic_head',lambda:'20261108_0139')
            with pytest.raises(ApplicationStateMigrationError):cli.assert_at_head(dsn=_ready_dsn())
        reads=[e for e in turn.graph_context_execution.events if isinstance(e,RelatedPageRead)]
        if two_saved_pages:
            from application_state.agent_conversation.build_related_pages import plan_handle
            from application_state.agent_conversation.native_retrieval import NativeRetrievalSelectedV1
            assert len(reads) == 2 and page_reads == [read.page.title for read in reads]
            selection = next(e for e in turn.graph_context_execution.events
                if isinstance(e, NativeRetrievalSelectedV1) and e.event_id == reads[0].selection_event_id)
            assert reads[1].selection_event_id == selection.event_id
            assert [handle for handle in selection.selected_handles if handle.startswith('saved-authored-page:')] == [
                plan_handle(read.page) for read in reads]
            for read in reads:
                expected = next(record['body'] for record in records if record['title'] == read.page.title)
                quote = expected.split('\n\n', 1)[1].strip()
                assert read.markdown == expected
                index, = [i for i, claim in enumerate(turn.completion.answer_segments)
                          if claim.kind == 'related_page_claim' and claim.read_id == read.read_id]
                opened = client.get(f'/api/live/agent/worlds/{world}/conversation/turns/{turn.turn_id}/related-pages/{read.read_id}',
                    params={'segment_index': index})
                assert opened.status_code == 200, opened.text
                assert opened.json()['excerpts'] == [quote]
                assert opened.json()['passages'][0]['content_sha256'] == sha256(quote.encode()).hexdigest()
            from application_state.agent_conversation.native_corpus import (
                NativeBodyReadAuthorizedV1, NativeBodyReadObservedV1, native_body_handle,
            )
            events = turn.graph_context_execution.events
            selections = [e for e in events if isinstance(e, NativeRetrievalSelectedV1)
                          and e.operation == 'select_candidates']
            assert len(selections) == 2 and selections[-1] == selection
            graph, = [e for e in events if isinstance(e, t.NativePlanAssertionReadAuthorizedV1)]
            graph_read, = [e for e in events if isinstance(e, t.NativePlanAssertionReadObservedV1)]
            source, = [e for e in events if type(e) is NativeBodyReadAuthorizedV1]
            source_read, = [e for e in events if type(e) is NativeBodyReadObservedV1]
            assert graph.provider_attempt_id != selection.controller_attempt_id
            assert source.retrieval_kind == 'section' and source_read.authorization_event_id == source.event_id
            source_handle = native_body_handle(source.catalog_sha256, source.section_id)
            assert source.provider_attempt_id == selection.controller_attempt_id
            assert source_handle in selection.selected_handles
            citation, = turn.completion.native_body_citations
            assert citation.read_event_id == source_read.event_id
            assert graph.sequence < graph_read.sequence < reads[0].sequence < reads[1].sequence < source.sequence < source_read.sequence
            opened_source = client.get(f'/api/live/agent/worlds/{world}/conversation/turns/{turn.turn_id}/native-body-excerpts/0')
            assert opened_source.status_code == 200, opened_source.text
            assert opened_source.json()['content'] == source_read.excerpt.text and source_quote in source_read.excerpt.text
            assert sha256(opened_source.json()['content'].encode()).hexdigest() == citation.excerpt_sha256
            opened_graph = client.get(f'/api/live/agent/worlds/{world}/conversation/turns/{turn.turn_id}/native-assertion-sources/0')
            assert opened_graph.status_code == 200, opened_graph.text
            assert opened_graph.json()['content'] == BODY.splitlines(keepends=True)[0]
            return
        assert len(reads)==1 and reads[0].markdown==related_body
        assert reads[0].page.document_id==saved.page.work_object_id
        opened=client.get(f'/api/live/agent/worlds/{world}/conversation/turns/{turn.turn_id}/related-pages/{reads[0].read_id}')
        assert opened.status_code==200,opened.text
        assert opened.json()['markdown']==related_body
        before_calls=len(wire.calls)
        reopened=client.post('/api/live/agent/turn',json=wire_request)
        assert reopened.status_code==200,reopened.text
        assert len(wire.calls)==before_calls
        assert AgentConversationService().inspect_turn(world_id=world,turn_id=turn.turn_id)==retained
        if saved_page_only:
            if different_saved_source:
                assert set(page_reads) == {second['title']}
                assert discoveries == [prior_question, different_saved_source['request']]
                assert opened.json()['page'] == reads[0].page.model_dump(mode='json')
                assert not opened_with_grant
                assert lane.repo.get_head(world) == original_head
            return
    assert turn.graph_context_receipt.work_context.plan_context_policy.graph_source=='reviewed_native_graph'
    if authored:
        history=client.get(f'/api/live/agent/worlds/{world}/conversation?include_turn_correlation=true')
        assert history.status_code==200,history.text
        assert history.json()['turns'][-1]['authored_references']==selected_references.model_dump(mode='json',by_alias=True)
    if plan_operation is not None:
        assert turn.graph_context_execution.policy.action.intent.plan_requested_operation==plan_operation
        history=client.get(f'/api/live/agent/worlds/{world}/conversation?include_turn_correlation=true')
        assert history.status_code==200,history.text
        assert history.json()['turns'][-1]['plan_requested_operation']==plan_operation
        from pathlib import Path
        from application_state.agent_conversation.plan_jev_decision import verify_input_records
        frozen=json.loads((Path(__file__).parent/'fixtures/plan_requested_work_v2_wire.json').read_text())
        auth=next(e for e in turn.graph_context_execution.events if isinstance(e,t.PlanRequestedWorkAuthorizedV2))
        refs=selected_references.model_dump(mode='json',by_alias=True) if selected_references else None
        actual_parent = opening_dispatches[0].parent
        actual_proof = dict(parent_request_json=actual_parent.model_dump_json(by_alias=True),
            request_json=opening_dispatches[0].prepared.body.decode())
        verify_input_records(turn.graph_context_receipt, turn.graph_context_execution, auth, actual_proof,
            question=turn.user_text, scope_sha256=actual_parent.scope_sha256)
        actual_wire = actual_parent.model_dump(mode='json', by_alias=True)
        missing_operation = dict(actual_wire)
        missing_operation.pop('plan_requested_operation')
        for altered, reason in (
                (actual_wire | {'plan_requested_operation':
                    'discuss' if plan_operation=='write_current_page' else 'write_current_page'}, 'explicit author operation'),
                (missing_operation, 'explicit author operation'),
                (frozen['parent'] | {'schema':'dmb_plan_requested_work_input_v5','authored_references':refs,
                    'plan_requested_operation': plan_operation}, 'combined SDK producer'),
                (frozen['parent'] | ({'schema':'dmb_plan_requested_work_input_v4','authored_references':refs}
                    if refs else {'schema':'dmb_plan_requested_work_input_v3'}), 'combined SDK producer')):
            with pytest.raises(ValueError,match=reason):
                verify_input_records(turn.graph_context_receipt,turn.graph_context_execution,auth,
                    actual_proof | {'parent_request_json':json.dumps(altered)},
                    question=turn.user_text,scope_sha256=actual_parent.scope_sha256)
    if authored_source:
        reads=[e for e in turn.graph_context_execution.events if isinstance(e,t.NativeAuthoredSourceReadV1)]
        assert len(reads)==1 and reads[0].catalog.source.revision.source_revision_id==source_ref.source_revision_id
        assert not hasattr(reads[0],'provider_attempt_id')
        writer=next(e for e in turn.graph_context_execution.events if type(e) is NativeWriterAuthorizedV1)
        assert reads[0].event_id in writer.native_read_event_ids
        assert ('A proposed note.' in reads[0].excerpt.text)==(authored_source=='full_document')
        opened=client.get(f'/api/live/agent/worlds/{world}/conversation/turns/{turn.turn_id}/native-body-excerpts/0')
        assert opened.status_code==200,opened.text
        expected_excerpt = reads[0].excerpt.text
        if authored_source == 'full_document':
            expected_excerpt = human_text[sections[1].char_start:sections[1].char_end]
        assert opened.json()['content'] == expected_excerpt
        replay=client.post('/api/live/agent/turn',json=wire_request)
        assert replay.status_code==200 and len(wire.calls)==1
        assert AgentConversationService().inspect_turn(world_id=world,turn_id=turn.turn_id)==retained
        return
    if authoring:
        from application_state.content.service import snapshot_content
        proposal=data['plan_proposal']
        assert proposal['capture']==capture.model_dump(mode='json',by_alias=True)
        expected_markdown = turn.completion.answer_segments[0].text
        if pdf_region is not None:
            expected_markdown += f" [PDF page {pdf_region.page}](#dmb-ref:citation:pdf_{turn.turn_id}_0)"
        assert proposal['replacement_markdown'] == expected_markdown + ('\n\nNo additional applicable rule is established.' if mixed else '')
        if pdf_region is not None:
            assert f"#dmb-ref:citation:pdf_{turn.turn_id}_0" in proposal["replacement_markdown"], (
                "Apply would save the reviewed prose without its verified PDF citation"
            )
        writer=next(e for e in turn.graph_context_execution.events if type(e) is NativeWriterAuthorizedV1)
        assert proposal['origin']['evidence_event_ids']==[str(identity) for identity in writer.native_read_event_ids]
        assert snapshot_content(capture.document_id).markdown==markdown

    if authored:
        from application_state.agent_conversation.authored_graph_references import BuildAuthoredReferenceAuthorizedV2,BuildAuthoredReferenceReadV2
        assert type(turn.graph_context_execution.policy.action.intent) is (t.SubmittedTurnIntentV4 if plan_operation is not None else t.SubmittedTurnIntentV3)
        assert turn.graph_context_execution.policy.action.intent.authored_references==selected_references
        grants=[e for e in turn.graph_context_execution.events if isinstance(e,BuildAuthoredReferenceAuthorizedV2)]
        observations=[e for e in turn.graph_context_execution.events if isinstance(e,BuildAuthoredReferenceReadV2)]
        assert not any(isinstance(e,t.NativePlanAssertionReadAuthorizedV1) for e in turn.graph_context_execution.events)
    else:
        grants=[e for e in turn.graph_context_execution.events if isinstance(e,t.NativePlanAssertionReadAuthorizedV1)]
        observations=[e for e in turn.graph_context_execution.events if isinstance(e,t.NativePlanAssertionReadObservedV1)]
    assert len(grants)==len(observations)==1 and grants[0].sequence<observations[0].sequence
    if prospective:
        from application_state.agent_conversation.native_retrieval import NativeReadBatchConcludedV1
        conclusions = [e for e in turn.graph_context_execution.events if type(e) is NativeReadBatchConcludedV1]
        assert bool(conclusions) != unavailable
        if not unavailable:
            assert not any(isinstance(e, t.PlanJevRetrievalSelectionV1) and e.operation == 'finish_retrieval'
                for e in turn.graph_context_execution.events)
    if unavailable:
        assert not completion['native_assertion_citations'] and observations[0].status=='partial'
    else:
        claim=completion['answer_segments'][0]
        assert claim['kind']=='native_assertion_claim' and claim['qualifications'][0]['standing']==('provisional' if qualified else 'established')
        if advancement:
            assert lane.repo.get_head(world)==original_head  # Query had no graph effect.
            admit_unrelated(lane, 'after-answer')
            original_head=lane.repo.get_head(world)  # Only this explicit admission advances it.
        opened=client.get(f'/api/live/agent/worlds/{world}/conversation/turns/{turn.turn_id}/native-assertion-sources/0')
        assert opened.status_code==200,opened.text
        if pdf_region is None:
            assert opened.json()['content']==(BODY.splitlines()[0] if advancement=='extension' else BODY.splitlines(keepends=True)[0])
        else:
            assert opened.json()['schema'] == 'dmb_native_assertion_pdf_source_read_v1'
            assert opened.json()['citation']['region'] == pdf_region.model_dump(mode='json')
            assert opened.json()['png_base64'].startswith('iVBORw0KGgo')
            import re

            from application_state.content.service import create_world_plan, commit_plan, snapshot_content

            plan = create_world_plan(world_id=world, title="Reviewed PDF citation")
            plan_id = str(plan.work_object_id)
            link = f"[PDF page {pdf_region.page}](#dmb-ref:citation:pdf_{turn.turn_id}_0)"
            scene = f"### First scene\n\n{proposal['replacement_markdown'] if authoring else link}\n"
            other = "### Second scene\n\nContinue the adventure.\n"
            plan, _ = commit_plan(plan_id, "# Plan\n\n" + scene + "\n" + other,
                expected_revision=plan.object_revision, expected_world_id=world)
            reordered = "# Plan\n\n" + other + "\n" + scene
            commit_plan(plan_id, reordered, expected_revision=plan.object_revision, expected_world_id=world)
            saved = snapshot_content(plan_id).markdown
            assert saved == reordered and saved.count(link) == 1
            saved_turn, saved_index = re.search(r"#dmb-ref:citation:pdf_([0-9a-f-]+)_([0-9]+)", saved).groups()
            reopened = client.get(f"/api/live/agent/worlds/{world}/conversation/turns/{saved_turn}/native-assertion-sources/{saved_index}")
            assert reopened.status_code == 200, reopened.text
            assert reopened.json() == opened.json()

        assert opened.json()['citation']==completion['native_assertion_citations'][0]
        denied=client.get(f'/api/live/agent/worlds/{world}/conversation/turns/{turn.turn_id}/native-assertion-sources/0?assertion=foreign')
        assert denied.status_code==422
    replay=client.post('/api/live/agent/turn',json=wire_request)
    assert replay.status_code==200,replay.text
    assert replay.json()['graph'] == expected_graph
    if authoring:
        assert replay.json()['plan_proposal']==data['plan_proposal']
    replay_context = replay.json()['rules_context']['base_context'] if mixed else replay.json()['plan_context']
    assert replay_context['completion'] == completion and len(wire.calls) == 1
    assert replay_context.get('settled_world_graph') == context.get('settled_world_graph')
    assert lane.repo.get_head(world)==original_head
    if not unavailable:
        from application_state.agent_conversation.native_reads import validate_execution_binding as validate_execution
        from application_state.agent_conversation.native_plan_assertions import validate_citation_records
        def validate_citations(completion,receipt,execution,authorization):
            from application_state.agent_conversation.native_plan_assertions import selected_read_records
            reads={(e.event_id,r.assertion.assertion_id):(e,r) for e,r in selected_read_records(execution)
                if e.event_id in authorization.native_read_event_ids}
            from application_state.agent_conversation.native_completion import _pending_graph_identity
            return validate_citation_records(completion,receipt,authorization,reads,
                pending_identity=_pending_graph_identity(receipt, execution))
        execution=turn.graph_context_execution
        authorization=next(e for e in execution.events if isinstance(e,NativeWriterAuthorizedV1))
        unsettled=execution.model_copy(update={'events':[e for e in execution.events if e not in observations]})
        with pytest.raises(ValueError,match='contiguous sequence'):
            validate_execution(turn.graph_context_receipt,unsettled)
        foreign=grants[0].model_copy(update={'query_sha256':'0'*64} if authored else {'provider_attempt_id':uuid4()})
        # inspected records are equal but not necessarily the same Python identity
        substituted=execution.model_copy(update={'events':[foreign if e.event_id==grants[0].event_id else e for e in execution.events]})
        with pytest.raises(ValueError,match='frozen context' if authored else 'current controller/query grant'):
            validate_execution(turn.graph_context_receipt,substituted)
        for field,value in [('provider_attempt_id',uuid4()),('read_revision_id','rev:foreign'),('span_sha256','0'*64) if pdf_region is None else ('region',pdf_region.model_copy(update={'right':.9}))]:
            bad=turn.completion.native_assertion_citations[0].model_copy(update={field:value})
            changed_completion=turn.completion.model_copy(update={'native_assertion_citations':[bad]})
            with pytest.raises(ValueError,match='original source support'):
                validate_citations(changed_completion,turn.graph_context_receipt,execution,authorization)
        claim=turn.completion.answer_segments[0]
        changed_completion=turn.completion.model_copy(update={'answer_segments':[claim.model_copy(update={'qualifications':[]})]})
        with pytest.raises(ValueError,match='qualifications'):
            validate_citations(changed_completion,turn.graph_context_receipt,execution,authorization)
        import os
        import psycopg
        from psycopg.types.json import Jsonb
        dsn=os.environ['DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL']
        bad_execution=execution.model_dump(mode='json',by_alias=True)
        bad_execution['events'][0]['kind']='unregistered_assertion_reader'
        from application_state.errors import ApplicationStateIntegrityError
        with psycopg.connect(dsn) as conn:
            try:
                # SQL owns storage shape; the typed APP reader owns event meaning.
                conn.execute('UPDATE agent.turn SET graph_context_execution=%s WHERE turn_id=%s',(Jsonb(bad_execution),turn.turn_id))
                conn.commit()
                with pytest.raises(ApplicationStateIntegrityError):
                    AgentConversationService().inspect_turn(world_id=world,turn_id=turn.turn_id)
            finally:
                conn.execute('UPDATE agent.turn SET graph_context_execution=%s WHERE turn_id=%s',
                    (Jsonb(execution.model_dump(mode='json',by_alias=True)),turn.turn_id))
                conn.commit()
        assert AgentConversationService().inspect_turn(world_id=world,turn_id=turn.turn_id)==retained
        from application_state import cli
        from application_state.errors import ApplicationStateMigrationError
        with monkeypatch.context() as old_reader:
            old_reader.setattr(cli,'_alembic_head',lambda:'20261031_0101')
            with pytest.raises(ApplicationStateMigrationError):
                cli.assert_at_head(dsn=dsn)
    if plan_operation is not None:
        changed=wire_request | {'plan_requested_operation':'discuss' if plan_operation=='write_current_page' else 'write_current_page'}
        assert client.post('/api/live/agent/turn',json=changed).status_code==409
    # Source choice is idempotency-bound, not a mutable retry preference.
    changed=wire_request|{'plan_context_policy':{'policy':'auto_plan_world'}}
    assert client.post('/api/live/agent/turn',json=changed).status_code==(422 if authored or plan_operation is not None else 409)
    return turn


@pytest.mark.parametrize("loss", ["pi_missing", "terminal"])
def test_ordinary_prep_worker_loss(lane, tmp_path, monkeypatch, native_read_admission_probes, loss):
    from apps.live_control_server.services import pi_world_loop as pi

    monkeypatch.setattr(pi, "_IDLE", pi.LifoQueue(maxsize=2))
    terminal = []
    if loss == "pi_missing":
        monkeypatch.setattr(pi, "_BUNDLE", tmp_path / "missing.mjs")
    else:
        reply = pi._Worker.reply

        def stop_before_ack(worker, result, expected, digest=None):
            if expected == "complete":
                terminal.append(result)
                worker.process.kill()
                worker.process.wait(timeout=5)
            return reply(worker, result, expected, digest)

        monkeypatch.setattr(pi._Worker, "reply", stop_before_ack)
    try:
        _ordinary_native_case(lane, tmp_path, monkeypatch, False, False, None,
                              'pi_missing' if loss == 'pi_missing' else None, False,
                              native_read_admission_probes, anchored='What visit is proposed on the open page?')
        assert terminal == (['written'] if loss == "terminal" else [])
        assert pi._IDLE.empty()
    finally:
        pi._shutdown()


def test_atomic_document_selection_cannot_read_after_worker_loss(
        lane, tmp_path, monkeypatch, native_read_admission_probes):
    from apps.live_control_server.services import pi_world_loop as pi
    from apps.live_control_server.services.plan_jev_driver import PlanJevDriver

    original = pi._Worker.reply
    refused = []

    def lose_read(worker, result, expected, digest=None):
        if expected == "read":
            refused.append(result)
            raise pi.PiUnavailable("Synthetic loss before the first selected read")
        return original(worker, result, expected, digest)

    monkeypatch.setattr(pi._Worker, "reply", lose_read)
    monkeypatch.setattr(PlanJevDriver, "apply_opening", lambda *_: pytest.fail("Read before worker approval"))
    _ordinary_native_case(lane, tmp_path, monkeypatch, False, False, None,
                          "pi_read_lost", False, native_read_admission_probes)
    assert len(refused) == 1 and refused[0]["operation"] in {"select_candidates", "discover_more"}


@pytest.fixture
def prep_pi_phases(monkeypatch):
    """Observe acknowledged frames from the bundled worker, including recovery."""
    from apps.live_control_server.services import pi_world_loop

    phases = []
    exchange = pi_world_loop._Worker.exchange

    def observe(worker, payload, expected, digest=None):
        event = exchange(worker, payload, expected, digest)
        phases.append(event)
        return event

    monkeypatch.setattr(pi_world_loop._Worker, "exchange", observe)
    return phases


@pytest.mark.parametrize('qualified,unavailable,advancement,failure,mixed', [
    (False,False,None,None,False),(True,False,None,None,False),(False,True,None,None,False),
    (False,False,'original',None,False),(False,False,'extension',None,False),
    (False,False,None,'malformed',False),(False,False,None,'incomplete',False),
    (False,False,None,'timeout',False),(False,False,None,None,True),
    (False,False,None,'query_missing',False)])
def test_fresh_ordinary_plan_native_question_delivers_reloads_and_opens_exact_source(
        lane,tmp_path,monkeypatch,qualified,unavailable,advancement,failure,mixed,native_read_admission_probes,
        prep_pi_phases):
    _ordinary_native_case(lane,tmp_path,monkeypatch,qualified,unavailable,advancement,failure,mixed,native_read_admission_probes)
    if failure is None:
        assert prep_pi_phases[-2:] == ["revision_write", "complete"]
        assert prep_pi_phases.count("revision_write") == 1
        decisions = prep_pi_phases.count("choose")
        assert prep_pi_phases == ["document", "document_work", "target", "read"] + ["choose", "read"] * decisions + ["revision_write", "complete"]
        if not (qualified or unavailable or mixed):
            assert decisions >= 1


@pytest.mark.parametrize('recovery', [None, 'intent', 'writer', 'lost_ack'], ids=['fresh', 'recover', 'writer', 'lost_ack'])
def test_ordinary_plan_anchored_discussion_uses_its_only_intent_for_writer(
        lane, tmp_path, monkeypatch, native_read_admission_probes, application_state_dsn,
        recovery, prep_pi_phases):
    import sys

    from application_state.agent_conversation import native_writer
    from apps.live_control_server.services.plan_jev_writer import PlanJevWriter

    full_frame_validation = []
    validate = native_writer._validate_writer_binding

    def track_binding(receipt, execution):
        caller = sys._getframe(1)
        if caller.f_code is PlanJevWriter._compose_packet.__code__:
            full_frame_validation.append(caller.f_locals["self"]._resumed_writer is not None)
        return validate(receipt, execution)

    monkeypatch.setattr(native_writer, "_validate_writer_binding", track_binding)
    _ordinary_native_case(lane, tmp_path, monkeypatch, False, False, None, None, False,
                          native_read_admission_probes, anchored='What visit is proposed on the open page?',
                          recovery_dsn=application_state_dsn if recovery else None,
                          writer_interruption=recovery if recovery in {'writer', 'lost_ack'} else None)
    assert prep_pi_phases[-2:] == ["revision_write", "complete"]
    assert prep_pi_phases.count("complete") == 1
    assert "choose" not in prep_pi_phases
    if recovery == "intent":
        # The fixture seeds a settled decision before starting the recovery worker.
        assert prep_pi_phases == ["revision_write", "complete"]
    else:
        assert prep_pi_phases[:2] == ["document", "document_work"]
        assert prep_pi_phases.count("document") == 1
    if recovery in {"writer", "lost_ack"}:
        assert full_frame_validation == [True]
    elif recovery is None:
        assert not full_frame_validation


def test_plan_metadata_offer_does_not_search_until_source_request(monkeypatch):
    from types import SimpleNamespace
    from apps.live_control_server.services import build_related_pages as service
    from apps.live_control_server.services.plan_jev_driver import PlanJevDriver
    from application_state.agent_conversation.native_plan_opening import NativePlanAuthorScopeObservedV1

    driver = object.__new__(PlanJevDriver)
    scope = SimpleNamespace(requested_work='discuss', source_use='conversation_only')
    execution = SimpleNamespace(events=[NativePlanAuthorScopeObservedV1.model_construct(scope_observation=scope)])
    driver.adapter = SimpleNamespace(request=SimpleNamespace(surface=SimpleNamespace(surface_id="plan")),
                                     _broker_execution=lambda: execution)
    driver.related_saved_pages = {"page": SimpleNamespace(title="Ledger", document_id="id", registry_revision=1)}
    driver.shared_build_pages = False
    driver.attempted_related_pages = set()
    driver.page_matches = None
    calls = []
    monkeypatch.setattr(service, "navigation_matches",
                        lambda *_: calls.append(scope.source_use) or {("id", 1): ["copper"]})
    assert "copper" not in driver._related_saved_page_candidates()[0].kind
    assert calls == []
    scope.source_use = 'source_needed'
    for _ in range(2):
        assert "copper" in driver._related_saved_page_candidates()[0].kind
    assert calls == ['source_needed']


def test_saved_navigation_stays_on_offered_revision_and_survives_lookup_failure(lane, monkeypatch):
    from types import SimpleNamespace
    from application_state.content import pages
    from application_state.errors import ApplicationStateUnavailableError
    from apps.live_control_server.services.build_related_pages import navigation_matches

    world = lane.world.world_id
    saved = pages.create_page(world_id=world, title="Ledger",
                              metadata=pages.PageMetadata(document_class="location"))
    key = saved.page.work_object_id
    saved, _ = pages.commit_page(str(key), "Harbor.\n\nCopper Toll, Straße, private note.", world_id=world,
                                  expected_revision=saved.page.object_revision, expected_working_copy_revision=None)
    revision = saved.page.object_revision
    request = SimpleNamespace(message="Harbor TOLL copper Straße", owner_scope=SimpleNamespace(world_id=world))
    pointer = SimpleNamespace(world_id=world, document_id=key, registry_revision=revision)
    assert navigation_matches(request, [pointer]) == {(key, revision): ["copper", "straße", "toll"]}
    pointer.registry_revision -= 1
    assert navigation_matches(request, [pointer]) == {}
    pointer.registry_revision = revision
    pointer.world_id = "elsewhere"
    assert navigation_matches(request, [pointer]) == {}

    def unavailable(*args, **kwargs):
        raise ApplicationStateUnavailableError("offline")

    pointer.world_id = world
    monkeypatch.setattr(pages, "saved_paragraph_matches", unavailable)
    assert navigation_matches(request, [pointer]) == {}


@pytest.mark.parametrize("saved_page_only", [False, True], ids=["source-required", "anchored"])
def test_fresh_ordinary_plan_routes_deferred_source_and_graph_to_selective_preparation(
        lane, tmp_path, monkeypatch, native_read_admission_probes, saved_page_only):
    from apps.live_control_server.services import plan_source_turn
    from application_state.agent_conversation.native_plan_opening import NativePlanAuthorScopeObservedV1
    from application_state.agent_conversation.native_plan_graph_need import NativePlanGraphQueryStartedV1

    monkeypatch.setenv("DMB_SELECTIVE_PREPARATION", "1")
    from apps.live_control_server.services import session_evidence
    from application_state.play.session_evidence import evidence
    from application_state.agent_conversation.build_related_pages import plan_session_pins
    from uuid import uuid4

    lookups = []
    run = str(uuid4())

    def recent(*, world_id, limit):
        lookups.append((world_id, limit))
        return [evidence(dict(world_id=world_id, run_id=run, revision=2, status="ended",
            final_thoughts="Visit the old quay.", checkpoint=dict(
                progress={"notes_by_element_id": {}}, captured_at="2026-06-03T15:00:00Z",
                run_revision=7, content={"markdown": "# Harbour", "content_sha256": "a"*64})),
            world_id, run, 2)]

    monkeypatch.setattr(session_evidence, "recent_session_evidence", recent)
    calls = []

    def selective(managed_world_id, principal, resolve_query, *, revision_id, resolve_identity, **_):
        source, authority = plan_source_turn.prepare(
            managed_world_id, principal, revision_id=revision_id,
            repository=lane.repo, resolve_identity=resolve_identity,
        )
        assert source is not None and source.authority == authority
        context, query = resolve_query(source)
        assert context.query == query
        calls.append((authority, query))
        return source, authority, context, query

    monkeypatch.setattr(plan_source_turn, "prepare_selective_query", selective)
    turn = _ordinary_native_case(lane, tmp_path, monkeypatch, False, False,
        None, None, False, native_read_admission_probes,
        related_page=saved_page_only, saved_page_only=saved_page_only, cite_review=not saved_page_only)
    assert len(calls) == (0 if saved_page_only else 1)
    assert lookups == ([] if saved_page_only else [(turn.provenance.world_id, 3)])
    if saved_page_only:
        return  # The ordinary helper also checks no Graph start or lexical grant.
    pins = plan_session_pins(turn.graph_context_execution)
    assert [(str(pin.run_id), pin.review_revision) for pin in pins] == [(run, 2)]
    import json
    execution = turn.graph_context_execution
    summary = turn.completion.answer_segments[-1]
    assert summary.kind == "session_summary" and summary.supports[0].owner_sha256 == pins[0].sha256
    for changed in ("removed", "review_revision", "sha256"):
        raw = json.loads(turn.model_dump_json(by_alias=True))
        packet, = (row["sessions"] for row in raw["graph_context_execution"]["events"] if row.get("sessions"))
        if changed == "removed":
            packet.clear()
        else:
            packet[0][changed] = 3 if changed == "review_revision" else "b"*64
        with pytest.raises(ValueError, match="frozen session review"):
            type(turn).model_validate_json(json.dumps(raw))
    for invalid in ("duplicate", "foreign"):
        raw = json.loads(execution.model_dump_json(by_alias=True))
        packet, = (row["sessions"] for row in raw["events"] if row.get("sessions"))
        if invalid == "duplicate":
            packet.append(packet[0])
        else:
            packet[0]["world_id"] = "other"
        with pytest.raises(ValueError, match="distinct reviews"):
            type(execution).model_validate_json(json.dumps(raw))
    events = turn.graph_context_execution.events
    intent, = (event for event in events if type(event) is NativePlanAuthorScopeObservedV1
               and event.scope_observation.requested_work)
    started, = (event for event in events if type(event) is NativePlanGraphQueryStartedV1)
    assert intent.sequence < started.sequence


def test_ordinary_plan_assertion_passages_preserve_saved_citation_reopen(
        lane, tmp_path, monkeypatch, native_read_admission_probes):
    from apps.live_control_server.services import native_graph_reads as native

    requested = []
    install_passage_reader(
        monkeypatch, type(lane.repo.open_native_source_view(lane.world.world_id)), requested,
    )

    def unexpected_body(*_args):
        pytest.fail('Ordinary assertion selection and citation reopen need only the exact passage')

    monkeypatch.setattr(native, 'open_admitted_native_text', unexpected_body)
    _ordinary_native_case(
        lane, tmp_path, monkeypatch, False, False, None, None, False, native_read_admission_probes,
    )
    assert len(requested) >= 2


def test_native_source_answer_with_synthetic_guest_principal(lane, tmp_path, monkeypatch, native_read_admission_probes):
    _ordinary_native_case(lane, tmp_path, monkeypatch, False, False, None, None, False,
        native_read_admission_probes, synthetic_guest=True)


@pytest.mark.parametrize('mixed',[False,True])
def test_current_plan_authoring_keeps_actual_native_source_and_proposal_origin(lane,tmp_path,monkeypatch,mixed,native_read_admission_probes):
    _ordinary_native_case(lane,tmp_path,monkeypatch,False,False,None,None,mixed,native_read_admission_probes,authoring=True)


def test_recorded_name_ambiguity_reaches_actual_ordinary_controller_and_keeps_citations(
        lane,tmp_path,monkeypatch,native_read_admission_probes):
    from apps.live_control_server.services import agent_turn_trace
    from tests.test_agent_turn_trace import assert_app_base_reply_acceptance

    logs = []
    monkeypatch.setattr(agent_turn_trace, 'emit_baseline_trace_log',
        lambda payload: logs.append(agent_turn_trace.retained_trace_payload(payload)))
    _ordinary_native_case(lane,tmp_path,monkeypatch,False,False,None,None,False,
        native_read_admission_probes,extra_name='Bee')
    [logged] = [log for log in logs if log.get('jev_transport')]
    assert_app_base_reply_acceptance(logged)
    [candidate] = [row['attributes'] for row in logged['spans']
                   if row['name'] == 'plan_opening_candidate_preparation' and row['status'] == 'ok']
    opening_client = next(row for row in logged['spans'] if row['name'] == 'jev_client_setup'
                          and candidate['end_offset_ms'] <= row['attributes']['start_offset_ms'])
    assert opening_client['status'] == 'ok'
    setup_end = round(opening_client['attributes']['end_offset_ms'], 1)
    request = next(row for row in logged['retrieval_work'] if row['operation'] == 'plan_jev_request_preparation'
                   and row['start_offset_ms'] >= setup_end)
    assert request['end_offset_ms'] <= next(row['dispatch_offset_ms'] for row in logged['jev_transport']
                                           if row['dispatch_offset_ms'] >= setup_end)
    graph_operations = {'authorize_native_read', 'observe_native_read'}
    app = [row for row in logged['app_storage'] if row['operation'] in graph_operations]
    # The admission fixture also exercises refused producers inside each timed operation.
    producer_counts = [(row['operation'], row['metrics']['native_graph_event']['count']) for row in app]
    assert producer_counts == [('authorize_native_read', 5), ('observe_native_read', 8)]
    assert all('native_graph_access' not in row['metrics'] for row in app)
    [opening] = [row for row in logged['app_storage'] if row['operation'] == 'record_plan_requested_work_selection']
    preparation = [row for row in logged['retrieval_work']
        if opening['end_offset_ms'] <= row['start_offset_ms'] and row['end_offset_ms'] <= app[0]['start_offset_ms']]
    assert [row['operation'] for row in preparation] == [
        'controller_usage_capture', 'controller_owned_client_close',
        'plan_opening_selection_check', 'plan_opening_related_catalog', 'plan_admitted_selection_check',
        'native_graph_read_state', 'native_graph_read_catalog', 'native_graph_read_record_ids',
        'native_graph_read_record_ids', 'native_graph_read_grant_binding',
    ]
    assert all(not row['failed'] for row in preparation)


@pytest.mark.parametrize('shape',['relationship','other-schema-json'])
def test_native_assertion_shapes_do_not_require_qualified_summary_json(lane,shape,monkeypatch):
    runtime=transport.runtime(lane.repo,dungeonbuddy_world_domain_contract(),
        dungeonbuddy_dnd5e_custom_predicate_profile(),now=NOW,operation_id='ordinary-shape')
    operations=(wk.CreateRelationship('reported-about',wk.DurableObjectRef(lane.ids['A']),'dungeonbuddy.custom:reports_on',wk.DurableObjectRef(lane.ids['B']),lane.meta),) if shape=='relationship' else (
        wk.UseExisting(lane.ids['B'],(wk.CreateFact('json','dnd5e:summary',wk.LiteralFactValue('{"schema":"different","note":"an ordinary literal"}'),lane.meta),)),)
    runtime.commit_prepared_change(runtime.prepare_change(wk.WorldChangeIntent(lane.world.world_id,'fixture',operations)),confirmed_by=GM.subject)
    before=lane.repo.get_head(lane.world.world_id)
    context,result=query(lane)
    reads,unavailable=read_selected(context,grant(context),GM)
    assert reads and not unavailable and not result.matches
    assert any(r.assertion.value.kind==('entity_ref' if shape=='relationship' else 'literal')
        and r.assertion.predicate==('dungeonbuddy.custom:reports_on' if shape=='relationship' else 'dnd5e:summary') for r in reads)
    if shape=='relationship':
        relationship=next(m for m in result.assertion_matches if 'reports_on' in m.label)
        assert relationship.subject_entity_id==lane.ids['A'] and not relationship.label.startswith('B ·')
        from application_state.agent_conversation.native_plan_assertions import object_record_ids, object_selection_handle

        selected = object_record_ids(result, (object_selection_handle(result, lane.ids['B']),), assertion=True)
        assert relationship.assertion_id in selected
        selected_reads, unavailable = read_selected(context, grant(context, selected), GM)
        assert not unavailable
        assert any(read.assertion.subject_entity_id == lane.ids['A']
                   and read.assertion.predicate == 'dnd5e:name'
                   and read.assertion.value.value == 'A' for read in selected_reads)
        from collections import Counter
        from dungeonmind.application.vnext.entity_reads import EntityReadService
        from apps.live_control_server.services import native_graph_reads

        ids = (lane.ids['A'], lane.ids['B'])
        entities = {key: EntityReadService().get_complete_entity(context.pinned[0], key) for key in ids}
        wire = native_graph_reads.assertion_contract
        calls = Counter()

        def count_contract(assertion):
            calls[assertion.assertion_id] += 1
            return wire(assertion)

        monkeypatch.setattr(native_graph_reads, 'assertion_contract', count_contract)
        assembled = native_graph_reads._assertion_matches(entities, excluded_subjects=set())
        shared = next(row for row in assembled if row.assertion_id == relationship.assertion_id)
        assert shared.discovered_entity_ids == tuple(sorted(ids))
        assert shared.assertion_sha256 == relationship.assertion_sha256
        assert calls[relationship.assertion_id] == 1

    assert lane.repo.get_head(lane.world.world_id)==before


@pytest.mark.parametrize("extension", [False, True])
def test_older_support_remains_readable_after_unrelated_source_admission(lane, extension):
    if extension:
        select_extension_support(lane)
    publish(lane)
    admit_unrelated(lane, "newer-unrelated-source")
    context, result = query(lane)
    opened = open_admitted_native_text(context.pinned[1], lane.meta.evidence_ref_ids[0])
    assert opened.status == "available"
    assert opened.source_authority_epoch < result.authority.acquisition_epoch
    reads, unavailable = read_selected(context, grant(context), GM)
    assert not unavailable and reads
    account = next(row for row in reads if row.assertion.predicate == "dnd5e:summary")
    assert account.spans[0].text == (BODY if extension else BODY.splitlines(keepends=True)[0])


def test_core_source_integrity_failure_remains_fail_closed(lane, monkeypatch):
    from dungeonmind.application.vnext.errors import NativeTextSourceAccessIntegrityError
    from apps.live_control_server.services.agent_turn_trace import AgentTurnTraceBuilder

    publish(lane)
    context, _ = query(lane)
    trace = AgentTurnTraceBuilder(agent_thread_id=None, turn_id=None,
                                 runtime="test", backend="test", mode="graph")
    view_type = type(context.pinned[1].source_view)
    original = view_type.get_native_text_source
    def damaged_body(view, **kwargs):
        stored = original(view, **kwargs)
        return replace(stored, body_bytes=b"tampered")
    monkeypatch.setattr(view_type, "get_native_text_source", damaged_body)
    with pytest.raises(NativeTextSourceAccessIntegrityError) as failure:
        read_selected(context, grant(context), GM, measure_work=trace.phase,
                      measure_detail=trace.measure_host_work)
    assert failure.value.reason == "body digest mismatch"
    assert [(span["name"], span["status"]) for span in trace.spans if span["kind"] == "phase"] == [
        ("native_selected_graph_authority_check", "ok"),
        ("native_selected_graph_materialization", "error"),
    ]
    [attempt] = [s for s in trace.spans if s["name"] == "native_graph_source_open"]
    assert attempt["status"] == "error" and attempt["attributes"]["error_count"] == 1
    assert not any(s["name"] == "native_graph_read_validation" for s in trace.spans)


def test_fresh_plan_cannot_dispatch_the_retired_optional_graph_contract(lane,tmp_path,monkeypatch,native_read_admission_probes):
    _ordinary_native_case(lane,tmp_path,monkeypatch,False,False,None,'legacy_policy',False,native_read_admission_probes)


def test_navigation_labels_use_local_aliases_for_unnamed_conflicting_and_duplicate_names():
    from apps.live_control_server.services.native_graph_reads import _navigation_labels
    def entity(identity,names,*,complete=True):
        return SimpleNamespace(found=True,completeness=SimpleNamespace(status='complete' if complete else 'partial'),
            assertions=[SimpleNamespace(subject_entity_id=identity,predicate='dnd5e:name',
                value=SimpleNamespace(kind='literal',value=name),metadata=SimpleNamespace(scope=[])) for name in names])
    rows={'host-id-one':entity('host-id-one',['Twin']), 'host-id-two':entity('host-id-two',['Twin']),
        'host-id-three':entity('host-id-three',[]),'host-id-four':entity('host-id-four',['Old','New',' Old ']),
        'host-id-five':entity('host-id-five',['Literal context_accounting and phase']),
        'host-id-six':entity('host-id-six',['Partial name'],complete=False)}
    labels=_navigation_labels(rows)
    assert len(set(labels.values()))==len(rows)
    assert labels['host-id-one'].startswith('Twin (object ')
    assert labels['host-id-two'].startswith('Twin (object ')
    assert labels['host-id-three'].startswith('Unnamed object ')
    assert labels['host-id-four'].startswith('Multiple recorded names (object ')
    assert json.loads(labels['host-id-four'].split(': ',1)[1]) == ['New','Old']
    assert labels['host-id-five']=='Literal context_accounting and phase'
    assert all(identity not in label for identity in rows for label in labels.values())
    assert _navigation_labels(dict(reversed(list(rows.items()))))==labels
    assert _navigation_labels(rows,complete_only=True)['host-id-six'].startswith('Unnamed object ')
    # A literal authored name is context even if it resembles an identifier.
    assert _navigation_labels({'literal-id':entity('literal-id',['literal-id'])})['literal-id']=='literal-id'


def test_multiple_navigation_names_preserve_spelling_and_scoped_json_boundaries():
    from apps.live_control_server.services.native_graph_reads import _navigation_labels
    names=['Éname','E\u0301name','éname','Name, "quoted"\nnext']
    def name(value,campaign):
        return SimpleNamespace(subject_entity_id='host-id',predicate='dnd5e:name',
            value=SimpleNamespace(kind='literal',value=value),
            metadata=SimpleNamespace(scope=[SimpleNamespace(axis='campaign',value=campaign)]))
    entity=SimpleNamespace(found=True,completeness=SimpleNamespace(status='complete'),
        assertions=[*(name(n,'c1') for n in names),name('Foreign secret','c2')])
    label=_navigation_labels({'host-id':entity},scope=(('campaign','c1'),),complete_only=True)['host-id']
    assert label.startswith('Multiple recorded names (object 1): ')
    assert json.loads(label.split(': ',1)[1])==sorted(names)
    assert '\n' not in label and 'Foreign secret' not in label and 'host-id' not in label


def test_subject_navigation_keeps_exact_scope_complete_read_and_about_witness():
    from apps.live_control_server.services.native_graph_reads import _subject_labels
    from apps.live_control_server.services import source_statements as statements
    identity,statement='host-subject-id','host-statement-id'
    name=lambda text,campaign:SimpleNamespace(subject_entity_id=identity,predicate='dnd5e:name',
        value=SimpleNamespace(kind='literal',value=text),metadata=SimpleNamespace(scope=[SimpleNamespace(axis=statements.CAMPAIGN_SCOPE_AXIS,value=campaign)]))
    about=SimpleNamespace(assertion_id='host-about-id',subject_entity_id=statement,predicate=statements.mapping.ABOUT,value=SimpleNamespace(entity_id=identity))
    entity=SimpleNamespace(found=True,completeness=SimpleNamespace(status='complete'),assertions=[name('Right name','c2'),name('Other campaign','c1'),about])
    rows={identity:entity};paths=[(identity,['host-about-id'])]
    assert _subject_labels(statement,paths,rows,'c2')=='Right name'
    entity.completeness.status='partial'
    assert _subject_labels(statement,paths,rows,'c2').startswith('Unnamed object ')
    with pytest.raises(ValueError,match='ABOUT witness'):
        _subject_labels(statement,[(identity,['wrong-witness'])],rows,'c2')


def test_native_query_labels_do_not_expose_entity_identity(lane):
    publish(lane,qualified=True)
    _,result=query(lane)
    labels=[row.label for row in (*result.object_matches,*result.assertion_matches)]
    assert labels
    assert all(identity not in label for identity in result.discovered_entity_ids for label in labels)
    assert any(row.subject_entity_id==lane.ids['B'] for row in result.assertion_matches)


@pytest.mark.parametrize('scope_mode',['campaign','world'])
def test_native_navigation_does_not_name_c1_assertion_from_c2_name(lane,monkeypatch,scope_mode):
    from apps.live_control_server.services import native_graph_reads as native
    publish(lane)
    original=native.EntityReadService()
    def read(context,identity):
        entity=original.get_complete_entity(context,identity)
        if identity!=lane.ids['B']:return entity
        rows=[]
        for row in entity.assertions:
            if row.subject_entity_id==identity and row.predicate=='dnd5e:name':
                row=replace(row,metadata=replace(row.metadata,
                    scope=tuple(replace(binding,value='c2') for binding in row.metadata.scope)))
            rows.append(row)
        return replace(entity,assertions=tuple(rows))
    monkeypatch.setattr(native,'EntityReadService',lambda:SimpleNamespace(get_complete_entity=read))
    _,result=native.prepare_query(lane.world.world_id,'What did B do?',GM,repository=lane.repo,
        resolve_binding=lambda _:bound(lane),scope_mode=scope_mode,campaign_id='c1' if scope_mode=='campaign' else None)
    summaries=[row for row in result.assertion_matches if row.subject_entity_id==lane.ids['B'] and row.label.endswith(' · dnd5e:summary')]
    assert summaries and all(row.label.startswith('Unnamed object ') for row in summaries)
    if scope_mode=='campaign':
        assert next(row.label for row in result.object_matches if row.entity_id==lane.ids['B']).startswith('Unnamed object ')
    # Read identity and qualifications remain Core-owned; labels grant nothing.
    assert all(row.subject_entity_id==lane.ids['B'] for row in summaries)


def test_benchmark_context_boundary_uses_actual_sdk_admission_without_writer_io(
        lane, tmp_path, monkeypatch, native_read_admission_probes):
    from copy import deepcopy
    from pathlib import Path
    from evals.buddy_benchmark.context_capture import validate_context_packet
    from evals.buddy_benchmark import workflow

    directory = tmp_path / 'context-benchmark'
    artifacts = tmp_path / 'artifacts'
    artifacts.mkdir(mode=0o700)
    monkeypatch.setenv('DMB_ARTIFACT_DATA_ROOT', str(artifacts))
    observed = _ordinary_native_case(lane, tmp_path, monkeypatch, False, False,
        None, 'context_capture', False, native_read_admission_probes)
    client, turn = observed['client'], observed['turn']
    case = dict(id='ordinary-context', question=observed['request']['message'],
        capture_dir=str(directory), prompt_dir=str(artifacts / 'out/agent_request_evidence'),
        capture_boundary='context_ready')
    result = workflow.report_case(case, Path('.'))
    assert result['capture_status'] == 'complete'
    assert result['delivery']['status'] == 'not_requested'
    assert result['delivery']['http_status'] == 503
    assert result['boundaries']['composition']['status'] == 'not_reached'
    assert result['operation']['writer_requests_sent'] == 0
    assert result['operation']['output_tokens'] > 0  # real mocked controller accounting
    assert result['context']['accepted_to_ready_ms'] >= 0
    assert result['context']['prepared_request_bytes'] > 0
    assert any(span['name'] == 'retrieval_decision' for span in result['context']['host_spans'])
    assert result['boundaries']['retrieval']['status'] == 'unknown'  # needs a context review
    replay = client.post('/api/live/agent/turn', json=observed['request'])
    assert replay.status_code == 409 and replay.json()['detail']['code'] == 'turn_already_authorized'
    # The next ordinary case starts a fresh conversation after the intentional
    # interruption; no lingering hook, claim or writer attempt is resumed.
    fields = {'schema', 'surface', 'owner_scope', 'primary_work', 'client_work_state',
        'graph_request', 'graph_selection', 'plan_context_policy'}
    second = directory / 'next-case'
    workflow.capture_case(client, observed['world'], {k:v for k,v in observed['request'].items() if k in fields},
        {'id':'next-context', 'question':'Which details are established about B?'}, second,
        context_only=True, writer_transport=True, detailed_trace=True)
    fresh = json.loads((second / 'history-after.json').read_text())['body']['turns']
    assert len(fresh) == 1 and fresh[0]['turn_id'] != str(turn.turn_id)
    assert fresh[0]['lifecycle_status'] == 'interrupted' and not fresh[0]['assistant_text']
    transport_ready = json.loads((second / 'context-ready.json').read_text())
    transport_request = json.loads((second / 'context-request.json').read_text())
    transport_stop = json.loads((second / 'context-stop.json').read_text())
    transport_case = dict(case, question='Which details are established about B?',
        capture_dir=str(second), capture_boundary='writer_transport', detailed_trace=True)
    transport_report = workflow.report_case(transport_case, Path('.'))
    assert transport_report['capture_boundary'] == 'writer_transport'
    assert transport_report['context']['detailed_host_trace']['interval_count'] > 0
    missing_detail = workflow.report_case(dict(case, detailed_trace=True), Path('.'))
    assert 'detailed-host-trace' in missing_detail['missing_artifacts']
    with pytest.raises(ValueError, match='requested mode'):
        workflow.report_case(dict(transport_case, detailed_trace=False), Path('.'))
    with pytest.raises(ValueError, match='requested boundary'):
        workflow.report_case(dict(case, capture_boundary='writer_transport'), Path('.'))
    with pytest.raises(ValueError, match='requested boundary'):
        workflow.report_case(dict(transport_case, capture_boundary='context_ready'), Path('.'))
    packet = validate_context_packet(transport_ready, transport_request, transport_stop)
    assert packet['request_to_transport_ms'] >= packet['request_to_ready_ms'] >= 0
    assert not (directory / 'detailed-host-trace.json').exists()
    detail = json.loads((second / 'detailed-host-trace.json').read_text())
    assert not detail['truncated']
    assert detail['end_monotonic_ns'] == transport_stop['transport_sink']['monotonic_ns']
    intervals = detail['intervals']
    assert intervals and len({span['trace_id'] for span in intervals}) == 1
    assert all(detail['start_monotonic_ns'] <= span['start_monotonic_ns']
               <= span['end_monotonic_ns'] <= detail['end_monotonic_ns'] for span in intervals)
    names = {span['name'] for span in intervals}
    assert {'execution_append', 'native_source_append',
            'native_writer_authorization_persistence', 'route_auth', 'first_jev_transport_entry',
            'plan_retrieval_complete', 'writer_packet_composition', 'writer_sdk_preparation',
            'writer_input_accounting', 'writer_pre_app_authorization',
            'plan_opening_candidate_preparation', 'plan_opening_selection_apply'} <= names
    assert 'plan_session_finish_before_writer' not in names
    tampered = deepcopy(transport_stop)
    tampered['transport_sink']['body_hex'] += '20'
    with pytest.raises(ValueError, match='Writer transport bytes'):
        validate_context_packet(transport_ready, transport_request, tampered)

    ready = json.loads((directory / 'context-ready.json').read_text())
    request = json.loads((directory / 'context-request.json').read_text())
    terminal = json.loads((directory / 'context-stop.json').read_text())
    for mutation in ('bytes', 'guard', 'repeat', 'lifecycle', 'turn', 'claim'):
        changed_request, changed_terminal = deepcopy(request), deepcopy(terminal)
        if mutation == 'bytes':
            changed_request['body_hex'] += '20'
        elif mutation == 'guard':
            changed_terminal['writer_io_guard_hits'] = 1
        elif mutation == 'repeat':
            changed_terminal['authorization_calls'] = 2
        elif mutation == 'lifecycle':
            event = next(e for e in changed_terminal['turn']['graph_context_execution']['events']
                if e.get('provider_attempt_id') == ready['provider_attempt_id'] and e['kind'] == 'provider_outcome')
            event['outcome'] = 'sdk_entered'
        elif mutation == 'turn':
            changed_terminal['turn']['turn_id'] = str(uuid4())
        else:
            changed_terminal['turn']['status'] = 'running'
        with pytest.raises(ValueError):
            validate_context_packet(ready, changed_request, changed_terminal)


def test_recorded_name_update_keeps_retained_query_hash_and_source_reopening(lane, monkeypatch):
    """Reopen the stored query, never regenerate names/search under newer code."""
    from apps.live_control_server.services import native_graph_reads as native
    from application_state.agent_conversation.native_plan_assertions import NativeGraphQueryV4
    publish(lane, extra_name='Alternative B')
    current_labels = native._navigation_labels

    def historical_labels(entities, **kwargs):
        labels = current_labels(entities, **kwargs)
        return {identity: ('Unnamed object ' + label.split('(object ', 1)[1].split(')', 1)[0]
                if label.startswith('Multiple recorded names (object ') else label)
            for identity, label in labels.items()}

    with monkeypatch.context() as patch:
        patch.setattr(native, '_navigation_labels', historical_labels)
        old_context, old_query = query(lane)
    frozen = old_query.model_dump_json(by_alias=True)
    stored = NativeGraphQueryV4.model_validate_json(frozen)
    _, new_query = query(lane)
    assert new_query.sha256 != stored.sha256
    assert new_query.discovered_entity_ids == stored.discovered_entity_ids
    assert new_query.search_result_sha256 == stored.search_result_sha256
    assert any(m.label.startswith('Unnamed object ') for m in stored.object_matches)
    assert any(m.label.startswith('Multiple recorded names') for m in new_query.object_matches)
    monkeypatch.setattr(native, 'resolve_managed_world_binding', lambda _: old_context.binding)
    monkeypatch.setattr(native.statements.native, 'repository', lambda: old_context.repository)
    monkeypatch.setattr(native, 'prepare_query', lambda *a, **k: pytest.fail('Historical query searched again'))
    monkeypatch.setattr(native, '_navigation_labels', lambda *a, **k: pytest.fail('Historical labels regenerated'))
    reopened = native.reopen_context(stored, GM)
    assert reopened.query.model_dump_json(by_alias=True) == frozen
    assert reopened.query.sha256 == old_query.sha256
    selected = grant(reopened)
    reads, unavailable = native.read_selected(reopened, selected, GM)
    assert reads and not unavailable
    assert {read.assertion.assertion_id for read in reads} == set(selected.assertion_ids)
    assert all(read.evidence and read.spans for read in reads)


# Prepared source membership already owns the immutable Graph revision. These
# tests exercise the real Core query owner, not a replacement catalog producer.
def _prepared_query_source(lane):
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import prepare_native_source_context
    binding = SimpleNamespace(**vars(bound(lane)), provisioning_id=None)
    context = prepare_native_source_context(managed_world_id=lane.world.world_id,
        principal=GM, repository=lane.repo, resolve_identity=lambda _: binding)
    return context, binding


def test_source_and_graph_routes_enabled_selective_and_preserves_result(monkeypatch):
    from contextlib import nullcontext
    from apps.live_control_server.services import plan_source_turn as owner

    monkeypatch.setenv("DMB_SELECTIVE_PREPARATION", "1")
    source, authority, context, query = object(), object(), object(), object()
    principal, resolver, identity = object(), object(), object()
    calls = []

    def selective(*args, **kwargs):
        calls.append((args, kwargs))
        return source, authority, context, query

    monkeypatch.setattr(owner, "prepare_selective_query", selective)
    result = owner.prepare_source_and_graph(
        "world:test", principal, revision_id="rev:pinned", resolve_identity=identity,
        resolve_query=resolver, phase=nullcontext, allow_selective=True,
        prepare_source=lambda *a, **k: pytest.fail("unexpected second preparation"),
        source_phase="source", query_phase="query",
    )
    assert result == (context, query, source, authority)
    assert calls == [(("world:test", principal, resolver), {
        "revision_id": "rev:pinned", "resolve_identity": identity, "phase": nullcontext,
        "source_phase": "source", "query_phase": "query",
    })]


def test_source_and_graph_selective_missing_head_does_not_resolve_again(monkeypatch):
    from apps.live_control_server.services import plan_source_turn as owner
    from application_state.agent_conversation import types as t

    monkeypatch.setenv("DMB_SELECTIVE_PREPARATION", "1")
    monkeypatch.setattr(owner, "prepare_selective_query", lambda *a, **k: None)
    context, query, source, authority = owner.prepare_source_and_graph(
        "world:test", object(), revision_id="rev:pinned", allow_selective=True,
        resolve_query=lambda *_: pytest.fail("unexpected query"),
        prepare_source=lambda *a, **k: pytest.fail("unexpected second preparation"),
    )
    assert context is source is None
    assert isinstance(query, t.NativePlanQueryUnavailableV1)
    assert query.reason == "native_graph_head_unavailable"
    assert isinstance(authority, t.NativeCorpusUnavailableV1)
    assert authority.failure_code == "native_source_head_unavailable"


@pytest.mark.parametrize("enabled,allowed,with_query", [
    (False, True, True), (True, False, True), (True, True, False),
])
def test_source_and_graph_skips_selective_without_all_gates(monkeypatch, enabled, allowed, with_query):
    from apps.live_control_server.services import plan_source_turn as owner

    monkeypatch.setenv("DMB_SELECTIVE_PREPARATION", "1" if enabled else "0")
    monkeypatch.setattr(owner, "prepare_selective_query", lambda *a, **k: pytest.fail("unexpected selective probe"))
    authority = object()
    source = SimpleNamespace(authority=authority)
    context, query = object(), object()
    preparations = []

    def prepare(*args, **kwargs):
        preparations.append((args, kwargs))
        return source, authority

    result = owner.prepare_source_and_graph(
        "world:test", object(), revision_id="rev:pinned", allow_selective=allowed,
        prepare_source=prepare, resolve_query=(lambda selected: (context, query)) if with_query else None,
    )
    assert result == ((context if with_query else None), (query if with_query else None), source, authority)
    assert len(preparations) == 1
    assert preparations[0][1]["revision_id"] == "rev:pinned"


def test_selective_plan_fallback_keeps_the_already_resolved_head(lane, monkeypatch):
    from contextlib import contextmanager, nullcontext

    from apps.live_control_server.services.plan_source_turn import prepare_selective_query
    from dungeonmind.application import vnext
    from dungeonmind.infrastructure.postgres import selective_query

    publish(lane, qualified=True)
    existing, binding = _prepared_query_source(lane)
    repo = lane.repo
    head = repo.get_head(binding.native_world_id)
    assert head.head_revision_id == existing.authority.revision_id
    observed = []
    probe_exited = False
    ordinary_opener = vnext.open_native_text_source_access_context

    def moving_head(space_id):
        assert space_id == binding.native_world_id
        if observed:
            return SimpleNamespace(head_revision_id="rev:published-after-the-probe")
        return head

    @contextmanager
    def inactive(repository, *, request, **fields):
        assert repository is repo
        nonlocal probe_exited
        observed.append(request.revision_id)
        yield None
        probe_exited = True

    def open_ordinary(**options):
        assert probe_exited, "fallback retained a transaction for an inactive projection"
        return ordinary_opener(**options)

    def compose(source):
        assert source.selective_query is None
        return prepare_query(lane.world.world_id, "What did B do?", GM, source_context=source,
                             resolve_binding=lambda _: binding)

    monkeypatch.setattr(repo, "get_head", moving_head)
    monkeypatch.setattr(selective_query, "open_selective_source_query", inactive)
    monkeypatch.setattr(vnext, "open_native_text_source_access_context", open_ordinary)
    prepared, authority, context, query_result = prepare_selective_query(
        lane.world.world_id, GM, compose, phase=lambda _: nullcontext(), repository=repo,
        resolve_identity=lambda _: binding,
    )
    assert observed == [head.head_revision_id]
    assert prepared.authority == authority
    assert authority.revision_id == query_result.authority.revision_id == head.head_revision_id
    assert context.repository is repo


@pytest.mark.parametrize("role", ["gm", "player"])
def test_selective_plan_constructs_request_for_verified_audience_schema(monkeypatch, role):
    from contextlib import contextmanager, nullcontext
    from dataclasses import dataclass

    from dungeonmind.application.vnext.builder import NATIVE_AUDIENCE_GRAPH_SCHEMA
    from dungeonmind.contracts.vnext import ProjectionRequestV2
    from dungeonmind.infrastructure.postgres import selective_query
    from graph_memory.vnext.domain_runtime import GM_LABEL, PLAYER_LABEL

    from apps.live_control_server.services import plan_source_turn

    repo = object()
    source, reader = object(), object()
    requests = []

    @dataclass(frozen=True)
    class Prepared:
        authority: str = "rev:pinned"
        selective_query: object | None = None

    @contextmanager
    def selective(repository, *, request, request_for_schema, **options):
        assert repository is repo
        selected = request_for_schema(NATIVE_AUDIENCE_GRAPH_SCHEMA)
        assert isinstance(selected, ProjectionRequestV2)
        assert (selected.space_id, selected.revision_id) == (request.space_id, request.revision_id)
        expected_audience = [GM_LABEL, PLAYER_LABEL] if role == "gm" else [PLAYER_LABEL]
        assert selected.audience_labels == expected_audience
        assert "standing_selector" not in selected.model_dump()
        requests.append(selected)
        yield source, reader

    def prepare_source(*, open_access, repository, **options):
        assert open_access(
            repository=repository, space_id="space:pinned", revision_id="rev:pinned",
            audience_labels=(), domain_contract=None,
        ) is source
        return Prepared()

    def compose(prepared):
        assert prepared.selective_query is reader
        return "context", "query"

    monkeypatch.setattr(selective_query, "open_selective_source_query", selective)
    monkeypatch.setattr(plan_source_turn, "prepare_native_source_context", prepare_source)
    _, authority, _, _ = plan_source_turn.prepare_selective_query(
        "world:pinned", SimpleNamespace(role=role), compose,
        phase=lambda _: nullcontext(), repository=repo,
    )
    assert len(requests) == 1
    assert authority == "rev:pinned"


def test_prepared_native_query_reuses_core_revision_and_preserves_exact_catalog(lane, monkeypatch):
    from apps.live_control_server.services import native_graph_reads as native
    from apps.live_control_server.services.agent_turn_trace import AgentTurnTraceBuilder

    trace = AgentTurnTraceBuilder(agent_thread_id=None, turn_id=None,
        runtime="test", backend="test", mode="test")
    publish(lane, qualified=True)
    source, binding = _prepared_query_source(lane)
    _, expected = prepare_query(lane.world.world_id, 'What did B do?', GM,
        repository=lane.repo, resolve_binding=lambda _: binding)
    def redundant(*args, **kwargs):
        pytest.fail('Prepared query reloaded its already admitted native revision')
    monkeypatch.setattr(lane.repo, 'get_revision', redundant)
    monkeypatch.setattr(native.statements.native, 'repository', redundant)
    context, actual = prepare_query(lane.world.world_id, 'What did B do?', GM,
        source_context=source, resolve_binding=lambda _: binding,
        measure_work=trace.measure_host_work)
    assert [span["name"] for span in trace.spans] == [
        "native_turn_graph_projection", "native_turn_graph_entity_search",
        "native_turn_graph_complete_entity_read", "native_turn_graph_match_catalog",
    ]
    assert all(span["status"] == "ok" for span in trace.spans)
    assert actual == expected
    assert context.repository is source.repository
    assert context.pinned[1] is source.access
    assert context.pinned[2] == context.pinned[0].domain_contract
    assert context.pinned[3] == context.pinned[0].semantic_profile
    assert context.query.authority.acquisition_epoch == source.authority.acquisition_epoch


@pytest.mark.parametrize('corruption', [
    'world', 'revision', 'domain', 'profile', 'epoch', 'access_world', 'parsed_revision',
])
def test_prepared_native_query_refuses_mismatched_authority_before_search(lane, monkeypatch, corruption):
    from apps.live_control_server.services import native_graph_reads as native
    source, binding = _prepared_query_source(lane)
    if corruption == 'world':
        source = replace(source, authority=source.authority.model_copy(update={'native_world_id': 'other'}))
    elif corruption == 'revision':
        source = replace(source, authority=source.authority.model_copy(update={'revision_id': 'other'}))
    elif corruption in {'domain', 'profile'}:
        name = corruption + '_ref'
        changed = getattr(source.authority, name).model_copy(update={'descriptor_sha256': 'f' * 64})
        source = replace(source, authority=source.authority.model_copy(update={name: changed}))
    elif corruption == 'epoch':
        source = replace(source, authority=source.authority.model_copy(
            update={'acquisition_epoch': source.authority.acquisition_epoch + 1}))
    elif corruption == 'access_world':
        source = replace(source, access=replace(source.access, space_id='other'))
    else:
        parsed = replace(source.access.parsed,
            identity=replace(source.access.parsed.identity, revision_id='other'))
        source = replace(source, access=replace(source.access, parsed=parsed))
    monkeypatch.setattr(native.SearchReadService, 'search_entities',
        lambda *a, **k: pytest.fail('Mismatched prepared authority reached Core search'))
    with pytest.raises(ValueError, match='capabilities differ|Prepared native query differs'):
        prepare_query(lane.world.world_id, 'What did B do?', GM,
            source_context=source, repository=lane.repo, resolve_binding=lambda _: binding)


def test_prepared_native_query_refuses_different_repository(lane):
    source, binding = _prepared_query_source(lane)
    with pytest.raises(ValueError, match='requires its source repository'):
        prepare_query(lane.world.world_id, 'What did B do?', GM,
            source_context=source, repository=object(), resolve_binding=lambda _: binding)


def test_prepared_native_query_still_refuses_binding_movement(lane):
    source, binding = _prepared_query_source(lane)
    moved = SimpleNamespace(**(vars(binding) | {'binding_version': 2}))
    bindings = iter((binding, moved))
    with pytest.raises(ValueError, match='binding changed during native query'):
        prepare_query(lane.world.world_id, 'What did B do?', GM,
            source_context=source, repository=lane.repo, resolve_binding=lambda _: next(bindings))


@pytest.mark.parametrize('unavailable', [False, True])
def test_prospective_batch_reaches_ordinary_writer_frontier_without_synthetic_finish(
        lane, tmp_path, monkeypatch, unavailable, native_read_admission_probes):
    _ordinary_native_case(lane, tmp_path, monkeypatch, False, unavailable,
        None, None, False, native_read_admission_probes, prospective=True)


def test_opening_app_proof_rejects_forged_accounting_with_unchanged_actual_sdk_bytes(
        lane, tmp_path, monkeypatch, native_read_admission_probes):
    _ordinary_native_case(lane, tmp_path, monkeypatch, False, False,
        None, None, False, native_read_admission_probes, prospective=True, opening_accounting_probe=True)


def test_interrupted_actual_opening_retains_unknown_attempt_without_provider_replay(
        lane, tmp_path, monkeypatch, native_read_admission_probes):
    _ordinary_native_case(lane, tmp_path, monkeypatch, False, False,
        None, 'opening_timeout', False, native_read_admission_probes)


def test_citation_closure_counts_distinct_evidence_across_reads(monkeypatch):
    from types import SimpleNamespace
    from application_state.agent_conversation import native_plan_assertions as owner
    from application_state.agent_conversation.types import NativeAssertionClaimV1

    metadata = {"standing": "provisional"}
    first_span = SimpleNamespace(evidence_ref_id="pdf-region-1")
    second_span = SimpleNamespace(evidence_ref_id="pdf-region-2")
    assertion = SimpleNamespace(assertion_id="assertion-A", metadata=metadata)
    first = SimpleNamespace(event_id="authored-read")
    repeat = SimpleNamespace(event_id="search-read")
    read = SimpleNamespace(assertion=assertion, spans=(first_span,))
    reads = {(first.event_id, assertion.assertion_id): (first, read),
             (repeat.event_id, assertion.assertion_id): (repeat, read)}
    claim = NativeAssertionClaimV1.model_construct(
        text="A cited Plan card", assertion_ids=[assertion.assertion_id], qualifications=[metadata])

    def citation(receipt, authorization, event, selected, span, *, index, pending_identity=None):
        assert pending_identity is None
        return SimpleNamespace(segment_index=index, read_event_id=event.event_id,
            assertion_id=selected.assertion.assertion_id, evidence_ref_id=span.evidence_ref_id)

    monkeypatch.setattr(owner, "citation", citation)
    completion = SimpleNamespace(answer_segments=[claim],
        native_assertion_citations=[citation(None, None, first, read, first_span, index=0)])
    owner.validate_citation_records(completion, None, None, reads)

    reads[(repeat.event_id, assertion.assertion_id)] = (
        repeat, SimpleNamespace(assertion=assertion, spans=(first_span, second_span)))
    with pytest.raises(ValueError, match="omitted a supporting span"):
        owner.validate_citation_records(completion, None, None, reads)

    completion.native_assertion_citations[0].read_event_id = "unadmitted-read"
    with pytest.raises(ValueError, match="lacks exact included support"):
        owner.validate_citation_records(completion, None, None, reads)


def test_relationship_grounding_uses_exact_admitted_names_and_support():
    from application_state.agent_conversation.native_corpus import NativeBodySupport
    from application_state.agent_conversation.native_plan_assertions import NativeAssertionLocationV1
    from application_state.agent_conversation.surface_evidence_answer import _ground_relationship

    pin = NativeAssertionLocationV1(evidence_ref_id="pin", source_artifact_id="doc",
        source_revision_id="rev", body_sha256="a"*64, start_byte=10, end_byte=20, span_sha256="b"*64)
    def record(subject, predicate, value):
        return None, SimpleNamespace(spans=[pin], assertion=SimpleNamespace(
            subject_entity_id=subject, predicate=predicate, value=value, assertion_id=subject + predicate))

    def name(subject):
        return record(subject, "dnd5e:name", SimpleNamespace(kind="literal", value=subject))

    def excerpt(start, revision="rev"):
        source = SimpleNamespace(artifact=SimpleNamespace(source_artifact_id="doc"),
            revision=SimpleNamespace(source_revision_id=revision, content_sha256="a"*64))
        section = SimpleNamespace(byte_start=start, byte_end=start+10)
        read = SimpleNamespace(excerpt=SimpleNamespace(section=section, text="0123456789"))
        return NativeBodySupport("body0", read, SimpleNamespace(source=source))

    edge = record("A", "leads", SimpleNamespace(kind="entity_ref", entity_id="B"))
    available = [edge, name("B"), name("C")]
    claimed = "C leads B."
    gap = _ground_relationship(claimed, available, selected={"Aleads"})
    assert "can’t verify" in gap and claimed not in gap
    assert _ground_relationship(claimed, available, excerpts=[excerpt(10)]) == gap
    assert _ground_relationship(claimed, available, excerpts=[excerpt(0)]) == claimed
    assert _ground_relationship(claimed, available, excerpts=[excerpt(10, "old")]) == claimed
    assert _ground_relationship("A leads B.", available + [name("A")], selected={"Aleads"}) == "A leads B."
    from application_state.agent_conversation.native_corpus import PriorBodyWriterSupport
    from application_state.agent_conversation.retained_conversation import RetainedBodySupport

    for start in (0, 10):
        expected = gap if start == 10 else claimed
        item = excerpt(start)
        retained = RetainedBodySupport(item.handle, item.read, item.catalog, None)
        clause = SimpleNamespace(source_artifact_id="doc", source_revision_id="rev", source_body_sha256="a"*64,
                                 clause_start_byte=start, clause_end_byte=start+10)
        citation = SimpleNamespace(source_artifact_id="doc", native_source_revision_id="rev",
            content_sha256="a"*64, excerpt_sha256=("b" if start == 10 else "c")*64)
        prior = PriorBodyWriterSupport("prior", None, SimpleNamespace(original_citation=citation))
        assert _ground_relationship(claimed, available, excerpts=[retained]) == expected
        assert _ground_relationship(claimed, available, excerpts=[prior]) == expected
        assert _ground_relationship(claimed, available, clauses=[clause]) == expected


def test_plan_repeated_detail_keeps_excerpt_and_replays(lane, tmp_path, monkeypatch, native_read_admission_probes):
    _ordinary_native_case(
        lane, tmp_path, monkeypatch, False, False, None, None, False, native_read_admission_probes,
        anchored='Check the gate. What does the open page say about the gate?', repeated_gap=True,
    )
