"""Bind a single advisory interval to the same reviewed copy as the slot check."""

from functools import cache
from hashlib import sha256
import json
from typing import Annotated, Literal, Self

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from .. import attack_worker
from . import references

PIN = "f86d098494182e5cf1b6c6c55ee95f695810d5137ed19286036fc0b856482e74"
Amount = Annotated[StrictInt, Field(ge=0, le=2**53 - 1)]


class _Facts(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Focus(_Facts):
    start_points: Amount | None = None
    minutes: Amount | None = None
    qualifying_activity: bool | None = None
    interruptions: list[str] | None = None
    contact: bool | None = None
    used_for_inspection: bool | None = None


class Separation(_Facts):
    min_feet: Amount
    continuous_minutes: Amount


class Check(_Facts):
    intent: Literal["begin", "observe", "release"]
    dead: bool | None = None
    # A reported change of owner needs independent identity evidence.
    no_replacement: bool | None = None
    separation: Separation | None = None
    blocked: bool | None = None
    rest: Focus | None = None

    @model_validator(mode="after")
    def compatible(self) -> Self:
        if self.no_replacement is False:
            raise ValueError("Replacement requires a separately verified actor.")
        if self.intent == "observe" and self.rest is not None:
            raise ValueError("Only a focused check takes a rest.")
        if self.intent != "release" and self.blocked is not None:
            raise ValueError("Only voluntary release checks for a block.")
        if self.intent == "begin" and self.separation is not None:
            raise ValueError("Separation applies to an existing bond.")
        return self


@cache
def _policy():
    try:
        raw = (attack_worker.BUNDLE / "instance_lifecycle.json").read_bytes()
        if sha256(raw).hexdigest() == PIN:
            return json.loads(raw)["ports"]["instance_lifecycle"]
    except OSError:
        pass
    raise HTTPException(503, "Check the installed item rules.")


# Response vocabulary by intent. Only RulesEngine decides which outcome applies.
_PAIRS = {
    "begin": {
        "begin": {"begin"},
        "blocked": {"recipient", "capacity", "interrupt", "interval", "begin"},
        "unknown": {"recipient", "capacity", "replace", "interval", "begin"},
    },
    "observe": {"retain": {"terminate"}, "unknown": {"terminate"}},
    "release": {
        "blocked": {"block", "interrupt", "interval"},
        "unknown": {"terminate", "block", "interval"},
    },
}


def _supported(answer, check, decision, reason):
    """Require corresponding observations and embedded witnesses, never compute thresholds."""
    if not isinstance(answer, dict):
        return False
    recipient, capacity = answer.get("recipient"), answer.get("capacity")
    if not isinstance(recipient, dict) or not isinstance(capacity, dict):
        return False
    who = recipient.get("decision")
    if who not in ("unrestricted", "applies", "excluded", "unknown"):
        return False
    if reason == "death":
        return check.dead is True
    if reason == "prerequisite":
        return who == "excluded"
    if reason == "separation":
        return check.separation is not None
    if decision == "blocked":
        match reason:
            case "interrupt":
                return bool(check.rest and check.rest.interruptions)
            case "block":
                return check.blocked is True
            case "capacity":
                return capacity.get("decision") in ("copy_limit", "total_limit")
            case "recipient":
                return check.dead is True or who == "excluded"
            case "begin":
                return bool(
                    check.rest
                    and (
                        check.rest.contact is False
                        or check.rest.used_for_inspection is True
                    )
                )
            case "interval":
                return check.rest is not None
    if decision not in ("begin", "retain", "end"):
        return True
    if (
        check.dead is not False
        or not check.no_replacement
        or who not in ("unrestricted", "applies")
    ):
        return False
    if decision != "begin" and check.separation is None:
        return False
    if decision == "retain":
        return True
    rest = check.rest
    if (
        not rest
        or rest.interruptions != []
        or rest.qualifying_activity is not True
        or rest.minutes is None
        or rest.start_points is None
    ):
        return False
    if reason == "release":
        return check.blocked is False
    return (
        capacity.get("decision") == "available"
        and rest.contact is True
        and rest.used_for_inspection is False
    )


def supported(answer, check, decision, reason, active):
    intent = check.intent
    allowed = _PAIRS[intent].get(decision, set())
    if decision == "end" and active:
        allowed = {"death", "prerequisite", "separation"}
        if intent == "release":
            allowed.add("release")
    return reason in allowed and _supported(answer, check, decision, reason)


def evaluate(check, snapshot, view):
    policy = _policy()
    intent = check.intent
    key = snapshot["instance"]
    active = any(row["instance"] == key for row in snapshot["active"])
    if active == (intent == "begin"):
        raise HTTPException(422, "Check whether this copy is already attuned.")
    request = check.model_dump(exclude={"no_replacement", "rest"})
    if check.no_replacement:
        request["replacements"] = []
    interval = None
    if check.rest is not None:
        interruptions = check.rest.interruptions
        if interruptions is not None and (
            len(set(interruptions)) != len(interruptions)
            or not set(interruptions) <= set(policy["interval"]["interruptions"])
        ):
            raise HTTPException(422, "Check the interruption type.")
        # Correlates this observation only. Never an event ID or a clock advance.
        interval = references.digest([view, snapshot, check.model_dump()])
        request["rest"] = dict(
            **check.rest.model_dump(),
            id=interval,
            actor=snapshot["actor"],
            focus=[key],
            clock=policy["clock"],
        )
    result = attack_worker.ask(
        dict(instance_lifecycle=dict(snapshot=snapshot, **request))
    )
    error = HTTPException(503, "Couldn’t check attunement. Try again.")
    if not isinstance(result, dict) or set(result) != {
        "snapshot",
        "decision",
        "reason",
        "rule",
        "interval",
    }:
        raise error
    decision, reason = result["decision"], result["reason"]
    if not isinstance(decision, str) or not isinstance(reason, str):
        raise error
    source = (
        "terminate" if reason in {"death", "prerequisite", "separation"} else reason
    )
    if (
        result["interval"] != interval
        or result["rule"] != policy["sources"].get(source)
        or not supported(result["snapshot"], check, decision, reason, active)
    ):
        raise error
    return result["snapshot"], dict(outcome=decision, reason=reason)
