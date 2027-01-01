"""Compare a complete, freshly observed set against the pinned sheet.

The accepted sheet is immutable. For a property that applies to a family
of rolls, ask for the incremental amount, never a guessed roll total.
"""

from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    ValidationError,
)

from .. import attack_worker
from . import capabilities

Token = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Name = Annotated[str, Field(min_length=1, max_length=128)]


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Observed(_Record):
    observed: dict[Token, dict[Name, StrictBool]]
    included: dict[Name, list[Token]]


class _Source(_Record):
    decision: Literal["inactive", "applies", "unknown"]
    missing: list[Name]
    proof: Token
    source: Name


class _Resolved(_Record):
    decision: Literal["resolved"]
    value: StrictInt
    base: StrictInt
    included: list[Token]
    sources: dict[Token, StrictInt]


class _Held(_Record):
    decision: Literal["held"]
    reason: Literal["basis", "observation"]


class _Reply(_Record):
    actor: Token
    hold: None
    copies: dict[Token, _Source]
    properties: dict[Name, _Resolved | _Held]


def options(active):
    """Only the installed factory can declare an observation or a property."""
    if not active:
        return {}
    data = capabilities.bundle()
    result = {}
    for row in active:
        k = row["source"]
        ports = data["programs"].get(k, {}).get("ports", {})
        terms = ports.get("item", {}).get("modifiers")
        if terms is None:
            return {}
        result[row["instance"]] = dict(
            observations=sorted(terms["requirements"]), properties=sorted(terms["add"])
        )
    return result


def compare(request, sheet, observed):
    offer = options(request["active"])
    if not offer or not request["complete"]:
        raise HTTPException(409, "Confirm the complete list of supported items first.")
    props = {p for row in offer.values() for p in row["properties"]}
    if (
        not observed.observed.keys() <= offer.keys()
        or any(
            not values.keys() <= set(offer[key]["observations"])
            for key, values in observed.observed.items()
        )
        or not observed.included.keys() <= props
        or any(
            len(set(ids)) != len(ids)
            or any(
                key not in offer or prop not in offer[key]["properties"] for key in ids
            )
            for prop, ids in observed.included.items()
        )
    ):
        raise HTTPException(422, "Choose observations for these active copies only.")
    basis = {}
    for prop, ids in observed.included.items():
        if prop == "armor_class":
            value = sheet.ac
            if type(value) is not int:
                continue
        else:
            # A delta from the printed bonus, independent of which roll is next.
            value = 0
        basis[prop] = dict(value=value, included=sorted(ids))
    active = [
        dict(row, observed=observed.observed.get(row["instance"], {}))
        for row in request["active"]
    ]
    actor_fields = {
        k: request[k] for k in ("actor", "ranks", "total", "branches", "complete")
    }
    raw = attack_worker.ask(
        dict(item_modifiers=dict(**actor_fields, active=active, basis=basis))
    )
    error = HTTPException(
        503, "Couldn’t verify these item bonuses. Reopen the sheet and try again."
    )
    if not isinstance(raw, dict) or raw.get("actor") != request["actor"]:
        raise error
    if raw.get("hold") in ("capacity", "eligibility", "incomplete", "unsupported"):
        return dict(hold=raw["hold"])
    try:
        reply = _Reply.model_validate(raw)
    except ValidationError:
        raise error from None
    if reply.copies.keys() != offer.keys():
        raise error
    expected = set(basis)
    data = capabilities.bundle()
    for item in active:
        key = item["instance"]
        witness = reply.copies[key]
        conditions = data["programs"][item["source"]]["ports"]["item"]["modifiers"][
            "requirements"
        ]
        provided = item["observed"]
        absent = sorted(conditions.keys() - provided.keys())
        contradicted = any(conditions[k] != v for k, v in provided.items())
        if (
            witness.source != item["source"]
            or witness.proof != data["proof"][item["source"]]
            or (witness.decision == "inactive") != contradicted
            or witness.missing != ([] if contradicted else absent)
            or bool(witness.missing) != (witness.decision == "unknown")
        ):
            raise error
        if witness.decision != "inactive":
            expected.update(offer[key]["properties"])
    if reply.properties.keys() != expected:
        raise error
    for prop, result in reply.properties.items():
        if result.decision != "resolved":
            continue
        relevant = {
            k
            for k, v in reply.copies.items()
            if prop in offer[k]["properties"] and v.decision != "inactive"
        }
        if (
            basis.get(prop) != dict(value=result.base, included=result.included)
            or result.sources.keys() != relevant
            or any(reply.copies[k].decision != "applies" for k in relevant)
            or not set(result.included) <= relevant
            or any(
                data["programs"][reply.copies[k].source]["ports"]["item"]["modifiers"][
                    "add"
                ][prop]
                != amount
                for k, amount in result.sources.items()
            )
            or result.value - result.base
            != sum(v for k, v in result.sources.items() if k not in result.included)
        ):
            raise error
    return dict(
        copies={
            k: v.model_dump(exclude={"source", "proof"})
            for k, v in reply.copies.items()
        },
        properties={k: v.model_dump() for k, v in reply.properties.items()},
    )
