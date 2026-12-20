from uuid import UUID

import pytest

from application_state.errors import ApplicationStateConflictError, ApplicationStateValidationError
from application_state.play.service import _admit_progress_payload, _parse_manifest_document, _validate_session_fork_transition


RUN_ID = UUID("33333333-3333-4333-8333-333333333333")
FORK_ID = "fork:" + "a" * 32
BASE = {
    "current_beat_id": "beat:first",
    "current_scene_id": "scene:gate",
    "resolved_beat_ids": [],
    "selections": {},
    "notes_by_element_id": {"scene:gate": "A prepared note."},
}
FORK = {
    "fork_id": FORK_ID,
    "from_scene_id": "scene:gate",
    "rejoin_scene_id": "scene:room",
    "title": "Follow the runner",
    "cue": "The runner drops a key.",
    "visited": False,
}
MANIFEST = {
    "schema_version": "dmb_play_run_reference_manifest_v2",
    "run_id": str(RUN_ID),
    "playable_artifact_id": "44444444-4444-4444-8444-444444444444",
    "playable_revision": 1,
    "playable_content_sha256": "a" * 64,
    "sealed_at": "2026-12-04T00:00:00Z",
    "beats": [
        {"beat_id": "beat:first", "beat_kind": "spine"},
        {"beat_id": "beat:second", "beat_kind": "spine"},
    ],
    "scenes": [
        {"scene_id": "scene:gate", "beat_id": "beat:first"},
        {"scene_id": "scene:room", "beat_id": "beat:second"},
    ],
    "choices": [],
    "options": [],
    "edges": [],
}


def admit(progress, previous=BASE):
    manifest = _parse_manifest_document(MANIFEST, run_id=RUN_ID)
    result = _admit_progress_payload(progress, manifest, status_code=422)
    _validate_session_fork_transition(previous, result)
    return result


def test_session_fork_rejoins_prepared_scene_and_keeps_notes_and_visit():
    available = admit(BASE | {"session_forks": [FORK]})
    active = admit(available | {
        "session_forks": [FORK | {"visited": True}], "active_fork_id": FORK_ID,
        "notes_by_element_id": BASE["notes_by_element_id"] | {FORK_ID: "The party took the key."},
    }, available)
    assert active["current_scene_id"] == "scene:gate"
    rejoined = admit(active | {
        "active_fork_id": None, "current_scene_id": "scene:room", "current_beat_id": "beat:second",
    }, active)
    assert "active_fork_id" not in rejoined
    assert rejoined["session_forks"] == [FORK | {"visited": True}]
    assert rejoined["notes_by_element_id"] == active["notes_by_element_id"]


def test_session_fork_rejects_destination_outside_the_run():
    with pytest.raises(ApplicationStateConflictError, match="session_forks"):
        admit(BASE | {"session_forks": [FORK | {"rejoin_scene_id": "scene:foreign"}]})


def test_session_fork_rejects_clearing_active_state_without_rejoining():
    active = admit(BASE | {"session_forks": [FORK | {"visited": True}], "active_fork_id": FORK_ID})
    with pytest.raises(ApplicationStateValidationError, match="Rejoin"):
        admit(active | {"active_fork_id": None}, active)


def test_session_fork_can_choose_rejoin_after_entering():
    pending = FORK | {"visited": True, "rejoin_scene_id": None}
    active = admit(BASE | {"session_forks": [pending], "active_fork_id": FORK_ID})
    rejoined = admit(active | {
        "session_forks": [FORK | {"visited": True}], "active_fork_id": None,
        "current_scene_id": "scene:room", "current_beat_id": "beat:second",
    }, active)
    assert rejoined["session_forks"][0]["rejoin_scene_id"] == "scene:room"
    with pytest.raises(ApplicationStateValidationError, match="unset rejoin Scene"):
        admit(rejoined | {"session_forks": [pending | {"rejoin_scene_id": "scene:gate"}]}, rejoined)


def test_group_checkpoints_round_trip_with_current_run_position():
    groups = {"Exchange": "scene:gate", "Bath House": "scene:room"}
    started = admit(BASE | {"group_scene_ids": groups, "active_group": "Exchange"})
    switched = admit(started | {
        "active_group": "Bath House",
        "current_beat_id": "beat:second",
        "current_scene_id": "scene:room",
    }, started)
    assert switched["group_scene_ids"] == groups
    assert switched["active_group"] == "Bath House"


@pytest.mark.parametrize(("groups", "active", "field"), [
    ({"Exchange": "scene:foreign"}, "Exchange", "group_scene_ids"),
    ({"Exchange": "scene:gate"}, "Bath House", "active_group"),
])
def test_group_checkpoints_reject_unknown_targets(groups, active, field):
    with pytest.raises(ApplicationStateConflictError, match=field):
        admit(BASE | {"group_scene_ids": groups, "active_group": active})


def test_party_locations_save_individual_and_group_positions_without_moving_current_scene():
    progress = BASE | {
        "group_scene_ids": {"Exchange": "scene:gate", "Bath House": "scene:room"},
        "group_locations": {"Exchange": "ent:exchange", "Bath House": "ent:bathhouse"},
        "party_positions": {
            "ent:bonogo": {"group": "Exchange", "location": None},
            "ent:baergrom": {"group": "Exchange", "location": "ent:edge"},
        },
    }
    saved = admit(progress)
    assert saved["current_scene_id"] == BASE["current_scene_id"]
    assert saved["party_positions"] == progress["party_positions"]
    assert saved["group_locations"] == progress["group_locations"]


@pytest.mark.parametrize("change, field", [
    ({"group_locations": {"Unknown": "ent:edge"}}, "group_locations"),
    ({"party_positions": {"ent:bonogo": {"group": "Unknown", "location": None}}}, "party_positions"),
    ({"party_positions": {"ent:bonogo": {"group": None, "location": None}}}, "party_positions"),
    ({"party_positions": {"ent:bonogo": {"group": None, "location": "not a graph ID"}}}, "party_positions"),
])
def test_party_locations_reject_unknown_groups_or_invalid_assignments(change, field):
    with pytest.raises(ApplicationStateConflictError, match=field):
        admit(BASE | {"group_scene_ids": {"Exchange": "scene:gate"}} | change)


def test_checked_progress_reuses_ordered_beats_and_preserves_input():
    from apps.live_control_server.services.play_run_registry import PlayRunProgress, _canonicalize_progress

    progress = PlayRunProgress.model_validate({
        **BASE, "resolved_beat_ids": ["beat:second", "beat:first", "beat:first"],
        "session_forks": [FORK],
    })
    before = progress.model_dump()
    ordered = _canonicalize_progress(progress)
    assert progress.model_dump() == before
    assert ordered.model_dump() == {**before, "resolved_beat_ids": ["beat:first", "beat:second"]}
    assert _canonicalize_progress(ordered) is ordered


def test_empty_progress_cannot_clear_ready_beat():
    from apps.live_control_server.services.play_run_registry import empty_play_run_progress

    manifest = _parse_manifest_document(MANIFEST, run_id=RUN_ID)
    empty = empty_play_run_progress().model_dump(mode="json")
    assert _admit_progress_payload(empty, manifest, status_code=422) == empty
    with pytest.raises(ApplicationStateValidationError, match="cannot be cleared"):
        _admit_progress_payload(empty, manifest, status_code=422, existing_progress=BASE)
    with pytest.raises(ApplicationStateValidationError, match="Malformed"):
        _admit_progress_payload({**empty, "selections": []}, manifest, status_code=422)
