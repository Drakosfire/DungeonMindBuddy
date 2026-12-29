"""Bind accepted, revision-pinned sheets to reviewed funding terms."""

from functools import cache
from hashlib import sha256
import json
from typing import Literal
from uuid import UUID
from pydantic import Field
from application_state.combat_encounters.placement import Closed
from application_state.combat_encounters.types import PoolReceipt, FundingEvent
from application_state.unit_of_work import checked_unit_of_work
from application_state.errors import ApplicationStateConflictError as Conflict
from scripts.combat_actor_snapshot import digest
from . import (
    action_economy,
    attack_worker,
    character_storage,
    live_pool,
    paid_slots,
    cast_commit,
)

PIN = "0cb950651d02368701f60e28633ba6cf2a51bb8c0c560464863441c852f6f117"


class Use(Closed):
    revision: int = Field(strict=True, gt=0)
    actor: str = Field(min_length=1, max_length=128)
    cast: UUID
    funding: str = Field(pattern=r"^[a-f0-9]{64}$")
    choice: str | None = Field(None, pattern=r"^[a-f0-9]{64}$")
    occurrence: str | None = Field(None, min_length=1, max_length=64)
    correct: str | None = Field(None, min_length=1, max_length=80)
    remaining: int | None = Field(None, strict=True, ge=0, le=999)
    face: int | None = Field(None, strict=True, ge=1, le=100)
    elapsed: int | None = Field(None, strict=True, ge=1)
    clear: Literal[True] | None = None
    commit: Literal[True]

    @property
    def direction(self):
        return None

    @property
    def targets(self):
        return [self.actor] if self.face is not None else []


def check(ok, msg="Reopen the sheet to check uses. Nothing was spent."):
    if not ok:
        raise Conflict(msg)


@cache
def release():
    raw = (attack_worker.BUNDLE / "funding.json").read_bytes()
    check(sha256(raw).hexdigest() == PIN)
    data = json.loads(raw)
    return data["predicates"], data["program"]["ports"]["funding"]


def sources(stats):
    ranks = action_economy.ranks_for(stats)
    if len(ranks) != 1 or stats.get("level") != sum(ranks.values()):
        return {}
    return {
        k: v
        for k, v in release()[0].items()
        if stats["level"] == v["level"]
        and ("job" not in v or v["job"].lower() in ranks)
        and (
            "origin" not in v
            or v["origin"].casefold() == (stats.get("species") or "").strip().casefold()
        )
    }


def project(grants, reading, stock, turn=None):
    spec = release()[1]
    query = dict(sources=sorted(grants), balances={k: v[1] for k, v in stock.items()})
    reply = attack_worker.ask(dict(funding=query))
    check("offers" in reply)
    routes = []
    for key, offer in reply["offers"].items():
        c = spec["choices"][key]
        routes.append(
            dict(
                {**c, **offer},
                key=key,
                hold=turn.reason(c["operation"]) if turn else None,
            )
        )
    return dict(
        token=digest([PIN, reading, stock, query]),
        routes=routes,
        accounts={k: dict(**spec["accounts"][k], left=v[1]) for k, v in stock.items()},
    )


def bind(conn, scope, sheet, owner):
    grants = sources(vars(sheet.sheet))
    if not grants or not owner:
        return None
    pin = character_storage.Pin(
        **scope.model_dump(), pc_id=sheet.pc_id, revision=sheet.revision, owner_id=owner
    )
    pair = character_storage._history(conn, pin)
    if not pair or pair[1].interpretation.review != "accepted":
        return None
    reading = pair[1].interpretation.version
    keys = sorted({k for v in grants.values() for k in v["accounts"]})
    stock = {
        k: live_pool.latest_balance(conn, *scope.params(), sheet.pc_id, k) for k in keys
    }
    return grants, reading, stock


def view(scope, sheet, principal, turn=None):
    if not principal or not sources(vars(sheet.sheet)):
        return None
    with checked_unit_of_work() as conn:
        state = bind(conn, scope, sheet, principal.subject)
    return project(*state, turn=turn) if state else None


def settle(saved, row, x, turn, state):
    grants, reading, stock = state
    view = project(*state, turn=turn)
    check(x.funding == view["token"])
    check(
        not turn.replay and not (saved.draft.effects and saved.draft.effects.pending),
        "Resolve pending checks or unlock the turn first.",
    )
    check(
        sum(bool(k) for k in (x.choice, x.occurrence, x.correct)) == 1
        and bool(x.correct) == (x.remaining is not None)
    )
    check(not any(e.cast == x.cast for e in saved.draft.funding_history))
    query = dict(
        sources=sorted(grants),
        balances={k: v[1] for k, v in stock.items()},
        choice=x.choice,
        occurrence=x.occurrence,
        face=x.face,
        hp=row.hp,
        maximum=row.max_hp,
        elapsed=x.elapsed,
        clear=x.clear,
    )
    result = attack_worker.ask(dict(funding=query))
    check(
        "changes" in result,
        "Check the balance, die and requirements before using this ability.",
    )
    changes = result["changes"]
    events = []
    route = None
    effect = None
    if x.correct:
        check(
            x.correct in stock
            and x.remaining <= view["accounts"][x.correct]["capacity"]
        )
        changes = {x.correct: x.remaining}
        label = "Correct " + view["accounts"][x.correct]["label"]
    elif x.occurrence:
        label = x.occurrence.replace("_", " ").capitalize()
    else:
        route = next((c for c in view["routes"] if c["key"] == x.choice), None)
        check(route and route["ready"] and not route["hold"])
        label = route["label"]
        term = route["effect"]
        if term["kind"] == "heal":
            events = [
                dict(
                    target=row.id,
                    hit=False,
                    restored=result["gain"],
                    hp=row.hp + result["gain"],
                )
            ]
        elif term["kind"] == "communication":
            if route["turns"]:
                check(
                    not any(
                        e.source_id == row.id and e.concentration
                        for e in (
                            saved.draft.effects.active if saved.draft.effects else []
                        )
                    ),
                    "End conflicting concentration before confirming the ritual.",
                )
            link = term["route"]
            effect = dict(
                name=label,
                targets=[row.id],
                rounds_left=term["rounds"],
                notes=f"Speak with and understand audible {link['category']}s. Influence applies. Ask about {', '.join(link['topics']).replace('_', ' ')} and observations in the last {link['recall_hours']} hours.",
            )
        elif term["kind"] == "manual":
            effect = dict(
                name=label,
                targets=[row.id],
                notes="Activation paid. Resolve consequences and end this effect manually.",
            )
        else:
            raise Conflict("Unsupported consequence.")
    draft = cast_commit.change(
        saved,
        x,
        dict(
            events=events,
            ended=[],
            cast=str(x.cast),
            artifact=PIN,
            receipt=digest([query, result, changes]),
            standard=effect,
        ),
    )
    draft.last_cast.ability = label
    if route:
        turn.commit(draft, route["operation"])
    receipts = []
    for key, n in changes.items():
        seq, left = stock[key]
        receipt = PoolReceipt(
            native=row.player_sheet.native_world_id,
            pc=row.player_sheet.pc_id,
            pool=key,
            actor=row.id,
            reading=reading,
            sequence=seq + 1,
            starting=left if left is not None else 0,
            remaining=n,
            operation="cast" if route else "rest" if x.occurrence else "set",
        )
        paid_slots.replace(draft, receipt)
        receipts.append(receipt)
    draft.funding_history.append(
        FundingEvent(
            cast=x.cast,
            actor=row.id,
            label=label,
            choice=x.choice,
            occurrence=x.occurrence,
            sources=route["sources"] if route else sorted(grants),
            round=draft.round,
            cursor=draft.effects.cursor if draft.effects else 0,
            placement=saved.placement,
            receipts=receipts,
            unknown=[k for k in changes if stock[k][1] is None],
            elapsed=x.elapsed,
            face=x.face,
        )
    )
    return draft


def undo(conn, saved, cast, draft):
    prior = saved.draft.funding_history
    if not prior or prior[-1].cast != cast or prior[-1].undone:
        return
    event = draft.funding_history[-1]
    for r in event.receipts:
        refund = paid_slots.refund(conn, saved, r)
        refund.unrecorded = r.pool in event.unknown
        paid_slots.replace(draft, refund)
    event.undone = True


def use(scope, version, saved, x, authorize, principal):
    from . import immediate
    from .combat_cast import _standard

    check(saved.placement and saved.placement.binding_version == version and principal)
    row = immediate.member(saved.draft, x.actor)
    sheet = immediate.pinned(scope, row)
    with checked_unit_of_work() as conn:
        immediate.confirm_pins(conn, scope, saved, x)
        check(_standard(conn, scope.world_id, saved.encounter_id) == saved)
        state = bind(conn, scope, sheet, principal.subject)
        check(state, "Accept this sheet revision in Players first.")
        from .player_inventory import stock

        rows = stock.db.history(
            scope, version, sheet.pc_id, saved.placement.campaign, conn=conn
        )
        turn = action_economy.Turn(saved, x.actor, vars(sheet.sheet), rows, x.cast)
        draft = settle(saved, row, x, turn, state)
        return cast_commit.save(conn, saved, draft, authorize)
