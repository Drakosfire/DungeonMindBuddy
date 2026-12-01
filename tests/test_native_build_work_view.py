"""Projection unit checks; actual SDK/admission qualification remains separate."""
from types import SimpleNamespace
from uuid import uuid4
import json
import pytest
from application_state.agent_conversation.native_build_work_view import (
    semantic_frame, selection_aliases, resolve_selectors,
)
from application_state.agent_conversation.build_primary_context import NATIVE_WORK_SCHEMA


def example():
    read, draft = str(uuid4()), str(uuid4())
    host = {'schema': NATIVE_WORK_SCHEMA, 'source_basis': {'document_id': 'host-page', 'visibility': 'internal'},
        'artifact_under_edit': {'policy': 'host-policy', 'role': 'host-role',
            'sections': [{'read_id': read, 'line_start': 1, 'line_end': 2,
                'text_ref': 'working_draft_context'}]},
        'working_draft_context': {'record_id': draft, 'snapshot_sha256': 'a'*64,
            'policy': 'host-policy', 'role': 'host-role', 'draft_markdown': 'Exact source\nquote.'}}
    return host, SimpleNamespace(policy=SimpleNamespace(action=None), events=[])


def test_local_source_and_draft_selectors_preserve_exact_single_body():
    host, execution = example()
    view = semantic_frame(host, execution)['build_work']
    assert view['current_draft']['markdown'] == host['working_draft_context']['draft_markdown']
    assert view['saved_sections'][0]['body_ref'] == 'current_draft'
    assert 'text' not in view['saved_sections'][0]
    wire = json.dumps(view)
    assert host['artifact_under_edit']['sections'][0]['read_id'] not in wire
    assert host['working_draft_context']['record_id'] not in wire
    assert 'snapshot_sha256' not in wire and 'host-policy' not in wire


def test_semantic_reply_keeps_domain_text_and_aliases_without_policy_flags(monkeypatch):
    from application_state.agent_conversation import native_build_work_view as view
    host, execution = example()
    host['working_draft_context']['draft_markdown'] = 'Our fictional motto is citation_policy.'
    monkeypatch.setattr(view, 'semantic_reply_eligible', lambda *_: True)
    result = semantic_frame(host, execution, supplied_source_references=True,
        typed_source_answer=True, lore_page_limitations=True,
        lore_request_reference=True, semantic_reply=True)['build_work']
    assert result['current_draft']['markdown'] == 'Our fictional motto is citation_policy.'
    assert result['current_draft']['selection'] == 'draft0'
    assert not {'citation_policy', 'source_answer_policy', 'lore_limitation_policy'} & set(result)
    # The frozen producer still reconstructs its original host-policy projection.
    old = semantic_frame(host, execution, supplied_source_references=True)['build_work']
    assert old['citation_policy'] == 'supplied_source_references_v1'


def test_semantic_reply_cannot_drop_its_host_evidence_contract(monkeypatch):
    from application_state.agent_conversation import native_build_work_view as view
    host, execution = example()
    monkeypatch.setattr(view, 'semantic_reply_eligible', lambda *_: True)
    flags = dict(supplied_source_references=True, typed_source_answer=True,
        lore_page_limitations=True, lore_request_reference=True, semantic_reply=True)
    for field in ('supplied_source_references', 'typed_source_answer',
                  'lore_page_limitations', 'lore_request_reference'):
        with pytest.raises(ValueError, match='captured work and host policies'):
            semantic_frame(host, execution, **(flags | {field: False}))
    monkeypatch.setattr(view, 'semantic_reply_eligible', lambda *_: False)
    with pytest.raises(ValueError, match='captured work and host policies'):
        semantic_frame(host, execution, **flags)


def test_only_selector_slots_are_resolved_and_foreign_choices_refused():
    host, _ = example()
    identity = host['artifact_under_edit']['sections'][0]['read_id']
    alias = selection_aliases(host)[identity]
    row = {'text': alias, 'supporting_quotes': [alias], 'section_read_ids': [alias]}
    result = resolve_selectors(row, host)
    assert result == row | {'section_read_ids': [identity]}
    with pytest.raises(ValueError, match='Unknown Build'):
        resolve_selectors({'read_id': identity}, host)


def test_unknown_work_fields_require_classification():
    host, execution = example()
    with pytest.raises(ValueError, match='Unclassified'):
        semantic_frame(host | {'future_owner_field': 'unexpected'}, execution)


@pytest.mark.parametrize('selection', [None, {'end': 987654, 'text': 'Keep this passage.'}])
def test_reader_reconstructs_historical_and_semantic_edit_targets(monkeypatch, selection):
    from hashlib import sha256
    from application_state.agent_conversation import build_primary_context as primary
    from application_state.agent_conversation.native_build_work_view import has_semantic_edit_target

    host, execution = example()
    host['captured_editor'] = {'basis': {'caret': 987650, **({'selection': selection} if selection else {})}}
    execution.policy.provider_roles = SimpleNamespace(writer=SimpleNamespace(model='fixture-writer'))
    monkeypatch.setattr(primary, 'native_work_frame', lambda *_: host)
    historical = semantic_frame(host, execution, semantic_edit_target=False)
    future = semantic_frame(host, execution, semantic_edit_target=True)
    assert semantic_frame(host, execution) == future
    assert historical['build_work']['edit_target']['caret'] == 987650
    expected = {'kind': 'replace_selection', 'text': selection['text']} if selection else {'kind': 'insert_at_caret'}
    assert future['build_work']['edit_target'] == expected
    assert has_semantic_edit_target(future) and not has_semantic_edit_target(historical)
    assert '987650' not in json.dumps(future) and '987654' not in json.dumps(future)

    def raw(frame):
        return json.dumps({'model': 'fixture-writer', 'input': [{'role': 'user', 'content': json.dumps(frame)}],
                           'text': {'format': {'name': 'historical-format'}}})

    for frame in (historical, future):
        wire = raw(frame)
        assert primary.verify_native_work_input(execution, None, wire) == sha256(wire.encode()).hexdigest()
    altered = json.loads(json.dumps(future))
    altered['build_work']['edit_target']['text'] = 'fabricated'
    with pytest.raises(ValueError, match='exact saved-work'):
        primary.verify_native_work_input(execution, None, raw(altered))
    if selection:
        altered = json.loads(json.dumps(future))
        altered['build_work']['edit_target']['kind'] = 'insert_at_caret'
        altered['build_work']['edit_target'].pop('text')
        with pytest.raises(ValueError, match='exact saved-work'):
            primary.verify_native_work_input(execution, None, raw(altered))


def test_future_edit_target_refuses_missing_or_competing_authority():
    host, execution = example()
    with pytest.raises(ValueError, match='captured editor'):
        semantic_frame(host, execution, semantic_edit_target=True)
    host['captured_editor'] = {'basis': {'caret': 1}, 'boundary_editor_json': '{}'}
    with pytest.raises(ValueError, match='unambiguous'):
        semantic_frame(host, execution, semantic_edit_target=True)
    host['captured_editor']['page_body_offer'] = {'end': 2}
    assert semantic_frame(host, execution)['build_work']['edit_target'] == {'kind': 'contextual_paragraph'}
    with pytest.raises(ValueError, match='unambiguous'):
        semantic_frame(host, execution, semantic_edit_target=True)


@pytest.mark.parametrize('offers', [('page_body',), ('page_end',), ('page_body', 'page_end')])
@pytest.mark.parametrize('selection', [None, {'end': 987654, 'text': 'Selected passage.'}])
def test_semantic_page_offer_reader_binds_exact_host_frame(monkeypatch, offers, selection):
    from application_state.agent_conversation import build_primary_context as primary
    from application_state.agent_conversation.native_build_work_view import has_semantic_edit_target
    host, execution = example()
    host['captured_editor'] = {'basis': {'caret': 987650, **({'selection': selection} if selection else {})},
        **{name + '_offer': {'end': 987699} for name in offers}}
    execution.policy.provider_roles = SimpleNamespace(writer=SimpleNamespace(model='fixture-writer'))
    monkeypatch.setattr(primary, 'native_work_frame', lambda *_: host)
    legacy = semantic_frame(host, execution, semantic_edit_target=False)
    future = semantic_frame(host, execution, semantic_edit_target=True)
    assert semantic_frame(host, execution) == future
    target = future['build_work']['edit_target']
    assert target == {'kind': 'offered_page_targets', 'offers': list(offers), 'captured': (
        {'kind': 'replace_selection', 'text': selection['text']} if selection else {'kind': 'insert_at_caret'})}
    assert has_semantic_edit_target(future) and not has_semantic_edit_target(legacy)
    assert '987650' not in json.dumps(future) and '987699' not in json.dumps(future)
    for frame in (legacy, future):
        raw = json.dumps({'model': 'fixture-writer', 'input': [{'role': 'user', 'content': json.dumps(frame)}]})
        assert primary.verify_native_work_input(execution, None, raw)
    target['offers'] = list(reversed(offers)) if len(offers) > 1 else ['page_body', 'page_end']
    raw = json.dumps({'model': 'fixture-writer', 'input': [{'role': 'user', 'content': json.dumps(future)}]})
    with pytest.raises(ValueError, match='exact saved-work'):
        primary.verify_native_work_input(execution, None, raw)


def test_semantic_page_offer_packet_cross_checks_both_carriers():
    from application_state.agent_conversation.build_proposal_input import proposal_packet_text
    target = {'kind': 'offered_page_targets', 'captured': {'kind': 'insert_at_caret'},
              'offers': ['page_body', 'page_end']}
    packet = {'task': 'compose_current_page', 'surface_work': {'build_work': {'edit_target': target}},
              'page_body_offer': True, 'page_end_offer': True}
    text = json.dumps(packet)
    image = {'type': 'input_image', 'image_url': 'data:image/jpeg;base64,AA==', 'detail': 'high'}
    carrier = {'input': [{'role': 'user', 'content': [{'type': 'input_text', 'text': text}, image]}]}
    assert proposal_packet_text({'input': text}) == text
    assert proposal_packet_text(carrier) == text
    for altered in (packet | {'page_body_offer': {'end': 42}}, packet | {'page_end_offer': False},
                    {key: value for key, value in packet.items() if key != 'page_end_offer'},
                    packet | {'surface_work': {'build_work': {'edit_target': target | {'offers': ['page_end', 'page_body']}}}},
                    packet | {'surface_work': {'build_work': {'edit_target': target | {'offers': ['page_body', 'page_body']}}}},
                    packet | {'surface_work': {'build_work': {'edit_target': target | {'offers': ['page_body', 'other']}}}},
                    packet | {'surface_work': {'build_work': {'edit_target': target | {'offers': []}}}},
                    packet | {'surface_work': {'build_work': {'edit_target': target | {'captured': {'kind': 'insert_at_caret', 'caret': 1}}}}}):
        with pytest.raises(ValueError):
            proposal_packet_text({'input': json.dumps(altered)})
        with pytest.raises(ValueError):
            proposal_packet_text({'input': [{'role': 'user', 'content': [
                {'type': 'input_text', 'text': json.dumps(altered)}, image]}]})
    historical = '{"task":"compose_current_page","page_body_offer":{"end":42}}'
    assert proposal_packet_text({'input': historical}) == historical


@pytest.mark.parametrize('extra', [
    {'boundary_editor_json': '{}'},
    {'boundary_editor_json': '{}', 'page_body_offer': {'end': 42}},
])
def test_default_preserves_contextual_projection(extra):
    host, execution = example()
    host['captured_editor'] = {'basis': {'caret': 17}, **extra}
    assert semantic_frame(host, execution) == semantic_frame(host, execution, semantic_edit_target=False)


@pytest.mark.parametrize('digest', [None, '', 'not-a-digest'])
def test_build_authorization_requires_a_valid_complete_work_commitment(digest):
    from pydantic import ValidationError
    from application_state.agent_conversation.native_execution import NativeBuildWriterAuthorizedV2
    from tests.test_surface_native_execution import component, native_writer
    _, root = component('build')
    old = native_writer('build', root.policy, sequence=0)
    data = old.model_dump(mode='json', by_alias=True)
    data['kind'] = 'native_build_writer_authorized_v2'
    data['work_frame_sha256'] = digest
    with pytest.raises(ValidationError):
        NativeBuildWriterAuthorizedV2.model_validate_json(json.dumps(data))


def test_build_authorization_cannot_be_relabelled_as_a_plan_writer():
    from pydantic import ValidationError
    from application_state.agent_conversation.native_execution import NativeBuildWriterAuthorizedV2
    from tests.test_surface_native_execution import component, native_writer, execution
    context, root = component('plan')
    old = native_writer('plan', root.policy, sequence=0)
    data = old.model_dump(mode='json', by_alias=True) | {
        'kind': 'native_build_writer_authorized_v2', 'work_frame_sha256': 'a'*64}
    event = NativeBuildWriterAuthorizedV2.model_validate_json(json.dumps(data))
    with pytest.raises(ValidationError, match='Build work authorization cannot'):
        execution(context.context_receipt_sha256, root.policy, [event])


def _committed_related_case():
    from application_state.agent_conversation import types as t
    from application_state.agent_conversation.native_execution import NativeBuildWriterAuthorizedV2
    from application_state.agent_conversation.native_writer import model_work_frame
    from tests.test_surface_native_related_pages import case
    from tests.test_surface_native_work_input import produce
    from tests.test_surface_native_completion import answer
    from tests.test_surface_native_execution import execution
    context, record, work = case()
    host = model_work_frame(context, record, **work)
    def project(value):
        view = semantic_frame(value, record)
        value.clear()
        value.update(view)
    stored, old, proof, _ = produce(context, record, work, mutate=project,
        candidate=answer([{'kind': 'discussion', 'text': 'No related claim selected.'}]))
    auth = NativeBuildWriterAuthorizedV2.model_validate_json(json.dumps(
        old.model_dump(mode='json', by_alias=True) | {
            'kind': 'native_build_writer_authorized_v2',
            'work_frame_sha256': t.canonical_sha256(host)}))
    stored = execution(context.context_receipt_sha256, stored.policy,
        [auth if e.event_id == auth.event_id else e for e in stored.events])
    return context, stored, auth, proof, work


def test_unused_related_read_mapping_is_committed_before_alias_resolution():
    from application_state.agent_conversation import build_related_pages as related
    from application_state.agent_conversation.native_writer import verify_input_records
    from tests.test_surface_native_execution import execution
    context, stored, auth, proof, work = _committed_related_case()
    verify_input_records(context, stored, auth, proof['prepared_request_json'], **work)
    read = next(e for e in stored.events if isinstance(e, related.RelatedPageRead))
    from uuid import UUID
    altered = read.model_copy(update={'read_id': UUID(int=read.read_id.int ^ 1)})
    mutated = execution(context.context_receipt_sha256, stored.policy,
        [altered if e.event_id == read.event_id else e for e in stored.events])
    with pytest.raises(ValueError, match='complete work commitment'):
        verify_input_records(context, mutated, auth, proof['prepared_request_json'], **work)


def test_semantic_build_carrier_cannot_downgrade_to_historical_authorization():
    from application_state.agent_conversation.native_execution import NativeWriterAuthorizedV1
    from application_state.agent_conversation.native_writer import verify_input_records
    from tests.test_surface_native_execution import execution
    context, stored, auth, proof, work = _committed_related_case()
    data = auth.model_dump(mode='json', by_alias=True)
    data.pop('work_frame_sha256')
    data['kind'] = 'native_writer_authorized_v1'
    old = NativeWriterAuthorizedV1.model_validate_json(json.dumps(data))
    downgraded = execution(context.context_receipt_sha256, stored.policy,
        [old if e.event_id == auth.event_id else e for e in stored.events])
    with pytest.raises(ValueError, match='complete authorization commitment'):
        verify_input_records(context, downgraded, old, proof['prepared_request_json'], **work)


@pytest.mark.parametrize('operation,schema,task', [
    ('propose_build_insertion','dmb_build_compose_input_v1','compose_current_page'),
    ('prepare_build_image','dmb_build_image_direction_input_v1','prepare_image_direction'),
])
@pytest.mark.parametrize('current_outer', [False, True])
def test_creative_carriers_refuse_mixed_work_generations(operation, schema, task, current_outer, monkeypatch):
    from application_state.agent_conversation.native_writer import _input_frames
    host, execution = example()
    from tests.test_surface_native_execution import component
    _, execution = component('build')
    monkeypatch.setattr('application_state.agent_conversation.build_intentional_response.selected_action',
        lambda _: SimpleNamespace(operation=operation))
    work = host if current_outer else semantic_frame(host, execution)
    packet = ({'task': task} if current_outer else {'schema': schema}) | {'surface_work': work}
    with pytest.raises(ValueError, match='mix historical and current'):
        _input_frames(json.dumps({'input': json.dumps(packet)}), execution, host['schema'])


def test_reopens_historical_draft_with_statblock_in_original_writer_format(monkeypatch):
    from hashlib import sha256
    from application_state.agent_conversation import build_primary_context
    from application_state.agent_conversation.native_build_work_view import VARIANT_WRITER_FORMAT

    host, execution = example()
    execution.policy.provider_roles = SimpleNamespace(writer=SimpleNamespace(model="fixture-writer"))
    host["response_contract"] = {
        "policy": "fixture", "requested_work": "draft_in_conversation", "intent_family": "discuss",
        "operation": "answer_from_sources", "purpose": "fulfill", "barrier": None,
        "barrier_detail": None, "capabilities": {}, "available_followups": [], "contract_sha256": "fixture",
    }
    definition = {"identity": {"name": "Fixture"}, "ruleset": {"name": "fixture-rules"}}
    host["saved_statblocks"] = [{"definition": definition}]
    monkeypatch.setattr(build_primary_context, "native_work_frame", lambda *_: host)

    historical = semantic_frame(host, execution)
    assert historical["build_work"]["saved_statblocks"] == [
        {"mechanics": {"identity": {"name": "Fixture"}}},
    ]
    assert "statblock_variant_guidance" not in historical["build_work"]
    current = semantic_frame(host, execution, include_variant=True)
    assert current["build_work"]["saved_statblocks"] == [
        {"mechanics": definition, "variant_source": "statblock0"},
    ]

    def body(frame, name):
        return json.dumps({
            "model": "fixture-writer",
            "input": [{"role": "user", "content": json.dumps(frame)}],
            "text": {"format": {"name": name}},
        })

    old_name = "surface_native_evidence_selectors_v2"
    from application_state.agent_conversation.native_build_work_view import VARIANT_EDITS_FORMAT

    edits = semantic_frame(host, execution, include_variant=True, variant_edits=True)
    assert "add_rules" in edits["build_work"]["statblock_variant_guidance"]
    for wire, name in [(historical, old_name), (current, VARIANT_WRITER_FORMAT), (edits, VARIANT_EDITS_FORMAT)]:
        raw = body(wire, name)
        assert build_primary_context.verify_native_work_input(
            execution, None, raw,
        ) == sha256(raw.encode()).hexdigest()
    with pytest.raises(ValueError, match="exact saved-work"):
        build_primary_context.verify_native_work_input(execution, None, body(current, old_name))


@pytest.mark.parametrize("variant_format, offered_field", [(False, True), (True, False)])
def test_variant_field_must_match_the_producing_writer_format(variant_format, offered_field):
    from application_state.agent_conversation.native_completion import normalize_candidate

    execution = SimpleNamespace(policy=SimpleNamespace(action=SimpleNamespace(surface_id="play")))
    evidence = SimpleNamespace(lore_outcome=False, semantic_reply=False, generic_limitations=False, variant_format=variant_format, frame={"answer_policy": "fixture"})
    candidate = {
        "schema": "fixture", "answer_segments": [], "limitations": [], "requested_detail_gaps": [],
    }
    if offered_field:
        candidate["statblock_variant"] = None
    with pytest.raises(ValueError, match="exact producing answer policy"):
        normalize_candidate(candidate, None, execution, None, evidence)


def test_statblock_rule_edits_preserve_unmentioned_mechanics():
    from application_state.agent_conversation.native_completion import _apply_statblock_rule_edits
    from tests.test_statblock_acceptance_reconciliation import _definition

    base = _definition().model_dump(mode="json")
    first = base["rule_elements"][0]
    addition = first | {"key": "new_rule", "costs": None}
    replacement = first | {"summary": "Explicit replacement", "costs": []}
    assembled = _apply_statblock_rule_edits(base, {
        "add_rules": [addition], "replace_rules": [replacement],
    })
    assert assembled == base | {"rule_elements": [replacement, *base["rule_elements"][1:], addition | {"costs": []}]}
    assert base == _definition().model_dump(mode="json")
    with pytest.raises(ValueError, match="key conflicts"):
        _apply_statblock_rule_edits(base, {"add_rules": [replacement], "replace_rules": []})
    with pytest.raises(ValueError, match="key conflicts"):
        _apply_statblock_rule_edits(base, {"add_rules": [], "replace_rules": [addition]})
    with pytest.raises(ValueError, match="key conflicts"):
        _apply_statblock_rule_edits(base, {"add_rules": [addition, addition], "replace_rules": []})


@pytest.mark.parametrize("usage_kind", ["manual", "once"])
def test_only_manual_single_self_reference_is_normalized_in_new_rules(usage_kind):
    from application_state.agent_conversation.native_completion import _apply_statblock_rule_edits
    from tests.test_statblock_acceptance_reconciliation import _definition

    base = _definition().model_dump(mode="json")
    first = base["rule_elements"][0]
    manual = first | {
        "key": "manual_truce", "automation_support": "manual",
        "usage": first["usage"] | {"kind": usage_kind, "uses": 1 if usage_kind == "once" else None},
        "mechanic": {"kind": "multiattack", "sequences": [
            {"element_key": "manual_truce", "count": 1, "choice_group": None},
        ]},
    }
    sequence = manual | {"key": "sequence", "mechanic": {
        "kind": "multiattack", "sequences": [
            {"element_key": first["key"], "count": 2, "choice_group": None},
        ],
    }}
    result = _apply_statblock_rule_edits(base, {"add_rules": [manual, sequence], "replace_rules": []})
    assert result == base | {"rule_elements": [
        *base["rule_elements"],
        manual | {"mechanic": {"kind": "human_adjudicated", "adjudication_tags": []}},
        sequence,
    ]}
    assert manual["mechanic"]["kind"] == "multiattack"


def test_variant_format_with_visible_reply_rejects_empty_segments_at_completion(monkeypatch):
    from application_state.agent_conversation.native_completion import normalize_candidate

    from application_state.agent_conversation import build_intentional_response

    monkeypatch.setattr(build_intentional_response, "native_review_enabled", lambda _: True)
    execution = SimpleNamespace(policy=SimpleNamespace(action=SimpleNamespace(surface_id="build")))
    evidence = SimpleNamespace(
        lore_outcome=False, semantic_reply=False,
        generic_limitations=False, variant_format=True, variant_visible_reply=True, frame={"answer_policy": "fixture"},
        work_frame={},
    )
    candidate = {
        "schema": "fixture", "answer_segments": [], "limitations": [],
        "requested_detail_gaps": [], "statblock_variant": None, "collaboration": {},
    }
    with pytest.raises(ValueError, match="requires a visible reply"):
        normalize_candidate(candidate, None, execution, None, evidence)


@pytest.mark.parametrize(
    ("quotes", "valid"),
    [
        (["Only after the bell."], True),
        ([], True),
        (["Only before the bell."], False),
        (["bell"], False),
    ],
)
def test_variant_witness_binds_unique_authored_clause_to_containing_rule(quotes, valid):
    from application_state.agent_conversation.native_completion import normalize_statblock_variant
    from tests.test_statblock_acceptance_reconciliation import _definition

    base = _definition().model_dump(mode="json")
    work = {
        "response_contract": {"requested_work": "draft_in_conversation", "operation": "answer_from_sources"},
        "saved_statblocks": [{"event_id": "4c63e929-fcec-4d8a-b787-4f908b3ce857", "definition": base}],
        "working_draft_context": {"draft_markdown": "Only after the bell. The bell falls silent."},
    }
    added = base["rule_elements"][0] | {"key": "truce"}
    proposal = {
        "source": "statblock0",
        "add_rules": [{"authored_quotes": quotes, "rule": added}],
        "replace_rules": [],
    }
    if not valid:
        with pytest.raises(ValueError, match="witness must identify exact authored text"):
            normalize_statblock_variant({"statblock_variant": proposal}, work,
                                        variant_edits=True, variant_witnesses=True)
    else:
        result = normalize_statblock_variant({"statblock_variant": proposal}, work,
                                             variant_edits=True, variant_witnesses=True)
        assert result.definition.model_dump()["rule_elements"][-1] == added


def test_carried_condition_binds_identical_text_to_playable_trigger_and_display():
    from application_state.agent_conversation.native_completion import _unwrap_witnessed_edits

    clause = "The gate opens only after the second bell."
    effect = "The guard steps aside."
    row = {
        "carried_condition": clause,
        "authored_quotes": [],
        "rule": {
            "activation": {"trigger": {"condition_text": "After a bell."}},
            "rules_text": effect,
        },
    }
    assembled, = _unwrap_witnessed_edits([row], clause, carried_condition=True)
    assert assembled["activation"]["trigger"]["condition_text"] == clause
    assert assembled["rules_text"] == f"{clause}\n\n{effect}"
    assert row["rule"]["rules_text"] == effect
    for bad_source in ("", f"{clause}\n{clause}"):
        with pytest.raises(ValueError, match="exact authored text"):
            _unwrap_witnessed_edits([row], bad_source, carried_condition=True)
    with pytest.raises(ValueError, match="requires a typed trigger"):
        _unwrap_witnessed_edits([row | {"rule": {"rules_text": effect}}], clause, carried_condition=True)


@pytest.mark.parametrize("review", [
    {"p1": "retain"},
    {"p1": "retain", "p2": "ignore"},
    {"p1": "retain", "p2": "omit", "p3": "retain"},
])
def test_variant_review_requires_every_exact_draft_handle(review):
    from application_state.agent_conversation.native_completion import normalize_statblock_variant

    work = {"working_draft_context": {"draft_markdown": "One.\r\n\r\nTwo."}}
    candidate = {"statblock_variant": {
        "passage_review": review, "source": "statblock0", "add_rules": [], "replace_rules": [],
    }}
    with pytest.raises(ValueError, match="review every offered draft passage"):
        normalize_statblock_variant(candidate, work, variant_edits=True, variant_passage_review=True)


def test_variant_passages_keep_exact_text_order_and_ignore_blank_separators():
    from application_state.agent_conversation.native_build_work_view import variant_draft_passages, variant_output_version

    work = {"working_draft_context": {"draft_markdown": "First.\r\n\t\r\n  Second.\n\nThird.\n"}}
    assert variant_draft_passages(work) == {"p1": "First.", "p2": "  Second.", "p3": "Third.\n"}
    assert variant_output_version(work) == 11
    assert variant_output_version({}) == 8


@pytest.mark.parametrize("drift", [None, "unbound", "omitted", "timing", "dependency"])
def test_retained_trigger_has_exact_binding_and_no_added_prerequisites(drift):
    from application_state.agent_conversation.native_completion import _validate_retained_trigger_bindings

    exact = "The gate opens only after the second bell."
    passages = {"p1": exact, "p2": "The guards stand aside."}
    activation = {
        "timing_text": "After a deal." if drift == "timing" else None,
        "trigger": {"source_element_key": "deal" if drift == "dependency" else None},
    }
    candidate = {
        "passage_review": {"p1": "omit" if drift == "unbound" else "retain_trigger", "p2": "retain"},
        "add_rules": [{"carried_condition": None if drift == "omitted" else exact,
                       "rule": {"activation": activation}}],
        "replace_rules": [],
    }
    if drift is None:
        _validate_retained_trigger_bindings(candidate, passages)
    else:
        with pytest.raises(ValueError, match="[Tt]rigger"):
            _validate_retained_trigger_bindings(candidate, passages)


def test_retained_v9_passage_disposition_keeps_its_completion_contract():
    from application_state.agent_conversation.native_completion import normalize_statblock_variant
    from tests.test_statblock_acceptance_reconciliation import _definition

    base = _definition().model_dump(mode="json")
    exact = "The gate opens only after the second bell."
    work = {
        "response_contract": {"requested_work": "draft_in_conversation", "operation": "answer_from_sources"},
        "saved_statblocks": [{"event_id": "4c63e929-fcec-4d8a-b787-4f908b3ce857", "definition": base}],
        "working_draft_context": {"draft_markdown": exact},
    }
    proposal = {
        "source": "statblock0",
        "passage_review": {"p1": "retain"},
        "add_rules": [{
            "authored_quotes": [], "carried_condition": None,
            "rule": base["rule_elements"][0] | {"key": "truce"},
        }],
        "replace_rules": [],
    }
    options = dict(variant_edits=True, variant_witnesses=True,
                   variant_carried_condition=True, variant_passage_review=True)
    normalize_statblock_variant({"statblock_variant": proposal}, work, **options)

    proposal["passage_review"]["p1"] = "retain_trigger"
    with pytest.raises(ValueError, match="review every offered draft passage"):
        normalize_statblock_variant({"statblock_variant": proposal}, work, **options)
    with pytest.raises(ValueError, match="requires a carried condition"):
        normalize_statblock_variant(
            {"statblock_variant": proposal}, work, variant_trigger_retention=True, **options,
        )

@pytest.mark.parametrize(
    ("handle", "valid"),
    [("p1", True), ("p2", False), ("p3", False), ("Only after the bell.", False)],
)
def test_variant_passage_witness_selects_exact_position_even_if_text_repeats(handle, valid):
    from application_state.agent_conversation.native_completion import normalize_statblock_variant
    from tests.test_statblock_acceptance_reconciliation import _definition

    base = _definition().model_dump(mode="json")
    work = {
        "response_contract": {"requested_work": "draft_in_conversation", "operation": "answer_from_sources"},
        "saved_statblocks": [{"event_id": "4c63e929-fcec-4d8a-b787-4f908b3ce857", "definition": base}],
        "working_draft_context": {"draft_markdown": "Only after the bell.\n\nOnly after the bell."},
    }
    added = base["rule_elements"][0] | {"key": "truce"}
    candidate = {"statblock_variant": {
        "source": "statblock0", "passage_review": {"p1": "retain", "p2": "omit"},
        "add_rules": [{"authored_passages": [handle], "carried_condition": None, "rule": added}],
        "replace_rules": [],
    }}
    flags = dict(variant_edits=True, variant_witnesses=True, variant_carried_condition=True,
                 variant_passage_review=True, variant_trigger_retention=True, variant_passage_witnesses=True)
    if not valid:
        with pytest.raises(ValueError, match="offered, non-omitted passage"):
            normalize_statblock_variant(candidate, work, **flags)
    else:
        result = normalize_statblock_variant(candidate, work, **flags)
        assert result.definition.model_dump()["rule_elements"][-1] == added


@pytest.mark.parametrize('choice', ['anchored', 'source_lookup', 'uncertain', 'current_saved_page'])
def test_scope_reader_accepts_exact_legacy_and_explicit_votes(choice):
    from application_state.agent_conversation import build_intentional_response as semantic
    from tests.test_build_current_scope_reader import _request, _response
    options = semantic.FUTURE_CURRENT_PAGE_SOURCE_NEED_OPTIONS
    for guidance in (semantic.FUTURE_CURRENT_PAGE_SOURCE_NEED_GUIDANCE,
                     semantic.EXPLICIT_CURRENT_PAGE_SOURCE_NEED_GUIDANCE):
        assert semantic.source_need(_request(options, guidance), _response(options, choice)) == choice
    assert semantic.source_need(_request(semantic.SOURCE_NEED_OPTIONS, semantic.SOURCE_NEED_GUIDANCE),
                                _response(semantic.SOURCE_NEED_OPTIONS, 'source_lookup')) == 'source_lookup'


def test_scope_reader_refuses_changed_guidance_options_and_ties():
    from application_state.agent_conversation import build_intentional_response as semantic
    from tests.test_build_current_scope_reader import _request, _response
    options = semantic.FUTURE_CURRENT_PAGE_SOURCE_NEED_OPTIONS
    guidance = semantic.EXPLICIT_CURRENT_PAGE_SOURCE_NEED_GUIDANCE
    with pytest.raises(ValueError):
        semantic.source_need(_request(options, guidance + ' altered'), _response(options, 'source_lookup'))
    with pytest.raises(ValueError):
        semantic.source_need(_request(options[:-1], guidance), _response(options, 'source_lookup'))
    tied = _response(options, 'source_lookup')
    tied['answers']['source_need']['probabilities']['source_lookup'] = .5
    tied['answers']['source_need']['probabilities']['current_saved_page'] = .5
    with pytest.raises(ValueError):
        semantic.source_need(_request(options, guidance), tied)


def test_scope_reader_validates_explicit_question_in_actual_selection_proof():
    from hashlib import sha256
    from application_state.agent_conversation import build_intentional_response as semantic
    from tests.test_surface_native_build_decision import sdk_case
    from tests.test_build_current_scope_reader import _request, _response
    from tests.test_build_source_free_routing import pending_execution_pair
    _, original, event, proof, trace, work = sdk_case()
    _, policy = pending_execution_pair()
    provider_roles = policy.provider_roles.model_copy(
        update={'controller': original.policy.provider_roles.controller},
    )
    policy = policy.model_copy(update={'provider_roles': provider_roles})
    request, response = json.loads(proof['request_json']), json.loads(proof['response_json'])
    decision = request['state']['decision']
    decision['state']['user_question'] = policy.action.intent.message
    decision['state']['interaction']['allowed_operations'] = list(policy.action.capabilities.operations)
    decision['state']['interaction']['capability_sha256'] = policy.action.intent.build_write_capability_sha256
    decision['request_id'] = 'select:' + semantic.digest(decision['state'])
    options = semantic.FUTURE_CURRENT_PAGE_SOURCE_NEED_OPTIONS
    request['questions']['source_need'] = _request(options, semantic.EXPLICIT_CURRENT_PAGE_SOURCE_NEED_GUIDANCE)['questions']['source_need']
    response['answers']['source_need'] = {'kind': 'choice', 'confidence': 1.0,
        **_response(options, 'source_lookup')['answers']['source_need']}
    proof = {'request_json': json.dumps(request), 'response_json': json.dumps(response)}
    request_hash, response_hash = (sha256(proof[key].encode()).hexdigest() for key in ('request_json', 'response_json'))
    auth = original.events[0].model_copy(update={'envelope_sha256': request_hash})
    prefix = SimpleNamespace(policy=policy, events=[auth, *original.events[1:]])
    event = event.model_copy(update={'controller_envelope_sha256': request_hash,
        'controller_response_sha256': response_hash, 'machine_request_id': decision['request_id'],
        'broker_operation_id': semantic.operation_id_for(work['turn_id'], 1, decision['request_id'], 'discuss'),
        'resolution': semantic.resolution_for(policy, 'discuss', source_scope='source_lookup')})
    trace['observations'][0]['materials'][0]['text'] = proof['response_json']
    semantic.validate_selection_records(prefix, event, proof, trace,
        user_text=policy.action.intent.message, turn_id=work['turn_id'], attempt=1)
    with pytest.raises(ValueError):
        semantic.validate_selection_records(prefix, event, proof | {'request_json': proof['request_json'] + ' '}, trace,
            user_text=policy.action.intent.message, turn_id=work['turn_id'], attempt=1)


from application_state.agent_conversation import native_writer
from tests.test_native_plan_assertions import lane as lane
from tests.test_surface_native_build_ordinary import _fresh_case

@pytest.mark.parametrize('offers,selection,interrupted', [
    (('page_body',), False, False), (('page_end',), True, False),
    (('page_body', 'page_end'), False, True),
])
def test_page_offer_writer_admission_and_readback(lane, tmp_path, monkeypatch, offers, selection, interrupted):
    from application_state.agent_conversation import AgentConversationService, native_build_work_view
    from application_state.agent_conversation.native_execution import NATIVE_WRITER_TYPES
    original_input = native_writer.authoring_input
    contexts = []

    def future_input(native_context, capability, instruction, operation):
        contexts.append(native_context)
        return original_input(native_context, capability, instruction, operation)

    monkeypatch.setattr(native_writer, 'authoring_input', future_input)
    if interrupted:
        def interrupt_delivery(*_args, **_kwargs):
            raise RuntimeError('synthetic delivery interruption')
        monkeypatch.setattr(AgentConversationService, 'complete_native_base_turn', interrupt_delivery)

    def send(client, _world, body, _decisions):
        for name in offers:
            body['build_write_capability'][name + '_offer'] = {'end': 50}
        if selection:
            body['build_write_capability']['basis']['selection'] = {'end': 3, 'text': 'An'}
        return client.post('/api/live/agent/turn', json=body)

    run = _fresh_case(lane, tmp_path, monkeypatch, None, True, False, True,
        requested_work='write_current_page', message='Add a short entry to this page.',
        capture_pending=True, dispatch=send)
    assert run.response.status_code == (503 if interrupted else 200), run.response.text
    assert run.turn.status == ('interrupted' if interrupted else 'completed')
    raw = run.writer.calls[-1].content.decode()
    envelope = json.loads(raw)
    packet = json.loads(envelope['input'])
    assert packet['surface_work']['build_work']['edit_target']['offers'] == list(offers)
    assert 'captured entry is always available as target captured' in envelope['instructions']
    assert all(packet[name + '_offer'] is True for name in offers)
    assert all(name + '_offer' not in packet for name in {'page_body', 'page_end'} - set(offers))
    def keys(value):
        if isinstance(value, dict):
            return set(value) | set().union(*(keys(item) for item in value.values()))
        if isinstance(value, list):
            return set().union(*(keys(item) for item in value))
        return set()
    assert not {'caret', 'world_id', 'document_id', 'content_sha256', 'draft_sha256',
                'editor_sha256', 'idempotency_key', 'conversation_id', 'end'} & keys(packet)
    execution = run.turn.graph_context_execution
    authorization, = [event for event in execution.events if type(event) in NATIVE_WRITER_TYPES]
    receipt, _, work = contexts[-1]
    native_writer.verify_input_records(receipt, execution, authorization, raw, **work, retained_build_proof=True)
    from copy import deepcopy
    forged_body = json.loads(raw)
    forged_packet = json.loads(forged_body['input'])
    forged_packet.pop(offers[0] + '_offer')
    forged_body['input'] = json.dumps(forged_packet)
    with pytest.raises(ValueError, match='offers differ'):
        native_writer.verify_input_records(receipt, execution, authorization, json.dumps(forged_body),
                                           **work, retained_build_proof=True)
    original_host = native_writer.model_work_frame
    host = original_host(receipt, type(execution).model_validate_json(execution.model_copy(
        update={'events': execution.events[:authorization.sequence]}).model_dump_json(by_alias=True)), **work)
    for field in ('caret', 'offer_end', 'world'):
        changed = deepcopy(host)
        editor = changed['captured_editor']
        if field == 'caret':
            editor['basis']['caret'] += 1
        elif field == 'offer_end':
            editor[offers[0] + '_offer']['end'] += 1
        else:
            editor['basis']['world_id'] = 'other-world'
        with monkeypatch.context() as altered:
            altered.setattr(native_writer, 'model_work_frame', lambda *_args, **_kwargs: changed)
            with pytest.raises(ValueError, match='complete work commitment'):
                native_writer.verify_input_records(receipt, execution, authorization, raw, **work, retained_build_proof=True)
    prefix = type(execution).model_validate_json(execution.model_copy(
        update={'events': execution.events[:authorization.sequence + 1]}).model_dump_json(by_alias=True))
    native_writer.verify_input_records(receipt, prefix, authorization, raw, **work, retained_build_proof=True)
    with monkeypatch.context() as old:
        old.setattr(native_build_work_view, 'has_semantic_edit_target',
                    lambda frame: frame.get('build_work', {}).get('edit_target', {}).get('kind')
                    in {'insert_at_caret', 'replace_selection'})
        with pytest.raises(ValueError):
            native_writer.verify_input_records(receipt, execution, authorization, raw, **work, retained_build_proof=True)


@pytest.mark.parametrize('target,message', [
    ('page_body', 'Rewrite the entire current page as a concise paragraph.'),
    ('page_end', 'Append a short paragraph after all existing page content.'),
])
def test_native_page_offer_producer_preserves_selected_result(lane, tmp_path, monkeypatch, target, message):
    from application_state.build_proposal.service import BuildProposalService

    def send(client, _world, body, _decisions):
        body['build_write_capability'][target + '_offer'] = {'end': 50}
        return client.post('/api/live/agent/turn', json=body)

    run = _fresh_case(lane, tmp_path, monkeypatch, None, True, False, True,
        requested_work='write_current_page', message=message, native_target_override=target,
        proposal_markdown='A concise orchid detail.', capture_pending=True, dispatch=send)
    assert run.response.status_code == 200, run.response.text
    record, = BuildProposalService().list(run.world, run.turn.conversation_id)
    assert record.state == 'proposed' and record.proposal.target == target
    assert not record.inserted_in_draft


@pytest.mark.parametrize('semantic,selection,interrupted', [(False, False, False), (True, False, False),
                                                              (True, True, False), (True, False, True)],
                         ids=['historical', 'future-insertion', 'future-selection', 'future-interrupted'])
def test_captured_target_writer_admission_and_readback(lane, tmp_path, monkeypatch, semantic, selection, interrupted):
    original = native_writer.authoring_input
    contexts = []

    def capture_producer(native_context, capability, instruction, operation):
        contexts.append(native_context)
        material = original(native_context, capability, instruction, operation)
        if not semantic:
            receipt, execution, work = native_context
            host = native_writer.model_work_frame(receipt, execution, **work)
            material['surface_work'] = semantic_frame(host, execution, semantic_edit_target=False)
        return material

    monkeypatch.setattr(native_writer, 'authoring_input', capture_producer)
    if interrupted:
        from application_state.agent_conversation import AgentConversationService

        def interrupt_delivery(*_args, **_kwargs):
            raise RuntimeError('synthetic delivery interruption')

        monkeypatch.setattr(AgentConversationService, 'complete_native_base_turn', interrupt_delivery)

    def send(client, _world, body, _decisions):
        if selection:
            body['build_write_capability']['basis']['selection'] = {'end': 3, 'text': 'An'}
        return client.post('/api/live/agent/turn', json=body)

    run = _fresh_case(lane, tmp_path, monkeypatch, None, True, False, True,
        requested_work='write_current_page', message='Add a short entry to this page.', capture_pending=True,
        dispatch=send)
    assert run.response.status_code == (503 if interrupted else 200), run.response.text
    assert run.turn.status == ('interrupted' if interrupted else 'completed')
    packet = json.loads(json.loads(run.writer.calls[-1].content)['input'])
    target = packet['surface_work']['build_work']['edit_target']
    expected = ({'kind': 'replace_selection', 'text': 'An'} if selection else
                {'kind': 'insert_at_caret'} if semantic else {'caret': 1})
    assert target == expected
    assert packet.get('page_body_offer') is None and packet.get('page_end_offer') is None
    if semantic:
        def keys(value):
            if isinstance(value, dict):
                return set(value) | set().union(*(keys(item) for item in value.values()))
            if isinstance(value, list):
                return set().union(*(keys(item) for item in value))
            return set()

        assert not {'caret', 'world_id', 'document_id', 'content_sha256', 'draft_sha256',
                    'editor_sha256', 'idempotency_key', 'conversation_id'} & keys(packet)
        # A rollback reader with only the old projection must not silently
        # accept this stored future record.
        from application_state.agent_conversation import native_build_work_view
        from application_state.agent_conversation.native_execution import NATIVE_WRITER_TYPES

        execution = run.turn.graph_context_execution
        authorization, = [event for event in execution.events if type(event) in NATIVE_WRITER_TYPES]
        receipt, _, work = contexts[-1]
        raw = run.writer.calls[-1].content.decode()
        native_writer.verify_input_records(receipt, execution, authorization, raw, **work, retained_build_proof=True)
        interrupted_prefix = type(execution).model_validate_json(execution.model_copy(
            update={'events': execution.events[:authorization.sequence + 1]}).model_dump_json(by_alias=True))
        native_writer.verify_input_records(receipt, interrupted_prefix, authorization, raw, **work,
                                           retained_build_proof=True)

        with monkeypatch.context() as old_reader:
            old_reader.setattr(native_build_work_view, 'has_semantic_edit_target', lambda _frame: False)
            with pytest.raises(ValueError):
                native_writer.verify_input_records(receipt, execution, authorization, raw, **work, retained_build_proof=True)
            with pytest.raises(ValueError):
                native_writer.verify_input_records(receipt, interrupted_prefix, authorization, raw, **work,
                                                   retained_build_proof=True)


@pytest.mark.parametrize('selection', [False, True])
@pytest.mark.parametrize('with_offer', [False, True])
def test_image_direction_uses_semantic_capture_without_activating_an_edit(lane, tmp_path, monkeypatch, selection, with_offer):
    from application_state.agent_conversation.build_intentional_response import selected_action
    from application_state.build_proposal.service import BuildProposalService

    def send(client, _world, body, _decisions):
        if selection:
            body['build_write_capability']['basis']['selection'] = {'end': 3, 'text': 'An'}
        if with_offer:
            body['build_write_capability']['page_end_offer'] = {'end': 50}
        return client.post('/api/live/agent/turn', json=body)

    run = _fresh_case(lane, tmp_path, monkeypatch, None, True, False, 'image',
        requested_work='prepare_image', message='Prepare an illustration of this page.',
        capture_pending=True, dispatch=send)
    assert run.response.status_code == 200, run.response.text
    body = json.loads(run.writer.calls[-1].content)
    packet = json.loads(body['input'])
    assert packet['task'] == 'prepare_image_direction'
    assert selected_action(run.turn.graph_context_execution).operation == 'prepare_build_image'
    captured = {'kind': 'replace_selection', 'text': 'An'} if selection else {'kind': 'insert_at_caret'}
    assert packet['surface_work']['build_work']['edit_target'] == (
        {'kind': 'offered_page_targets', 'captured': captured, 'offers': ['page_end']} if with_offer else captured)
    assert 'Nothing has been generated, inserted or saved' in body['instructions']
    assert not BuildProposalService().list(run.world, run.turn.conversation_id)

    def keys(value):
        if isinstance(value, dict):
            return set(value) | set().union(*(keys(item) for item in value.values()))
        if isinstance(value, list):
            return set().union(*(keys(item) for item in value))
        return set()

    assert not {'caret', 'world_id', 'document_id', 'content_sha256', 'draft_sha256',
                'editor_sha256', 'idempotency_key', 'conversation_id'} & keys(packet)


@pytest.mark.parametrize('historical', [False, True])
def test_captured_proposal_retains_related_page_citation(lane, tmp_path, monkeypatch, historical):
    from application_state.build_proposal.service import BuildProposalService
    original = native_writer.authoring_input

    if historical:
        def legacy(native_context, capability, instruction, operation):
            material = original(native_context, capability, instruction, operation)
            receipt, execution, work = native_context
            host = native_writer.model_work_frame(receipt, execution, **work)
            material['surface_work'] = semantic_frame(host, execution, semantic_edit_target=False)
            return material
        monkeypatch.setattr(native_writer, 'authoring_input', legacy)

    run = _fresh_case(lane, tmp_path, monkeypatch, None, True, False, True,
        requested_work='write_current_page', message='Add an inventory table.',
        source_need='source_lookup', read_optional_page=True, cite_optional_page=True,
        proposal_markdown='| towels | 6 |', capture_pending=True)
    assert run.response.status_code == 200, run.response.text
    proposal, = BuildProposalService().list(run.world, run.turn.conversation_id)
    citation, = proposal.proposal.citations
    assert citation.quote == 'The linen inventory lists six towels.'
    assert citation.supports == '| towels | 6 |'


def test_discussion_without_captured_editor_preserves_writer_work(lane, tmp_path, monkeypatch):
    from application_state.agent_conversation import native_build_work_view as view
    original = view.semantic_frame
    observed = []

    def capture(host, execution, **kwargs):
        result = original(host, execution, **kwargs)
        if 'semantic_edit_target' not in kwargs and 'captured_editor' not in host:
            observed.append(result == original(host, execution, **kwargs, semantic_edit_target=False))
        return result

    monkeypatch.setattr(view, 'semantic_frame', capture)
    run = _fresh_case(lane, tmp_path, monkeypatch, None, True, False, False,
        requested_work='discuss', message='Discuss this draft.', capture_write=True,
        capture_pending=True, source_need='anchored')
    assert run.response.status_code == 200, run.response.text
    assert observed and all(observed)


@pytest.mark.parametrize('historical', [False, True])
def test_captured_proposal_retains_recap_citation(lane, tmp_path, monkeypatch, historical):
    from application_state.build_proposal.service import BuildProposalService
    from tests.test_surface_native_build_ordinary import STAFL_RECAP
    original = native_writer.authoring_input
    if historical:
        def legacy(native_context, capability, instruction, operation):
            material = original(native_context, capability, instruction, operation)
            receipt, execution, work = native_context
            host = native_writer.model_work_frame(receipt, execution, **work)
            material['surface_work'] = semantic_frame(host, execution, semantic_edit_target=False)
            return material
        monkeypatch.setattr(native_writer, 'authoring_input', legacy)
    def send(client, _world, body, _decisions):
        body['build_authored_references'] = None
        return client.post('/api/live/agent/turn', json=body)

    run = _fresh_case(lane, tmp_path, monkeypatch, None, True, False, True,
        requested_work='write_current_page', message='Summarize Stafl and the early sessions on this page.',
        native_body='direct_support', native_source_text=STAFL_RECAP, cite_native_recap=True,
        proposal_markdown='Stafl offers to identify the party’s items.', capture_pending=True, dispatch=send)
    assert run.response.status_code == 200, run.response.text
    proposal, = BuildProposalService().list(run.world, run.turn.conversation_id)
    if not proposal.proposal.recap_citations:
        raise AssertionError('No recap citation; events: ' + ','.join(
            event.kind for event in run.turn.graph_context_execution.events))
    citation, = proposal.proposal.recap_citations
    assert citation.quote == 'Before heading to sleep Stafl asks'
    assert citation.supports == 'Stafl offers to identify the party’s items.'


def test_unknown_captured_writer_outcome_refuses_retry_input(lane, tmp_path, monkeypatch):
    _fresh_case(lane, tmp_path, monkeypatch, 'retry_unknown', True, False, True,
        requested_work='write_current_page', message='Add a short entry to this page.',
        capture_pending=True)



from hashlib import sha256
import inspect

import pytest

from application_state.build_proposal.service import BuildProposalService
from tests.test_native_plan_assertions import lane as lane
import tests.test_surface_native_build_ordinary as ordinary


class ProposalObserved(Exception):
    """Stop the shared fixture after checking its actual HTTP result."""


@pytest.mark.parametrize("blank", [True, False], ids=["blank-draft", "populated-control"])
def test_captured_draft_reaches_persisted_proposal(lane, tmp_path, monkeypatch, blank):
    # The shared fixture has active owners. Adapt only its synthetic input and
    # a substring-count assertion that is ambiguous for a newline; its exact
    # current_draft.markdown assertion and real authorization remain intact.
    source = inspect.getsource(ordinary._fresh_case)
    draft = "text = image_markdown + 'An unsaved orchid possibility. Never a played fact. 🌸'"
    assert source.count(draft) == 1
    if blank:
        source = source.replace(draft, "text = '\\n'")
        count = ("if mode:\n                    assert body['input'].count("
                 "json.dumps(expected_draft, ensure_ascii=False)[1:-1]) == 1")
        assert source.count(count) == 1
        source = source.replace(count, "if mode:\n                    if expected_draft.strip():\n"
                                "                        assert body['input'].count("
                                "json.dumps(expected_draft, ensure_ascii=False)[1:-1]) == 1")
    namespace = {}
    exec(compile(source, "<blank-build-http-fixture>", "exec"), ordinary.__dict__, namespace)

    def send(client, world, body):
        if blank:
            digest = sha256(b"\n").hexdigest()
            assert body["build_draft_context"]["snapshot"]["draft_markdown"] == "\n"
            assert body["build_write_capability"]["draft_markdown"] == "\n"
            assert body["build_write_capability"]["basis"]["draft_sha256"] == digest
        response = client.post("/api/live/agent/turn", json=body)
        assert response.status_code == 200, response.text
        action = BuildProposalService().get(world, response.json()["knowledge_context"]["completion"]["action_id"])
        assert action.state == "proposed" and not action.inserted_in_draft
        if blank:
            assert action.reservation.basis.draft_sha256 == digest
        raise ProposalObserved()

    with pytest.raises(ProposalObserved):
        namespace["_fresh_case"](
            lane, tmp_path, monkeypatch, None, True, False, True,
            requested_work="write_current_page", message="Write a short timeline on this page.", dispatch=send,
        )


@pytest.mark.parametrize('target', ['captured', 'page_body', 'page_end'])
def test_blank_draft_offers_reach_native_writer_and_persist_target(lane, tmp_path, monkeypatch, target):
    source = inspect.getsource(ordinary._fresh_case)
    draft = "text = image_markdown + 'An unsaved orchid possibility. Never a played fact. 🌸'"
    assert source.count(draft) == 1
    source = source.replace(draft, "text = '\\n'")
    count = ("if mode:\n                    assert body['input'].count("
             "json.dumps(expected_draft, ensure_ascii=False)[1:-1]) == 1")
    assert source.count(count) == 1
    source = source.replace(count, "if mode:\n                    if expected_draft.strip():\n"
                            "                        assert body['input'].count("
                            "json.dumps(expected_draft, ensure_ascii=False)[1:-1]) == 1")
    namespace = {}
    exec(compile(source, '<blank-build-target-http-fixture>', 'exec'), ordinary.__dict__, namespace)

    def send(client, _world, body, _decisions):
        assert body['build_write_capability']['draft_markdown'] == '\n'
        assert body['build_write_capability'].get('boundary_editor_json') is None
        body['build_write_capability']['page_body_offer'] = {'end': 2}
        body['build_write_capability']['page_end_offer'] = {'end': 2}
        return client.post('/api/live/agent/turn', json=body)

    run = namespace['_fresh_case'](lane, tmp_path, monkeypatch, None, True, False, True,
        requested_work='write_current_page', message='Write a short timeline on this page.',
        native_target_override=target, capture_pending=True, dispatch=send)
    assert run.response.status_code == 200, run.response.text
    record, = BuildProposalService().list(run.world, run.turn.conversation_id)
    assert record.state == 'proposed' and record.proposal.target == target and not record.inserted_in_draft
    packet = json.loads(json.loads(run.writer.calls[-1].content)['input'])
    assert packet['surface_work']['build_work']['edit_target'] == {
        'kind': 'offered_page_targets', 'captured': {'kind': 'insert_at_caret'},
        'offers': ['page_body', 'page_end']}
    assert packet['page_body_offer'] is True and packet['page_end_offer'] is True
    def keys(value):
        if isinstance(value, dict):
            return set(value) | set().union(*(keys(item) for item in value.values()))
        if isinstance(value, list):
            return set().union(*(keys(item) for item in value))
        return set()
    assert not {'caret', 'world_id', 'document_id', 'content_sha256', 'draft_sha256',
                'editor_sha256', 'idempotency_key', 'conversation_id', 'end'} & keys(packet)
    # Exercise the real durable review and page owners after the scripted HTTP
    # turn. Editor hashes are synthetic here; the mounted UI test owns the real
    # editor transaction and this does not claim a joined browser flow.
    from application_state.build_proposal.review import BuildProposalReviewService, BuildReviewCommand
    from tests.page_fixtures import page_text, save_page
    review_service = BuildProposalReviewService()
    opened = review_service.execute(run.world, record.action_id,
        BuildReviewCommand(operation='open', expected_revision=0))
    apply_id = uuid4()
    saved_markdown = record.proposal.replacement_markdown + '\n'
    fields = {'apply_id': apply_id, 'after_editor_sha256': 'a' * 64,
              'after_draft_sha256': sha256(saved_markdown.encode()).hexdigest()}
    if target == 'page_body':
        fields['page_body_target'] = record.reservation.page_body_offer
    elif target == 'page_end':
        fields['page_end_target'] = record.reservation.page_end_offer
    command = BuildReviewCommand(operation='prepare', expected_revision=opened.revision, **fields)
    pending = review_service.execute(run.world, record.action_id, command)
    assert review_service.execute(run.world, record.action_id, command) == pending
    save_page(tmp_path, record.reservation.basis.document_id, saved_markdown)
    assert page_text(tmp_path, record.reservation.basis.document_id) == saved_markdown
    confirm = BuildReviewCommand(operation='confirm', expected_revision=pending.revision, apply_id=apply_id)
    applied = review_service.execute(run.world, record.action_id, confirm)
    reopened = BuildProposalReviewService().get(run.world, record.action_id)
    assert reopened == applied and applied.state == 'applied'
    assert BuildProposalReviewService().execute(run.world, record.action_id, confirm) == applied
    assert page_text(tmp_path, record.reservation.basis.document_id) == saved_markdown
    assert len(run.writer.calls) == 1


@pytest.mark.parametrize(('target', 'source_backed'), [('captured', False), ('page_body', False), ('page_end', False), ('page_body', True)], ids=['captured', 'page-body', 'page-end', 'source-backed-page-body'])
def test_blank_editor_postimage_survives_real_app_save_and_recovery(lane, tmp_path, monkeypatch, target, source_backed):
    import os
    import shutil
    import subprocess
    from pathlib import Path
    from application_state.build_proposal.review import BuildProposalReviewService, BuildReviewCommand
    from tests.page_fixtures import page_text, save_page

    ui = Path(__file__).resolve().parents[1] / 'apps/live-control-ui'
    runner = ui / 'node_modules/vite-node/vite-node.mjs'
    if not runner.is_file() or not shutil.which('node') or not shutil.which('flock'):
        pytest.skip('joined editor/App witness requires the locked frontend dependencies and flock')

    def witness(value):
        result = subprocess.run(['flock', '-n', f'/tmp/dungeonmind-frontend-verification-{os.getuid()}.lock',
            'node', str(runner), 'tests/fixtures/blankBridgeWitness.ts'], cwd=ui,
            input=json.dumps(value), text=True, capture_output=True, check=False)
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)

    source = inspect.getsource(ordinary._fresh_case)
    draft = "text = image_markdown + 'An unsaved orchid possibility. Never a played fact. 🌸'"
    assert source.count(draft) == 1
    source = source.replace(draft, "text = '\\n'")
    count = ("if mode:\n                    assert body['input'].count("
             "json.dumps(expected_draft, ensure_ascii=False)[1:-1]) == 1")
    assert source.count(count) == 1
    source = source.replace(count, "if mode:\n                    if expected_draft.strip():\n"
                            "                        assert body['input'].count("
                            "json.dumps(expected_draft, ensure_ascii=False)[1:-1]) == 1")
    if source_backed:
        # Keep private corpus data out of the synthetic owner test. These two
        # literals are scripted candidate/quote controls, not product rules.
        assert source.count('Longmont Session 3') == 1
        assert source.count('Before heading to sleep Stafl asks') == 1
        source = source.replace('Longmont Session 3', 'Synthetic Session 3')
        source = source.replace('Before heading to sleep Stafl asks', 'Sable sealed the gate')
    namespace = {}
    exec(compile(source, '<joined-blank-build-http-fixture>', 'exec'), ordinary.__dict__, namespace)
    captures = []

    def send(client, _world, body, _decisions):
        capability = body['build_write_capability']
        capture = witness({'mode': 'capture', 'basis': capability['basis']})
        assert capture['draft'] == capability['draft_markdown'] == '\n'
        capability['basis'] = capture['basis']
        capability['page_body_offer'] = capture['pageBodyOffer']
        capability['page_end_offer'] = capture['pageEndOffer']
        body['build_draft_context']['snapshot']['editor_sha256'] = capture['basis']['editor_sha256']
        if source_backed:
            body['build_authored_references'] = None
        captures.append(capture)
        return client.post('/api/live/agent/turn', json=body)

    source_options = dict(native_body='direct_support', cite_native_recap=True,
        native_source_text='# Intro\n\nA fictional recap.\n\n# Synthetic Session 3\n\nSable sealed the gate before dawn.\n',
        proposal_markdown='Sable sealed the gate before dawn.', finish_after_reads=True) if source_backed else {}
    run = namespace['_fresh_case'](lane, tmp_path, monkeypatch, None, True, False, True,
        requested_work='write_current_page', message=('Summarize Sable’s impact in the first several sessions on this page.'
            if source_backed else 'Write a short timeline on this page.'),
        native_target_override=target, capture_pending=True, dispatch=send, **source_options)
    assert run.response.status_code == 200, run.response.text
    record, = BuildProposalService().list(run.world, run.turn.conversation_id)
    assert record.proposal.target == target and record.reservation.basis.model_dump(mode='json') == captures[0]['basis']
    if source_backed:
        citation, = record.proposal.recap_citations
        assert citation.quote == 'Sable sealed the gate'
        assert citation.supports == 'Sable sealed the gate before dawn.'
        turn_id = record.reservation.origin.durable_turn_id
        reopened = run.client.get(f'/api/live/agent/worlds/{run.world}/conversation/turns/{turn_id}/native-body-excerpts/0')
        assert reopened.status_code == 200, reopened.text
        assert citation.quote in reopened.json()['content']
        assert reopened.json()['citation']['excerpt_sha256'] == citation.excerpt_sha256
    applied_editor = witness({'mode': 'apply', 'basis': captures[0]['basis'], 'target': target,
                              'replacement': record.proposal.replacement_markdown})
    service = BuildProposalReviewService()
    opened = service.execute(run.world, record.action_id, BuildReviewCommand(operation='open', expected_revision=0))
    apply_id = uuid4()
    fields = {'apply_id': apply_id, 'after_editor_sha256': applied_editor['afterEditorSha256'],
              'after_draft_sha256': applied_editor['afterDraftSha256']}
    if target == 'page_body':
        fields['page_body_target'] = record.reservation.page_body_offer
    elif target == 'page_end':
        fields['page_end_target'] = record.reservation.page_end_offer
    pending = service.execute(run.world, record.action_id,
        BuildReviewCommand(operation='prepare', expected_revision=opened.revision, **fields))
    committed = save_page(tmp_path, record.reservation.basis.document_id, applied_editor['markdown'])
    saved_markdown = page_text(tmp_path, record.reservation.basis.document_id)
    assert saved_markdown == applied_editor['markdown']
    inspection = witness({'mode': 'inspect', 'basis': captures[0]['basis'],
        'savedMarkdown': saved_markdown, 'savedRevision': committed.revision,
        'savedDigest': sha256(saved_markdown.encode()).hexdigest(),
        'afterEditorSha256': pending.apply.after_editor_sha256,
        'afterDraftSha256': pending.apply.after_draft_sha256})
    assert inspection['state'] == 'after' and inspection['markdown'] == saved_markdown
    reopened = BuildProposalReviewService().get(run.world, record.action_id)
    assert reopened == pending and reopened.state == 'applying'
    confirm = BuildReviewCommand(operation='confirm', expected_revision=reopened.revision, apply_id=apply_id)
    done = BuildProposalReviewService().execute(run.world, record.action_id, confirm)
    assert done.state == 'applied'
    assert BuildProposalReviewService().execute(run.world, record.action_id, confirm) == done
    assert page_text(tmp_path, record.reservation.basis.document_id) == saved_markdown
    assert saved_markdown.count(record.proposal.replacement_markdown) == 1 and len(run.writer.calls) == 1


def test_distinct_blank_proposal_saves_conflict_at_real_page_owner(lane, tmp_path, monkeypatch):
    """Two prepared proposals retain separate receipts; only one stale-basis Save wins."""
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from application_state.build_proposal.review import BuildProposalReviewService, BuildReviewCommand
    from application_state.content import pages
    from application_state.errors import ApplicationStateConflictError
    from tests.page_fixtures import page_text

    source = inspect.getsource(ordinary._fresh_case)
    draft = "text = image_markdown + 'An unsaved orchid possibility. Never a played fact. 🌸'"
    assert source.count(draft) == 1
    source = source.replace(draft, "text = '\\n'")
    count = ("if mode:\n                    assert body['input'].count("
             "json.dumps(expected_draft, ensure_ascii=False)[1:-1]) == 1")
    assert source.count(count) == 1
    source = source.replace(count, "if mode:\n                    if expected_draft.strip():\n"
                            "                        assert body['input'].count("
                            "json.dumps(expected_draft, ensure_ascii=False)[1:-1]) == 1")
    namespace = {}
    exec(compile(source, '<blank-conflict-http-fixture>', 'exec'), ordinary.__dict__, namespace)
    run = namespace['_fresh_case'](lane, tmp_path, monkeypatch, None, True, False, True,
        requested_work='write_current_page', message='Write a short timeline on this page.', capture_pending=True)
    assert run.response.status_code == 200, run.response.text
    service = BuildProposalService()
    first, = service.list(run.world, run.turn.conversation_id)
    # Seed the second proposal through the same real proposal owner; this is a
    # synthetic second writer response, not a second model or ordinary Send.
    reservation = first.reservation.model_copy(update={'idempotency_key': uuid4(), 'origin': None})
    second, created = service.reserve(reservation)
    assert created and second.action_id != first.action_id
    second = service.advance(run.world, second.action_id, expected_revision=second.revision,
        state='authorized', authorization=first.authorization.model_copy(update={'provider_attempt_id': uuid4()}))
    second = service.advance(run.world, second.action_id, expected_revision=second.revision, state='sdk_entered')
    raw = json.loads(first.raw_response)
    raw['replacement_markdown'] = 'A different concurrent timeline.'
    second = service.advance(run.world, second.action_id, expected_revision=second.revision,
        state='response_received', raw_response=json.dumps(raw))
    second = service.advance(run.world, second.action_id, expected_revision=second.revision, state='proposed')
    assert second.proposal.replacement_markdown != first.proposal.replacement_markdown

    reviews = BuildProposalReviewService()
    pending = []
    for index, record in enumerate((first, second)):
        opened = reviews.execute(run.world, record.action_id, BuildReviewCommand(operation='open', expected_revision=0))
        text = record.proposal.replacement_markdown + '\n'
        command = BuildReviewCommand(operation='prepare', expected_revision=opened.revision,
            apply_id=uuid4(), after_editor_sha256=str(index + 1) * 64,
            after_draft_sha256=sha256(text.encode()).hexdigest())
        pending.append((record, reviews.execute(run.world, record.action_id, command), text))

    page_id = first.reservation.basis.document_id
    basis = pages.snapshot_page(page_id, world_id=run.world)
    barrier = Barrier(2)
    def commit(item):
        barrier.wait(timeout=10)
        try:
            pages.commit_page(page_id, item[2], world_id=run.world,
                expected_revision=basis.page.object_revision,
                expected_working_copy_revision=basis.working_copy_revision)
            return 'saved'
        except ApplicationStateConflictError:
            return 'conflict'
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(commit, pending))
    assert sorted(outcomes) == ['conflict', 'saved']
    winner, loser = outcomes.index('saved'), outcomes.index('conflict')
    assert page_text(tmp_path, page_id) == pending[winner][2]
    retained = reviews.get(run.world, pending[loser][0].action_id)
    assert retained.state == 'applying' and retained.apply == pending[loser][1].apply
    assert retained.markdown + '\n' == pending[loser][2]
    assert reviews.get(run.world, pending[winner][0].action_id).state == 'applying'
    assert pending[loser][2] != pending[winner][2]


def test_real_http_history_and_cited_unicode_proposal_bind_automatic_completion(lane, tmp_path, monkeypatch):
    """Compare the UI's actual canonical check to owner-produced HTTP history."""
    import os
    import shutil
    import subprocess
    from pathlib import Path
    from tests.test_surface_native_build_ordinary import STAFL_RECAP

    ui = Path(__file__).resolve().parents[1] / 'apps/live-control-ui'
    runner = ui / 'node_modules/vite-node/vite-node.mjs'
    if not runner.is_file() or not shutil.which('node') or not shutil.which('flock'):
        pytest.skip('HTTP-to-UI completion proof requires locked frontend dependencies and flock')
    def send(client, _world, body, _decisions):
        body['build_authored_references'] = None
        return client.post('/api/live/agent/turn', json=body)
    run = _fresh_case(lane, tmp_path, monkeypatch, None, True, False, True,
        requested_work='write_current_page', message='Summarize Stafl and the early sessions on this page.',
        native_body='direct_support', native_source_text=STAFL_RECAP, cite_native_recap=True,
        proposal_markdown='Stafl offers to identify the party’s items.', capture_pending=True, dispatch=send)
    assert run.response.status_code == 200, run.response.text
    record, = BuildProposalService().list(run.world, run.turn.conversation_id)
    assert record.proposal.recap_citations and '’' in record.proposal.replacement_markdown
    response = run.client.get(f'/api/live/agent/worlds/{run.world}/conversation',
                              params={'include_turn_correlation':'true'})
    assert response.status_code == 200, response.text
    turn, = [row for row in response.json()['turns'] if row['turn_id'] == str(record.reservation.origin.durable_turn_id)]
    script = ui / 'tests/fixtures/autoCompletionWitness.ts'
    result = subprocess.run(['flock', '-n', f'/tmp/dungeonmind-frontend-verification-{os.getuid()}.lock',
        'node', str(runner), str(script)], cwd=ui,
        input=json.dumps({'record':record.model_dump(mode='json'), 'turn':turn}, ensure_ascii=False),
        text=True, capture_output=True, check=False)
    assert result.returncode == 0, result.stderr
    proof = json.loads(result.stdout)
    assert proof == {'digest':turn['knowledge_context']['completion']['proposal_result_sha256'],
                     'correct':True, 'missing':False, 'altered':False}
