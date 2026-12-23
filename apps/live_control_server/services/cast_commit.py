"""Commit a recomputed, complete attack proposal under encounter CAS."""

from datetime import UTC, datetime
from uuid import uuid4

from application_state.combat_encounters import repository as repo
from application_state.combat_encounters.types import CombatEncounterDraft
from application_state.errors import ApplicationStateConflictError as Conflict
from scripts.combat_actor_snapshot import digest

from . import paid_slots


def change(saved, attempt, result, payment=None):
    if (
        (result.get("payment") is not None) != (payment is not None)
        or result["cast"] != str(attempt.cast)
        or [e["target"] for e in result["events"]] != attempt.targets
    ):
        raise Conflict("Unsupported result")
    data = saved.draft.model_dump(mode="json", by_alias=True)
    actors = {a["id"]: a for a in data["entities"]}
    prior = {}
    for event in result["events"]:
        if not event["hit"] and "restored" not in event:
            continue
        k = event["target"]
        row = actors[k]
        prior.setdefault(
            k,
            {
                field: row[field]
                for field in ("hp", "temp_hp", "conditions", "defeated")
            },
        )
        if "restored" in event:
            row["hp"] = event["hp"]
            continue
        life = event["life"]
        row.update(hp=life["hp"], temp_hp=life["temporary"], defeated=life["dead"])
        if life["incapacitated"]:
            row["conditions"] = [*row["conditions"], "Unconscious"]
        if life["prone"]:
            row["conditions"] = [*row["conditions"], "Prone"]
    ending = set(result["ended"])
    old = None
    # Mirror finishSummons inside the same operation, before recording undo.
    for key in prior:
        row = actors[key]
        card = row.get("companion_card")
        if (
            card
            and row["hp"] == 0
            and any(
                e["id"] == card["effect_id"] and key in e["summon_ids"]
                for e in data.get("effects", {}).get("active", [])
            )
        ):
            ending.add(card["effect_id"])
    if ending:
        state = data["effects"]
        old = saved.draft.effects.model_dump(mode="json")
        active = state["active"]
        if not ending.issubset({e["id"] for e in active}):
            raise Conflict("Effect changed")
        while children := {e["id"] for e in active if e["owner_id"] in ending} - ending:
            ending.update(children)
        state["active"] = [e for e in active if e["id"] not in ending]
        for e in active:
            if e["id"] not in ending:
                continue
            state["review_summons"] = list(
                dict.fromkeys(state["review_summons"] + e["summon_ids"])
            )
            if h := state.get("history"):
                interval = next(
                    (i for i in h["intervals"] if i["effect"] == e["id"]), None
                )
                if interval is None:
                    continue
                interval["ended"] = len(h["ticks"])
                h["ticks"].append(
                    {
                        "id": str(uuid4()),
                        "kind": "effect.ended",
                        "actor": e["source_id"],
                        "number": data["round"],
                    }
                )
    data["last_cast"] = {
        "cast": str(attempt.cast),
        "revision": saved.revision + 1,
        "request": digest(attempt.model_dump(mode="json")),
        "receipt": result["receipt"],
        "artifact": result["artifact"],
        "consequences": result.get("consequences", []),
        "before": prior,
        "effects": old,
        "undone": False,
        "hits": sum(e["hit"] for e in result["events"]),
        "damage": sum(
            e.get("allocation", {}).get("taken", 0) for e in result["events"]
        ),
    }
    draft = CombatEncounterDraft.model_validate(data)
    if payment:
        draft.last_cast.payment = payment
        paid_slots.replace(draft, payment)
    return draft


def undo(saved, cast, refund=None):
    data = saved.draft.model_dump(mode="json", by_alias=True)
    last = data.get("last_cast")
    if last and last.get("payment") and not refund:
        raise Conflict("Paid undo requires the slot-aware writer.")
    if (
        not last
        or last["cast"] != str(cast)
        or last["revision"] != saved.revision
        or last["undone"]
    ):
        raise Conflict("Only the most recent unchanged cast can be undone.")
    for row in data["entities"]:
        if row["id"] in last["before"]:
            row.update(last["before"][row["id"]])
    if last["effects"] is not None:
        data["effects"] = last["effects"]
    last.pop("consequences", None)
    last.update(undone=True, revision=saved.revision + 1, before={}, effects=None)
    draft = CombatEncounterDraft.model_validate(data)
    if refund:
        paid_slots.replace(draft, refund)
    return draft


def save(conn, saved, draft, authorize):
    try:
        draft = CombatEncounterDraft.model_validate(
            draft.model_dump(mode="json", by_alias=True)
        )
    except ValueError as exc:
        raise Conflict(
            "Cannot save this cast. Check encounter size and state."
        ) from exc
    authorize()
    after = repo.cas_replace_draft(
        conn,
        encounter_id=saved.encounter_id,
        world_id=saved.world_id,
        expected_revision=saved.revision,
        draft=draft.model_dump(mode="json", by_alias=True),
        updated_at=datetime.now(UTC),
    )
    if not after:
        raise Conflict("Encounter changed. Reload before casting.")
    return {"status": "saved", "record": after.model_dump(mode="json", by_alias=True)}
