"""World recall reads the selected session, never today's document or Tracker."""
from uuid import uuid4

import pytest

from application_state.combat_encounters.service import save_encounter
from application_state.combat_encounters.types import SaveCombatEncounterRequest
from application_state.content.service import commit_plan
from application_state.errors import ApplicationStateNotFoundError, ApplicationStateValidationError
from application_state.play import session_encounters
from application_state.play.campaign_session import read_campaign_session
from application_state.play.edition_service import read_content
from application_state.play.lifecycle import set_world_play_session_trash
from application_state.play.service import replace_world_play_run_progress
from application_state.play.session_review import ReviewCommand, commit_review
from tests.application_state.play_runtime_helpers import V2_SOURCE_MARKDOWN
from tests.application_state.session_encounter_helpers import historical_world_run
from tests.application_state.test_run_scene_encounters_postgres import materialization_case, request_for
from tests.test_combat_scene_templates import scene_case


WORLD = "elderwyld"


def review(run, action="end", revision=0, **values):
    content = read_content(world_id=WORLD, run_id=str(run))
    return commit_review(
        world_id=WORLD, run_id=str(run), command_id=str(uuid4()),
        request=ReviewCommand(action=action, expected_revision=revision,
                              expected_run_revision=content.observed_run_revision,
                              expected_content_sha256=content.content_sha256, **values),
    )


def selected(run, revision=1, world=WORLD, **options):
    return read_campaign_session(world_id=world, run_id=str(run), review_revision=revision, **options)


def test_separates_saved_origin_preparation_and_played_evidence(scene_case):
    p = scene_case
    run, materialize, template = materialization_case(p)
    session_encounters.materialize_encounter(
        world_id=WORLD, run_id=run, scene_id="scene:gate", request=materialize)
    progress = dict(session_encounters.inspect_creation(world_id=WORLD, run_id=run).aggregate.run.progress)
    progress["notes_by_element_id"] = {"scene:gate": "The ferryman ambushed us instead."}
    replace_world_play_run_progress(world_id=WORLD, run_id=str(run), expected_run_revision=1, progress=progress)
    review(run, final_thoughts="The guard stayed home.")
    review(run, "save", 1, draft_markdown="Speculative recap draft")
    draft = template.draft.model_dump(mode="json")
    draft["entities"][0]["name"] = "New guardian"
    save_encounter(world_id=WORLD, encounter_id=template.encounter_id,
                   request=SaveCombatEncounterRequest(expected_revision=2, draft=draft))
    commit_plan(str(p.obj.work_object_id), V2_SOURCE_MARKDOWN + "\nLater Plan",
                expected_world_id=WORLD, expected_revision=p.obj.object_revision)

    record = selected(run, 2, include_plan=True, include_preparation=True)
    assert record.plan.markdown == V2_SOURCE_MARKDOWN
    assert record.plan.work_revision_id == p.rev.work_revision_id
    assert record.plan.content_sha256 == p.rev.content_sha256
    roster, = record.preparation
    assert (roster.scene_id, roster.title, roster.names) == ("scene:gate", template.draft.title, ("Gate guard", "Watcher"))
    assert roster.template == materialize.template
    assert [item["text"] for item in record.review["sources"]] == [
        "The ferryman ambushed us instead.", "The guard stayed home."]
    assert "Speculative recap" not in repr(record)
    assert "Keep this note" not in repr(record)


@pytest.mark.parametrize("legacy", [True, False])
def test_no_capture_is_distinct_from_explicit_empty_and_neither_proves_play(scene_case, legacy):
    p = scene_case
    run = uuid4()
    if legacy:
        historical_world_run(world_id=WORLD, run_id=run, playable_artifact_id=p.obj.work_object_id,
                             expected_playable_revision=p.rev.revision_n,
                             expected_playable_content_sha256=p.rev.content_sha256)
    else:
        session_encounters.create_session(world_id=WORLD, run_id=run, request=request_for(p))
    review(run)
    record = selected(run, include_preparation=True)
    assert record.plan is None
    assert record.preparation == (None if legacy else ())
    assert record.review["sources"] == []


def test_session_uses_checkpoint_origin_even_if_legacy_runbook_is_rebased(application_state_dsn):
    from application_state.content.service import commit_runbook
    from application_state.play.service import rebase_world_play_run
    from tests.application_state.play_runtime_helpers import V2_SURVIVING_TARGET_MARKDOWN
    from tests.application_state.test_play_runtime_world_runs_postgres import _create_world_run

    run = str(uuid4())
    doc, original, _ = _create_world_run(world_id=WORLD, run_id=run, historical=True)
    review(run)
    _, later = commit_runbook(str(doc.work_object_id), V2_SURVIVING_TARGET_MARKDOWN,
                              expected_revision=doc.object_revision)
    rebase_world_play_run(world_id=WORLD, run_id=run, expected_run_revision=1,
                          target_playable_revision=later.revision_n,
                          target_playable_content_sha256=later.content_sha256)
    assert selected(run, include_plan=True).plan == original


@pytest.mark.parametrize("rehash", [False, True])
def test_rejects_changed_checkpoint_before_attributing_a_session_title(scene_case, rehash):
    import psycopg
    from psycopg.types.json import Jsonb
    from application_state.content.types import sha256_utf8
    from application_state.errors import ApplicationStateIntegrityError

    run = uuid4()
    session_encounters.create_session(world_id=WORLD, run_id=run, request=request_for(scene_case))
    saved = review(run)
    content = saved["checkpoint"]["content"]
    content["markdown"] = "# Foreign session\n" + content["markdown"]
    if rehash:
        content["content_sha256"] = sha256_utf8(content["markdown"])
    with psycopg.connect(scene_case.dsn) as conn:
        conn.execute("UPDATE play.session_review_revision SET payload=%s WHERE run_id=%s",
                     (Jsonb(saved), run))
    with pytest.raises(ApplicationStateIntegrityError):
        selected(run)


def test_run_local_edition_keeps_its_own_digest_and_original_plan(scene_case):
    from application_state.play.edition_service import commit_content
    from tests.application_state.test_play_run_editions_postgres import request_for as edition_request

    run = str(uuid4())
    session_encounters.create_session(world_id=WORLD, run_id=run, request=request_for(scene_case))
    source = read_content(world_id=WORLD, run_id=run)
    saved = commit_content(world_id=WORLD, run_id=run, command_id=str(uuid4()),
                           request=edition_request(source, "Only in this Run"))
    review(run)
    record = selected(run, include_plan=True)
    assert record.review["session_content_sha256"] == saved.accepted_content_sha256
    assert record.review["session_content_sha256"] != record.plan.content_sha256
    assert record.plan == scene_case.rev


def test_only_current_ended_review_in_selected_world(scene_case, monkeypatch):
    run, _, _ = materialization_case(scene_case)
    with pytest.raises(ApplicationStateNotFoundError):
        selected(run)
    review(run)
    with pytest.raises(ApplicationStateNotFoundError):
        selected(run, world="other")
    with pytest.raises(ApplicationStateValidationError):
        selected(run, True)
    review(run, "save", 1, final_thoughts="Amended note")
    with pytest.raises(ApplicationStateNotFoundError):
        selected(run)
    with monkeypatch.context() as patch:
        def unexpected(*args, **kwargs):
            pytest.fail("Unrequested preparation read")
        patch.setattr(session_encounters, "_receipt", unexpected)
        record = selected(run, 2)
        assert record.preparation is None and record.plan is None
        assert record.review["sources"][0]["text"] == "Amended note"
    review(run, "reopen", 2)
    for revision in (2, 3):
        with pytest.raises(ApplicationStateNotFoundError):
            selected(run, revision)
    review(run, "end", 3)
    set_world_play_session_trash(world_id=WORLD, run_id=run, expected_revision=1,
                                 expected_content_revision=0, restore=False)
    with pytest.raises(ApplicationStateNotFoundError):
        selected(run, 4)
