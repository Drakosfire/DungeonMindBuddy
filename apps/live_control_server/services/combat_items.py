"""Resolve only fresh, host-projected item grants, never a submitted program."""

from typing import Literal
from uuid import UUID
from pydantic import Field, StrictInt
from application_state.errors import ApplicationStateConflictError as Conflict
from application_state.combat_encounters.placement import Closed
from application_state.unit_of_work import checked_unit_of_work
from scripts.combat_actor_snapshot import digest
from . import combat_inventory as inventory, attack_worker, cast_commit
from .player_inventory import stock, capabilities as grants
from . import action_economy as economy, immediate, interventions


class Answer(Closed):
    request: str = Field(pattern="^[a-f0-9]{64}$")
    value: list[StrictInt] = Field(min_length=1, max_length=24)


class Use(Closed):
    triggered: str | None = Field(None,min_length=1,max_length=128,exclude_if=lambda v:v is None)
    opportunity: Literal["movement","action","bonus_action","reaction"] | None = Field(None,exclude_if=lambda v:v is None)
    visible: bool | None = Field(None,strict=True,exclude_if=lambda v:v is None)
    direction: immediate.Selection | None = Field(default=None,exclude_if=lambda v:v is None)
    revision: int = Field(strict=True, gt=0)
    cast: UUID
    item: str = Field(min_length=1, max_length=512)
    actor: str = Field(min_length=1, max_length=128)
    target: str = Field(min_length=1, max_length=128)
    stock_pin: str = Field(pattern="^[a-f0-9]{64}$")
    opening: int | None = Field(
        None, strict=True, gt=0, le=2147483647, exclude_if=lambda v: v is None
    )
    record_ammo: Literal[True] | None = Field(None, exclude_if=lambda v: v is None)
    ammunition: str | None = Field(None, max_length=512)
    mode: Literal["melee", "thrown", "ranged", "drink", "administer"]
    feet: int | None = Field(None, strict=True, ge=0, le=100000, exclude_if=lambda v: v is None)
    hands: int | None = Field(None, strict=True, ge=0, le=2, exclude_if=lambda v: v is None)
    defense: Literal["normal", "resistance", "immunity", "vulnerability"] = "normal"
    roll: Literal["normal", "advantage", "disadvantage"] = "normal"
    wake: str | None = Field(None, max_length=128)
    commit: Literal[True]
    contribution: list[StrictInt]|None=Field(None,max_length=24,exclude_if=lambda v:v is None)
    answers: list[Answer] = Field(max_length=3)

    @property
    def targets(self):
        return [self.target]


def check(ok, message="Review the saved inventory, turn and target."):
    if not ok:
        raise Conflict(message)


def actor(row, allow_zero=False):
    check(
        not row.defeated
        and not row.waiting_to_enter
        and type(row.hp) is type(row.max_hp) is int
        and 0 <= row.hp <= row.max_hp
        and row.max_hp > 0
        and (row.hp or allow_zero),
        "Check current and maximum HP.",
    )
    check(
        not row.conditions
        or (not row.hp and set(row.conditions) <= {"Prone", "Unconscious"}),
        f"{row.name} has {', '.join(row.conditions)}. "
        "Resolve this use at the table while the condition applies.",
    )
    return dict(
        actor=dict(
            scope="character" if row.team == "pc" or row.player_sheet else "monster",
            prone="Prone" in row.conditions,
        ),
        state=dict(
            target=row.id,
            hp=row.hp,
            maximum=row.max_hp,
            temporary=row.temp_hp,
            defenses=[],
            adjustments=[],
        ),
    )


def check_effects(state, actors, source, dest, mode):
    if not state:
        return
    if state.pending:
        prompt = state.pending[0]
        name = actors[prompt.actor_id].name
        raise Conflict(f"Open Effects and resolve {name}’s {prompt.instruction} first.")
    for effect in state.active:
        if effect.standard and not (effect.concentration and effect.source_id==dest.id):
            continue
        if effect.capability and not (effect.concentration and effect.source_id==dest.id):
            continue
        if effect.next_attack and effect.next_attack.role=="defender" and mode in ("melee","ranged","thrown","spell"):
            continue
        if effect.activation:
            continue
        if effect.roll_grant and effect.roll_grant.armor and not effect.concentration:
            continue
        if effect.sense:
            continue
        linked = {effect.source_id, *effect.target_ids}
        if source.id not in linked and dest.id not in linked:
            continue
        # The brain toggle records maintenance only. An outgoing weapon
        # strike cannot damage its owner. Never ignore a recipient, duration,
        # owned effect, extra mechanic or a target's concentration check.
        if (
            mode in {"melee", "ranged", "thrown"}
            and source.id != dest.id
            and effect.source_id == source.id
            and effect.model_dump(exclude_defaults=True, exclude={"id", "source_id"})
            == dict(
                name="Concentration", concentration=True, target_ids=[], summon_ids=[], owner_id=None,
                instructions=[], notes="", rounds_left=None,
            )
            and not any(child.owner_id == effect.id for child in state.active)
        ):
            continue
        who = source if source.id in linked else dest
        raise Conflict(
            f"{who.name} · {effect.name}. This item can’t account for that effect. "
            "Resolve this use at the table or review it in Effects."
        )


def attack_event(strike, dest):
    event = dict(target=dest.id, hit=False)
    impact = strike.get("impact")
    if impact:
        if "allocation" in impact:
            event.update(
                hit=True, allocation=impact["allocation"], life=impact["life"]
            )
        else:
            check(impact["amount"] == 0)
            event.update(
                hit=True,
                allocation=dict(taken=0),
                life=dict(
                    hp=dest.hp,
                    temporary=dest.temp_hp,
                    dead=False,
                    incapacitated=False,
                    prone=False,
                ),
            )
    return event


def resolve(saved, sheet, x, items, rows, *, offer=None, rider=None, adjustment=None, equipment=None):
    from . import standard_actions as actions
    check(bool(offer)==bool(x.direction))
    reaction = bool(x.triggered or x.opportunity)
    check(sum(map(bool,(x.triggered,x.opportunity,offer))) <= 1)
    draft = saved.draft
    actors = {row.id: row for row in draft.entities}
    source = actors.get(x.actor)
    dest = actors.get(x.target)
    check(
        source and dest and (offer is not None or reaction or source.id == draft.active_turn_entity_id),
        "Use an item on its owner's turn.",
    )
    check(
        x.wake == (dest.id if dest.hp == 0 else None),
        "Confirm unconsciousness is from zero HP only.",
    )
    check_effects(draft.effects, actors, source, dest, x.mode)
    stock_items = {i["key"]: i for i in items}

    def get(k, *, weapon=None):
        i = stock_items.get(k)
        if i and (found := i.get("recognition")):
            check(
                i["source"] == "sheet"
                and not i["reviews"]
                and not i["stale"]
                and not i.get("uncertain")
                and i["quantity"] != 0
            )
            if weapon:
                check(
                    weapon in found.get("for_weapons", ()),
                    "Select compatible ammunition.",
                )
                b = grants.Binding(definition="ammo/" + weapon, ready=True)
            else:
                check(found.get("binding"))
                b = grants.Binding.model_validate(found["binding"])
            if i["quantity"] is None:
                # Taking a non-consuming action attests to the selected occurrence.
                # Paying from a stack requires a count before the first debit.
                pays = bool(weapon) or x.mode == "thrown"
                check(not pays or x.opening, "Enter the remaining count.")
                i = dict(i, quantity=x.opening if pays else 1)
            return i, b, grants.options()[b.definition]
        b = i and grants.prepared(i, sheet.revision)
        check(b, "Item unavailable. Check ready status, count and time in Players.")
        return i, b, grants.options()[b.definition]

    item, b, rule = get(x.item)
    attack = rule["kind"] == "attack"
    check(not (offer or reaction) or attack)
    from . import equipment_selection as mastery
    consumed=[]
    if x.triggered:
        held=actions.readied(draft,x.actor,x.triggered,"weapon")
        actions.rules.project("weapon",{},held=held)
        consumed.append(x.triggered)
    if x.opportunity:
        check(x.mode=="melee","Choose a melee weapon for an opportunity attack.")
        actions.opportunity(draft,source,dest,"melee_weapon",x.opportunity)
    check(attack or rule["kind"] == "restore")
    if x.record_ammo:
        check(
            x.opening and not x.ammunition and rule.get("ammo")
            and item.get("recognition", {}).get("can_count_ammo"),
            "Check existing ammunition before counting a new stack.",
        )
    if x.opening is not None and not x.record_ammo:
        original=stock_items.get(x.ammunition if rule.get("ammo") else x.item)
        check(original and original["quantity"] is None,"Stock changed. Reopen inventory.")
    if not offer and not reaction and not any(r.actor==x.actor for r in draft.expenditures) and not (draft.effects and draft.effects.retcon):
        legacy=stock.ITEM_COSTS[rule["kind"]]
        check(stock.available(rows,saved.encounter_id,draft.round,legacy),
          f"{source.name} spent their {legacy} in round {draft.round}. Check the action bar.")
    stats=sheet.sheet
    check(not adjustment or (attack and not offer))
    granted = [interventions.profiles()[adjustment]["feature"]] if adjustment else []
    account=economy.Turn(saved,x.actor,vars(stats),rows,x.cast,x.item if attack and not offer and not reaction and economy.limited(b) else None,granted=granted,trigger=str(x.cast) if offer or reaction else None)
    operation="respond" if offer or reaction else economy.program()["costs"][rule["kind"]]
    follow = mastery.follow(account,item) if attack and not offer and not reaction and account.reason(operation) else None
    if not follow and (reason:=account.reason(operation)):
        if attack and account.choices["Attack"]==[] and economy.limited(b) and any(r.resource==x.item and r.window==account.windows["own"] and r.sequence<r.capacity for r in account.receipts):
            raise Conflict("Loading prevents another shot. Choose a different weapon.")
        raise Conflict(reason)
    if follow:
        marker, receipt = follow
        # Several strikes can witness the same Light opportunity. Settle all
        # of this turn's alternatives together. Undo restores all of them.
        consumed.extend(mastery.openings(account))
        spend=receipt.model_dump()
    else:
        spend=account.choices[operation][0]["receipts"][0]
    activation=account.balances[spend["pool"]]["label"]
    turn=(draft.effects.cursor if draft.effects else 0)+1
    a = actor(source)
    a["can_act"] = True
    actors = {x.target: actor(dest, not attack), x.actor: a}
    hands, feet = x.hands, x.feet
    if attack:
        check(x.mode in rule["modes"], "Choose a listed attack mode.")
        # The table selects a legal attack in ordinary reach/range. Represent
        # that band by its Gold boundary only inside this worker request.
        if hands is None:
            hands = 2 if rule.get("ammo") else rule["grip"]
        if feet is None:
            feet = grants.normal_distance(b.definition, x.mode)
    else:
        check(feet is not None and hands is not None, "Check potion range.")
    adv=dis=False
    if attack:
        adv,dis,links=actions.attack_modifiers(draft,source,dest,x.visible,feet<=5 if x.feet is not None or x.mode=="melee" and feet<=5 else None)
        consumed.extend(links)
    stack = dict(
        hands=hands, quantity=dict(s=item["quantity"]), ready=dict(s=True), ammo={}
    )
    q = dict(
        owner=x.actor,
        recipient=x.actor,
        expected=saved.revision,
        revision=saved.revision,
        turn=turn,
        cursor=turn,
        parent=spend["parent"],
        event=str(x.cast),
        index=max(0,spend["sequence"]-1),
        actors=actors,
        sources=[],
        targets={
            x.target: dict(
                eligible=True,
                feet=feet,
                advantage=adv or x.roll == "advantage",
                disadvantage=dis or x.roll == "disadvantage",
            )
        },
        ledger=dict(
            owner=x.actor,
            revision=x.revision,
            cursor=turn,
            turn=turn,
            resolved=[],
            effects=[],
            available={activation: True},
            stock={x.actor: stack},
        ),
    )
    data = dict(
        snapshot=q,
        intent=rule["kind"],
        slot="s",
        target=x.target,
        definition=b.definition,
        answers=[v.model_dump() for v in x.answers],
        review=digest([x.stock_pin, x.item, x.ammunition, x.mode]),
    )
    debit = item
    if attack:
        check(
            source != dest
            and type(dest.ac) is int
            and dest.ac > 0,
            "Choose a legal attack mode and a target with AC.",
        )
        stats = sheet.sheet
        scores = {
            "Strength": stats.abilities.get("str"),
            "Dexterity": stats.abilities.get("dex"),
        }
        check(
            scores[b.ability]
            and (not b.trained or stats.proficiency and stats.proficiency > 0),
            "Check ability scores and proficiency on the pinned sheet.",
        )
        check(hands >= rule["grip"], "Check available hands.")
        profile = economy.weapon_profile(vars(stats))
        if spend["sequence"]>1:
            q["ledger"]["available"][activation]=False
            q["ledger"]["attack"]=dict(kind="Attack",active=True,id=spend["parent"],limit=spend["capacity"],used=q["index"],turn=turn,replaceable=True,maneuver_used=False)
        a.update(
            **profile,
            own_melee_bonus=0,
            mounted=False,
            reading=sheet.digest,
            sheet_revision=sheet.revision,
            equipment=dict(
                **profile,
                revision=sheet.revision,
                version=sheet.digest,
                scores=scores,
                proficiency=stats.proficiency,
                choices=dict(
                    s=dict(
                        item=rule["name"],
                        ability=b.ability,
                        trained=b.trained,
                        mastered=bool(item.get("recognition",{}).get("mastery")) and not offer and not reaction,
                    )
                ),
            ),
        )
        data.update(mode=x.mode, hands=rule["grip"])
        q["clock"]={x.actor:{"start":turn}}
        if mastery.used(account):
            q["ledger"]["light_used"] = {x.actor: turn}
        if follow:
            data["followup"]=True
            q["ledger"]["available"]={}
            q["ledger"]["light"]={x.actor:dict(turn=turn,slot=marker.standard.value[1:],free=marker.standard.value[0]=="1")}
        target = actors[x.target]
        from .roll_cast import target_armor
        target["ac"] = target_armor(saved, dest, equipment)
        if x.defense != "normal":
            target["state"]["defenses"].append(
                dict(source="review", kind=x.defense, damage_type=rule["damage"])
            )
        if b.rider:
            data["extra"] = dict(kind=rule["damage"], dice=1, sides=int(b.rider[1:]))
        if unit := rule.get("ammo"):
            if x.record_ammo:
                # Only a checked server offer can open stock. No write until settlement.
                ammo = grants.options()["ammo/" + b.definition]
                debit = dict(
                    key="gm:" + str(x.cast), name=ammo["name"], quantity=x.opening,
                    definition="ammo/" + b.definition, basis=digest([x.cast.hex, b.definition, x.opening]),
                )
            else:
                debit, _, ammo = get(x.ammunition, weapon=b.definition)
            check(
                ammo.get("weapon") == b.definition and ammo.get("unit") == unit,
                "Select compatible ammunition.",
            )
            stack["ammo"][unit] = debit["quantity"]
        else:
            check(x.ammunition is None)
    else:
        check(
            x.mode == ("drink" if x.actor == x.target else "administer")
            and not x.ammunition
            and x.defense == "normal"
            and x.roll == "normal"
            and (x.actor != x.target or not x.feet)
        )
        data["grade"] = b.grade
    if x.opening is not None and not x.record_ammo:
        check(
            attack
            and (rule.get("ammo") or x.mode == "thrown")
            and debit.get("recognition")
            and stock_items[debit["key"]]["quantity"] is None,
            "Stock changed. Reopen inventory.",
        )
    if item.get("recognition") or debit.get("recognition"):
        data["review"] = digest(
            [
                data["review"],
                sheet.digest,
                item["basis"],
                debit["basis"],
                debit["quantity"],
                x.opening,
            ]
        )
    if reaction:
        # The outer transaction spends a Reaction. Delegate one strike to the
        # existing weapon port, with no continuation or additional attacks.
        q["ledger"]["available"]={account.balances["action"]["label"]:True}
        q["parent"]=str(x.cast)
        q["index"]=0
        data["review"]=digest([data["review"],x.triggered,x.opportunity])
    if offer:
        offer.bind(data,source,account,rider=rider,attempt=x,saved=saved)
    if adjustment:
        data["intervention"] = interventions.quote(account, adjustment)
    result = attack_worker.ask(dict(item=data))
    if result.get("status") == "ask":
        return result
    check(
        result.get("status") == "settled",
        "Check the extra damage requirements, roll and weapon range." if offer else "Check the rolls, remaining stock, target and range.",
    )
    after = result["ledger"]["stock"][x.actor]
    units = debit["quantity"] - (
        after["ammo"][rule["ammo"]] if rule.get("ammo") else after["quantity"]["s"]
    )
    check(
        units == int(not attack or bool(rule.get("ammo")) or x.mode == "thrown"),
        "Unexpected stock movement.",
    )
    if attack:
        event = attack_event(result["strike"], dest)
    else:
        event = dict(target=x.target, hit=False)
        event.update(
            restored=result["restored"],
            hp=result["after"]["state"]["hp"],
            remove_labels=["Unconscious"] if not dest.hp else [],
        )
    from . import funded_actions
    if attack:
        question=funded_actions.contribution(draft,x,actors,event,result["strike"]["critical"],"weapon",x.contribution)
        if question:
            return question
    else:
        check(x.contribution is None)
    receipt = dict(
        events=[event],
        cast=str(x.cast),
        artifact=immediate.PIN if offer else grants.PIN,
        receipt=digest([result,event]),
        ended=consumed,
    )
    if attack and not offer and not reaction:
        if follow:
            check(result["ledger"]["light_used"][x.actor] == turn)
        light=result["ledger"].get("light") if not follow and not mastery.used(account) and mastery.light(item) is not None and any(mastery.light(other) for other in items) else None
        receipt["equipment_effects"]=mastery.consequences(result,item,x,consumed,draft,light)
    changed = cast_commit.change(saved, x, receipt)
    changed.last_cast.item_pc = sheet.pc_id
    if offer:
        offer.commit(changed,result,x.actor)
    if "intervention" in result:
        check(adjustment)
        interventions.charge(account, data["intervention"], result["intervention"])
    if follow:
        mastery.settle(account, follow[1], changed)
    else:
        account.commit(changed,operation)
    return changed, debit, units, ("followup:" + marker.id if follow else activation)


def handle(scope, version, principal, encounter_id, x, authorize):
    from .combat_cast import _standard

    with checked_unit_of_work() as conn:
        saved = _standard(conn, scope.world_id, encounter_id)
    last = saved.draft.last_cast
    if last and last.cast == x.cast:
        check(
            last.item_pc
            and not last.undone
            and last.request == digest(x.model_dump(mode="json"))
            and last.revision == saved.revision
        )
        authorize()
        return dict(status="saved", record=saved.model_dump(mode="json", by_alias=True))
    check(
        saved.revision == x.revision and saved.placement,
        "Place and save the encounter first.",
    )
    pin = next((a.player_sheet for a in saved.draft.entities if a.id == x.actor), None)
    check(
        pin
        and sum(
            1
            for a in saved.draft.entities
            if a.player_sheet and a.player_sheet.pc_id == pin.pc_id
        )
        == 1
    )
    sheets = inventory.service.sheets.history(scope, pin.pc_id)
    check(
        sheets
        and (sheets[0].revision, sheets[0].operation_id)
        == (pin.revision, pin.operation_id),
        "Reopen the current player sheet.",
    )
    body = inventory.Request(
        expected_revision=x.revision,
        pc_id=pin.pc_id,
        revision=pin.revision,
        operation_id=pin.operation_id,
    )
    view = inventory.read(scope, version, principal, saved, body)
    check(x.stock_pin == view["stock_pin"], "Inventory changed. Refresh the sheet.")
    rows, prior = inventory.reviews(scope, version, pin.pc_id, saved.placement)
    check(
        inventory.token(saved, pin.pc_id, rows, prior, view["graph_revision"],view.get("training"))
        == x.stock_pin
    )
    offer=immediate.prepare(scope,version,saved,x) if x.direction else None
    rider=immediate.evidence(scope,sheets[0])[1] if offer and x.direction.optional else None
    adjustment = None
    if not offer and x.mode in ("melee", "ranged", "thrown"):
        adjustment = immediate.adjustment(scope, sheets[0])
    from .combat_equipment import Contributions
    equipment = Contributions(scope, version, principal, saved)
    result = resolve(saved, sheets[0], x, view["items"], rows, offer=offer, rider=rider,
                     adjustment=adjustment, equipment=equipment)
    authorize()
    if isinstance(result, dict):
        return result
    draft, debit, units, activation = result
    graph, facts, _ = inventory.sheet_facts(scope, version, principal)
    check(graph == view["graph_revision"], "World changed. Review inventory again.")
    if x.record_ammo:
        position = saved.placement
        valid, witness, _ = inventory.facts(facts, pin.pc_id, position.campaign, position.session)
        check(valid)
        debit["basis"] = inventory.digest([pin.pc_id, witness, position.campaign, debit["key"], [], []])
    with checked_unit_of_work() as conn:
        check(
            _standard(conn, scope.world_id, encounter_id) == saved,
            "Encounter changed. Reload before using this item.",
        )
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
            ("players:" + scope.world_id,),
        )
        immediate.confirm_pins(conn,scope,saved,x)
        equipment.before_save(conn)
        if view.get("training"):
            from . import equipment_selection
            check(equipment_selection.read(scope,principal,sheets[0],[],conn=conn)==view["training"],
                  "Training changed. Reopen the sheet.")
        for key in {x.item, debit["key"]}:
            stock.db.require_uncontested(
                conn, scope, version, pin.pc_id, key, saved.placement
            )
        if x.record_ammo:
            rows = stock.record_count(conn, scope, version, saved, pin, debit, graph, rows)
        stock.pay(
            conn,
            scope,
            version,
            saved,
            pin,
            x.cast,
            debit,
            units,
            activation,
            view["graph_revision"],
            rows,
            prior,
        )
        return cast_commit.save(conn, saved, draft, authorize)
