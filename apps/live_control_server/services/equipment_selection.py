"""Bind an accepted selection to independent, ready inventory instances."""

import re
from application_state import player_sheets
from application_state.errors import ApplicationStateConflictError as Conflict
from scripts.combat_actor_snapshot import digest
from . import character_storage, ranked_selection
from .action_economy import ranks_for
from .character_binding import Gap, _Fields
from .player_inventory import capabilities, recognition


def _printed(pair, stats):
    fields = _Fields(*pair)

    def field(k):
        return fields.field(k).text.strip()

    if (
        field("CLASS  LEVEL") != stats["classes"].strip()
        or int(field("ProfBonus")) != stats["proficiency"]
    ):
        raise Gap("profile")
    weapons = recognition.catalog()[0]
    keys = []
    for span in fields.spans:
        name = span.locator.field or ""
        if re.fullmatch(r"weaponMastery[0-9]+", name):
            keys.append(weapons[recognition.canonical(field(name))])
    return keys


def _recorded(pair, sheet):
    from .progression import recorded_equipment

    if pair is None:
        # A manual revision supplies explicit choices without relying on
        # unreviewed document fields. An import still needs its own reading.
        if sheet.extraction != "manual":
            return {}
    else:
        if pair[1].interpretation.review != "accepted":
            return {}
        try:
            printed = _printed(pair, vars(sheet))
        except (Gap, ValueError, KeyError, TypeError):
            return {}
        # A printed list may show a weapon once or once per grant. Never
        # assign sources from field order or silently override a conflict.
        selected = [k for picks in sheet.equipment_choices.picks.values() for k in picks]
        if printed and sorted(printed) not in (sorted(selected), sorted(set(selected))):
            return {}
    return recorded_equipment(sheet)


def selection(pair, stats):
    if (
        not pair
        or pair[1].interpretation.review != "accepted"
        or type(stats.get("level")) is not int
    ):
        return {}
    ranks = ranks_for(stats)
    if len(ranks) != 1:
        return {}
    try:
        keys = _printed(pair, stats)
        if not keys:
            return {}
        return ranked_selection.qualify(
            ranks, stats["level"], keys, stats["proficiency"]
        )
    except (Gap, ValueError, KeyError, TypeError):
        return {}


def traits(key):
    data = capabilities.bundle()
    b = data["bindings"][key]
    table = data["programs"][b["program"]]["ports"]["offer"]
    weapon = table["weapons"][b["weapon"]]
    return "Light" in weapon["traits"], table["effects"][weapon["mastery"]]


def apply(items, selected):
    for item in items:
        found = item.get("recognition") or {}
        choice = found.get("binding") or {}
        key = choice.get("definition")
        if not (
            key in selected
            and choice["ready"]
            and choice["trained"]
            and item.get("quantity") != 0
            and not item.get("uncertain")
            and not item.get("stale")
            and not item.get("reviews")
        ):
            continue
        _, rule = traits(key)
        if rule.get("requires_light_extra_attack") or (
            rule.get("maximum_rolls") == 1
            and rule.get("mode") in ("advantage", "disadvantage")
        ):
            found["mastery"] = selected[key]["property"]


def read(scope, principal, sheet, items, *, conn=None, display_only=False):
    if (
        not getattr(principal, "subject", None)
        or not isinstance(sheet, player_sheets.Snapshot)
        or sheet.sheet.level is None
    ):
        return None
    # Keep the original version pin for all level-one sheets.
    record = sheet.sheet.equipment_choices
    if record is None and sheet.sheet.level != 1:
        try:
            if not ranked_selection.single_source(ranks_for(vars(sheet.sheet))):
                return None
        except ranked_selection.Unverified:
            return None
    pin = character_storage.Pin(
        **scope.model_dump(),
        pc_id=sheet.pc_id,
        revision=sheet.revision,
        owner_id=principal.subject,
    )
    pair = (
        character_storage._history(conn, pin)
        if conn is not None
        else character_storage.load(pin)
    )
    try:
        choices = (
            _recorded(pair, sheet.sheet) if record is not None
            else selection(pair, vars(sheet.sheet))
        )
    except Conflict:
        # The roster can still show admitted inventory without optional
        # properties. Combat quotes and transaction checks require the worker.
        if display_only and conn is None:
            return None
        raise
    if record is not None:
        if not choices:
            return None
        apply(items, choices)
        version = pair[1].interpretation.version if pair else None
        return digest([
            sheet.digest, sheet.pc_id, sheet.revision, str(sheet.operation_id),
            version, record.model_dump(), choices,
        ])
    if not pair or pair[1].interpretation.review != "accepted":
        return None
    apply(items, choices)
    return digest([sheet.digest, pair[1].interpretation.version, choices])


def light(item):
    binding = item.get("recognition", {}).get("binding")
    if not binding:
        return None
    trait, rule = traits(binding["definition"])
    if trait and binding["ready"] and item.get("quantity") != 0:
        return bool(
            item["recognition"].get("mastery")
            and rule.get("requires_light_extra_attack")
        )
    return None


def used(turn):
    return any(
        r.turn == turn.windows["turn"] and r.operation == "light_followup"
        for r in turn.receipts
    )


def settle(turn, debit, draft):
    from application_state.combat_encounters.types import Expenditure

    # Save independent costs (including an adjustment) and the worker's
    # turn marker. A restored action does not refund this occurrence.
    draft.expenditures.extend(turn.prior)
    draft.expenditures.append(
        Expenditure(
            actor=turn.actor,
            event=turn.event,
            pool=debit.pool,
            operation="light_followup",
            units=0,
            parent=debit.parent,
            window=turn.windows["turn"],
            turn=turn.windows["turn"],
            own=turn.windows["own"],
        )
    )


def _openings(turn):
    from .standard_actions import terms

    saved, actor = turn.saved, turn.actor
    for row in terms(saved.draft, actor, "light", source=actor):
        event = row.id.removeprefix("light:")
        debit = next(
            (
                r
                for r in turn.receipts
                if r.event == event
                and r.operation == "Attack"
                and r.turn == turn.windows["turn"]
                and r.own == turn.windows["own"]
            ),
            None,
        )
        if debit:
            yield row, debit


def openings(turn):
    return [row.id for row, _ in _openings(turn)]


def follow(turn, item):
    saved, actor = turn.saved, turn.actor
    if (
        turn.choices.get("Attack")
        or used(turn)
        or turn.blocked
        or turn.replay
        or "incapacitated" in turn.features
        or actor != saved.draft.active_turn_entity_id
    ):
        return None
    free = light(item)
    if free is None:
        return None
    for row, debit in _openings(turn):
        if row.standard.value[1:] == digest(item["key"]):
            continue
        if any(
            r.resource == item["key"] and r.parent == debit.parent
            for r in turn.receipts
        ):
            continue
        if free or row.standard.value[0] == "1":
            return row, debit
    return None


def consequences(result, item, x, ended, draft, opened):
    from .standard_actions import terms

    updates = []

    def add(kind, label, target, until, value=None):
        updates.append(
            dict(
                name=label,
                targets=[target],
                standard=dict(kind=kind, until=until, value=value),
            )
        )

    if opened:
        row = opened[x.actor]
        add(
            "light",
            "Light attack",
            x.actor,
            "turn_end",
            str(int(row["free"])) + digest(x.item),
        )
    for effect in result["ledger"].get("effects", []):
        rule = {
            ("advantage", "end_of_attackers_next_turn"): ("against", "next_end"),
            ("disadvantage", "start_of_attackers_next_turn"): (
                "outgoing",
                "next_start",
            ),
        }.get((effect["mode"], effect["expiry"]))
        if not rule or effect["source"] != x.actor or effect["target"] != x.target:
            raise Conflict("Check the weapon effect.")
        kind, until = rule
        ended.extend(e.id for e in terms(draft, x.target, kind, source=x.actor))
        anchor = (
            (draft.effects.last_start(x.actor) if draft.effects else "initial")
            if kind == "against"
            else None
        )
        add(kind, item["recognition"]["mastery"], x.target, until, anchor)
    return updates
