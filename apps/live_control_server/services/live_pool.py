"""Latest saved receipt per player. Never infer remaining uses from printed capacity."""
import json
import re
from hashlib import sha256
from pathlib import Path

from application_state.errors import ApplicationStateConflictError as Conflict
from application_state.unit_of_work import checked_unit_of_work
from . import character_storage as storage
from .character_binding import Gap, Number, _Fields, _one

PIN = "0b7ee332fb686b49253a51e108b2c2d623cf605b5cd3db4f944a8a40bfa7a832"


def bind(pair):
    raw = Path(__file__).with_name("staged_save.json").read_bytes()
    if sha256(raw).hexdigest() != PIN:
        raise Conflict("Definition changed")
    card = json.loads(raw)
    history, reading = pair
    if reading.interpretation.review != "accepted":
        return None
    fields = _Fields(history, reading)
    try:
        name, index = _one([(s, m[1]) for s in fields.spans if s.text.strip() == card["name"]
                            and (m := re.fullmatch(r"spellName(\d+)", s.locator.field))])
        for key, value in {**card["requires"], "spellName"+index: card["name"],
                           "spellPage"+index: card["reference"], "spellSource"+index: card["grant"]}.items():
            if fields.field(key, name.page).text.strip() != value:
                return None
        dc = fields.number(Number.model_validate(card["dc"]), name.page).value
    except Gap:
        return None
    return dict(**{**card, "dc": dc}, occurrence=name.id, version=reading.interpretation.version)


def lookup(conn, pin, operation):
    row = conn.execute("SELECT operation_id FROM public.player_sheet_revision "
                       "WHERE world_id=%s AND native_world_id=%s AND pc_id=%s AND revision=%s",
                       pin.params()[:4]).fetchone()
    if not row or row[0] != operation:
        raise Conflict("Pinned sheet changed")
    pair = storage._history(conn, pin)
    card = bind(pair) if pair else None
    if not card:
        return None
    sequence, remaining = latest_balance(conn, pin.world_id, pin.native_world_id, pin.pc_id, card["pool"]["id"])
    return dict(**card, sequence=sequence, remaining=remaining)


def latest_balance(conn, world, native, pc, pool):
    latest = conn.execute("""
        SELECT (r->>'sequence')::integer, CASE WHEN r->>'unrecorded'='true' THEN NULL ELSE (r->>'remaining')::integer END
        FROM combat.encounter e CROSS JOIN LATERAL jsonb_array_elements(e.draft->'pools') r
        WHERE e.world_id=%s AND r->>'native'=%s AND r->>'pc'=%s AND r->>'pool'=%s
          AND NOT EXISTS (SELECT 1 FROM combat.scene_template t WHERE t.encounter_id=e.encounter_id)
          AND NOT EXISTS (SELECT 1 FROM combat.run_scene_encounter t WHERE t.encounter_id=e.encounter_id)
        ORDER BY 1 DESC LIMIT 1
        """, (world, native, pc, pool)).fetchone()
    return latest or (0, None)


def inspect_pool(pin, operation):
    with checked_unit_of_work() as conn:
        return lookup(conn, pin, operation)


def validate_change(card, change):
    if getattr(change, "unrecorded", False) or getattr(change, "spent_turn", None) is not None:
        raise Conflict("Turn evidence belongs to the cast server")
    if (not card or card["version"] != change.reading or card["pool"]["id"] != change.pool
            or change.sequence != card["sequence"] + 1
            or card["remaining"] not in (None, change.starting)):
        raise Conflict("Slots or sheet changed. Reopen the character sheet.")
    capacity = card["pool"]["capacity"]
    if (max(change.starting, change.remaining) > capacity
            or change.operation == "cast" and change.remaining != change.starting - 1
            or change.operation == "rest" and change.remaining != capacity):
        raise Conflict("Check remaining uses")


def verify(request, world, conn, old, new):
    from . import hosted_auth, hosted_native_graph_access as access, native_graph_explorer as graph
    access.require_combat_encounter_access(request, world)
    owner = (access.enforce_native_graph_gm(request).subject
             if hosted_auth.deployment_environment() in hosted_auth.LOCAL_ENVIRONMENTS
             else "hosted_dms:" + access._hosted_subject(request))
    prior = {r.key(): r for r in old.pools}
    changes = [r for r in new.pools if prior.get(r.key()) != r]
    if len(changes) != 1 or prior.keys() - {r.key() for r in new.pools}:
        raise Conflict("Change one resource at a time")
    change = changes[0]
    actor = next((a for a in old.entities if a.id == change.actor), None)
    sheet = actor and actor.player_sheet
    if (not sheet or (sheet.native_world_id, sheet.pc_id) != (change.native, change.pc)
            or not any(a.id == actor.id and a.player_sheet == sheet for a in new.entities)
            or graph._resolve_binding(world)["native_world_id"] != change.native):
        raise Conflict("Reopen the pinned character sheet")
    pin = storage.Pin(world_id=world, native_world_id=change.native, pc_id=change.pc,
                      revision=sheet.revision, owner_id=owner)
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", ("players:"+world,))
    card = lookup(conn, pin, sheet.operation_id)
    validate_change(card, change)
    if change.operation == "cast":
        verify_cast(card, actor.id, old.effects, new.effects)


def verify_cast(card, caster, old, new):
    if not new or not new.pending or (old and old.pending):
        raise Conflict("A cast needs its initial saves")
    prior = {e.id for e in old.active} if old else set()
    fresh = {e.id: e for e in new.active if e.id not in prior}
    roots = [e for e in fresh.values() if e.concentration and e.source_id == caster
             and e.name == card["name"] and e.rounds_left == card["rounds"] and not e.owner_id]
    if len(roots) != 1 or len(fresh) != len(new.pending)+1:
        raise Conflict("Check the new concentration effect")
    seen = set()
    for prompt in new.pending:
        child = fresh.get(prompt.effect_id)
        if (not child or child.owner_id != roots[0].id or child.source_id != caster
                or child.target_ids != [prompt.actor_id] or prompt.actor_id in seen
                or prompt.instruction_index != 0 or prompt.dc != card["dc"]
                or child.instructions[0].action != "save" or prompt.instruction != card["save"]
                or not child.stages or child.stages.phase != "first"
                or (child.stages.initial, child.stages.final, child.stages.ends_on_damage)
                != (card["initial"], card["final"], card["ends_on_damage"])
                or (child.instructions[0].timing, child.instructions[0].whose, child.instructions[0].dc)
                != ("end", "target", card["dc"])):
            raise Conflict("Check the initial save for each target")
        seen.add(prompt.actor_id)
