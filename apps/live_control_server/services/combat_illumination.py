"""Read-only GM point checks. Neither inventory nor light values come from the client."""

import json
from hashlib import sha256
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field
from application_state.combat_encounters.placement import RunEncounterScope
from application_state.errors import ApplicationStateConflictError as Conflict
from . import attack_worker, combat_inventory
from .player_inventory import service, lighting
from .player_inventory.projection import digest

PIN = "7d7716dfc16c28c7ad52288adf6e29a39962019de6d97d7343ebe1dcfb42d34c"
Feet = Annotated[int, Field(ge=0, le=2147483647)]


class Sample(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    observer: str = Field(min_length=1, max_length=128)
    distance: Feet
    ambient: Literal["Darkness", "Dim Light", "Bright Light"]
    magical_darkness: bool
    # One distance per source. Null means temporarily covered at the table.
    distances: dict[str, Feet | None] = Field(max_length=256)
    basis: str = Field(pattern="^[a-f0-9]{64}$")


class LightQuery(BaseModel):
    run: RunEncounterScope | None = None
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: int = Field(gt=0)
    illumination: Literal[True]
    campaign: str | None = Field(default=None, min_length=1, max_length=256)
    session: int | None = Field(default=None, ge=1, le=2147483647)
    sample: Sample | None = None


def _rules():
    raw = (attack_worker.BUNDLE / "illumination.json").read_bytes()
    if sha256(raw).hexdigest() != PIN:
        raise Conflict("Light policy changed.")
    policy = json.loads(raw)
    return dict(roles=policy["roles"], vision=policy["darkvision"]["light_perception"])


def _pins(scope, version, saved):
    if not saved.placement:
        return []
    actors = {}
    for entity in saved.draft.entities:
        pin = entity.player_sheet
        if (
            not pin
            or entity.waiting_to_enter
            or pin.native_world_id != scope.native_world_id
        ):
            continue
        if pin.pc_id in actors:
            raise Conflict("Resolve duplicate player rows before checking light.")
        actors[pin.pc_id] = (entity.id, pin)
    return [
        (actor, pin, combat_inventory.reviews(scope, version, pc, saved.placement))
        for pc, (actor, pin) in actors.items()
    ]


def _current(scope, actors):
    sheets = {s.pc_id: s for s in service.sheets.history(scope)}
    return {
        actor
        for actor, pin, _ in actors
        if (s := sheets.get(pin.pc_id))
        and (s.revision, s.operation_id) == (pin.revision, pin.operation_id)
    }


def _emitters(scope, version, actors, campaign, rows, current, rules, placement):
    claimed = set()
    contested = set()
    result = []
    for actor, pin, reviews in actors:
        if actor not in current:
            continue
        items = combat_inventory.items_at(rows, pin.pc_id, placement, reviews)
        for item in items:
            if (
                not item["reviews"]
                or not item["available"]
                or item["stale"]
                or item["state"] != "carried"
            ):
                continue
            key = item["key"]
            decision = item["reviews"][-1]
            if decision["sheet_revision"] != pin.revision:
                continue
            if key in claimed:
                contested.add(key)
            claimed.add(key)
            if not item["light"]:
                continue
            identity = [
                *scope.params(),
                version,
                campaign,
                actor,
                pin.pc_id,
                str(pin.operation_id),
                decision["version"],
                item["basis"],
            ]
            source = lighting.sources(
                [item], scope=identity, distances={key: 0}, **rules
            )
            if not source:
                continue
            result.append(
                (
                    identity,
                    item,
                    dict(
                        actor=actor,
                        id=source[0]["source"],
                        name=item["name"],
                        session=decision["observation"]["session"],
                        **item["light"],
                    ),
                )
            )
    if any(item["key"] in contested for _, item, _ in result):
        raise Conflict("Resolve competing holders in Players.")
    return result


def _sample(saved, sample, emitters, rules):
    if sample.observer not in {
        e.id for e in saved.draft.entities if not e.waiting_to_enter
    }:
        raise Conflict("Choose an observer in this encounter.")
    if set(sample.distances) != {s["id"] for _, _, s in emitters}:
        raise Conflict("Supply a distance or cover for every light.")
    sources = []
    for identity, item, info in emitters:
        distance = sample.distances[info["id"]]
        if identity is None:
            if distance is not None and distance<=info["feet"]+info["additional_dim"]:
                band="bright" if distance<=info["feet"] else "dim"
                sources.append(dict(source=info["id"],kind=lighting.bands(**rules)[band],magical=True))
            continue
        if distance is not None:
            sources.extend(
                lighting.sources(
                    [item], scope=identity, distances={item["key"]: distance}, **rules
                )
            )
    from .timed_cast import _terms

    effects = saved.draft.effects
    grants = [
        dict(
            id=e.id,
            recipient=sample.observer,
            action=e.sense.action,
            program=e.sense.program,
            remaining_cycles=e.sense.remaining_cycles,
        )
        for e in (effects.active if effects else [])
        if e.sense and sample.observer in e.target_ids
    ]
    for e in effects.active if effects else []:
        if e.sense and sample.observer in e.target_ids:
            step = _terms({"action": e.sense.action, "program": e.sense.program})
            if step["change"]["feet"] != e.sense.feet:
                raise Conflict("Check the saved range for this grant.")
    result = attack_worker.ask(
        dict(
            illumination=dict(
                ambient=sample.ambient,
                magical_darkness=sample.magical_darkness,
                sources=sources,
                sight=dict(
                    recipient=sample.observer,
                    distance_feet=sample.distance,
                    grants=grants,
                ),
            )
        )
    )
    if not isinstance(result, dict) or not result.get("perceived"):
        raise Conflict("Sight could not be resolved. Review active grants.")
    return result


def observe(scope, version, principal, saved, request):
    if saved.revision != request.revision or saved.world_id != scope.world_id:
        raise Conflict("Refresh this encounter.")
    placement = saved.placement
    campaign = placement.campaign if placement else None
    session = placement.session if placement else None
    if request.campaign not in (None, campaign) or request.session not in (None, session):
        raise Conflict("Use this encounter's campaign and session.")
    actors = _pins(scope, version, saved)
    rules = _rules()
    emitters = []
    graph = epoch = None
    candidates = [
        row
        for row in actors
        if session
        and any(
            r["observation"].get("light") and r["observation"]["session"] <= limit
            for reviews, limit in [
                (row[2][0], session), (row[2][1], placement.prior.through if placement.prior else 0)
            ]
            for r in reviews
        )
    ]
    if candidates:
        candidates = actors
        epoch = (
            service.inspection.native.read_repository()
            .open_native_source_view(scope.native_world_id)
            .epoch
        )
        graph, rows, _ = service.admitted(scope, version, principal)
        if placement:
            combat_inventory.verify(placement, scope, version, graph, rows)
        current = _current(scope, candidates)
        emitters = _emitters(
            scope, version, candidates, campaign, rows, current, rules, placement
        )
    from . import funding
    for e in saved.draft.effects.active if saved.draft.effects else []:
        if getattr(e,"capability",None) and e.capability.kind=="light" and e.rounds_left:
            rule=funding.release()[1]["choices"].get(e.capability.choice)
            if not rule:
                raise Conflict("Check the source of the active light.")
            light=rule["effect"]["program"]["ports"]["subscriptions"]["light"]
            emitters.append((None,None,dict(actor=e.source_id,id=e.id,name=e.capability.detail,session=session,
                feet=light["bright"],additional_dim=light["dim"],band="bright",magical=True)))
    lights = [s for _, _, s in emitters]
    if len(lights) > 256:
        raise Conflict("Too many lights to check together.")
    basis = digest(
        [
            *scope.params(),
            version,
            *([placement.model_dump()] if placement else []),
            str(saved.encounter_id),
            campaign,
            session,
            graph,
            epoch,
            lights,
        ]
    )
    reply = dict(
        status="illumination",
        campaign=campaign,
        session=session,
        campaigns=[],
        lights=lights,
        basis=basis,
    )
    if request.sample:
        if request.sample.basis != basis:
            raise Conflict("Light sources changed. Refresh before checking sight.")
        reply["result"] = _sample(saved, request.sample, emitters, rules)
    if candidates:
        head = service.inspection.native.read_repository().get_head(
            scope.native_world_id
        )
        if (
            not head
            or head.head_revision_id != graph
            or service.inspection.native.read_repository()
            .open_native_source_view(scope.native_world_id)
            .epoch
            != epoch
            or _current(scope, candidates) != current
        ):
            raise Conflict("The World or sheet changed. Refresh lights.")
    if actors != _pins(scope, version, saved):
        raise Conflict("Inventory changed. Refresh lights.")
    return reply
