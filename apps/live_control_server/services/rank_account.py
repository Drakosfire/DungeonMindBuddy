"""Verified addresses for independent balances. No current balance is cached."""

from functools import lru_cache
from hashlib import sha256
import json
from typing import Literal

from pydantic import BaseModel, Field, PositiveInt, ValidationError

from . import attack_worker, progression

PIN = "88c327a5fb16dea87e4699f1bf57e874385bf8ddeedc6c0c3b7cacdb6a76cb83"


class Account(BaseModel, strict=True, extra="forbid", frozen=True):
    resource: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    tier: PositiveInt
    capacity: PositiveInt
    recover: dict[str, Literal["full"]]
    restored: PositiveInt | None


@lru_cache(maxsize=1)
def _terms(bundle):
    try:
        raw = (bundle / "ranked_accounts.json").read_bytes()
    except OSError as exc:
        raise progression._Unsupported from exc
    if sha256(raw).hexdigest() != PIN:
        raise progression._Unsupported
    return json.loads(raw)["ports"]["ranked_accounts"]["independent"]


# The persisted pool predates ranked accounts. Translate only its wire
# address and the printed slot qualifier. The worker owns eligibility,
# tier, capacity and refresh. Shared receipts must never be reclassified.
_RECEIPTS = {("warlock", "pact_magic"): "pact"}
_QUALIFIERS = {"pact": "Pact"}


def qualifier(pool):
    return _QUALIFIERS.get(pool)


def address(owner, resource):
    # A tier is a property of the current rank. Advancing it cannot open
    # a new account or claim an older, ambiguous shared receipt.
    return _RECEIPTS.get((owner, resource), f"rank:{owner}:{resource}")


def funding_address(key):
    resource, sep, tier = key.partition(":")
    if not sep or not tier.isdigit():
        return key
    if resource == "slot":
        return key
    owners = [
        owner
        for owner, terms in _terms(attack_worker.BUNDLE).items()
        if terms["resource"] == resource
    ]
    if len(owners) != 1:
        raise progression._Unsupported
    return address(owners[0], resource)


@lru_cache(maxsize=256)
def lookup(owner, rank, occurrence=None):
    ranks = ((owner, rank),)
    capacity = progression._capacity(ranks, rank)
    request = {} if occurrence is None else {"occurrence": occurrence}
    reply = attack_worker.ask(
        {"rank_lookup": dict(ranks=ranks, total=rank, accounts=request)}
    )
    if not isinstance(reply, dict) or set(reply) != {owner}:
        raise progression._Unsupported
    try:
        account = Account.model_validate(reply[owner])
    except ValidationError as exc:
        raise progression._Unsupported from exc
    if (
        capacity.shared is not None
        or capacity.independent != {owner: [account.tier, account.capacity]}
        or _terms(attack_worker.BUNDLE).get(owner)
        != dict(resource=account.resource, recover=account.recover)
        or account.restored
        != (account.capacity if occurrence in account.recover else None)
    ):
        raise progression._Unsupported
    return account
