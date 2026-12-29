"""One action to prepare a bound spell, one triggered reaction to release it.

The spell port still validates the chosen slot on release. Supply the single
prepaid use, never the character's current balance. Undo release restores
the hold. Undo preparation goes through the ordinary slot-aware writer.
"""

from . import paid_slots, cast_commit, standard_actions as actions
from .standard_actions import require, digest, rules


def supported(spec, account):
    # Only installed action-time spells with the ordinary target protocol.
    return account.spell(spec) in ("Magic", "paid") and not any(
        spec.get(k) for k in ("roll_grant", "temporary", "timed", "recovery", "removal")
    )


def identity(x, spec, slot):
    return digest([x.actor, x.version, x.occurrence, spec["action"], slot])


def can_prepare(draft, actor):
    state = draft.effects
    return not state or (
        state.cursor == state.processed
        and not state.pending
        and not actions.terms(draft, actor, "held")
        and not any(e.concentration and e.source_id == actor for e in state.active)
    )


def offer(draft, x, spec):
    if not actions.ready_window(draft):
        return None
    for effect in actions.terms(draft, x.actor, "held"):
        if not effect.standard.spell:
            continue
        for slot in spec.get("caps") or [None]:
            if identity(x, spec, slot) == effect.standard.spell:
                return dict(link=effect.id, trigger=effect.standard.trigger, slot=slot)
    return None


def prepare(saved, pin, x, spec, turn, rows, quote):
    require(
        supported(spec, turn)
        and not x.triggered
        and x.commit
        and x.ready.strip()
        and not (x.answers or x.targets or x.rulings or x.reviewed)
        and quote.get("decision", {}).get("kind") == "targets",
        "Choose an action spell and its level before readying.",
    )
    require(
        can_prepare(saved.draft, x.actor),
        "Return to the current turn and end any previous hold or concentration.",
    )
    receipt = dict(
        events=[],
        ended=[
            e.id
            for e in actions.terms(saved.draft, x.actor, "hidden")
            if actions.verbal(spec)
        ],
        cast=str(x.cast),
        artifact=rules.PIN,
    )
    payment = None
    if rows:
        pool = next((row for row in rows if row["level"] == x.slot), None)
        require(
            pool and pool["remaining"] and x.slot in spec["slots"],
            "Choose an available level.",
        )
        receipt["payment"] = dict(slot=x.slot, spent=1, remaining=pool["remaining"] - 1)
        payment = paid_slots.charge(saved, pin, x, rows, receipt)
    term, _ = rules.project(
        "reserve",
        dict(
            trigger=x.ready,
            choice="cast",
            casting_time="action",
            paid=True,
            spell=identity(x, spec, x.slot),
        ),
    )
    receipt.update(
        standard=dict(
            name="Ready · " + spec["name"],
            targets=[x.actor],
            notes=x.ready,
            standard=dict(kind=term["kind"], until=term["until"], **term["value"]),
        ),
        receipt=digest([x.model_dump(mode="json"), term]),
    )
    draft = cast_commit.change(saved, x, receipt, payment)
    turn.commit(draft, turn.spell(spec))
    draft.last_cast.ability = "Ready · " + spec["name"]
    return draft


def unlock(saved, x, spec, turn, grant):
    match = offer(saved.draft, x, spec)
    require(
        supported(spec, turn)
        and match
        and match["link"] == x.triggered
        and match["slot"] == x.slot
        and not x.ready
        and not x.adjust
        and x.sequences is None,
        "The readied spell or its level changed.",
    )
    key = identity(x, spec, x.slot)
    _, price = rules.project(
        "cast",
        dict(spell=key),
        held=dict(
            choice="cast", triggered=True, active=True, spell=key, concentrating=True
        ),
    )
    grant.update(turn_spends=0)
    if x.slot:
        grant.update(remaining={str(x.slot): 1})
    return price


def finish(draft, x, spec, result):
    if x.triggered:
        require(
            result.pop("payment", None)
            == (dict(slot=x.slot, spent=1, remaining=0) if x.slot else None),
            "Check the prepared slot.",
        )
        if x.triggered not in result["ended"]:
            result["ended"].append(x.triggered)
