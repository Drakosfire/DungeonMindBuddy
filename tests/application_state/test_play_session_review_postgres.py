from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
import psycopg
import pytest
from tests.application_state.test_play_run_editions_postgres import create_source_run, read, WORLD, snapshot
from application_state.play.session_review import ReviewCommand, commit_review, read_review
from application_state.play.service import replace_world_play_run_progress
from application_state.play.lifecycle import set_world_play_session_trash
from application_state.errors import ApplicationStateConflictError, ApplicationStateNotFoundError


def request(run_id, action="end", revision=0, **extra):
    content = read(run_id)
    return ReviewCommand(action=action, expected_revision=revision, expected_run_revision=content.observed_run_revision,
                         expected_content_sha256=content.content_sha256, **extra)


def test_checkpoint_notes_draft_history_replay_and_plan_integrity(application_state_dsn):
    _, _, aggregate = create_source_run()
    run_id = str(aggregate.run.run_id)
    progress = dict(aggregate.run.progress)
    progress["notes_by_element_id"] = {"scene:gate": "Party saved a soldier; name uncertain."}
    replace_world_play_run_progress(world_id=WORLD, run_id=run_id, expected_run_revision=1, progress=progress)
    before = snapshot(application_state_dsn)
    command = str(uuid4()); body = request(run_id)
    ended = commit_review(world_id=WORLD, run_id=run_id, command_id=command, request=body)
    assert ended["status"] == "ended"
    assert ended["checkpoint"]["progress"] == progress
    assert ended["final_thoughts"] == ""
    assert ended["draft_markdown"] == ""
    assert read(run_id).markdown not in ended["draft_markdown"]
    assert commit_review(world_id=WORLD, run_id=run_id, command_id=command, request=body) == ended
    saved = commit_review(world_id=WORLD, run_id=run_id, command_id=str(uuid4()), request=request(run_id,"save",1,draft_markdown="# Reviewed draft\nThe soldier escaped."))
    assert saved["checkpoint"] == ended["checkpoint"]
    with pytest.raises(ApplicationStateConflictError):
        commit_review(world_id=WORLD, run_id=run_id, command_id=str(uuid4()), request=request(run_id,"save",1,draft_markdown="stale"))
    assert snapshot(application_state_dsn) == before
    reopened = commit_review(world_id=WORLD, run_id=run_id, command_id=str(uuid4()), request=request(run_id,"reopen",2))
    assert reopened["status"] == "playing" and reopened["draft_markdown"] == saved["draft_markdown"]
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT count(*) FROM play.session_review_revision WHERE run_id=%s",(run_id,)).fetchone()[0] == 3
    assert read_review(world_id=WORLD,run_id=run_id)["review"] == reopened


def test_review_rejects_foreign_world_stale_source_and_duplicate_command_bytes(application_state_dsn):
    _,_,aggregate = create_source_run(); run_id=str(aggregate.run.run_id)
    assert read_review(world_id=WORLD,run_id=run_id)["review"] is None
    body=request(run_id); command=str(uuid4())
    with pytest.raises(ApplicationStateNotFoundError):read_review(world_id="other-world",run_id=run_id)
    with pytest.raises(ApplicationStateConflictError):
        commit_review(world_id=WORLD,run_id=run_id,command_id=command,request=body.model_copy(update={"expected_run_revision":999}))
    commit_review(world_id=WORLD,run_id=run_id,command_id=command,request=body)
    with pytest.raises(ApplicationStateConflictError):
        commit_review(world_id=WORLD,run_id=run_id,command_id=command,request=request(run_id,"save",1,draft_markdown="collision"))


def test_concurrent_end_commands_accept_only_one_checkpoint(application_state_dsn):
    _,_,aggregate=create_source_run();run_id=str(aggregate.run.run_id);body=request(run_id)
    def end():
        try:return commit_review(world_id=WORLD,run_id=run_id,command_id=str(uuid4()),request=body)["revision"]
        except ApplicationStateConflictError:return "conflict"
    with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(lambda _:end(),range(2)))
    assert sorted(map(str,results)) == ["1","conflict"]


def test_later_notes_do_not_rewrite_the_end_checkpoint_and_trash_blocks_review(application_state_dsn):
    _,_,aggregate=create_source_run();run_id=str(aggregate.run.run_id)
    ended=commit_review(world_id=WORLD,run_id=run_id,command_id=str(uuid4()),request=request(run_id))
    progress=dict(aggregate.run.progress);progress["notes_by_element_id"]={"scene:gate":"Later correction"}
    replace_world_play_run_progress(world_id=WORLD,run_id=run_id,expected_run_revision=1,progress=progress)
    observed=read_review(world_id=WORLD,run_id=run_id)
    assert observed["source_changed"] is True
    assert observed["review"]["checkpoint"]==ended["checkpoint"]
    set_world_play_session_trash(world_id=WORLD,run_id=aggregate.run.run_id,expected_revision=2,expected_content_revision=0,restore=False)
    with pytest.raises(ApplicationStateConflictError):read_review(world_id=WORLD,run_id=run_id)


def test_final_thoughts_are_optional_authored_and_separate_from_legacy_text(application_state_dsn):
    _,_,aggregate=create_source_run();run_id=str(aggregate.run.run_id)
    body=request(run_id,final_thoughts="Remember the players' promise.")
    ended=commit_review(world_id=WORLD,run_id=run_id,command_id=str(uuid4()),request=body)
    assert ended["final_thoughts"]=="Remember the players' promise."
    assert ended["draft_markdown"]==""
    older_client=commit_review(world_id=WORLD,run_id=run_id,command_id=str(uuid4()),request=request(run_id,"save",1,draft_markdown="Retained older browser text"))
    assert older_client["final_thoughts"]==ended["final_thoughts"]
    changed=commit_review(world_id=WORLD,run_id=run_id,command_id=str(uuid4()),request=request(run_id,"save",2,final_thoughts="Next time: the promise."))
    assert changed["final_thoughts"]=="Next time: the promise."
    assert changed["draft_markdown"]=="Retained older browser text"


@pytest.mark.parametrize("scene", [True, False])
def test_authored_field_transaction(application_state_dsn, scene):
    from application_state.play.authored_field import PlayField, replace_field
    from application_state.play.service import get_world_play_run_aggregate
    from application_state.unit_of_work import checked_unit_of_work

    _, _, aggregate = create_source_run()
    key = aggregate.run.run_id
    scope = dict(world_id=WORLD, run_id=key)
    note = PlayField(**scope, field="scene_note", scene_id="scene:gate")
    thoughts = PlayField(**scope, field="closing_reflections", scene_id=None)
    target, forbidden = (note, thoughts) if scene else (thoughts, note)
    run = str(key)
    ended = commit_review(**scope, command_id=str(uuid4()), request=request(run, "end", final_thoughts="First"))
    saved = commit_review(**scope, command_id=str(uuid4()), request=request(run, "save", 1, draft_markdown="Separate"))
    if scene:
        commit_review(**scope, command_id=str(uuid4()), request=request(run, "reopen", 2))
    with checked_unit_of_work() as conn:
        with pytest.raises(ApplicationStateConflictError):
            forbidden.read(conn)
        with pytest.raises(ApplicationStateConflictError):
            note.model_copy(update={"scene_id": "scene:missing"}).read(conn)
        before, text = target.read(conn)
        assert before.present is (not scene)
        assert text == ("" if scene else "First")

    with pytest.raises(RuntimeError, match="rollback"):
        with checked_unit_of_work() as conn:
            replace_field(conn, before, text="temporary", command_id=uuid4())
            raise RuntimeError("rollback")

    with checked_unit_of_work() as conn:
        assert target.read(conn) == (before, text)
        changed = replace_field(conn, before, text="A new note.\nΩ", command_id=uuid4())
        assert target.read(conn) == (changed, "A new note.\nΩ")
    assert changed.run_revision == before.run_revision + int(scene)
    assert changed.review_revision == before.review_revision + int(not scene)
    with checked_unit_of_work() as conn:
        with pytest.raises(ApplicationStateConflictError):
            replace_field(conn, before, text="stale", command_id=uuid4())
        restored = replace_field(conn, changed, text=text if before.present else None, command_id=uuid4())
        assert target.read(conn) == (restored, text)
    assert restored.present == before.present
    assert get_world_play_run_aggregate(**scope).run.progress == aggregate.run.progress
    head = read_review(**scope)["review"]
    assert head["checkpoint"] == ended["checkpoint"]
    assert head["draft_markdown"] == saved["draft_markdown"]
    assert head["final_thoughts"] == "First"
    assert head["status"] == ("playing" if scene else "ended")


def test_note_rejects_intervening_end_and_reopen(application_state_dsn):
    from application_state.play.authored_field import PlayField, replace_field
    from application_state.unit_of_work import checked_unit_of_work

    _, _, aggregate = create_source_run()
    run = str(aggregate.run.run_id)
    scope = dict(world_id=WORLD, run_id=run)
    target = PlayField(**scope, field="scene_note", scene_id="scene:gate")
    with checked_unit_of_work() as conn:
        before, _ = target.read(conn)
    commit_review(**scope, command_id=str(uuid4()), request=request(run, "end"))
    commit_review(**scope, command_id=str(uuid4()), request=request(run, "reopen", 1))
    with checked_unit_of_work() as conn:
        now, _ = target.read(conn)
        assert now.run_revision == before.run_revision
        assert now.review_revision == before.review_revision + 2
        with pytest.raises(ApplicationStateConflictError):
            replace_field(conn, before, text="Stale note", command_id=uuid4())
        assert target.read(conn) == (now, "")


def test_note_rejects_new_edition_without_progress_change(application_state_dsn):
    from application_state.play.authored_field import PlayField, replace_field
    from application_state.unit_of_work import checked_unit_of_work
    from tests.application_state.test_play_run_editions_postgres import request_for, save

    _, _, aggregate = create_source_run()
    run = aggregate.run.run_id
    note = PlayField(world_id=WORLD, run_id=run, field="scene_note", scene_id="scene:gate")
    with checked_unit_of_work() as conn:
        before, _ = note.read(conn)
    save(run, request_for(read(run)))
    with checked_unit_of_work() as conn:
        after, _ = note.read(conn)
        assert after.run_revision == before.run_revision
        assert after.review_revision == before.review_revision
        assert after.edition_revision == before.edition_revision + 1
        with pytest.raises(ApplicationStateConflictError):
            replace_field(conn, before, text="Outdated", command_id=uuid4())
        assert note.read(conn) == (after, "")


@pytest.mark.parametrize("scene", [True, False])
def test_play_field_undo_chain(application_state_dsn, scene):
    from application_state.agent_conversation.play_document_edit import PlayChange, apply, reverse
    from application_state.play.authored_field import PlayField, replace_field
    from application_state.unit_of_work import checked_unit_of_work

    _, _, aggregate = create_source_run()
    run = str(aggregate.run.run_id)
    scope = dict(world_id=WORLD, run_id=run)
    if not scene:
        commit_review(**scope, command_id=str(uuid4()), request=request(run, "end", final_thoughts="Original Ω"))
    address = PlayField(**scope, field="scene_note" if scene else "closing_reflections",
                        scene_id="scene:gate" if scene else None)
    owner = dict(actor_key="actor", conversation_id=uuid4())
    with checked_unit_of_work() as conn:
        base, initial = address.read(conn)
        first = apply(conn, base, text="One", turn_id=uuid4(), **owner)
    with checked_unit_of_work() as conn:
        second = apply(conn, first.after, text="Two", turn_id=uuid4(), **owner)
        with pytest.raises(ApplicationStateConflictError):
            reverse(conn, first, [second])
        assert address.read(conn) == (second.after, "Two")
    with checked_unit_of_work() as conn:
        undo = reverse(conn, PlayChange.model_validate_json(second.model_dump_json()), [])
        assert address.read(conn) == (undo.after, "One")
    with checked_unit_of_work() as conn:
        for chain in ([], [undo], [second, undo.model_copy(update={"actor_key": "other"})],
                      [second, undo.model_copy(update={"turn_id": uuid4()})]):
            with pytest.raises(ApplicationStateConflictError):
                reverse(conn, first, chain)
        restored = reverse(conn, first, [second, undo])
        assert address.read(conn) == (restored.after, initial)
        assert restored.after.present == base.present
        assert base.equivalent(restored.after)
    with pytest.raises(ValueError):
        PlayChange.model_validate({**second.model_dump(), "original": "Tampered"})
    with pytest.raises(ValueError):
        PlayChange.model_validate({**first.model_dump(), "after": second.after})
    with checked_unit_of_work() as conn:
        edit = apply(conn, restored.after, text="One", turn_id=uuid4(), **owner)
        manual = replace_field(conn, edit.after, text="Manual", command_id=uuid4())
        same = replace_field(conn, manual, text="One", command_id=uuid4())
        with pytest.raises(ApplicationStateConflictError):
            reverse(conn, edit, [])
        assert address.read(conn) == (same, "One")
