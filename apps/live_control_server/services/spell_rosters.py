"""Compare recorded source choices only. Never add to accepted spell evidence."""

from functools import lru_cache
from hashlib import sha256
from application_state.errors import ApplicationStateConflictError
from . import attack_worker, feature_choices, option_benefits
from .action_economy import ranks_for
from .progression import _Unsupported, _selection, _capacity, _project_windows, _observed

_PROGRAM = "8b38556ef0b39b51baad100d73debb2b3ce9ff90009ee76b731c825bfedb680d"


@lru_cache(maxsize=1)
def _pinned(bundle):
    return sha256((bundle / "progression.json").read_bytes()).hexdigest() == _PROGRAM


def sources(classes, level):
    ranks = ranks_for(dict(classes=classes, level=level))
    if not ranks or level is None:
        raise ValueError("Enter the level of each class before choosing spells.")
    keys = tuple(sorted(ranks.items()))
    try:
        if not _pinned(attack_worker.BUNDLE):
            raise _Unsupported
        pools = _capacity(keys, level)
        owners = (
            set(pools.shared.owners if pools.shared else []) | pools.independent.keys()
        )
        choices = _selection(keys, level, frozenset(owners)) if owners else {}
    except (OSError, _Unsupported):
        raise ValueError(
            "Class lists unavailable. Check the classes and levels."
        ) from None
    return keys, choices


def _qualified(keys, level, choices, sheet):
    if sheet is None or not sheet.feature_choices:
        return choices, None
    try:
        milestones = _observed(keys, level, sheet, saving=True)
        decisions = feature_choices.resolve(
            keys, level, sheet.subclasses, milestones, sheet.feature_choices
        )
    except (_Unsupported, feature_choices.Unverified) as exc:
        raise option_benefits.Unavailable from exc
    local = {k: dict(v) for k, v in choices.items()}
    context = option_benefits.apply(
        keys, level, sheet.subclasses, sheet.feature_choices, {}, decisions, local
    )
    return local, context


def comparison(sheet):
    if not sheet.spell_rosters:
        return {}
    keys, choices = sources(sheet.classes, sheet.level)
    base = choices
    choices, context = _qualified(keys, sheet.level, choices, sheet)
    result = {}
    for owner, pick in sheet.spell_rosters.items():
        if (
            owner not in choices
            or pick.program != _PROGRAM
            or pick.rank != dict(keys)[owner]
        ):
            raise ValueError("Review the spell lists after changing classes or levels.")
        selected = dict(selected=pick.prepared)
        if pick.collection is not None:
            selected["collection"] = pick.collection
        roster = dict(source=owner, cantrips=pick.cantrips, prepared=selected)
        request = dict(roster=roster)
        # Earlier revisions could record only the printed count. Verify that exact
        # observation under its original contract and disclose the unfilled choice.
        unfilled = bool(choices[owner].get("benefits")) and len(pick.cantrips) == base[owner]["cantrips"]
        if context and not unfilled:
            request = dict(contributions=dict(context, roster=roster))
        answer = attack_worker.ask(
            dict(rank_lookup=dict(ranks=keys, total=sheet.level, **request))
        )
        if answer == {"status": "invalid"}:
            raise ValueError(
                f"Check {owner.title()} spell counts, choices and book evidence."
            )
        menu = base[owner] if unfilled else choices[owner]
        by_id = menu["identified"]
        # Match every returned identity, name and tier to the sealed menu.
        # A refusal, stale worker or partial reply must never publish a subset.
        needs_book = any(row[2] == "collection" for row in by_id.values())
        # Positive evidence may cover more than the current preparation.
        # Never infer membership from eligibility, including level gains.
        observed = set(pick.collection or [])
        if (
            needs_book != (pick.collection is not None)
            or len(observed) != len(pick.collection or [])
            or (needs_book and not set(pick.prepared) <= observed)
            or any(k not in by_id or by_id[k][2] != "collection" for k in observed)
        ):
            raise ValueError("Check the recorded book spells and the prepared subset.")
        expected = {"source": owner}
        for field in ("cantrips", "prepared"):
            ids = getattr(pick, field)
            if (
                len(set(ids)) != len(ids)
                or len(ids) != menu[field]
                or not by_id.keys() >= set(ids)
            ):
                raise ValueError("Incomplete spell list.")
            role = (
                "cantrip"
                if field == "cantrips"
                else ("collection" if needs_book else "ordinary")
            )
            if any(by_id[k][2] != role for k in ids):
                raise ValueError("Check the source and level for each spell.")
            expected[field] = [
                dict(id=k, label=by_id[k][0], tier=by_id[k][1]) for k in sorted(ids)
            ]
        if answer != expected or any(
            type(row["tier"]) is not int
            for field in ("cantrips", "prepared")
            for row in answer[field]
        ):
            raise ValueError("Spell list comparison unavailable. Retry.")
        result[owner] = {
            field: sorted([row["label"] for row in expected[field]])
            for field in ("cantrips", "prepared")
        }
        if unfilled:
            result[owner]["unfilled_cantrips"] = choices[owner]["cantrips"] - menu["cantrips"]
        extra = observed.difference(pick.prepared)
        if extra:
            result[owner]["unprepared"] = sorted(by_id[k][0] for k in extra)
    return {"spell_rosters": result}


def menu(classes, level, sheet=None):
    keys, choices = sources(classes, level)
    choices, _ = _qualified(keys, level, choices, sheet)
    sources_by_owner = {}
    for owner, options in choices.items():
        available = [
            dict(id=key, label=label, tier=tier)
            for key, (label, tier, state) in options["identified"].items()
            if state in ("cantrip", "ordinary", "collection")
        ]
        sources_by_owner[owner] = dict(
            rank=dict(keys)[owner],
            cantrips=options["cantrips"],
            prepared=options["prepared"],
            book=any(row[2] == "collection" for row in options["identified"].values()),
            options=sorted(available, key=lambda item: (item["tier"], item["label"])),
        )
        if options.get("benefits"):
            sources_by_owner[owner]["benefits"] = options["benefits"]
    _project_windows(keys, level, sources_by_owner)
    return dict(program=_PROGRAM, sources=sources_by_owner)


def validate(sheet):
    try:
        comparison(sheet)
    except ApplicationStateConflictError:
        raise ValueError(
            "Spell lists unavailable. Retry or clear the choices."
        ) from None


def compare_change(request):
    """Read-only comparison. Both observations and the event are explicit."""
    owner = request.owner
    keys, choices = sources(request.classes, request.level)
    current = dict(keys).get(owner)
    old, new = request.before, request.after
    if (
        owner not in choices
        or old.program != _PROGRAM
        or new.program != _PROGRAM
        or new.rank != current
        or old.rank != current - int(request.moment == "advance")
    ):
        raise ValueError("Compare one class at the same level or one level higher.")

    retained = request.retained
    picks = option_benefits.retained_picks(owner, retained) if retained else None
    if picks and not choices[owner]["cantrips"]:
        raise option_benefits.Unavailable

    def prepared(pick):
        observed = {"selected": pick.prepared}
        if pick.collection is not None:
            observed["collection"] = pick.collection
        return observed

    def compare(field, before, after):
        query = dict(source=owner, moment=request.moment, before=before, after=after)
        lookup = dict(ranks=keys, total=request.level)
        if picks and field == "free_proposal":
            lookup["contributions"] = dict(branches=[], scores={}, picks=picks, retained_change=query)
        else:
            lookup[field] = query
        answer = attack_worker.ask(dict(rank_lookup=lookup))
        if answer == {"status": "invalid"}:
            raise ValueError("Check both spell lists and their class levels.")
        removed = len(set(before["selected"]) - set(after["selected"]))
        growth = len(after["selected"]) - len(before["selected"])
        if (
            not isinstance(answer, dict)
            or set(answer) != {"removed", "growth", "allowance", "within_limit"}
            or any(
                type(answer[k]) is not int or answer[k] < 0
                for k in ("removed", "growth", "allowance")
            )
            or answer["allowance"] > len(before["selected"])
            or answer["removed"] != removed
            or answer["growth"] != growth
            or answer["within_limit"] is not (removed <= answer["allowance"])
        ):
            raise ValueError("Spell comparison unavailable. Retry.")
        return answer

    result = {"prepared": compare("proposal", prepared(old), prepared(new))}
    if choices[owner]["cantrips"]:
        result["cantrips"] = compare(
            "free_proposal", {"selected": old.cantrips}, {"selected": new.cantrips}
        )
    elif old.cantrips or new.cantrips:
        raise ValueError("Leave separate cantrip grants out of the class list.")
    return result
