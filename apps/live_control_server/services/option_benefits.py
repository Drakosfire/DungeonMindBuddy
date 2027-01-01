"""Bind selected benefits without changing cached base tables or recorded lists."""

from functools import lru_cache
from hashlib import sha256
import json

from pydantic import BaseModel, PositiveInt, ValidationError

from . import attack_worker

PROGRAM = "f742f39c5687650431546f82ff5da01be95a08885b80649a47a4b698c22b500b"


class Unavailable(ValueError):
    def __init__(self):
        super().__init__(
            "Couldn’t verify feature benefits. Review the class choices and retry."
        )


class _Check(BaseModel, strict=True, extra="forbid"):
    axis: str
    modifier: str
    minimum: PositiveInt
    skills: list[str]
    bonus: int | None


class _Effect(BaseModel, strict=True, extra="forbid"):
    group: str
    track: str
    amount: PositiveInt
    check: _Check


class _Result(BaseModel, strict=True, extra="forbid"):
    effects: dict[str, _Effect]
    limits: dict[str, PositiveInt]


@lru_cache(maxsize=1)
def _effects(bundle):
    try:
        raw = (bundle / "option_contributions.json").read_bytes()
    except OSError as exc:
        raise Unavailable from exc
    if sha256(raw).hexdigest() != PROGRAM:
        raise Unavailable
    return json.loads(raw)["ports"]["option_contributions"]["effects"]


def retained_picks(owner, witnesses):
    """Only the observed local grant groups belong in a retained proposal."""
    from . import feature_choices

    before, after = witnesses.before, witnesses.after
    if before.picks != after.picks:
        raise Unavailable
    try:
        feature_choices.verify_program(before)
        feature_choices.verify_program(after)
    except feature_choices.Unverified as exc:
        raise Unavailable from exc
    terms = _effects(attack_worker.BUNDLE)
    for group, options in before.picks.items():
        for key in options:
            term = terms.get(key)
            if (
                not term
                or term["group"] != group
                or term["track"] != owner
                or not term.get("allowance")
            ):
                raise Unavailable
    return sorted(before.picks.items())


def apply(ranks, total, branches, record, scores, decisions, menus):
    """Augment only this view. Return the same context for worker roster validation."""
    if not record:
        return None
    due = {
        key: rule
        for key, rule in _effects(attack_worker.BUNDLE).items()
        if key in record.picks.get(rule["group"], ())
    }
    if not due:
        return None
    context = dict(
        branches=sorted(branches.items()),
        picks=sorted(record.picks.items()),
        scores=scores,
    )
    answer = attack_worker.ask(
        dict(rank_lookup=dict(ranks=ranks, total=total, contributions=context))
    )
    try:
        result = _Result.model_validate(answer)
    except ValidationError as exc:
        raise Unavailable from exc
    if result.effects.keys() != due.keys():
        raise Unavailable
    additions = {}
    for key, rule in due.items():
        effect = result.effects[key]
        check = effect.check
        decision = decisions.get(rule["group"])
        if (
            not decision
            or key not in (decision.selected or ())
            or effect.group != rule["group"]
            or effect.track != rule["track"]
            or effect.amount != rule["allowance"]["amount"]
            or check.model_dump(exclude={"bonus"}) != rule["check"]
            or (check.modifier in scores) != (check.bonus is not None)
            or (check.bonus is not None and check.bonus < check.minimum)
        ):
            raise Unavailable
        additions.setdefault(effect.track, []).append(
            dict(
                group=effect.group,
                option=key,
                label=decision.options[key],
                amount=effect.amount,
                check=check.model_dump(),
            )
        )
    if result.limits.keys() != additions.keys() or not additions.keys() <= menus.keys():
        raise Unavailable
    for owner, rows in additions.items():
        if result.limits[owner] != menus[owner]["cantrips"] + sum(
            r["amount"] for r in rows
        ):
            raise Unavailable
    for owner, rows in additions.items():
        menus[owner].update(cantrips=result.limits[owner], benefits=rows)
    return context
