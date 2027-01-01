"""Server-owned payment for levelled attacks. Caller holds the Players lock."""

import re

from application_state.combat_encounters.types import PoolReceipt
from application_state.errors import ApplicationStateConflictError as Conflict
from scripts.combat_actor_snapshot import digest

from .character_binding import Gap
from .live_pool import latest_balance
from . import rank_account


def printed_capacity(text, account=None):
    qualifier = rank_account.qualifier(account)
    label = "Slots?" + ("|" + re.escape(qualifier) if qualifier else "")
    match = re.fullmatch(rf"([1-9])(?: (?:{label}))?(?: ([O○]+))?", text.strip(), re.IGNORECASE)
    if not match or (match[2] and len(match[2]) != int(match[1])):
        raise Gap("Check printed slot capacity")
    return int(match[1])


def capacities(fields, page, spec):
    pools = {}
    for tier in spec["slots"]:
        key = f"spellSlotHeader{tier}"
        if not any(
            s.locator.field == key and s.page == page and s.text.strip()
            for s in fields.spans
        ):
            continue
        text = fields.field(key, page).text.strip()
        pools[tier] = printed_capacity(text, spec.get("payment_account"))
    if not pools:
        raise Gap("No supported slots on this page")
    return pools


def turn(draft, actor):
    if draft.active_turn_entity_id != actor:
        return None
    # Legacy receipt key and eligibility only. Live payments use the
    # mechanical window from the installed economy, including across exports.
    state = draft.effects
    if state and state.replay_locked:
        return None
    return digest([draft.round, actor])


def balances(conn, pin, caps, account=None):
    rows = []
    for tier, capacity in caps.items():
        if account and len(caps) != 1:
            raise Conflict("Check the independent slot level.")
        pool = account or f"slot:{tier}"
        sequence, remaining = latest_balance(
            conn, pin.world_id, pin.native_world_id, pin.pc_id, pool
        )
        rows.append(
            {
                **({"label": rank_account.label(account)} if account else {}),
                "level": tier,
                "capacity": capacity,
                "pool": pool,
                "sequence": sequence,
                "remaining": remaining,
            }
        )
    return rows


def replace(draft, receipt):
    draft.pools = [r for r in draft.pools if r.key() != receipt.key()] + [receipt]
    if len(draft.pools) > 256:
        raise Conflict("Too many saved resources.")


def apply(saved, pin, attempt, rows, grant):
    draft = saved.draft
    prior = {
        r.pool: r
        for r in draft.pools
        if r.native == pin.native_world_id and r.pc == pin.pc_id
    }
    if attempt.sequences is not None and attempt.sequences != {
        str(r["level"]): r["sequence"] for r in rows
    }:
        raise Conflict("Slots changed. Cancel and reopen the spell.")
    if attempt.adjust is not None:
        if (
            not attempt.commit
            or attempt.sequences is None
            or attempt.targets
            or attempt.answers
            or attempt.slot
            or set(attempt.adjust) != {str(r["level"]) for r in rows}
        ):
            raise Conflict("Reopen slot management.")
        updated = draft.model_copy(deep=True)
        for row in rows:
            count = attempt.adjust[str(row["level"])]
            if not 0 <= count <= row["capacity"]:
                raise Conflict("Check remaining slots.")
            old = prior.get(row["pool"])
            replace(
                updated,
                PoolReceipt(
                    native=pin.native_world_id,
                    pc=pin.pc_id,
                    actor=attempt.actor,
                    pool=row["pool"],
                    reading=attempt.version,
                    sequence=row["sequence"] + 1,
                    starting=row["remaining"]
                    if row["remaining"] is not None
                    else count,
                    remaining=count,
                    operation="set",
                    spent_turn=old.spent_turn if old else None,
                ),
            )
        return updated
    if attempt.slot is not None and attempt.sequences is None:
        raise Conflict("Choose a current slot.")
    # A correction above uses the actual previous receipt. Inspection and
    # casting see only balances valid for this revision, as on the sheet.
    for row in rows:
        row["remaining"] = rank_account.observed(row["remaining"], row["capacity"])
    grant["occurrence"] = digest([grant["occurrence"], rows])
    grant["remaining"] = {
        str(r["level"]): r["remaining"]
        for r in rows
        if r["remaining"] is not None and 0 <= r["remaining"] <= r["capacity"]
    }
    return None


def charge(saved, pin, attempt, rows, result):
    row = next((r for r in rows if r["level"] == attempt.slot), None)
    from .action_economy import turns
    tick = turns(saved, attempt.actor)["turn"] if turn(saved.draft, attempt.actor) else None
    if (
        not tick
        or not row
        or not row["remaining"]
        or result.get("payment")
        != {"slot": attempt.slot, "spent": 1, "remaining": row["remaining"] - 1}
    ):
        raise Conflict("Check slot payment and current turn.")
    return PoolReceipt(
        native=pin.native_world_id,
        pc=pin.pc_id,
        actor=attempt.actor,
        pool=row["pool"],
        reading=attempt.version,
        sequence=row["sequence"] + 1,
        starting=row["remaining"],
        remaining=row["remaining"] - 1,
        operation="cast",
        spent_turn=tick,
    )


def refund(conn, saved, receipt):
    conn.execute(
        "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
        ("players:" + saved.world_id,),
    )
    if receipt not in saved.draft.pools or latest_balance(
        conn, saved.world_id, *receipt.key()
    ) != (receipt.sequence, receipt.remaining):
        raise Conflict("Slots changed after this cast. Reconcile manually.")
    return receipt.model_copy(
        update={
            "operation": "set",
            "sequence": receipt.sequence + 1,
            "starting": receipt.remaining,
            "remaining": receipt.starting,
            "spent_turn": None,
        }
    )
