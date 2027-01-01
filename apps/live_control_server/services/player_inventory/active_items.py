"""One unsaved comparison of observed active copies at a pinned inventory view."""

from collections import Counter
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    ValidationError,
    model_validator,
)

from .. import attack_worker
from . import benefits as item_benefits
from . import earned, intervals, recipient, references

Token = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    view: Token
    instance: Token
    active: list[Token]
    complete: StrictBool
    check: intervals.Check | None = None
    benefits: item_benefits.Observed | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    @model_validator(mode="after")
    def disjoint(self):
        if self.benefits is not None and (
            self.check is not None
            or not self.complete
            or self.instance not in self.active
        ):
            raise ValueError(
                "Confirm the active copy separately from a rest or release."
            )
        return self


class _Capacity(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    decision: Literal[
        "unknown", "already_active", "available", "copy_limit", "total_limit"
    ]
    rule: str
    domain: str
    via: str | None
    total: StrictInt | None
    per_definition: StrictInt
    occupied: StrictInt
    copies: StrictInt
    complete: StrictBool


def _stale():
    raise HTTPException(
        409, "Inventory changed. Refresh the sheet and select the active items again."
    )


def compare(
    scope,
    version,
    principal,
    saved,
    items,
    *,
    campaign,
    session,
    position,
    observation=None,
    evidence=None,
):
    """Use only references projected by the authorized reader, never client definitions."""
    refs = {}
    ledger = []
    for item in items:
        ref = item.get("reference")
        if not ref or ref["requirement"] == "no_header_requirement":
            continue
        instance = ref["instance"]
        if instance in refs:
            if observation is None:
                return {}
            _stale()
        refs[instance] = ref
        ledger.append(
            (
                instance,
                ref["source"],
                ref["evidence"],
                item["basis"],
                item["reviews"][-1]["version"],
            )
        )
    if not refs or not campaign or type(session) is not int or session < 1:
        if observation is None:
            return {}
        _stale()

    actor = references.digest(
        [
            *scope.params(),
            version,
            saved.pc_id,
            saved.revision,
            str(saved.operation_id),
            saved.digest,
        ]
    )
    view = references.digest([actor, campaign, session, position, sorted(ledger)])
    if observation is None:
        return dict(active_view=view)

    ids = observation.active
    key = observation.instance
    if (
        observation.view != view
        or key not in refs
        or len(set(ids)) != len(ids)
        or not set(ids) <= refs.keys()
    ):
        _stale()
    ranks = recipient._printed(scope, principal, saved)
    if not ranks:
        return dict(decision="unverified")
    choice = refs[key]
    active = [dict(instance=i, source=refs[i]["source"]) for i in sorted(ids)]
    facts, labels = earned.collect(
        choice, ranks, saved.sheet, [row for row in active if row["instance"] != key]
    )
    request = dict(
        actor=actor,
        instance=key,
        source=choice["source"],
        active=active,
        complete=observation.complete,
        ranks=sorted(ranks.items()),
        total=saved.sheet.level,
        branches=sorted((earned.branches(saved.sheet) or {}).items()),
        facts=facts,
    )
    extra = {}
    if observation.check is None:
        result = attack_worker.ask(dict(instance_limits=request))
    else:
        result, extra["check"] = intervals.evaluate(observation.check, request, view)
    error = HTTPException(503, "Couldn’t check item capacity. Try again.")
    if not isinstance(result, dict) or result.get("instance") != key:
        raise error
    match = result.get("recipient")
    if not isinstance(match, dict) or (
        match.get("actor"),
        match.get("source"),
        match.get("evidence"),
    ) != (actor, choice["source"], choice["evidence"]):
        raise error
    if choice["requirement"] == "restricted":
        extra.update(earned.witness(match, labels, ranks))
    try:
        cap = _Capacity.model_validate(result.get("capacity"))
    except ValidationError:
        raise error from None
    counts = Counter(refs[i]["source"] for i in ids)
    if (
        cap.occupied != len(ids)
        or cap.complete != observation.complete
        or cap.copies != counts[choice["source"]]
        or (cap.decision == "already_active") != (key in ids)
        or cap.per_definition < 1
        or (cap.total is not None and cap.total < cap.per_definition)
        or (cap.decision == "copy_limit" and cap.copies < cap.per_definition)
        or (
            cap.decision == "total_limit"
            and (not ids or (cap.total is not None and cap.occupied < cap.total))
        )
        or cap.decision == "available"
        and (
            not cap.complete
            or cap.total is None
            or cap.occupied >= cap.total
            or cap.copies >= cap.per_definition
            or any(n > cap.per_definition for n in counts.values())
        )
    ):
        raise error
    if observation.benefits is not None:
        extra["benefits"] = item_benefits.compare(
            request, saved.sheet, observation.benefits
        )
    elif key in ids and observation.complete and observation.check is None:
        if options := item_benefits.options(active):
            extra["benefit_options"] = options
    if evidence is not None:
        evidence["recipient"] = match.get("decision")
    return dict(
        decision=cap.decision,
        occupied=cap.occupied,
        total=cap.total,
        complete=cap.complete,
        **extra,
    )
