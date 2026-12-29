"""Authorization and attribution against the real ended-session reader."""
from uuid import uuid4

import pytest

from application_state.agent_conversation import world_session_records as records
from application_state.content.service import commit_plan
from application_state.errors import ApplicationStateNotFoundError
from application_state.play import campaign_session, session_encounters
from application_state.play.service import replace_world_play_run_progress
from apps.live_control_server.services.world_conversation_catalog import _completed_sessions
from tests.application_state.play_runtime_helpers import V2_SOURCE_MARKDOWN
from tests.application_state.session_encounter_helpers import historical_world_run
from tests.application_state.test_play_campaign_session import WORLD, review
from tests.application_state.test_run_scene_encounters_postgres import materialization_case, request_for
from tests.test_combat_scene_templates import scene_case  # noqa: F401


def open_record(catalog, kind, *, world=WORLD, authorize=lambda _: None):
    return records.read_selected_record(
        world_id=world, catalog=catalog, pointer=catalog.sessions[0], kind=kind, authorize=authorize)


def test_separate_selected_session_records(scene_case):
    run, selection, template = materialization_case(scene_case)
    progress = dict(session_encounters.inspect_creation(world_id=WORLD, run_id=run).aggregate.run.progress)
    progress["notes_by_element_id"] = {"scene:gate": "The ferryman joined. ![Ferry](dmb-media:secret)"}
    replace_world_play_run_progress(world_id=WORLD, run_id=str(run), expected_run_revision=1, progress=progress)
    review(run, final_thoughts="Watcher never appeared.", draft_markdown="Invented recap.")
    catalog = _completed_sessions(WORLD)
    commit_plan(str(scene_case.obj.work_object_id), V2_SOURCE_MARKDOWN + "\nLater change",
                expected_world_id=WORLD, expected_revision=scene_case.obj.object_revision)

    notes = open_record(catalog, "review")
    plan = open_record(catalog, "plan")
    roster = open_record(catalog, "preparation")
    for item in (notes, plan, roster):
        assert records.SessionRecord.model_validate_json(item.model_dump_json()) == item
        visible = repr(records.visible_record(item))
        for private in (str(run), str(scene_case.obj.work_object_id), str(template.encounter_id),
                        "dmb-media:secret", "Later change", "Invented recap."):
            assert private not in visible
    assert plan.source.work_revision_id == scene_case.rev.work_revision_id
    assert plan.source.markdown == V2_SOURCE_MARKDOWN
    assert roster.source.rosters[0].template == selection.template
    assert roster.source.rosters[0].names == ("Gate guard", "Watcher")
    assert "ferryman" not in repr(records.visible_record(roster))
    assert "Gate guard" not in repr(records.visible_record(notes))
    assert [row["kind"] for row in records.visible_record(notes)["passages"]] == [
        "scene_note", "closing_reflections"]
    actual = records.witness(notes, 0, "The ferryman joined.")
    assert actual.quote == "The ferryman joined."
    reflection = records.witness(notes, 1, "Watcher")
    prepared = records.witness(roster, 0, "Watcher")
    assert records.open_witness(notes, reflection)["kind"] == "closing_reflections"
    assert records.open_witness(roster, prepared)["kind"] == "prepared_roster"
    with pytest.raises(ValueError, match="differs"):
        records.open_witness(notes, prepared.model_copy(update={"passage": 1}))
    for slot, quote in [(0, "Watcher"), (0, "dmb-media:secret"), (-1, "Watcher"), (False, "ferryman"),
                        (1, " "), (2, "Watcher")]:
        with pytest.raises(ValueError):
            records.witness(notes, slot, quote)


@pytest.mark.parametrize("legacy", [False, True])
def test_missing_capture_and_empty_capture_stay_distinct(scene_case, legacy):
    run = uuid4()
    if legacy:
        historical_world_run(world_id=WORLD, run_id=run, playable_artifact_id=scene_case.obj.work_object_id,
                             expected_playable_revision=scene_case.rev.revision_n,
                             expected_playable_content_sha256=scene_case.rev.content_sha256)
    else:
        session_encounters.create_session(world_id=WORLD, run_id=run, request=request_for(scene_case))
    review(run)
    catalog = _completed_sessions(WORLD)
    assert records.visible_record(open_record(catalog, "review"))["passages"] == []
    prepared = records.visible_record(open_record(catalog, "preparation"))
    assert prepared["capture"] == ("unknown" if legacy else "recorded")
    assert prepared["passages"] == []


def test_session_selection_rechecks_scope_and_review(scene_case, monkeypatch):
    run, *_ = materialization_case(scene_case)
    review(run)
    catalog = _completed_sessions(WORLD)
    with monkeypatch.context() as patch:
        patch.setattr(campaign_session, "read_campaign_session", lambda **kw: pytest.fail("unexpected read"))
        with pytest.raises(PermissionError):
            open_record(catalog, "review", authorize=lambda _: False)
        with pytest.raises(ValueError):
            open_record(catalog, "review", world="elsewhere")
        with pytest.raises(ValueError):
            open_record(catalog, "recap_draft")
        with pytest.raises(ValueError):
            records.read_selected_record(world_id=WORLD, catalog=catalog, kind="plan", authorize=lambda _: None,
                pointer=catalog.sessions[0].model_copy(update={"review_revision": 2}))
    decisions = iter([None, False])
    with pytest.raises(PermissionError, match="changed"):
        open_record(catalog, "review", authorize=lambda _: next(decisions))
    review(run, "save", 1, final_thoughts="Changed")
    with pytest.raises(ApplicationStateNotFoundError):
        open_record(catalog, "review")


def test_locked_review_cannot_stall_selected_session(scene_case):
    import psycopg

    run, *_ = materialization_case(scene_case)
    review(run)
    catalog = _completed_sessions(WORLD)
    with psycopg.connect(scene_case.dsn) as owner:
        owner.execute("SET LOCAL idle_in_transaction_session_timeout = '4s'")
        owner.execute("LOCK TABLE play.session_review_revision IN ACCESS EXCLUSIVE MODE")
        with pytest.raises(psycopg.errors.QueryCanceled):
            open_record(catalog, "review")
    assert open_record(catalog, "review").source.kind == "review"


def test_review_link_projection_preserves_external_destinations_and_original_offsets():
    from application_state.agent_conversation.model_markdown import retained_quote_locator

    target = f"/play?world={WORLD}&run={uuid4()}&evidence_revision=3"
    owned = f"[Review](https://buddy.dungeonmind.net{target})"
    external = f"[Example](https://example.org{target})"
    source = f"{owned} or {external}"
    projected, locate = retained_quote_locator(source)
    assert projected == f"Review or {external}"
    assert source[slice(*locate("Review"))] == owned


def test_pasted_buddy_review_link_retains_only_visible_label(scene_case):
    run, *_ = materialization_case(scene_case)
    destination = f"/play?world={WORLD}&run={run}&evidence_revision=1"
    review(run, final_thoughts=f"See [the ambush]({destination}) again.")
    record = open_record(_completed_sessions(WORLD), "review")
    assert records.visible_record(record)["passages"][0]["text"] == "See the ambush again."
    assert records.witness(record, 0, "the ambush").quote == "the ambush"
    with pytest.raises(ValueError):
        records.witness(record, 0, destination)


def test_writer_binds_only_the_visible_prefix_across_three_records(scene_case):
    from types import SimpleNamespace
    from application_state.agent_conversation import world_session_answers as answers
    from application_state.agent_conversation.world_session_selection import WorldSessionRead

    run, *_ = materialization_case(scene_case)
    review(run, final_thoughts="Fox crossed. Fox stayed.")
    record = open_record(_completed_sessions(WORLD), "review")

    def event(text):
        passage = records.ReviewText(kind="closing_reflections", text=text, sha256=records.sha256_utf8(text))
        source = record.source.model_copy(update={"passages": (passage,)})
        return WorldSessionRead(event_id=uuid4(), sequence=1, selection_event_id=uuid4(),
                                handle="test", record=record.model_copy(update={"source": source}))

    execution = SimpleNamespace(policy=SimpleNamespace(action=SimpleNamespace(surface_id="world")),
        events=(event("A"*12000), event("B"*11988), event("Fox crossed. Fox stayed.")))
    last = answers.writer_records(execution)["records"][-1]
    assert last["truncated"] and last["passages"][0]["text"] == "Fox crossed."
    project = answers.claim_projector(execution)
    row = dict(kind="session_record_claim", text="Fox appeared.", selection_id="record2.0", supporting_quote="Fox")
    claim = project(row)
    assert claim.support.visible_chars == 12
    assert records.open_witness(execution.events[-1].record, claim.support)["quote"] == "Fox"
    answers.validate_claims(SimpleNamespace(answer_segments=(claim,)), execution)
    with pytest.raises(ValueError):
        project({**row, "supporting_quote": "stayed."})
    shorter = claim.model_copy(update={"support": claim.support.model_copy(update={"visible_chars": 3})})
    with pytest.raises(ValueError):
        answers.validate_claims(SimpleNamespace(answer_segments=(shorter,)), execution)


def test_quotes_only_from_visible_unique_text(scene_case, monkeypatch):
    run, *_ = materialization_case(scene_case)
    review(run, final_thoughts="Fox Fox 🐉 at dawn. Private tail.")
    record = open_record(_completed_sessions(WORLD), "review")
    monkeypatch.setattr(records, "MAX_VISIBLE_CHARS", len("Fox Fox 🐉 at dawn."))
    assert records.visible_record(record)["truncated"]
    assert records.witness(record, 0, "🐉 at dawn.").quote == "🐉 at dawn."
    for quote in ["Fox", "Private tail.", ""]:
        with pytest.raises(ValueError):
            records.witness(record, 0, quote)


def test_short_context_uses_only_original_visible_note(scene_case):
    from types import SimpleNamespace
    from application_state.agent_conversation import world_session_answers as answers
    from application_state.agent_conversation.world_session_selection import WorldSessionRead

    run, *_ = materialization_case(scene_case)
    review(run, final_thoughts="Original.")
    record = open_record(_completed_sessions(WORLD), "review")

    def event(text):
        note = records.ReviewText(kind="scene_note", element_id="scene:gate", text=text,
                                  sha256=records.sha256_utf8(text))
        source = record.source.model_copy(update={"passages": (note,)})
        return WorldSessionRead(event_id=uuid4(), sequence=1, selection_event_id=uuid4(),
                                handle="test", record=record.model_copy(update={"source": source}))

    def context(*texts):
        execution = SimpleNamespace(policy=SimpleNamespace(action=SimpleNamespace(surface_id="world")),
                                    events=tuple(map(event, texts)))
        claim = answers.claim_projector(execution)(dict(kind="session_record_claim", text="Fox.",
            selection_id=f"record{len(texts)-1}.0", supporting_quote="Fox"))
        return answers._short_context(execution, claim)

    assert context("Other Fox", "Fox " + "a"*252) == "Fox " + "a"*252
    assert context("Fox " + "a"*253) is None
    assert context("a"*12000, "b"*11994, "Fox left. Private tail.") is None
    assert context("Fox") is None
