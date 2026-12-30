"""Offer the released starting choices and verify each private witness before save."""

from hashlib import sha256
from itertools import permutations
import json

from application_state.errors import ApplicationStateConflictError
from application_state.player_sheets import StartingScores
from . import attack_worker
from .progression import _ATTRIBUTES

_PROGRAM = "4b2f46aa7e9de9463e34b7be0a52e77bf93f0fd06b44823206976fb56e660a90"
_AXES = list(_ATTRIBUTES.values())
_UNAVAILABLE = "Starting score rules unavailable. Retry or enter scores manually."


def options():
    try:
        raw = (attack_worker.BUNDLE / "starting_scores.json").read_bytes()
    except OSError:
        raise ValueError(_UNAVAILABLE) from None
    if sha256(raw).hexdigest() != _PROGRAM:
        raise ValueError(_UNAVAILABLE)
    data = json.loads(raw)["ports"]["allocation"]
    if set(_AXES) != data["axes"].keys():
        raise ValueError(_UNAVAILABLE)
    choices = sorted(
        {row for pattern in data["patterns"] for row in permutations(pattern)}
    )
    return dict(
        program=_PROGRAM,
        axes=_AXES,
        methods=data["methods"],
        domains={
            key: dict(
                label=domain["label"],
                adjustments=[
                    dict.fromkeys(_AXES, 0)
                    | dict(zip(domain["allowed"], row, strict=True))
                    for row in choices
                ],
            )
            for key, domain in data["domains"].items()
        },
    )


def _ask(query):
    try:
        result = attack_worker.ask({"starting_scores": query})
    except ApplicationStateConflictError:
        raise ValueError(_UNAVAILABLE) from None
    if result == {"status": "invalid"}:
        raise ValueError(
            "Check the scores, background increases and dice for this method."
        )
    if not isinstance(result, dict) or "status" in result:
        raise ValueError(_UNAVAILABLE)
    return result


def construct(entry: StartingScores):
    profile = options()
    domain = profile["domains"].get(entry.domain)
    if entry.program != profile["program"] or not domain:
        raise ValueError("Reopen the score builder and select a current background.")
    if entry.method == "roll":
        if not entry.rolls:
            raise ValueError("Enter the dice for each ability.")
        totals = _ask({"observations": entry.rolls}).get("totals")
        if (
            not isinstance(totals, list)
            or len(totals) != len(_AXES)
            or any(type(n) != int for n in totals)
        ):
            raise ValueError(_UNAVAILABLE)
        base = dict(zip(_AXES, totals, strict=True))
        if entry.base and entry.base != base:
            raise ValueError("The assigned scores do not match the dice.")
        entry = entry.model_copy(update={"base": base})
    result = _ask(entry.model_dump(mode="json", exclude={"program"}))
    scores = result.get("scores")
    left = result.get("remaining")
    if (
        not isinstance(scores, dict)
        or scores.keys() != set(_AXES)
        or any(type(n) != int or n < 0 for n in scores.values())
        or "remaining" not in result
        or (type(left) != int if entry.method == "budget" else left is not None)
    ):
        raise ValueError(_UNAVAILABLE)
    return dict(
        starting_scores=entry,
        abilities={k: scores[v] for k, v in _ATTRIBUTES.items()},
        background=domain["label"],
        remaining=left,
    )


def validate_starting(sheet):
    if sheet.starting_scores is None:
        return
    result = construct(sheet.starting_scores)
    if sheet.level != 1:
        # A later printed value may already include temporary or external changes.
        from .starting_skills import options as ranks

        try:
            if getattr(sheet, "class_path", None) is None:
                ranks(sheet.classes, sheet.level, sheet.background, ranked=True)
            else:
                # Validate the path itself in validate_choices on every write.
                from .starting_skills import context_for

                context_for(sheet.starting_class, sheet.background)
        except ValueError:
            raise ValueError(
                "Score history needs a supported class or recorded order and a matching background. "
                "Remove the starting assignment to save printed values."
            ) from None
    if sheet.background != result["background"] or (
        sheet.level == 1 and sheet.abilities != result["abilities"]
    ):
        raise ValueError("Reapply the starting scores or switch to manual entry.")
