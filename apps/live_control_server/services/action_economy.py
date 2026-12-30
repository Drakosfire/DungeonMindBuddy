"""Project the installed action port over a saved standard encounter.

The browser never supplies a pool balance, feature list, price or window.
History may be checkpointed. Keep the last known boundary with its debit.
"""

from functools import cache
from hashlib import sha256
import json
import re
from uuid import UUID
from typing import Literal
from application_state.combat_encounters.placement import Closed
from pydantic import Field

from application_state.combat_encounters.types import Expenditure
from application_state.errors import ApplicationStateConflictError as Conflict
from scripts.combat_actor_snapshot import digest
from . import attack_worker
from .player_inventory import stock, capabilities

PIN = "d9917ff49b2eec8b4bbe53d53c0f4bd0effa2737499c1d4636db94da36b9a05b"


class Inspect(Closed):
    revision: int = Field(strict=True, gt=0)
    actor: str = Field(min_length=1, max_length=128)
    allowances: Literal[True]


class Decision(Closed):
    revision: int = Field(strict=True, gt=0)
    actor: str = Field(min_length=1, max_length=128)
    cast: UUID
    adjust: Literal["action", "bonus", "response"]
    spend: bool = Field(strict=True)
    reason: str = Field(min_length=1, max_length=160)
    commit: Literal[True]


@cache
def program():
    raw = (attack_worker.BUNDLE / "economy.json").read_bytes()
    if sha256(raw).hexdigest() != PIN:
        raise Conflict("The action rules changed. Reopen Combat.")
    return json.loads(raw)


def turns(saved, actor):
    draft = saved.draft
    effects = draft.effects
    history = effects and effects.history

    position = (
        effects.selected_position()
        if effects and effects.cursor < effects.processed
        else None
    )

    def anchor(who):
        if history:
            # A later start by the same actor belongs to a different budget.
            ticks = history.ticks if position is None else history.ticks[: position + 1]
            for tick in reversed(ticks):
                if tick.kind == "turn.start" and (not who or tick.actor == who):
                    return digest([str(saved.encounter_id), history.stream, tick.id])
        if effects:
            for a in reversed(effects.anchors):
                if not who or a.actor == who:
                    return digest([str(saved.encounter_id), a.stream, a.id])
        # A checkpoint drops ticks, never a current expenditure. Opening
        # an old encounter without any tick gets a stable initial window.
        if position is not None:
            # No prior start or checkpoint for this actor. Never borrow a
            # receipt from a later turn, even if it was recorded first.
            return digest([str(saved.encounter_id), actor, "initial"])
        for r in reversed(draft.expenditures):
            if r.actor == actor and r.own and r.turn:
                return r.own if who else r.turn
        return digest([str(saved.encounter_id), actor, "initial"])

    return dict(own=anchor(actor), turn=anchor(None), rest=str(saved.encounter_id))


def ranks_for(sheet):
    # Rank must be printed per class. Never add levels across classes.
    ranks = {}
    for token in re.split(r"[,/+]", sheet.get("classes") or ""):
        m = re.fullmatch(r"([^0-9]+?)\s+([1-9][0-9]?)", token.strip())
        if not m or m[1].lower() in ranks:
            return {}
        ranks[m[1].lower()] = int(m[2])
    total = sum(ranks.values())
    if total > 20 or sheet.get("level") not in (None, total):
        return {}
    return ranks


def features(sheet):
    ranks = ranks_for(sheet)
    # Intersect the live weapon release with the allowance tiers so a
    # continuation can never exceed the admitted equipment program.
    terms = capabilities.bundle()["programs"]["action_attack"]["ports"]["offer"]
    admitted = {f"{r['class']}:{r['level']}": r["count"] for r in terms["tiers"]}
    tiers = program()["ports"]["economy"]["operations"]["Attack"]["tiers"]
    return [
        t
        for t in tiers
        if admitted.get(t) == tiers[t]
        and ranks.get(t.split(":")[0].lower(), 0) >= int(t.split(":")[1])
    ]


def weapon_profile(sheet):
    # The installed equipment offer needs a single verified class and rank.
    ranks = ranks_for(sheet)
    offer = capabilities.bundle()["programs"]["action_attack"]["ports"]["offer"]
    valid = [
        t for t in offer["tiers"] if ranks.get(t["class"].lower(), 0) >= t["level"]
    ]
    if not valid:
        return {"class": "unclassified", "class_level": 1}
    name = max(valid, key=lambda t: t["count"])["class"]
    return {"class": name, "class_level": ranks[name.lower()]}


def legacy(saved, actor, rows, windows):
    draft = saved.draft
    # Older stock entries only prove a round. Keep that conservative hold
    # on each ambiguous occurrence until the GM corrects the selected one.
    # A newer payment (even a voided one) already has its own exact window.
    number = draft.round
    receipts = [r for r in draft.expenditures if r.actor == actor]
    events = {r.event for r in receipts}
    rows = [r for r in rows if r.get("operation") not in events]
    prior = stock.item_turn(rows, saved.encounter_id, number)
    keys = [
        "action" if k == "attack" else "bonus"
        for k in ("attack", "restore")
        if prior[k]["spent"]
    ]
    if any(
        p.actor == actor and p.spent_turn == digest([number, actor])
        for p in draft.pools
    ):
        keys.append("slot")
    return [
        Expenditure(
            actor=actor,
            event=f"legacy-{number}-{k}",
            pool=k,
            units=1,
            window=windows["turn" if k == "slot" else "own"],
            own=windows["own"],
            turn=windows["turn"],
        )
        for k in keys
        if not any(
            r.pool == k
            and r.window == windows["turn" if k == "slot" else "own"]
            and r.event.startswith("legacy-")
            for r in receipts
        )
    ]


def limited(binding):
    data = capabilities.bundle()
    b = data["bindings"][binding.definition]
    return (
        "weapon" in b
        and "Loading"
        in data["programs"][b["program"]]["ports"]["offer"]["weapons"][b["weapon"]][
            "traits"
        ]
    )


class Turn:
    def __init__(self, saved, actor, sheet, rows, event, resource=None, *, granted=(), trigger=None):
        self.saved = saved
        self.stats = sheet
        self.actor = actor
        self.event = str(event)
        self.windows = turns(saved, actor)
        self.prior = legacy(saved, actor, rows, self.windows)
        draft = saved.draft
        if any(r.event == self.event for r in draft.expenditures):
            raise Conflict("Already recorded. Reopen the current turn.")
        self.receipts = [
            r
            for r in draft.expenditures + self.prior
            if r.actor == actor and not r.voided
        ]
        self.features = [*features(sheet), *granted]
        self.trigger=trigger
        self.blocked = any(
            a.id == actor and (a.defeated or a.waiting_to_enter) for a in draft.entities
        )
        effects = draft.effects
        self.replay = bool(
            effects and effects.cursor < effects.processed and effects.replay_locked
        )
        if effects and any(
            actor in e.target_ids
            and (
                e.roll_grant
                and e.roll_grant.retry
                or e.stages
                and e.stages.phase in ("repeat", "final")
            )
            for e in effects.active
        ):
            self.features.append("incapacitated")
        self.result = attack_worker.ask(
            dict(
                economy=dict(
                    actor=actor,
                    owner=draft.active_turn_entity_id or "-",
                    event=self.event,
                    features=self.features,
                    windows=self.windows,
                    resource=resource,
                    **({'trigger':trigger} if trigger else {}),
                    receipts=[
                        r.model_dump(exclude={"voided", "ruling", "own", "turn"})
                        for r in self.receipts
                    ],
                )
            )
        )
        if self.result.get("status") != "quoted":
            raise Conflict("Unable to verify the turn. Refresh Combat.")
        self.choices = self.result["choices"]
        self.balances = self.result["balances"]

    def reason(self, operation):
        if self.replay:
            return "Unlock this turn to make changes."
        if self.blocked:
            return "Out of combat."
        if self.actor != self.saved.draft.active_turn_entity_id and not (operation=="respond" and self.trigger):
            return "Available on this character’s turn."
        if "incapacitated" in self.features:
            return "Incapacitated"
        if operation=="respond" and not self.choices.get(operation):
            return "Reaction unavailable until their next turn."
        if self.choices.get(operation):
            return None
        op = program()["ports"]["economy"]["operations"].get(operation)
        if operation == "ordinary":
            return "Action spent or unavailable this turn."
        if not op:
            return "No verified activation cost."
        for key in [*op.get("costs", {}), *op["pools"]]:
            if self.balances[key]["left"] == 0:
                return self.balances[key]["label"] + " spent this turn."
        return "Unavailable on this turn."

    def spell(self, spec):
        k = program()["casting"].get(spec["action"])
        if "slots" in spec:
            k = program()["costs"]["slot"].get(k)
        return k

    def commit(self, draft, operation):
        reason = self.reason(operation)
        if reason:
            raise Conflict(reason)
        draft.expenditures.extend(self.prior)
        for r in self.choices[operation][0]["receipts"]:
            draft.expenditures.append(
                Expenditure(**r, own=self.windows["own"], turn=self.windows["turn"])
            )

    def adjudicate(self, decision):
        key = decision.adjust
        if self.replay or not decision.reason.strip():
            raise Conflict("Use the current turn and enter a ruling.")
        if key != "response" and self.actor != self.saved.draft.active_turn_entity_id:
            raise Conflict("Only a reaction is available off turn.")
        balance = self.balances[key]
        if bool(balance["left"]) != decision.spend:
            raise Conflict("That allowance has changed. Refresh the sheet.")
        draft = self.saved.draft.model_copy(deep=True)
        draft.expenditures.extend(self.prior)
        if not decision.spend:
            for r in draft.expenditures:
                if (
                    r.actor == self.actor
                    and r.pool == key
                    and r.window == balance["window"]
                    and r.operation != "light_followup"
                ):
                    r.voided = True
        draft.expenditures.append(
            Expenditure(
                actor=self.actor,
                event=self.event,
                pool=key,
                units=int(decision.spend),
                window=balance["window"],
                own=self.windows["own"],
                turn=self.windows["turn"],
                operation=digest(decision.model_dump(mode="json")),
                ruling=decision.reason.strip(),
            )
        )
        return draft

    def equipment(self):
        result = dict(round=self.saved.draft.round)
        for kind in ("attack", "restore"):
            operation = program()["costs"][kind]
            label = self.balances[
                program()["ports"]["economy"]["operations"][operation]["pools"][0]
            ]["label"]
            result[kind] = dict(cost=label, spent=bool(self.reason(operation)))
        return result

    def summary(self):
        option = self.choices["Attack"]
        next_attack = option[0]["receipts"][0] if option else None
        locked = [
            r.resource
            for r in self.receipts
            if r.resource and next_attack and r.parent == next_attack["parent"]
        ]
        return dict(
            active=self.actor == self.saved.draft.active_turn_entity_id,
            replay=self.replay,
            rulings=[
                dict(
                    label=self.balances[r.pool]["label"],
                    text=r.ruling,
                    spent=bool(r.units),
                )
                for r in self.saved.draft.expenditures
                if r.actor == self.actor
                and r.ruling
                and r.window == self.balances[r.pool]["window"]
            ][-3:],
            magic=self.reason("Magic"),
            paid=self.reason("paid"),
            balances=[
                dict(
                    key=k,
                    label=self.balances[k]["label"],
                    left=self.balances[k]["left"],
                )
                for k in ("action", "bonus", "response")
            ],
            attacks=next_attack["capacity"] - next_attack["sequence"] + 1
            if next_attack
            else 0,
            locked=locked,
            hold=self.reason("Attack")
            if self.replay or self.blocked or "incapacitated" in self.features
            else None,
        )


def draft_activation(conn, saved, draft):
    """Legacy staged casts and companion cards settle inside the draft CAS."""
    from application_state.player_sheets import Scope

    old = saved.draft
    actions = [
        (p.actor, "paid")
        for p in draft.pools
        if p not in old.pools and p.operation == "cast"
    ]
    for entity in draft.entities:
        if entity.companion_card and not any(
            a.id == entity.id and a.companion_card == entity.companion_card
            for a in old.entities
        ):
            if not entity.companion:
                raise Conflict("Check the companion's controller.")
            actions.append((entity.companion.controller_id, "Magic"))
    if not actions:
        return
    if len(actions) != 1 or old.active_turn_entity_id != draft.active_turn_entity_id:
        raise Conflict("Save the current turn before casting.")
    from application_state.combat_encounters.effects import preserve_starts

    preserve_starts(old, draft)

    def selection(d):
        f = d.effects
        return (d.round, f.cursor if f else 0, f.processed if f else 0, f and f.retcon)

    if selection(old) != selection(draft):
        raise Conflict("Save the turn selection before casting.")
    actor, operation = actions[0]
    row = next((a for a in old.entities if a.id == actor), None)
    if not row or not row.player_sheet or (old.effects and old.effects.pending):
        raise Conflict("Check the caster and resolve outstanding checks first.")
    pin = row.player_sheet
    prior = []
    if saved.placement:
        scope = Scope(world_id=saved.world_id, native_world_id=pin.native_world_id)
        p = saved.placement
        prior = stock.db.history(
            scope, p.binding_version, pin.pc_id, p.campaign, conn=conn
        )
    Turn(saved, actor, {}, prior, f"draft-{saved.revision}").commit(draft, operation)
