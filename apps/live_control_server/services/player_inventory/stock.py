"""Append-only inventory events. Use the caller's encounter transaction."""

from uuid import uuid4
from application_state.errors import ApplicationStateConflictError as Conflict
from application_state import player_inventory as db


ITEM_COSTS = {"attack": "Action", "restore": "Bonus Action"}


def item_turn(rows, encounter, turn):
    """Use the same character history and refund rules as settlement."""
    return {
        "round": turn,
        **{
            kind: dict(cost=cost, spent=not available(rows, encounter, turn, cost))
            for kind, cost in ITEM_COSTS.items()
        },
    }


def current(rows):
    return rows[-1]["version"] if rows else 0


def available(rows, encounter, turn, activation):
    refunded = {
        r["stock_event"]["refund"]
        for r in rows
        if r.get("stock_event", {}).get("refund")
    }
    return not any(
        r["version"] not in refunded
        and (s := r.get("stock_event"))
        and not s.get("refund")
        and (s["encounter"], s["turn"], s["activation"])
        == (str(encounter), turn, activation)
        for r in rows
    )


def subtract(items, rows, through, continued=False):
    for item in items:
        if bool(item.get("continued_from")) != continued or not item["reviews"]:
            continue
        review = item["reviews"][-1]
        offset = 0
        for r in rows:
            event = r.get("stock_event")
            if (
                not event
                or r["key"] != item["key"]
                or (not continued and r["version"] <= review["version"])
            ):
                continue
            if through is not None and r["observation"]["session"] > through:
                continue
            if r["basis"] != item["basis"] or event["origin"] != review["version"]:
                item.update(stale=True, light=None)
                continue
            item["stock_session"] = max(
                item.get("stock_session", 0), r["observation"]["session"]
            )
            offset += event["units"]
        if offset:
            if item["quantity"] is None or not 0 <= offset <= item["quantity"]:
                item.update(stale=True, light=None)
                continue
            item["quantity"] -= offset
            if item["quantity"] == 0:
                item.update(state="consumed", light=None)
    return items


def record_count(conn, scope, version, saved, pin, debit, graph, rows):
    """Record the GM's count and the first debit in the same transaction."""
    from .projection import Observation

    observation = Observation(
        session=saved.placement.session, state="carried", quantity=debit["quantity"],
        note="Counted before attacking in Combat.",
        binding=dict(definition=debit["definition"], ready=True),
    )
    payload = dict(
        key=debit["key"], name=debit["name"], basis=debit["basis"],
        counted_in=str(saved.encounter_id), observation=observation.model_dump(mode="json"),
    )
    expected = current(rows)
    db.append(
        scope, version, pin.pc_id, saved.placement.campaign, revision=pin.revision,
        graph=graph, expected=expected, operation=uuid4(), payload=payload, conn=conn,
    )
    debit["reviews"] = [dict(payload, version=expected + 1)]
    return [*rows, *debit["reviews"]]


def pay(
    conn, scope, version, saved, pin, op, item, units, activation, graph, rows, prior
):
    p = saved.placement
    args = (scope, version, pin.pc_id, p.campaign)
    if p.prior and current(
        db.history(scope, version, pin.pc_id, p.prior.campaign, conn=conn)
    ) != current(prior):
        raise Conflict("Earlier inventory changed.")
    for r in rows:
        if "bond_event" not in r and r["key"] == item["key"] and r["observation"]["session"] > p.session:
            raise Conflict("Resolve later stock records in Players first.")
    expected = current(rows)
    event = dict(
        encounter=str(saved.encounter_id),
        turn=saved.draft.round,
        activation=activation,
        units=units,
        origin=0 if item.get("recognition") else item["reviews"][-1]["version"],
        **({"before": item["quantity"]} if item.get("recognition") else {}),
    )
    db.append(
        *args,
        revision=pin.revision,
        graph=graph,
        expected=expected,
        operation=op,
        conn=conn,
        payload=dict(
            operation=str(op),
            key=item["key"],
            name=item["name"],
            basis=item["basis"],
            observation={"session": p.session},
            stock_event=event,
        ),
    )


def refund(conn, scope, saved, last):
    p = saved.placement
    if not p:
        raise Conflict("Check encounter placement.")
    args = (scope, p.binding_version, last.item_pc, p.campaign)
    rows = db.history(*args, conn=conn)
    if not rows or rows[-1].get("operation") != str(last.cast):
        raise Conflict("Inventory changed since this action. Review stock first.")
    row = rows[-1]
    event = row["stock_event"]
    if event["encounter"] != str(saved.encounter_id):
        raise Conflict("Check the item receipt.")
    db.append(
        *args,
        revision=row["sheet_revision"],
        graph=row["graph_revision"],
        expected=current(rows),
        operation=uuid4(),
        conn=conn,
        payload=dict(
            key=row["key"],
            name=row["name"],
            basis=row["basis"],
            observation=row["observation"],
            stock_event=dict(event, refund=current(rows), units=-event["units"]),
        ),
    )
