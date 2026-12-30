"""Internal verified transitions. Never accept an evaluator or writes over HTTP."""

from application_state.combat_encounters import repository as repo
from application_state.combat_encounters.types import (
    MechanicalChange,
    CombatEncounterRecord,
)
from application_state.errors import ApplicationStateConflictError as Conflict
from scripts.combat_actor_snapshot import digest
from .cast_commit import save

# Remaining consequences belong to their issuing instance. Do not overwrite
# sheet, equipment, funding, standard turn or spell-slot records here.
FIELDS = {
    "hp",
    "max_hp",
    "temp_hp",
    "defeated",
    "init",
    "ac",
    "conditions",
    "temp_expires",
}


def check(ok):
    if not ok:
        raise Conflict("Mechanical decision changed. Reload the encounter.")


def active(draft, subject, source):
    result = {}
    for event in draft.mechanical_changes:
        if not event.undone and (event.subject, event.source) == (subject, source):
            result.update(event.result)
    return result


def read(conn, saved):
    record = repo.get_encounter(
        conn, world_id=saved.world_id, encounter_id=saved.encounter_id
    )
    check(record is not None)
    return record


def settle(
    conn,
    saved,
    *,
    actor,
    subject,
    source,
    occurrence,
    operation,
    facts,
    pin,
    resolve,
    authorize,
):
    """Only a trusted provider may derive a typed patch from fresh host facts."""
    authorize()
    token = digest(
        [
            str(saved.encounter_id),
            saved.revision,
            actor,
            subject,
            source,
            occurrence,
            operation,
            facts,
            pin,
        ]
    )
    current = read(conn, saved)
    for event in current.draft.mechanical_changes:
        if event.occurrence == occurrence:
            check(event.request == token and not event.undone)
            return current
    check(saved.revision == current.revision)
    draft = current.draft.model_copy(deep=True)
    rows = {r.id: r for r in draft.entities}
    check(actor in rows and subject in rows)
    row = rows[subject]
    decision = resolve(current.model_copy(deep=True), active(draft, subject, source))
    check(decision and not decision.get("hold"))
    fields = decision["fields"].copy()
    check(set(fields) <= FIELDS and (fields or decision["result"]))
    if "temp_hp" in fields:
        check(not row.temp_expires or fields["temp_hp"] <= row.temp_hp)
        if not fields["temp_hp"]:
            fields["temp_expires"] = None
    candidate = type(row).model_validate({**row.model_dump(mode="python"), **fields})
    check(
        all(
            type(getattr(candidate, k)) is type(v) and getattr(candidate, k) == v
            for k, v in fields.items()
        )
    )
    before = {k: getattr(row, k) for k in fields}
    event = MechanicalChange(
        occurrence=occurrence,
        request=token,
        revision=current.revision,
        actor=actor,
        subject=subject,
        source=source,
        proof=decision["proof"],
        before=before,
        after=fields,
        result=decision["result"],
    )
    for k, v in fields.items():
        setattr(row, k, v)
    draft.mechanical_changes.append(event)
    return CombatEncounterRecord.model_validate(
        save(conn, current, draft, authorize)["record"]
    )


def undo(conn, saved, occurrence, authorize):
    authorize()
    current = read(conn, saved)
    draft = current.draft.model_copy(deep=True)
    check(saved.revision == current.revision and draft.mechanical_changes)
    event = draft.mechanical_changes[-1]
    check(
        event.occurrence == occurrence
        and not event.undone
        and current.revision == event.revision + 1
    )
    row = next((r for r in draft.entities if r.id == event.subject), None)
    check(row and all(getattr(row, k) == v for k, v in event.after.items()))
    for k, v in event.before.items():
        setattr(row, k, v)
    event.undone = True
    return CombatEncounterRecord.model_validate(
        save(conn, current, draft, authorize)["record"]
    )
