"""Record an explicit, complete observation after the shared worker comparison."""

from types import SimpleNamespace
from uuid import UUID

from fastapi import HTTPException
from pydantic import Field, model_validator

from application_state import player_inventory as db, player_sheets as sheets
from application_state.errors import ApplicationStateConflictError
from application_state.unit_of_work import checked_unit_of_work
from . import active_items, bond_history, references, service
from .projection import facts, project_facts


class Record(sheets.Record):
    native_world_id: sheets.Name
    binding_version: int = Field(strict=True, gt=0)
    pc_id: sheets.Name
    revision: int = Field(strict=True, gt=0)
    campaign: str = Field(min_length=1, max_length=256)
    session: int = Field(strict=True, gt=0, le=2147483647)
    expected: int = Field(strict=True, ge=0)
    graph_revision: str = Field(min_length=1)
    operation_id: UUID
    observation: active_items.Observation | None = None
    undo: int | None = Field(default=None, strict=True, gt=0)

    @model_validator(mode="after")
    def exactly_one(self):
        if (self.undo is None) == (self.observation is None):
            raise ValueError("Choose one attunement decision or Undo.")
        if self.observation and (
            not self.observation.complete or not self.observation.check
        ):
            raise ValueError("Confirm the complete list and check the outcome first.")
        return self


def _items(scope, version, saved, body, rows, reviews):
    evidence = facts(rows, saved.pc_id, body.campaign, body.session)
    if not evidence[0]:
        raise ApplicationStateConflictError("Refresh the inventory before saving.")
    items = project_facts(
        evidence, saved.pc_id, body.campaign, body.session, saved, reviews
    )
    references.project(items, scope, version, saved)
    return items


def _compare(scope, version, principal, saved, body, rows, reviews):
    items = _items(scope, version, saved, body, rows, reviews)
    req = body.observation
    witness = {}
    answer = active_items.compare(
        scope,
        version,
        principal,
        saved,
        items,
        campaign=body.campaign,
        session=body.session,
        position=["players", body.graph_revision, body.expected],
        observation=req,
        evidence=witness,
    )
    if answer.get("check", {}).get("outcome") not in ("begin", "end"):
        raise HTTPException(409, "Check the attunement again. No change recorded.")
    pins = bond_history.copies(items)
    selected = set(req.active) | {req.instance}
    event = bond_history.Decision(
        actor=bond_history.identity(scope, version, saved),
        campaign=body.campaign,
        session=body.session,
        pins={k: pins[k] for k in selected},
        request=req,
        result=answer["check"],
        recipient=witness["recipient"],
        capacity=answer["decision"],
    )
    keys = {
        item["reference"]["instance"]: item["key"]
        for item in items
        if item.get("reference")
    }
    return keys[req.instance], [keys[k] for k in sorted(selected)], event


def _receipt(rows, operation, fingerprint):
    for row in rows:
        if row.get("bond_operation") == operation:
            if row["bond_fingerprint"] != fingerprint:
                raise ApplicationStateConflictError(
                    "This operation already recorded another decision."
                )
            return {"version": row["version"]}
    return None


def save(scope, version, principal, body, recheck):
    if (body.native_world_id, body.binding_version) != (scope.native_world_id, version):
        raise ApplicationStateConflictError("World changed. Reopen Players.")
    args = (scope, version, body.pc_id, body.campaign)
    operation = str(body.operation_id)
    fingerprint = references.digest(body.model_dump(mode="json"))
    reviews = db.history(*args)
    if retry := _receipt(reviews, operation, fingerprint):
        return retry
    history = sheets.history(scope, body.pc_id)
    if not history or history[0].revision != body.revision:
        raise ApplicationStateConflictError("Sheet changed. Reopen Players.")
    saved = history[0]
    if not reviews or reviews[-1]["version"] != body.expected:
        raise ApplicationStateConflictError("Inventory changed. Refresh this sheet.")
    graph, rows, _ = service.admitted(scope, version, principal)
    if graph != body.graph_revision:
        raise ApplicationStateConflictError("World changed. Refresh this sheet.")
    last = bond_history.latest(reviews)
    if last and last["observation"]["session"] > body.session:
        raise ApplicationStateConflictError("Undo the later attunement decision first.")
    if body.undo is not None:
        if (
            not last
            or last["version"] != body.undo
            or last["sheet_revision"] != saved.revision
            or last["observation"]["session"] != body.session
        ):
            raise ApplicationStateConflictError(
                "Select the latest decision at its recorded session."
            )
        key = last["key"]
        event = bond_history.Undo(target=body.undo)
        # Undo can restore several active copies, including ones outside
        # the retracted decision. Check every restored claim under lock.
        items = _items(scope, version, saved, body, rows, reviews)
        after = [
            *reviews,
            dict(observation={"session": body.session}, bond_event=event.model_dump()),
        ]
        restored = bond_history.recorded(
            scope, version, saved, items, after, body.campaign, body.session
        )
        active = restored.get("attunement", {}).get("active", [])
        keys = [
            item["key"]
            for item in items
            if (item.get("reference") or {}).get("instance") in active
        ]
    else:
        key, keys, event = _compare(
            scope, version, principal, saved, body, rows, reviews
        )
    payload = dict(
        key=key,
        observation={"session": body.session},
        bond_operation=operation,
        bond_fingerprint=fingerprint,
        bond_event=event.model_dump(mode="json"),
    )
    recheck()
    with checked_unit_of_work() as conn:
        db.lock_players(conn, scope)
        current = db.history(*args, conn=conn)
        if retry := _receipt(current, operation, fingerprint):
            return retry
        position = SimpleNamespace(
            campaign=body.campaign, session=body.session, prior=None
        )
        for item in keys:
            db.require_uncontested(conn, scope, version, saved.pc_id, item, position)
        db.append(
            *args,
            revision=saved.revision,
            graph=graph,
            expected=body.expected,
            operation=body.operation_id,
            payload=payload,
            conn=conn,
        )
    return {"version": body.expected + 1}
