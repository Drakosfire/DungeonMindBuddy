from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4
from hashlib import sha256

import pytest

from application_state import player_sheets as sheets
from application_state.errors import (
    ApplicationStateConflictError,
    ApplicationStateNotFoundError,
)
from apps.live_control_server.services.character_storage import (
    Pin,
    stage,
    load,
    publish,
)
from apps.live_control_server.services.character_review import (
    Original,
    Correction,
    Rename,
)
from apps.live_control_server.services.character_structure import interpret
from apps.live_control_server.services.character_evidence import Extraction
from tests.test_character_structure import draft


def allowed():
    pass


def revoked():
    raise PermissionError("revoked")


def fixture():
    scope = sheets.Scope(world_id="m", native_world_id="w")
    pin = Pin(**scope.model_dump(), pc_id="a", revision=1, owner_id="owner")
    pdf = b"%PDF-test"
    sheets.append(
        scope,
        pc_id="a",
        expected=0,
        operation_id=uuid4(),
        sheet=sheets.Sheet(name="Test", level=4, extraction="widgets"),
        pdf=pdf,
    )
    evidence = draft("Pulse - signal.").evidence
    original = Original.from_draft(
        interpret(
            Extraction(
                evidence.model_copy(
                    update={
                        "source": evidence.source.model_copy(
                            update={"sha256": sha256(pdf).hexdigest()}
                        )
                    }
                ),
                (),
            )
        )
    )
    return scope, pin, original


def rename(name):
    return Correction(
        change=Rename(kind="label", target="e0", replacement=name),
        assertion="Reviewed title",
    )


def test_publish_replay_and_isolation(application_state_dsn):
    scope, pin, original = fixture()
    for _ in range(2):
        base = stage(pin, original, recheck=allowed)
    assert load(pin) is None
    assert load(pin, base=base)[1] == original.reading
    request = dict(
        base=base, expected=None, changes=(), operation_id=uuid4(), recheck=allowed
    )
    first = publish(pin, **request)
    assert first.interpretation.review == "accepted"
    second_request = dict(
        request,
        operation_id=uuid4(),
        changes=(rename("Signal"),),
        expected=first.interpretation.version,
    )
    second = publish(pin, **second_request)
    assert load(pin)[1] == second == publish(pin, **second_request)
    assert (
        load(pin, version=first.interpretation.version)[1]
        == first
        == publish(pin, **request)
    )
    assert second.interpretation.entries[0].label == "Signal"
    assert len(load(pin)[0].decisions) == 2
    assert len(sheets.history(scope, "a")) == 1
    assert sheets.source(scope, "a", 1) == b"%PDF-test"
    with pytest.raises(ApplicationStateConflictError):
        publish(pin, **dict(request, changes=(rename("Other"),)))
    with pytest.raises(ApplicationStateConflictError):
        publish(pin, **dict(second_request, operation_id=uuid4()))
    with pytest.raises(PermissionError):
        publish(pin, **dict(request, recheck=revoked))
    for key, value in [
        ("owner_id", "visitor"),
        ("pc_id", "b"),
        ("revision", 2),
        ("world_id", "x"),
        ("native_world_id", "other"),
    ]:
        other = pin.model_copy(update={key: value})
        assert load(other) is None
        with pytest.raises(ApplicationStateNotFoundError):
            load(other, base=base)


def test_rollback_and_retry(application_state_dsn):
    _, pin, original = fixture()
    with pytest.raises(PermissionError):
        stage(pin, original, recheck=revoked)
    with pytest.raises(ApplicationStateNotFoundError):
        load(pin, base=original.base)
    base = stage(pin, original, recheck=allowed)
    first = publish(
        pin, base=base, expected=None, operation_id=uuid4(), changes=(), recheck=allowed
    )
    request = dict(
        base=base,
        expected=first.interpretation.version,
        changes=(rename("Edited"),),
        operation_id=uuid4(),
    )
    with pytest.raises(PermissionError):
        publish(pin, **request, recheck=revoked)
    assert load(pin)[1] == first
    assert publish(pin, **request, recheck=allowed) == load(pin)[1]
    with pytest.raises(ApplicationStateConflictError):
        stage(
            pin,
            Original(reading=draft("Pulse").model_copy(), exceptions=()),
            recheck=allowed,
        )


def test_parallel_review(application_state_dsn):
    _, pin, original = fixture()
    base = stage(pin, original, recheck=allowed)
    ready = Barrier(2, timeout=10)

    def attempt(title):
        ready.wait()
        try:
            return publish(
                pin,
                base=base,
                expected=None,
                operation_id=uuid4(),
                changes=(rename(title),),
                recheck=allowed,
            )
        except ApplicationStateConflictError:
            return None

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(attempt, ["A", "B"]))
    assert results.count(None) == 1
    assert load(pin)[1] == next(x for x in results if x is not None)


def test_changed_draft_does_not_replace_decisions(application_state_dsn):
    from application_state.errors import ApplicationStateValidationError

    from apps.live_control_server.services.character_storage import inventory

    scope, pin, original = fixture()
    base = stage(pin, original, recheck=allowed)
    first = publish(
        pin, base=base, expected=None, operation_id=uuid4(), changes=(), recheck=allowed
    )
    edited = original.reading.evidence
    revised = edited.model_copy(
        update=dict(
            spans=(
                edited.spans[0].model_copy(
                    update=dict(text="Revised visual transcription")
                ),
            )
        )
    )
    other = stage(
        pin, Original.from_draft(interpret(Extraction(revised, ()))), recheck=allowed
    )
    request = dict(
        expected=first.interpretation.version,
        operation_id=uuid4(),
        changes=(),
        recheck=allowed,
    )
    with pytest.raises(ApplicationStateConflictError):
        publish(pin, base=other, **request)
    with pytest.raises(ApplicationStateValidationError):
        publish(pin, base=base, **request)
    assert load(pin)[1] == first
    row, = inventory(scope, pin.owner_id)
    assert row["base"] == base and row["version"] == first.interpretation.version


def test_staged_alternative_is_readable_and_literal_escapes_survive(
    application_state_dsn,
):
    from application_state.errors import ApplicationStateValidationError

    _, pin, original = fixture()
    base = stage(pin, original, recheck=allowed)
    accepted = publish(
        pin, base=base, expected=None, operation_id=uuid4(), changes=(), recheck=allowed
    )
    evidence = original.reading.evidence

    def alternative(text):
        revised = evidence.model_copy(
            update=dict(spans=(evidence.spans[0].model_copy(update=dict(text=text)),))
        )
        return Original.from_draft(interpret(Extraction(revised, ())))

    different = alternative(r"Literal \u0000")
    other = stage(pin, different, recheck=allowed)
    assert load(pin, base=other)[1] == different.reading
    with pytest.raises(ApplicationStateValidationError):
        stage(pin, alternative("actual \0 character"), recheck=allowed)
    assert load(pin)[1] == accepted


def test_reading_inventory_tracks_progress_without_altering_sources(application_state_dsn):
    from apps.live_control_server.services.character_storage import inventory

    scope, pin, original = fixture()
    sheets.append(scope, pc_id="a", expected=1, operation_id=uuid4(),
                  sheet=sheets.Sheet(name="Test", level=4, extraction="widgets"),
                  pdf=b"%PDF-second")
    before = sheets.history(scope, "a")
    initial = inventory(scope, "owner")
    assert [item["revision"] for item in initial] == [2, 1]
    assert all(item["base"] is None and item["exceptions"] is None for item in initial)
    base = stage(pin, original, recheck=allowed)
    draft = inventory(scope, "owner")
    assert draft[0] == initial[0]
    assert draft[1]["base"] == base and draft[1]["version"] is None
    assert draft[1]["exceptions"] == 0 and draft[1]["unresolved"] == 1
    accepted = publish(pin, base=base, expected=None, changes=(rename("Edited"),),
                       operation_id=uuid4(), recheck=allowed)
    assert inventory(scope, "owner")[1]["version"] == accepted.interpretation.version
    assert inventory(scope, "other") == initial
    assert inventory(scope.model_copy(update={"native_world_id": "other"}), "owner") == []
    assert sheets.history(scope, "a") == before
    assert sheets.source(scope, "a", 1) == b"%PDF-test"
    assert sheets.source(scope, "a", 2) == b"%PDF-second"
