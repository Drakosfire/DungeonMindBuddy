"""One read-only inventory at the encounter position for both sheets and Sight."""

from uuid import UUID

from fastapi import HTTPException
from pydantic import Field

from application_state.combat_encounters.placement import Closed, RunEncounterScope
from . import combat_placement
from .player_inventory import active_items, bond_history, service
from .player_inventory.display import sheet_facts
from .player_inventory.projection import (
    LINKS,
    active,
    anchor,
    campaign_of,
    facts,
    project,
    project_facts,
    sheet_rows,
)


from .player_inventory.stock import current, item_turn, subtract
from .player_inventory.projection import digest

def token(saved,pc,now,prior,graph,training=None):
    if training:
        return digest([token(saved,pc,now,prior,graph),training])
    return digest([str(saved.encounter_id),saved.revision,pc,current(now),current(prior),graph])

class Request(Closed):
    run: RunEncounterScope | None = None
    expected_revision: int = Field(strict=True, ge=1)
    pc_id: str = Field(min_length=1, max_length=256)
    revision: int = Field(strict=True, ge=1)
    operation_id: UUID
    item_check: active_items.Observation | None = None


def verify(p, scope, version, graph, rows):
    combat_placement.resolve(
        p,
        dict(
            native_world_id=scope.native_world_id,
            binding_version=version,
            graph_revision=graph,
            **combat_placement.catalog(rows),
        ),
        reread=True,
    )


def reviews(scope, version, pc, p):
    def history(c):
        return service.db.history(scope, version, pc, c)

    return history(p.campaign), history(p.prior.campaign) if p.prior else []


def changes(rows, p):
    """A later claim can challenge custody even if its item was typed only in C1."""
    affected, uncertain = set(), set()
    for row in rows:
        if not active(row) or campaign_of(row) != p.campaign:
            continue
        when = anchor(row.metadata)
        if when and (when > p.session or (when == p.session and p.relation == "start")):
            continue
        if row.predicate in LINKS and row.value.kind == "entity_ref":
            node = (
                row.subject_entity_id
                if LINKS[row.predicate] == "located in"
                else row.value.entity_id
            )
        elif (
            row.predicate == "dnd5e:classification"
            and row.value.kind == "term_ref"
            and row.value.term != "dnd5e:item"
        ):
            node = row.subject_entity_id
        else:
            continue
        key = "graph:" + node
        affected.add(key)
        if not when or (when == p.session and p.relation != "end"):
            uncertain.add(key)
    return affected, uncertain


def items_at(rows, pc, p, decisions, sheet=None, *, encounter=None):
    return _placed(rows, pc, p, decisions, sheet, encounter)[0]


def _placed(rows, pc, p, decisions, sheet, encounter):
    now, earlier = decisions
    cutoff = p.session - int(p.relation == "start")
    affected, uncertain = changes(rows, p)
    if p.relation not in ("start", "end"):
        uncertain.update(
            r["key"] for r in now
            if not r.get("stock_event") and "bond_event" not in r and r["observation"]["session"] == p.session
            and (not encounter or r.get("counted_in") != str(encounter))
        )
    holders = set()
    evidence = facts(rows, pc, p.campaign, cutoff, verified_holders=holders)
    valid = evidence[0]
    result = {
        item["key"]: item for item in project_facts(evidence, pc, p.campaign, cutoff, sheet, now)
    }
    if p.prior:
        prior = p.prior
        if valid:
            for item in project(
                rows, pc, prior.campaign, prior.through, sheet, earlier
            ):
                key = item["key"]
                if (
                    key in result
                    or item["stale"]
                    or not item["available"]
                    or item["state"] not in ("possessed", "carried")
                ):
                    continue
                if (
                    item["source"] == "sheet"
                    and sheet is not None
                    and not key.startswith(f"sheet:{sheet.revision}:")
                ):
                    continue
                # A linked report must still identify the same reviewed character.
                if any(
                    e.get("reviewed_player") == pc and e["subject"] not in holders
                    for e in item["history"]
                ):
                    continue
                if key in affected:
                    uncertain.add(key)
                result[key] = dict(item, continued_from=prior.campaign)
    # Printed lines have no acquisition date. They stay reference-only.
    for line in sheet_rows(sheet):
        result.setdefault(
            line["key"],
            dict(
                key=line["key"],
                name=line["name"],
                source="sheet",
                history=[],
                reviews=[],
                available=False,
                stale=False,
                state="unknown",
                place="",
                quantity=None,
                light=None,
            ),
        )
    # At session start, exclude current-session acquisition facts but
    # retain stock already spent at the table, including this encounter.
    if cutoff < p.session:
        subtract(result.values(), [r for r in now if r.get("stock_event") and r["observation"]["session"]==p.session], p.session)
    subtract(result.values(),now,p.session,continued=True)
    for key in uncertain & result.keys():
        result[key].update(
            state="unknown",
            place="",
            quantity=None,
            light=None,
            stale=True,
            uncertain=True,
        )
    return sorted(
        result.values(), key=lambda item: (item["name"].casefold(), item["key"])
    ), valid


def read(scope, version, principal, saved, body, *, inspect_equipment=None):
    p = saved.placement
    if (
        saved.world_id != scope.world_id
        or not p
        or saved.revision != body.expected_revision
    ):
        raise HTTPException(409, "Reopen the saved encounter and check its time.")

    def matches(pin):
        return pin and (
            pin.native_world_id,
            pin.pc_id,
            pin.revision,
            pin.operation_id,
        ) == (scope.native_world_id, body.pc_id, body.revision, body.operation_id)

    if not any(
        matches(getattr(actor, "player_sheet", None)) for actor in saved.draft.entities
    ):
        raise HTTPException(409, "Reopen this participant’s saved sheet.")
    history = service.sheets.history(scope, body.pc_id)
    sheet = next(
        (
            s
            for s in history
            if (s.pc_id, s.revision, s.operation_id)
            == (body.pc_id, body.revision, body.operation_id)
        ),
        None,
    )
    if not sheet:
        raise HTTPException(409, "This saved sheet is unavailable.")
    graph, rows, _ = sheet_facts(scope, version, principal, p)
    verify(p, scope, version, graph, rows)
    decisions = reviews(scope, version, body.pc_id, p)
    items, valid = _placed(rows, body.pc_id, p, decisions, sheet, saved.encounter_id)
    from .player_inventory.recognition import recognize, offer_missing_ammo
    now, earlier = decisions
    if p.relation == "start":
        valid, _, _ = facts(rows, body.pc_id, p.campaign, p.session)
    prior = [r for r in earlier if p.prior and r["observation"]["session"] <= p.prior.through]
    recognize(items, sheet, now, scope=scope, valid=valid, prior=prior, through=p.session)
    from . import equipment_selection as mastery
    training = mastery.read(scope, principal, sheet, items) if valid else None
    for item in items:
        if item["reviews"] and item["reviews"][-1].get("sheet_revision", sheet.revision) != sheet.revision:
            item.update(available=False, hold="Review this item against the current sheet in Players.")
    from .player_inventory import references
    references.project(items, scope, version, sheet)
    if valid and p.relation != "start":
        offer_missing_ammo(items, (*now, *prior))
    if decisions != reviews(scope, version, body.pc_id, p):
        raise HTTPException(409, "Inventory changed. Refresh this sheet.")
    stock_pin = token(saved, body.pc_id, *decisions, graph, training)
    if inspect_equipment:
        if sheet != history[0] or not valid:
            raise HTTPException(409, "Reopen the current sheet and review inventory.")
        return inspect_equipment(sheet, items, decisions, ["encounter", stock_pin, p.relation])
    comparison = active_items.compare(
        scope, version, principal, sheet, items, campaign=p.campaign,
        session=p.session, position=["encounter", stock_pin, p.relation],
        observation=body.item_check,
    )
    if body.item_check is not None:
        return comparison
    from .action_economy import Turn
    actor=next(a for a in saved.draft.entities if matches(getattr(a,"player_sheet",None)))
    turn=Turn(saved,actor.id,vars(sheet.sheet),now,"inspect") if getattr(actor,"id",None) and getattr(saved.draft,"active_turn_entity_id",None) else None
    if turn and training:
        for item in items:
            if mastery.follow(turn,item):
                item["recognition"]["followup"] = True
    return dict(
        training=training,
        campaign=p.campaign,
        campaigns=[p.campaign],
        graph_revision=graph,
        expected=0,
        items=items,
        item_turn=turn.equipment() if turn else item_turn(now, saved.encounter_id, saved.draft.round),
        economy=turn.summary() if turn else None,
        stock_pin=stock_pin,
        **comparison,
        **bond_history.recorded(scope, version, sheet, items, now, p.campaign, p.session, p.relation),
        definitions=service.options(),
        can_review=False,
        session=p.session,
        encounter_id=str(saved.encounter_id),
        revision=saved.revision,
    )
