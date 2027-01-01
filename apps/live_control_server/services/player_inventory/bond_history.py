"""Project the last explicit list at a known session boundary, never a benefit."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from . import active_items, intervals, references


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Result(_Record):
    outcome: Literal["begin", "end"]
    reason: str


class Decision(_Record):
    actor: active_items.Token
    campaign: str
    session: int = Field(gt=0)
    pins: dict[active_items.Token, active_items.Token]
    request: active_items.Observation
    result: Result
    recipient: Literal["unrestricted", "applies", "excluded", "unknown"]
    capacity: Literal["available", "already_active"]


class Undo(_Record):
    target: int = Field(gt=0)


def identity(scope, version, saved):
    return references.digest(
        [
            *scope.params(),
            version,
            saved.pc_id,
            saved.revision,
            str(saved.operation_id),
            saved.digest,
        ]
    )


def copies(items):
    """Bind physical instances to the exact reviews still visible to this reader."""
    pins = {}
    for item in items:
        ref = item.get("reference")
        if not ref or ref["requirement"] == "no_header_requirement":
            continue
        key = ref["instance"]
        if key in pins:
            return {}
        pins[key] = references.digest(
            [
                ref["source"],
                ref["evidence"],
                item["basis"],
                item["reviews"][-1]["version"],
            ]
        )
    return pins


def latest(rows, through=None):
    """Undo can only retract the last recorded decision at its own position."""
    stack = []
    for row in rows:
        if "bond_event" not in row:
            continue
        when = row["observation"]["session"]
        if through is not None and when > through:
            continue
        event = row["bond_event"]
        if isinstance(event, dict) and "target" in event:
            undo = Undo.model_validate(event)
            if (
                not stack
                or stack[-1]["version"] != undo.target
                or stack[-1]["observation"]["session"] != when
            ):
                raise ValueError("Unmatched attunement correction")
            stack.pop()
        else:
            if stack and when < stack[-1]["observation"]["session"]:
                raise ValueError("Unordered attunement history")
            stack.append(row)
    return stack[-1] if stack else None


def recorded(scope, version, saved, items, rows, campaign, through, relation="end"):
    """A dated GM report can suggest a selection. It cannot authorize a use."""
    if not campaign:
        return {}
    hold = {"attunement": {"review": True}}
    try:
        cutoff = through - 1 if through is not None and relation == "start" else through
        row = latest(rows, cutoff)
        if row is None:
            return {}
        event = Decision.model_validate(row["bond_event"])
        req = event.request
        before = set(req.active)
        focus = req.instance
        if (
            row["sheet_revision"] != saved.revision
            or event.actor != identity(scope, version, saved)
            or event.session != row["observation"]["session"]
            or event.campaign != campaign
            or (event.session == through and relation not in ("start", "end"))
            or not req.complete
            or len(before) != len(req.active)
            or req.check is None
            or set(event.pins) != before | {focus}
            or (event.capacity == "already_active") != (focus in before)
            or not intervals.supported(
                dict(
                    recipient=dict(decision=event.recipient),
                    capacity=dict(decision=event.capacity),
                ),
                req.check,
                event.result.outcome,
                event.result.reason,
                focus in before,
            )
        ):
            return hold
        current = copies(items)
        if any(current.get(k) != pin for k, pin in event.pins.items()):
            return hold
        if event.result.outcome == "begin":
            if req.check.intent != "begin" or focus in before:
                return hold
            after = before | {focus}
        else:
            if req.check.intent == "begin" or focus not in before:
                return hold
            after = before - {focus}
        return dict(
            attunement=dict(
                session=event.session,
                active=sorted(after),
                instance=focus,
                outcome=event.result.outcome,
                version=row["version"],
            )
        )
    except (ValidationError, ValueError, TypeError, KeyError):
        return hold
