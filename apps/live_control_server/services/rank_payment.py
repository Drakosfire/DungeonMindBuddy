"""Match worker-approved choices with class schedules and the printed page."""

from pydantic import BaseModel, PositiveInt, ValidationError

from . import paid_slots, progression, rank_account
from .character_binding import Gap


class Option(BaseModel, strict=True, extra="forbid", frozen=True):
    owner: str | None
    tier: PositiveInt
    capacity: PositiveInt


def _check_page(fields, page, shared, account, independent):
    # A page has only one header per tier. Check a complete printed
    # schedule. Neither a blank header nor its circles establish a balance.
    printed = paid_slots.capacities(
        fields, page, {"slots": range(1, 10), "payment_account": account}
    )
    name = rank_account.qualifier(account)
    marked = {
        level
        for level in printed
        if name
        and name.casefold()
        in fields.field(f"spellSlotHeader{level}", page).text.casefold().split()
    }
    if marked:
        if marked != independent.keys():
            raise Gap("Check the marked slot level")
        rest = {level: n for level, n in printed.items() if level not in marked}
        if any(printed[k] != n for k, n in independent.items()) or (
            rest and rest != shared
        ):
            raise Gap("Check both printed schedules")
    elif printed != (shared or independent):
        raise Gap("Check the printed slot schedule")


def options(fields, page, ranks, schedule, minimum, tiers, payments):
    """Keep worker directionality. The page and ranks can only veto a route."""
    bound = rank_account.from_ranks(ranks, sum(ranks.values()))
    if schedule != progression._capacity(
        tuple(sorted(ranks.items())), sum(ranks.values())
    ):
        raise Gap("Check the class schedule")
    if not bound or not isinstance(payments, list) or not payments:
        raise Gap("Check the separate spell accounts")
    account = rank_account.address(bound.owner, bound.terms.resource)
    independent = {bound.terms.tier: bound.terms.capacity}
    shared = {}
    if isinstance(schedule.shared, progression._Shared):
        shared = {i: n for i, n in enumerate(schedule.shared.counts, 1) if n}
    _check_page(fields, page, shared, account, independent)
    result = {}
    for row in payments:
        try:
            item = Option.model_validate(row)
        except ValidationError as exc:
            raise Gap("Check the payment option") from exc
        if item.owner is None:
            address, caps = f"slot:{item.tier}", shared
        elif item.owner == bound.owner:
            address, caps = account, independent
        else:
            raise Gap("Check the payment owner")
        if (
            address in result
            or item.tier < minimum
            or item.tier not in tiers
            or caps.get(item.tier) != item.capacity
        ):
            raise Gap("Check the payment schedule")
        result[address] = (item.tier, item.capacity)
    return result
