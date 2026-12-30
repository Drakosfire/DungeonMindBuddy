"""Present earned adjustments. Eligibility and totals must come from the same replay."""

from hashlib import sha256
from itertools import permutations
import json

from . import attack_worker, starting_scores
from .progression import _ATTRIBUTES

_PROGRAM = "dd51ebdbcbc5f747e7642230102c9cd3e0106437192c40d0a6189ae3277866d3"
_SHORT = {v: k for k, v in _ATTRIBUTES.items()}
_UNAVAILABLE = "Score history unavailable. Retry or keep the printed scores."
_REVIEW = "Review the starting assignment and each earned increase."


def active(sheet):
    return (
        sheet.level is not None
        and sheet.level > 1
        and sheet.starting_scores is not None
    )


def _profile(pin):
    try:
        raw = (attack_worker.BUNDLE / "advances.json").read_bytes()
    except OSError:
        raise ValueError(_UNAVAILABLE) from None
    if sha256(raw).hexdigest() != _PROGRAM:
        raise ValueError(_UNAVAILABLE)
    port = json.loads(raw)["ports"]["advances"]
    if port["allocation"] != starting_scores._PROGRAM or port["elections"] != pin:
        raise ValueError(_UNAVAILABLE)
    return port


def _short(row):
    if (
        type(row) is not dict
        or not row
        or not row.keys() <= _SHORT.keys()
        or any(type(n) is not int for n in row.values())
    ):
        raise ValueError(_UNAVAILABLE)
    return {_SHORT[k]: v for k, v in row.items()}


def _scores(row):
    result = _short(row)
    if result.keys() != _ATTRIBUTES.keys():
        raise ValueError(_UNAVAILABLE)
    return result


def _choices(option, rule):
    if option.get("allocation") != rule:
        raise ValueError(_UNAVAILABLE)
    if not rule:
        return {}
    actions = [
        _short(dict(zip(combo, shape, strict=True)))
        for shape in rule["patterns"]
        for combo in permutations(rule["allowed"], len(shape))
    ]
    distinct = {tuple(sorted(a.items())) for a in actions}
    return dict(increases=[dict(a) for a in sorted(distinct)], cap=rule["cap"])


def _growth(data, gains):
    # Verify the returned trace against the observations, without evaluating rules.
    pools = data["pools"]
    if type(pools) is not dict or len(pools) != 1:
        raise ValueError
    ((faces, count),) = pools.items()
    if (
        type(faces) is not str
        or not 1 <= len(faces) <= 5
        or not faces.isascii()
        or not faces.isdecimal()
        or faces.startswith("0")
        or int(faces) > 65535
        or type(count) is not int
        or count != len(gains) + 1  # The admitted profile earns one unit per level.
        or any(n != "fixed" and n > int(faces) for n in gains)
    ):
        raise ValueError
    if data["base"] is None:
        if (
            set(data) != {"pools", "base", "hold"}
            or data["hold"] != "fixed_below_minimum"
            or "fixed" not in gains
        ):
            raise ValueError
        return data
    if set(data) != {"pools", "base", "history"} or type(data["base"]) is not int:
        raise ValueError
    previous = None
    for rank, (row, _) in enumerate(zip(data["history"], gains, strict=True), 2):
        if (
            type(row) is not list
            or len(row) != 4
            or any(type(n) is not int for n in row)
        ):
            raise ValueError
        level, added, credit, total = row
        if level != rank or added < 1 or credit < 0 or total < 1:
            raise ValueError
        if (previous is None and total <= added + credit) or (
            previous is not None and total != previous + added + credit
        ):
            raise ValueError
        previous = total
    if previous != data["base"]:
        raise ValueError
    return data


def replay(sheet, query, picks, pin):
    if query["observations"] or sheet.starting_scores.domain != query["background"]:
        raise ValueError(_REVIEW)
    port = _profile(pin)
    entry = starting_scores.construct(sheet.starting_scores)["starting_scores"]
    steps = [
        [
            chosen,
            {_ATTRIBUTES[k]: v for k, v in pick.increase.items()}
            if pick.increase
            else None,
        ]
        for chosen, pick in zip(query["chosen"], picks, strict=True)
    ]
    gains = sheet.elective_choices.gains if sheet.elective_choices else None
    response = attack_worker.ask(
        {
            "score_history": dict(
                owner=query["owner"],
                level=query["level"],
                branch=query["branch"],
                lineage=query["lineage"],
                starting=entry.model_dump(mode="json", exclude={"program"}),
                steps=steps,
                **({"gains": gains} if gains is not None else {}),
            )
        }
    )
    if response == {"status": "invalid"}:
        if gains is not None:
            raise ValueError("Check each HP roll and finish the choices for this level.")
        raise ValueError(_REVIEW)
    try:
        extra = {}
        if gains is not None:
            if (
                len(gains) != sheet.level - 1
                or response["eligibility"]["complete"] is not True
            ):
                raise ValueError
            extra["growth"] = _growth(response["growth"], gains)
        if type(response) is not dict or set(response) - extra.keys() != {
            "scores",
            "changes",
            "eligibility",
            "modifiers",
        }:
            raise ValueError(_UNAVAILABLE)
        result = response["eligibility"]
        allowed = result.get("next", {}).get("allowed", {})
        options = {
            k: _choices(v, port["rules"].get(port["selected"].get(k)))
            for k, v in allowed.items()
        }
        effects = []
        labels = _labels(port)
        requested = {
            (p.source, p.rank): (p.choice, p.increase) for p in picks if p.increase
        }
        for change in response["changes"]:
            source, rank = change["source"], change["rank"]
            if type(rank) is not int or not 0 <= rank <= sheet.level:
                raise ValueError(_UNAVAILABLE)
            delta = _short(change["delta"])
            if "choice" in change:
                if requested.pop((source, rank)) != (change["choice"], delta):
                    raise ValueError(_UNAVAILABLE)
                title = None
            else:
                title = labels[source]
            effects.append(
                dict(
                    rank=rank,
                    label=title,
                    increase=delta,
                    scores=_scores(change["scores"]),
                )
            )
        values = _scores(response["scores"])
        if requested or (effects and effects[-1]["scores"] != values):
            raise ValueError(_UNAVAILABLE)
        return (
            result,
            options,
            dict(
                scores=values,
                modifiers=_scores(response["modifiers"]),
                changes=effects,
                **extra,
            ),
        )
    except (KeyError, TypeError, AttributeError, IndexError, ValueError):
        raise ValueError(_UNAVAILABLE) from None


def _labels(port):
    return {k: v["label"] for k, v in port["scheduled"].items()}
