"""One complete equipment observation per placed actor. Never patch sheet or AC."""

from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator
from application_state import player_inventory as db
from application_state.combat_encounters.placement import Closed
from application_state.errors import ApplicationStateConflictError as Conflict
from application_state.unit_of_work import checked_unit_of_work
from scripts.combat_actor_snapshot import digest

from . import combat_inventory as inventory, mechanical_change as ledger
from .player_inventory import active_items, bond_history, capabilities

SOURCE = "equipment.observation"
STALE = "Equipment changed. Recheck or clear the bonuses in Inventory."


class Change(Closed):
    revision: int = Field(strict=True, gt=0)
    actor: str = Field(min_length=1, max_length=128)
    operation: UUID
    equipment: Literal["apply", "clear", "undo"]
    observation: active_items.Observation | None = None

    @model_validator(mode="after")
    def valid(self):
        if (self.equipment == "apply") != (self.observation is not None):
            raise ValueError("Provide the observed items only when applying bonuses.")
        if self.observation and not self.observation.benefits:
            raise ValueError("Check item bonuses first.")
        return self


def latest(saved, actor):
    return next(
        (
            e
            for e in reversed(saved.draft.mechanical_changes)
            if e.source == SOURCE and e.subject == actor and not e.undone
        ),
        None,
    )


def _actor(saved, actor):
    rows = saved.draft.entities
    row = next((r for r in rows if r.id == actor), None)
    if not row or not row.player_sheet or not saved.placement:
        raise Conflict("Choose a saved character in a placed encounter.")
    if (
        sum(
            1
            for r in rows
            if r.player_sheet and r.player_sheet.pc_id == row.player_sheet.pc_id
        )
        != 1
    ):
        raise Conflict("Use one combatant per character for equipment bonuses.")
    return row


def _verify(conn, scope, version, principal, saved, actor, obs, *, replay=False):
    row = _actor(saved, actor)
    pin = row.player_sheet
    body = inventory.Request(
        expected_revision=saved.revision,
        pc_id=pin.pc_id,
        revision=pin.revision,
        operation_id=pin.operation_id,
        item_check=obs,
    )

    def compare(sheet, items, decisions, position):
        p = saved.placement

        def check(request):
            return active_items.compare(
                scope,
                version,
                principal,
                sheet,
                items,
                campaign=p.campaign,
                session=p.session,
                position=position,
                observation=request,
            )

        # Only a server receipt may advance to the current stock view. Verify
        # stable custody and the worker answer below even on an unrelated spend.
        if replay:
            view = check(None).get("active_view")
            if not view:
                raise Conflict(STALE)
            request = obs.model_copy(update={"view": view})
        else:
            request = obs
        result = check(request)
        report = result.get("benefits", {})
        properties = report.get("properties", {})
        if (
            result.get("decision") != "already_active"
            or not properties
            or any(
                prop not in ("armor_class", "saving_throw", "ability_check")
                or value["decision"] != "resolved"
                for prop, value in properties.items()
            )
            or not any(v.get("sources") for v in properties.values())
        ):
            raise Conflict("Confirm use and which bonuses are already on the sheet.")
        armor = properties.get("armor_class")
        if armor and row.ac != armor["base"]:
            raise Conflict(
                "Tracker AC differs from sheet AC. Review it before using bonuses."
            )
        copies = bond_history.copies(items)
        if not set(obs.active) <= copies.keys():
            raise Conflict(STALE)
        db.lock_players(conn, scope)
        current_revision = conn.execute(
            "SELECT max(revision) FROM public.player_sheet_revision "
            "WHERE world_id=%s AND native_world_id=%s AND pc_id=%s",
            (*scope.params(), pin.pc_id),
        ).fetchone()[0]
        if current_revision != pin.revision:
            raise Conflict(STALE)
        campaigns = [p.campaign] + ([p.prior.campaign] if p.prior else [])
        for idx, campaign in enumerate(campaigns):
            if decisions[idx] != db.history(
                scope, version, pin.pc_id, campaign, conn=conn
            ):
                raise Conflict(STALE)
        for item in items:
            if (item.get("reference") or {}).get("instance") in obs.active:
                db.require_uncontested(conn, scope, version, pin.pc_id, item["key"], p)
        proof = digest(
            [
                SOURCE,
                str(saved.encounter_id),
                saved.world_id,
                saved.ruleset_digest,
                actor,
                p.model_dump(mode="json"),
                pin.model_dump(mode="json"),
                bond_history.identity(scope, version, sheet),
                capabilities.PIN,
                {key: copies[key] for key in obs.active},
                [
                    [r["version"] for r in rows if "bond_event" in r]
                    for rows in decisions
                ],
                obs.model_dump(mode="json"),
                report,
            ]
        )
        return proof, properties

    return inventory.read(
        scope, version, principal, saved, body, inspect_equipment=compare
    )


def current(conn, scope, version, principal, saved, actor):
    """Re-derive from the visible evidence for this action. No stored totals."""
    event = latest(saved, actor)
    if not event or not event.result.get("observation"):
        return {}
    effects = saved.draft.effects
    if effects and effects.cursor < effects.processed:
        raise Conflict("Return to the current turn or clear the equipment observation.")
    obs = active_items.Observation.model_validate_json(event.result["observation"])
    proof, properties = _verify(
        conn, scope, version, principal, saved, actor, obs, replay=True
    )
    if proof != event.proof:
        raise Conflict(STALE)
    return properties


def handle(scope, version, principal, encounter_id, x, authorize):
    from .combat_cast import _standard

    authorize()
    with checked_unit_of_work() as conn:
        saved = _standard(conn, scope.world_id, encounter_id)
        key = str(x.operation)
        last = (
            saved.draft.mechanical_changes[-1]
            if saved.draft.mechanical_changes
            else None
        )
        same = last and (last.source, last.actor, last.occurrence) == (
            SOURCE,
            x.actor,
            key,
        )
        if x.equipment == "undo":
            if not same:
                raise Conflict("Only the latest equipment change can be undone.")
            if last.undone:
                ledger.check(saved.revision == x.revision + 1 == last.revision + 2)
                result = saved
            else:
                ledger.check(saved.revision == x.revision)
                result = ledger.undo(conn, saved, key, authorize)
        else:
            ledger.check(
                saved.revision == x.revision
                or (same and saved.revision == x.revision + 1 == last.revision + 1)
            )

            def decide(record, _prior):
                obs = x.observation
                if obs:
                    state = record.draft.effects
                    if state and state.cursor < state.processed:
                        raise Conflict("Confirm equipment on the current turn.")
                    proof, _ = _verify(
                        conn, scope, version, principal, record, x.actor, obs
                    )
                else:
                    old = latest(record, x.actor)
                    if not old or not old.result.get("observation"):
                        raise Conflict("There are no equipment bonuses to clear.")
                    proof = digest(["clear", old.proof])
                return dict(
                    proof=proof,
                    fields={},
                    result={"observation": obs.model_dump_json() if obs else ""},
                )

            result = ledger.settle(
                conn,
                saved.model_copy(update={"revision": x.revision}),
                actor=x.actor,
                subject=x.actor,
                source=SOURCE,
                occurrence=key,
                operation=x.equipment,
                facts=x.model_dump(mode="json"),
                pin=version,
                resolve=decide,
                authorize=authorize,
            )
        authorize()
        return dict(
            status="saved", record=result.model_dump(mode="json", by_alias=True)
        )


def roll_modifier(equipment, actor, family, printed):
    """Only adjust a known modifier. Final totals and automatic outcomes stay final."""
    if equipment is None or printed is None:
        return printed
    term = equipment(actor, family)
    if term is None:
        return printed
    return printed + term["value"] - term["base"]


class Contributions:
    """Recheck a relevant actor once within a decision, then under the write lock.

    Some actions ask for dice before opening their final transaction. Do
    not let a target's equipment change between quotation and payment.
    """

    def __init__(self, scope, version, principal, saved, conn=None):
        self.saved = saved
        self.context = (scope, version, principal, saved)
        self.conn = conn
        self.checked = {}

    def __call__(self, actor, prop):
        if actor not in self.checked:
            event = latest(self.saved, actor)
            if not event or not event.result.get("observation"):
                return None
            if not self.context[2]:
                raise Conflict(STALE)
            if self.conn is None:
                with checked_unit_of_work() as conn:
                    result = current(conn, *self.context, actor)
            else:
                result = current(self.conn, *self.context, actor)
            self.checked[actor] = result
        return self.checked[actor].get(prop)

    def before_save(self, conn):
        for actor, values in self.checked.items():
            if values != current(conn, *self.context, actor):
                raise Conflict(STALE)


def display(saved, equipment):
    """Isolate invalidated observations on the tracker. Actions still fail closed."""
    from fastapi import HTTPException
    from .roll_cast import project_armor

    status = {}
    held = set()
    for row in saved.draft.entities:
        event = latest(saved, row.id)
        if not event or not event.result.get("observation"):
            continue
        try:
            equipment(row.id, "armor_class")
        except (HTTPException, Conflict) as error:
            if isinstance(error, HTTPException) and error.status_code not in (409, 422):
                raise
            held.add(row.id)
            status[row.id] = {"stale": True}
            continue
        status[row.id] = {
            prop: value["value"] - value["base"]
            for prop, value in equipment.checked[row.id].items()
        }

    def available(actor, prop):
        return None if actor in held else equipment(actor, prop)

    reply = project_armor(saved, equipment=available)
    for actor in held:
        reply["projections"].pop(actor, None)
    if status:
        reply["equipment"] = status
    return reply
