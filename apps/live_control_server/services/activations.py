"""One verified self activation. Payment and projection share the cast CAS."""

from functools import cache
from hashlib import sha256
import json
from typing import Literal
from uuid import UUID
from pydantic import Field

from application_state.combat_encounters.placement import Closed
from application_state.combat_encounters.types import Expenditure
from application_state.errors import ApplicationStateConflictError as Conflict
from scripts.combat_actor_snapshot import digest
from . import action_economy, attack_worker, cast_commit, interventions

PIN = "e862c9ff564753b5c5b83bcb3980b5d0c23227fcee86bbaa0e538caade99b0d3"
SOURCE = "f75e43893fbc3768ebe74982497a378b777308ee1147db69ce0d319a3319de33"


class Use(Closed):
    revision: int = Field(strict=True, gt=0)
    actor: str = Field(min_length=1, max_length=128)
    activate: str = Field(min_length=1, max_length=128)
    cast: UUID
    face: int | None = Field(default=None, strict=True, ge=1, le=100)
    remaining: int | None = Field(default=None, strict=True, ge=1, le=100)
    commit: Literal[True]

    @property
    def direction(self):
        return None

    @property
    def targets(self):
        return []


@cache
def profiles():
    def read(p, pin):
        raw = p.read_bytes()
        if sha256(raw).hexdigest() != pin:
            raise Conflict("Check the installed ability release.")
        return json.loads(raw)

    path = attack_worker.BUNDLE
    grants = read(path / "activated.json", PIN)["grants"]
    sources = read(path.parent / "activation_sources.json", SOURCE)
    if grants.keys() != sources.keys() or any(
        g["digest"] != sources[k]["digest"] for k, g in grants.items()
    ):
        raise Conflict("Check the verified ability sources.")
    return {
        k: dict(**sources[k], name=g["name"], **g["program"]["ports"]["activate"])
        for k, g in grants.items()
    }


def eligibility(scope, version, saved, actor):
    from . import immediate

    if not saved.placement or saved.placement.binding_version != version:
        return []
    row = immediate.member(saved.draft, actor)
    if not row.player_sheet:
        return []
    sheet = immediate.pinned(scope, row)
    features = immediate._features(scope, sheet)
    if len(features) < 4 or not features[3]:
        return []
    rows, _ = immediate.combat_inventory.reviews(
        scope, version, sheet.pc_id, saved.placement
    )
    return [(key, vars(sheet.sheet), rows) for key in features[3]]


def quote(saved, actor, key, stats, rows, event):
    from . import combat_items, immediate

    row = immediate.member(saved.draft, actor)
    spec = profiles()[key]
    pay = spec.get("payment")
    t = action_economy.Turn(
        saved,
        actor,
        stats,
        rows,
        event,
        granted=[key] + ([pay["feature"]] if pay else []),
    )
    balance = t.balances[spec["budget"]]
    left = interventions.remaining(t, pay["pool"], pay) if pay else None
    state = saved.draft.effects
    hold = t.reason(key)
    if hold and not t.replay and saved.draft.active_turn_entity_id == actor:
        if not balance["left"]:
            hold = balance["label"] + " spent this turn."
        elif left == 0:
            hold = "No dice left."
    if not hold:
        try:
            combat_items.actor(row)
        except Conflict as exc:
            hold = str(exc)
        if state and state.pending:
            hold = "Resolve pending checks first."
        if any(e["kind"] == "armor" for e in spec["effects"]) and (
            type(row.ac) is not int or row.ac < 0
        ):
            hold = "Set recorded AC first."
    return t, dict(
        grant=key,
        name=spec["name"],
        action=balance["label"],
        remaining=left,
        resource=pay,
        hold=hold,
        effects=spec["effects"],
    )


def inspect(scope, version, saved, actor):
    return [
        quote(saved, actor, *entry, "inspect-activation")[1]
        for entry in eligibility(scope, version, saved, actor)
    ]


def use(scope, version, saved, x):
    for key, stats, rows in eligibility(scope, version, saved, x.actor):
        if key == x.activate:
            return settle(saved, x, stats, rows)
    raise Conflict("No verified ability on this sheet.")


def settle(saved, x, stats, rows):
    t, offer = quote(saved, x.actor, x.activate, stats, rows, x.cast)
    if offer["hold"]:
        raise Conflict(offer["hold"])
    pay = offer["resource"]
    if pay and offer["remaining"] is None:
        if x.remaining is None or not pay["units"] <= x.remaining <= pay["capacity"]:
            raise Conflict("Enter the dice left before use.")
        t.prior.append(
            Expenditure(
                actor=x.actor,
                event=t.event,
                own=t.windows["own"],
                turn=t.windows["turn"],
                window=t.balances[pay["pool"]]["window"],
                pool=pay["pool"],
                units=pay["capacity"] - x.remaining,
                operation="opening",
            )
        )
    elif x.remaining is not None:
        raise Conflict("Reopen to check the current balance.")
    state = saved.draft.effects
    pos = state.selected_position() if state else None
    # A retcon bills the selected occurrence. Its visible consequences
    # have already lived through any recorded intervening turns.
    later = state.history.ticks[pos + 1 :] if pos is not None else []
    result = attack_worker.ask(
        dict(
            activate=dict(
                grant=x.activate,
                face=x.face,
                ended=pos is not None,
                restarted=any(
                    t.kind == "turn.start" and t.actor == x.actor for t in later
                ),
            )
        )
    )
    if (
        result.get("status") != "projected"
        or result.get("proof") != profiles()[x.activate]["digest"]
    ):
        raise Conflict("Check the die result and reopen the ability.")
    terms = [
        dict(**e, event=t.event, grant=x.activate, proof=result["proof"])
        for e in result["effects"]
    ]
    draft = cast_commit.change(
        saved,
        x,
        dict(
            events=[],
            ended=[],
            cast=t.event,
            artifact=PIN,
            receipt=digest([x.model_dump(mode="json"), result]),
            activations=terms,
        ),
    )
    draft.last_cast.ability = offer["name"]
    t.commit(draft, x.activate)
    return draft
