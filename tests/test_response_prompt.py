"""Response instructions have explicit, inspectable component ownership."""
from dataclasses import FrozenInstanceError
from hashlib import sha256

import pytest

from application_state.agent_conversation.response_prompt import compose_response_prompt


def test_response_contract_has_no_inactive_capability_instructions():
    prompt = compose_response_prompt()
    text = prompt.instructions.lower()
    for inactive in ["retrieve", "call a tool", "image_prompt", "focused_edit_target", "save the page", "publish"]:
        assert inactive not in text
    assert [c.name for c in prompt.components] == ["voice", "evidence", "citations", "response_output"]
    assert "every" in text and "material clause" in text
    assert "native structured-output schema" in text
    assert "not a completed event" in text
    assert len(prompt.instructions) < 3000


def test_component_manifest_is_host_only_and_binds_actual_instructions():
    prompt = compose_response_prompt()
    manifest = prompt.manifest()
    assert manifest["instructions_sha256"] == sha256(prompt.instructions.encode()).hexdigest()
    assert [c["version"] for c in manifest["components"]] == ["1", "1", "3", "1"]
    assert "\n\n".join(c["text"] for c in manifest["components"]) == prompt.instructions
    assert all(c["sha256"] == sha256(c["text"].encode()).hexdigest() for c in manifest["components"])
    assert "sha256" not in prompt.instructions and "buddy_response_v1" not in prompt.instructions
    with pytest.raises(FrozenInstanceError):
        prompt.components[0].text = "changed"


def test_rules_response_guidance_is_present_only_when_active():
    base = compose_response_prompt()
    active = compose_response_prompt(rules_instructions="Use only supplied Rules supports.")
    assert len(active.components) == len(base.components) + 1
    assert active.components[-1].name == "rules_response"
    assert active.instructions.startswith(base.instructions)
    with pytest.raises(ValueError):
        compose_response_prompt(rules_instructions=" ")


def test_related_page_guidance_is_an_explicit_separate_component():
    prompt = compose_response_prompt(rules_instructions="Supplied Rules.",
                                     related_page_instructions="Quote the supplied page.")
    assert [c.name for c in prompt.components][-2:] == ['rules_response', 'related_pages_response']
    assert prompt.instructions.endswith('Quote the supplied page.')
    assert 'Quote the supplied page.' not in compose_response_prompt().instructions
    with pytest.raises(ValueError):
        compose_response_prompt(related_page_instructions=' ')


@pytest.mark.parametrize('task', ['clarify', 'scoped_discussion', 'explain_capability', 'different_destination'])
def test_conversation_task_has_a_versioned_component_without_inactive_tools(task):
    prompt = compose_response_prompt(task=task)
    assert len(prompt.components) == 5
    assert len(prompt.instructions) < 3000
    assert 'image_prompt' not in prompt.instructions
    assert 'instructions_sha256' not in prompt.instructions
    if task == 'scoped_discussion':
        assert 'only assignment' in prompt.instructions and 'siblings are context' in prompt.instructions
    with pytest.raises(ValueError):
        compose_response_prompt(task='future_unknown_task')


def test_build_source_status_is_explicit_and_does_not_change_other_profiles():
    base = compose_response_prompt()
    build = compose_response_prompt(build_source_status=True)
    assert 'next-session pickup or resume instruction' not in base.instructions
    assert build.components[-1].name == 'build_source_status'
    assert build.components[-1].version == '2'
    for guidance in ('cite the offered saved page evidence', 'Respect draft-only requests',
                     'distinguish the versions', 'Never cite saved text for a draft-only detail'):
        assert guidance in build.instructions
        assert guidance not in base.instructions
    assert 'Report supported completed events as completed' in build.instructions.replace('\n', ' ')
    with pytest.raises(ValueError):
        compose_response_prompt(task='clarify', build_source_status=True)


def test_graph_guidance_preserves_topic_without_action_or_revision_authority():
    from types import SimpleNamespace
    from application_state.agent_conversation.surface_action_catalog import (
        GRAPH_ADVICE, GRAPH_CONNECT, GRAPH_LOOKUP, conversation_work, graph_guidance, has_graph_guidance,
    )
    from application_state.agent_conversation.native_plan_opening import (
        NativePlanAuthorScopeObservationV1, NativePlanAuthorScopeObservedV1,
    )
    from application_state.agent_conversation.native_retrieval import NativeRetrievalSelectedV1
    from application_state.agent_conversation.types import BuildOpeningIntentSelectedV1

    assert conversation_work(GRAPH_ADVICE, {GRAPH_ADVICE: 1}) == "discuss"
    assert graph_guidance(GRAPH_ADVICE, None) is True
    assert graph_guidance(GRAPH_ADVICE, SimpleNamespace(relation="new_topic")) is True
    assert graph_guidance(GRAPH_ADVICE, SimpleNamespace(relation="repeat")) is None
    for choice in (GRAPH_LOOKUP, GRAPH_CONNECT, "discuss", None):
        assert graph_guidance(choice, None) is None
    unrelated = SimpleNamespace(graph_guidance=True)
    assert not has_graph_guidance(SimpleNamespace(events=[unrelated]))
    for enabled in (True, None):
        plan = NativePlanAuthorScopeObservationV1.model_construct(graph_guidance=enabled)
        for event in (
            NativePlanAuthorScopeObservedV1.model_construct(scope_observation=plan),
            NativeRetrievalSelectedV1.model_construct(graph_guidance=enabled),
            BuildOpeningIntentSelectedV1.model_construct(graph_guidance=enabled),
        ):
            active = has_graph_guidance(SimpleNamespace(events=[event, unrelated]))
            assert active is bool(enabled)
            prompt = compose_response_prompt(graph_guidance=active)
            assert ("Save connection" in prompt.instructions) is active
            assert ("graph_guidance" in [c.name for c in prompt.components]) is active


@pytest.mark.parametrize("task", ["answer", "plan_contextual_discussion"])
def test_scene_evidence_applies_only_to_adventure_discussion(task):
    prompt = compose_response_prompt(task=task, plan_discussion=True, prior_dialogue=True)
    assert prompt.components[-1].name == "scene_evidence"
    assert "shortest offered authored_excerpt" in prompt.instructions
    assert "Do not restate" in prompt.instructions
    assert "Respect draft-only requests" in prompt.instructions
    for profile in ({"world_discussion": True}, {"run_discussion": True},
                    {"plan_discussion": True, "rules_instructions": "Use rules."}):
        assert "shortest offered authored_excerpt" not in compose_response_prompt(**profile).instructions


@pytest.mark.parametrize("extra", [None, "native_body_claim", "related_page_claim", "future_claim"])
def test_world_citation_guidance_tracks_actual_output_choices(extra):
    kinds = ["discussion", "proposal", "revision_offer"]
    if extra:
        kinds.append(extra)
    choices = [{"properties": {"kind": {"const": kind}}} for kind in kinds]
    schema = {"properties": {"answer_segments": {"items": {"anyOf": choices}}}}
    prompt = compose_response_prompt(world_discussion=True, prior_dialogue=True,
                                    revision_offers=True, answer_schema=schema)
    names = [item["name"] for item in prompt.manifest()["components"]]
    assert ("citations" in names) == bool(extra)
    assert ("Each factual segment" in prompt.instructions) == bool(extra)
    assert {"evidence", "dialogue_recall", "revision_offer"} <= set(names)


def test_world_unknown_schema_preserves_citation_guidance():
    prompt = compose_response_prompt(world_discussion=True, answer_schema={})
    assert "Each factual segment" in prompt.instructions


def test_direct_dialogue_has_only_applicable_components():
    choices = [{"properties": {"kind": {"const": kind}}} for kind in ("discussion", "proposal")]
    schema = {"properties": {"answer_segments": {"items": {"anyOf": choices}}}}
    options = dict(world_discussion=True, answer_schema=schema, direct_dialogue=True)
    first = compose_response_prompt(**options)
    later = compose_response_prompt(**options, prior_dialogue=True)
    assert [c.name for c in first.components] == ["voice", "direct_dialogue"]
    assert "Leave limitations and requested_detail_gaps empty." in first.instructions
    assert later.components[:-1] == first.components
    assert later.components[-1].name == "dialogue_recall"
    for key in ("revision_offers", "graph_guidance", "rules_instructions", "saved_work", "completed_sessions"):
        with pytest.raises(ValueError):
            compose_response_prompt(**options, **{key: True})


def test_compact_discussion_preserves_evidence_and_replay_boundaries():
    from types import SimpleNamespace as Record

    from application_state.agent_conversation.native_evidence_view import (
        discussion_wire_frame, restore_discussion_frame,
    )
    from application_state.agent_conversation.native_retrieval import NativeRetrievalSelectedV1

    direct = NativeRetrievalSelectedV1.model_construct(operation="finish_retrieval", selected_handles=[])
    execution = Record(policy=Record(action=Record(surface_id="world")), events=[direct])
    work = dict(requested_work="discuss", dialogue_reference=[])
    brief = {"user_question": "Who decided?"}
    full = restore_discussion_frame(brief, work, execution)
    assert full["native_body_evidence"]["source_access"] == "unavailable"
    assert discussion_wire_frame(full, work, execution) == brief
    changed = restore_discussion_frame({"user_question": "Something else"}, work, execution)
    assert changed != full
    assert restore_discussion_frame(brief | {"extra": True}, work, execution) is None
    for patch in ({"input_status": "partial"}, {"native_assertions": {"assertions": [1]}},
                  {"native_body_evidence": {"excerpts": ["text"]}},
                  {"native_statements": {"status": "denied"}}):
        source = full | patch
        assert discussion_wire_frame(source, work, execution) is source
    for events in ([], [direct, direct], [direct.model_copy(update={"operation": "discover_more"})],
                   [direct.model_copy(update={"world_action": "edit"})]):
        execution.events = events
        assert discussion_wire_frame(full, work, execution) is full
        assert restore_discussion_frame(brief, work, execution) is None

def test_session_and_dialogue_guidance_follow_available_evidence():
    plain = compose_response_prompt(world_discussion=True)
    choices = [{"properties": {"kind": {"const": "session_record_claim"}}}]
    schema = {"properties": {"answer_segments": {"items": {"anyOf": choices}}}}
    recall = compose_response_prompt(world_discussion=True, prior_dialogue=True, completed_sessions=True,
                                     answer_schema=schema)
    empty = compose_response_prompt(world_discussion=True, completed_sessions=True, answer_schema={})
    assert "session_record_claim" not in empty.instructions
    assert "No usable session passage" in empty.instructions
    for fragment in ("session_group", "GM chose or adopted", "For each premise drawn from a session passage"):
        assert fragment not in plain.instructions
        assert recall.instructions.count(fragment) == 1
    assert "session_group" not in compose_response_prompt(world_discussion=True, prior_dialogue=True).instructions


def test_session_aliases_are_stable_without_disclosing_storage_keys(monkeypatch):
    from datetime import datetime, timezone
    from types import SimpleNamespace
    from uuid import uuid4
    from application_state.agent_conversation import world_session_answers as answers
    from application_state.agent_conversation.world_session_records import (
        Preparation, SessionRecord, WorldSessionPointer,
    )

    first = WorldSessionPointer(run_id=uuid4(), review_revision=1, title="The crossing",
                                ended_at=datetime.now(timezone.utc), source_count=0)
    other = first.model_copy(update={"run_id": uuid4()})
    newer = first.model_copy(update={"review_revision": 2})

    def records(pointers):
        return [SimpleNamespace(record=SessionRecord(world_id="world", session=p,
                  source=Preparation(rosters=()))) for p in pointers]

    monkeypatch.setattr(answers, "selected_records", records)
    before = answers.writer_records([first])["records"]
    after = answers.writer_records([first, other, first, newer])["records"]
    assert before == after[:1]
    assert [row["session_group"] for row in after] == [1, 2, 1, 3]
    assert str(first.run_id) not in str(after) and str(other.run_id) not in str(after)
    assert "review_revision" not in str(after)

@pytest.mark.parametrize("has_passage", [False, True])
def test_rules_answer_preserves_the_base_session_contract(has_passage):
    kinds = ["discussion"] + (["session_record_claim"] if has_passage else [])
    choices = [{"properties": {"kind": {"const": kind}}} for kind in kinds]
    base = {"properties": {"answer_segments": {"items": {"anyOf": choices}}}}
    schema = {"properties": {"base_output": {"anyOf": [{"$ref": "#/$defs/Base"}, {"type": "null"}]}},
              "$defs": {"Base": base}}
    prompt = compose_response_prompt(world_discussion=True, answer_schema=schema,
                                     completed_sessions=True, rules_instructions="Use rules support.")
    assert ("session_record_claim" in prompt.instructions) == has_passage
    assert ("No usable session passage" in prompt.instructions) != has_passage
    assert "Each factual segment" in prompt.instructions


def test_mixed_play_records_respect_both_citation_contracts():
    claims = [{"properties": {"kind": {"const": kind}}}
              for kind in ("session_record_claim", "related_page_claim")]
    schema = {"properties": {"answer_segments": {"items": {"anyOf": claims}}}}
    prompt = compose_response_prompt(world_discussion=True, completed_sessions=True,
                                     recap_pages=True, answer_schema=schema)
    assert "Only notes" not in prompt.instructions
    assert "distinct from played truth" not in prompt.instructions
    for phrase in ("designated recaps", "session_record_claim", "related_page_claim",
                   "Silence leaves participation unknown", "cite each",
                   "different campaigns", "only when they concern the same event",
                   "session numbers order the records", "A heading alone establishes no event",
                   "without assigning the event to either session", "Count repeated accounts of one event once"):
        assert phrase in prompt.instructions
    for options in ({}, dict(world_discussion=True, direct_dialogue=True),
                    dict(world_discussion=True, related_page_instructions="other")):
        with pytest.raises(ValueError, match="single World"):
            compose_response_prompt(recap_pages=True, **options)


def test_empty_adventure_record_does_not_disqualify_saved_recap():
    page = {"properties": {"kind": {"const": "related_page_claim"}}}
    schema = {"properties": {"answer_segments": {"items": {"anyOf": [page]}}}}
    prompt = compose_response_prompt(world_discussion=True, completed_sessions=True,
                                     recap_pages=True, answer_schema=schema)
    assert "No usable session passage" not in prompt.instructions
    assert "Use the saved recap independently" in prompt.instructions
    assert "related_page_claim" in prompt.instructions
    assert "session_record_claim" not in prompt.instructions


def test_comparison_requires_multiple_usable_kinds_in_one_session():
    claim = {"properties": {"kind": {"const": "session_record_claim"}}}
    schema = {"properties": {"answer_segments": {"items": {"anyOf": [claim]}}}}
    plan = dict(session_group=1, kind="plan", passages=[dict(text="A private detail")])
    roster = dict(plan, kind="preparation")

    def prompt(rows):
        return compose_response_prompt(world_discussion=True, completed_sessions=True,
                                       session_records=rows, answer_schema=schema)

    ordinary = prompt([]).instructions
    for second in (plan, dict(roster, session_group=2), dict(roster, passages=[])):
        assert prompt([plan, second]).instructions == ordinary
    combined = prompt([plan, roster, dict(plan, kind="review")])
    assert combined.instructions.count("identify the requested subset") == 1
    assert "A private detail" not in combined.instructions
    assert "including the roster" in combined.instructions
    linked = prompt([plan, dict(plan, kind="review", passages=[dict(text="Session 28")])])
    assert "in the same group, for an explicit link" in linked.instructions
    assert "Cite the link when present" in linked.instructions
    assert "Only if that link is unknown" in linked.instructions
    assert "Session 28" not in linked.instructions
    assert "An omission" in combined.instructions
    assert "Silence leaves participation unknown" in combined.instructions
    with pytest.raises(ValueError, match="require completed session context"):
        compose_response_prompt(world_discussion=True, session_records=[plan, roster])


def test_latest_end_tie_uses_distinct_groups_and_preserves_comparison():
    claim = {"properties": {"kind": {"const": "session_record_claim"}}}
    schema = {"properties": {"answer_segments": {"items": {"anyOf": [claim]}}}}
    first = dict(session_group=1, kind="plan", passages=[dict(text="private")],
                 ended_at="2026-01-01T18:00:00Z")
    second = dict(first, session_group=2, ended_at="2026-01-01T20:00:00+02:00")
    roster = dict(first, kind="preparation")

    def instructions(*rows):
        return compose_response_prompt(world_discussion=True, completed_sessions=True,
                                       session_records=rows, answer_schema=schema).instructions

    ordinary = instructions(first)
    for other in (first, dict(second, ended_at=None), dict(second, ended_at="invalid"),
                  dict(second, ended_at="2026-01-01T18:00:00"), dict(second, session_group=None)):
        assert instructions(first, other) == ordinary
    later = dict(first, session_group=3, ended_at="2026-01-01T17:00:00-02:00")
    assert instructions(first, second, later) == ordinary
    assert instructions(first, second, dict(later, session_group=1)) == ordinary
    tied = instructions(first, second)
    assert tied == instructions(second, first, first)
    assert tied == instructions(first, dict(second, passages=[], status="unavailable"))
    assert tied.count("share the latest end time") == 1
    assert "session name or correction" in tied and "For a comparison" in tied
    assert "ask only which session the GM means and stop" in tied
    assert "Wait for the answer before listing participants" in tied
    prompt = compose_response_prompt(world_discussion=True, completed_sessions=True,
                                     session_records=[first, second], answer_schema=schema)
    component, = [c for c in prompt.manifest()["components"] if c["name"] == "session_time_tie"]
    assert component["version"] == "2"
    assert tied == ordinary + "\n\n" + component["text"]
    assert "private" not in tied.replace(ordinary, "")
    combined = instructions(first, roster, second)
    assert "identify the requested subset" in combined
    assert "share the latest end time" in combined

    unavailable = [dict(row, passages=[], status="unavailable") for row in (first, second)]
    gap = compose_response_prompt(world_discussion=True, completed_sessions=True,
                                  session_records=unavailable, answer_schema={"properties": {}})
    assert "No usable session passage" in gap.instructions
    assert "share the latest end time" in gap.instructions
    assert "session_record_claim" not in gap.instructions


def test_session_claim_scope_follows_available_selectors():
    def instructions(*kinds, mixed=False):
        choices = [{"properties": {"kind": {"const": kind}}} for kind in kinds]
        schema = {"properties": {"answer_segments": {"items": {"anyOf": choices}}}}
        if mixed:
            schema = {"properties": {"base_output": {}}, "$defs": {"Base": schema}}
        return compose_response_prompt(world_discussion=True, completed_sessions=True,
                                       answer_schema=schema).instructions

    for mixed in (False, True):
        empty = instructions("discussion", mixed=mixed)
        pages = instructions("discussion", "native_body_claim", mixed=mixed)
        play = instructions("discussion", "session_record_claim", mixed=mixed)
        both = instructions("native_body_claim", "session_record_claim", mixed=mixed)
        for text in (pages, both):
            assert "cite facts from native_body_evidence with native_body_claim" in text
        for text in (empty, play):
            assert "cite facts from native_body_evidence" not in text
        for text in (play, both):
            assert "Never attach a play claim to a plan or roster citation" in text
            assert "The grouping key is not a session number" in text
            assert "answer conditionally" in text
            assert "Do not substitute a conflicting session" in text
            assert "say when prior use is unknown" in text
        for text in (empty, pages):
            assert "play claim" not in text
            assert "answer conditionally" not in text


def test_session_native_and_related_page_claims_use_their_own_selectors():
    choices = [{"properties": {"kind": {"const": kind}}}
               for kind in ("native_body_claim", "related_page_claim", "discussion")]
    schema = {"properties": {"answer_segments": {"items": {"anyOf": choices}}}}
    prompt = compose_response_prompt(world_discussion=True, completed_sessions=True,
                                     recap_pages=True, page_selection=True, answer_schema=schema)
    assert "cite facts from native_body_evidence with native_body_claim" in prompt.instructions
    assert "use related_page_claim with one passage_id" in prompt.instructions
    assert "session_record_claim" not in prompt.instructions
