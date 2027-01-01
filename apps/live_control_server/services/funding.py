"""Bind accepted, revision-pinned sheets to reviewed funding terms."""

from copy import deepcopy
from functools import cache
from hashlib import sha256
import json
from typing import Literal
from uuid import UUID
from pydantic import Field
from application_state.combat_encounters.placement import Closed
from application_state.combat_encounters.types import PoolReceipt, FundingEvent
from application_state.unit_of_work import checked_unit_of_work
from application_state.errors import ApplicationStateConflictError as Conflict
from scripts.combat_actor_snapshot import digest
from . import (
    action_economy,
    attack_worker,
    character_storage,
    character_binding,
    live_pool,
    paid_slots,
    progression,
    rank_account,
    cast_commit,
)

from . import funded_actions as actions

PIN = (attack_worker.BUNDLE / "funding.sha256").read_text().strip()


class Use(Closed):
    revision: int = Field(strict=True, gt=0)
    actor: str = Field(min_length=1, max_length=128)
    cast: UUID
    funding: str = Field(pattern=r"^[a-f0-9]{64}$")
    choice: str | None = Field(None, pattern=r"^[a-f0-9]{64}$")
    occurrence: str | None = Field(None, min_length=1, max_length=64)
    correct: str | None = Field(None, min_length=1, max_length=80)
    remaining: int | None = Field(None, strict=True, ge=0, le=999)
    face: int | None = Field(None, strict=True, ge=1, le=100)
    elapsed: int | None = Field(None, strict=True, ge=1)
    clear: Literal[True] | None = None
    facts: actions.Inputs | None = Field(None, exclude_if=lambda v: v is None)
    commit: Literal[True]

    @property
    def direction(self):
        return None

    @property
    def targets(self):
        if (
            self.facts
            and self.facts.target
            and (self.facts.face is not None or self.facts.total is not None)
        ):
            return [self.facts.target]
        return [self.actor] if self.face is not None else []


def check(ok, msg="Reopen the sheet to check uses. Nothing was spent."):
    if not ok:
        raise Conflict(msg)


@cache
def release():
    raw = (attack_worker.BUNDLE / "funding.json").read_bytes()
    check(sha256(raw).hexdigest() == PIN)
    data = json.loads(raw)
    return (
        data["predicates"],
        data["program"]["ports"]["funding"],
        data.get("selected", {}),
    )


class _QuoteUnavailable(Conflict):
    pass


def _lookup(data):
    try:
        return attack_worker.ask(data)
    except Conflict as exc:
        raise _QuoteUnavailable(str(exc)) from exc


def sources(stats, pair=None):
    ranks = action_economy.ranks_for(stats)
    total = stats.get("level")
    if not ranks or type(total) is not int or total != sum(ranks.values()):
        return {}
    context = dict(
        ranks=sorted(ranks.items()),
        total=total,
        origin=(stats.get("species") or "").strip(),
    )
    # Check the track even for first-rank species grants. An unsupported
    # sheet can still open its inventory and ordinary turn controls.
    result = _lookup(dict(funding_sources=context))
    if result.get("status") == "invalid":
        return {}
    qualified = result.get("qualified")
    check(result.get("total") == total and isinstance(qualified, dict))
    if total > 1:
        grants = {}
        for source, pool in qualified.items():
            grant = release()[0].get(source)
            check(grant and grant["accounts"] == [pool] and "selection" not in grant)
            grants[source] = dict(grant, rank_context=context)
        return grants

    eligible = {
        k: v
        for k, v in release()[0].items()
        if "selection" not in v
        if stats["level"] == v["level"]
        and ("job" not in v or v["job"].lower() in ranks)
        and (
            "origin" not in v
            or v["origin"].casefold() == (stats.get("species") or "").strip().casefold()
        )
    }

    if pair:
        eligible.update(actions.select(stats, pair, next(iter(ranks)), *release()))
    return {k: dict(v, rank_context=context) for k, v in eligible.items()}


def physical(k):
    try:
        return rank_account.funding_address(k)
    except progression._Unsupported as exc:
        raise _QuoteUnavailable("Check the installed account source.") from exc


def rank_context(grants):
    check(grants)
    context = next(iter(grants.values()))["rank_context"]
    check(all(grant["rank_context"] == context for grant in grants.values()))
    return context


def quote(grants, stock):
    # Preserve the stored receipt across revisions. When a previous balance
    # exceeds the installed initial capacity, ask for current limits before
    # presenting the observation. Never initialize an unknown balance.
    spec = release()[1]
    context = rank_context(grants)
    balances = {k: left for k, (_, left) in stock.items()}
    query = dict(sources=sorted(grants), balances=balances, rank_context=context)
    if any(
        left is not None and left > spec["accounts"][k]["capacity"]
        for k, left in balances.items()
    ):
        unknown = dict(query, balances=dict.fromkeys(stock))
        initial = _lookup(dict(funding=unknown))
        check("offers" in initial)
        for k, left in balances.items():
            limit = initial["quantities"].get(k, spec["accounts"][k])["capacity"]
            if left is not None and left > limit:
                balances[k] = None
    reply = _lookup(dict(funding=query))
    check("offers" in reply and "quantities" in reply)
    return query, reply


def term(spec, choice, quantities):
    # Keep cached release data immutable, including nested benefit lists.
    rule = spec["choices"][choice]
    key = rule["pool"]
    if key not in quantities:
        return rule
    amount = quantities[key]["amount"]
    benefit = spec["quantities"]["bindings"][key]["benefit"]
    if benefit is None:
        check(amount is None)
        return rule
    check(type(amount) is int and amount > 0)
    result = deepcopy(rule)
    if benefit == "rank_add":
        result["effect"]["add"] = amount
    else:
        check(benefit == "bonus_temporary")
        for effect in result["effect"]["effects"]:
            if effect["kind"] == "temporary":
                effect["amount"] = amount
    return result


def _offers(grants, reading, stock, turn):
    spec = release()[1]
    query, reply = quote(grants, stock)
    routes = []
    for key, offer in reply["offers"].items():
        c = term(spec, key, reply["quantities"])
        witnesses = [
            s
            for s in offer["sources"]
            if c["action"] in grants[s].get("allowed", [c["action"]])
            and (
                "allowed" not in grants[s]
                or not c["pool"]
                or c["pool"] in grants[s]["accounts"]
            )
        ]
        if not witnesses:
            continue
        offer["sources"] = witnesses
        if "attack" in grants[witnesses[0]]:
            offer.update(
                attack=grants[witnesses[0]]["attack"], dc=grants[witnesses[0]]["dc"]
            )
        routes.append(
            dict(
                {**c, **offer},
                key=key,
                hold=turn.reason(c["operation"]) if turn else None,
            )
        )
    return dict(
        token=digest([PIN, reading, stock, query, grants]),
        links=actions.links(turn) if turn else [],
        witnesses={
            k: v.get("label")
            or v.get("origin")
            or k.removeprefix(v.get("job", "").lower() + "_").replace("_", " ").title()
            for k, v in grants.items()
        },
        routes=routes,
        accounts={
            k: dict(
                spec["accounts"][k],
                left=query["balances"][k],
                capacity=reply["quantities"].get(k, spec["accounts"][k])["capacity"],
            )
            for k in stock
        },
    )


def project(grants, reading, stock, independent=None, *, turn=None):
    # Only quote accounts admitted by the funding program. A class pool
    # can exist without granting any of its selected actions.
    legacy = {k: stock[k] for g in grants.values() for k in g["accounts"]}
    view = (
        _offers(grants, reading, legacy, turn)
        if grants
        else dict(links=[], witnesses={}, routes=[], accounts={})
    )
    if independent:
        key = independent.key
        account = independent.display(stock[key][1])
        if key in view["accounts"]:
            original = view["accounts"][key]
            check(
                all(original[k] == account[k] for k in ("capacity", "recover", "left"))
            )
        view["accounts"][key] = account
        view["token"] = digest(
            [
                view.get("token"),
                reading,
                stock,
                independent.model_dump(),
                rank_account.PIN,
            ]
        )
    return view


def _account(stats):
    try:
        return rank_account.from_ranks(
            action_economy.ranks_for(stats), stats.get("level")
        )
    except (progression._Unsupported, Conflict) as exc:
        raise _QuoteUnavailable("Check the installed account source.") from exc


def bind(conn, scope, sheet, owner):
    if not owner:
        return None
    pin = character_storage.Pin(
        **scope.model_dump(), pc_id=sheet.pc_id, revision=sheet.revision, owner_id=owner
    )
    pair = character_storage._history(conn, pin)
    if not pair or pair[1].interpretation.review != "accepted":
        return None
    stats = vars(sheet.sheet)
    grants = sources(stats, pair)
    independent = _account(stats)
    if independent and independent.rank != stats["level"]:
        # A class total cannot substitute for the accepted split. Do not
        # suppress unrelated balances if the class evidence is incomplete.
        try:
            printed = (
                character_binding._Fields(*pair).field("CLASS  LEVEL").text.strip()
            )
            if printed != stats["classes"].strip():
                independent = None
        except character_binding.Gap:
            independent = None
    if not grants and not independent:
        return None
    reading = pair[1].interpretation.version
    keys = {k for v in grants.values() for k in v["accounts"]}
    if independent:
        keys.add(independent.key)
    check(len({physical(k) for k in keys}) == len(keys))
    stock = {
        k: live_pool.latest_balance(conn, *scope.params(), sheet.pc_id, physical(k))
        for k in sorted(keys)
    }
    return grants, reading, stock, independent


def view(scope, sheet, principal, turn=None):
    if not principal:
        return None
    try:
        with checked_unit_of_work() as conn:
            state = bind(conn, scope, sheet, principal.subject)
        return project(*state, turn=turn) if state else None
    except _QuoteUnavailable:
        # Discovery is optional. Writes always bind and quote again.
        return None


def settle(saved, row, x, turn, state, *, equipment=None):
    grants, reading, stock = state[:3]
    independent = state[3] if len(state) == 4 else None
    view = project(*state, turn=turn)
    check(x.funding == view["token"])
    check(
        not turn.replay and not (saved.draft.effects and saved.draft.effects.pending),
        "Resolve pending checks or unlock the turn first.",
    )
    check(
        sum(bool(k) for k in (x.choice, x.occurrence, x.correct)) == 1
        and bool(x.correct) == (x.remaining is not None)
    )
    check(not any(e.cast == x.cast for e in saved.draft.funding_history))
    if not x.choice:
        check(
            x.face is None and x.elapsed is None and x.clear is None and x.facts is None
        )
    keys = {k for v in grants.values() for k in v["accounts"]}
    if x.occurrence:
        check(any(x.occurrence in a["recover"] for a in view["accounts"].values()))
    # An occurrence can concern only the independent account. Do not
    # submit an unrelated rest to the earlier funding program.
    ordinary_event = (
        x.occurrence
        if any(x.occurrence in view["accounts"][k]["recover"] for k in keys)
        else None
    )
    query = dict(
        sources=sorted(grants),
        balances={k: view["accounts"][k]["left"] for k in sorted(keys)},
        rank_context=rank_context(grants) if grants else None,
        choice=x.choice,
        occurrence=ordinary_event,
        face=x.face,
        hp=row.hp,
        maximum=row.max_hp if type(row.max_hp) is int else None,
        elapsed=x.elapsed,
        clear=x.clear,
    )
    route = next((c for c in view["routes"] if c["key"] == x.choice), None)
    check(not x.choice or route)
    continuing = bool(x.facts and x.facts.link)
    composite = route and route["effect"]["kind"] in ("program", "bundle")
    check(bool(composite) == bool(x.facts))
    if composite:
        result = actions.resolve(saved, row, x, turn, query, route, equipment=equipment)
        if result.get("status") == "ask":
            return result
    elif grants:
        result = attack_worker.ask(dict(funding=query))
    else:
        result = dict(changes={})
    check(
        "changes" in result,
        "Check the balance, die and requirements before using this ability.",
    )
    changes = dict(result["changes"])
    if independent and x.occurrence in independent.terms.recover:
        try:
            answer = rank_account.lookup(
                independent.owner, independent.rank, x.occurrence
            )
        except progression._Unsupported as exc:
            raise Conflict("Reopen the sheet to check recovery.") from exc
        restored = answer.restored
        key = independent.key
        check(
            restored is not None and (key not in keys or changes.get(key) == restored)
        )
        changes[key] = restored
    events = []
    extra = {}
    effect = None
    if x.correct:
        check(
            x.correct in stock
            and x.remaining <= view["accounts"][x.correct]["capacity"]
        )
        changes = {x.correct: x.remaining}
        label = "Correct " + view["accounts"][x.correct]["label"]
    elif x.occurrence:
        if row.temp_expires == x.occurrence and row.temp_hp:
            events = [dict(target=row.id, hit=False, temporary=0)]
            extra["funded_bundle"] = True
        label = x.occurrence.replace("_", " ").capitalize()
    else:
        check(continuing or (route["ready"] and not route["hold"]))
        label = route["label"]
        term = route["effect"]
        if composite:
            events, effect, extra = actions.project(row, route, result)
            label = result.get("label", label)
        elif term["kind"] == "heal":
            events = [
                dict(
                    target=row.id,
                    hit=False,
                    restored=result["gain"],
                    hp=row.hp + result["gain"],
                )
            ]
        elif term["kind"] == "communication":
            if route["turns"]:
                check(
                    not any(
                        e.source_id == row.id and e.concentration
                        for e in (
                            saved.draft.effects.active if saved.draft.effects else []
                        )
                    ),
                    "End conflicting concentration before confirming the ritual.",
                )
            link = term["route"]
            effect = dict(
                name=label,
                targets=[row.id],
                rounds_left=term["rounds"],
                notes=f"Speak with and understand audible {link['category']}s. Influence applies. Ask about {', '.join(link['topics']).replace('_', ' ')} and observations in the last {link['recall_hours']} hours.",
            )
        elif term["kind"] == "manual":
            effect = dict(
                name=label,
                targets=[row.id],
                notes="Activation paid. Resolve consequences and end this effect manually.",
            )
        else:
            raise Conflict("Unsupported consequence.")
    from .standard_actions import finish_cast

    ending = {"ended": list(result.get("ended", []))}
    if route and not continuing:
        finish_cast(saved.draft, x.actor, route["effect"], ending)
    draft = cast_commit.change(
        saved,
        x,
        dict(
            events=events,
            ended=ending["ended"],
            cast=str(x.cast),
            artifact=PIN,
            receipt=digest([query, result, changes]),
            standard=effect,
            **extra,
        ),
    )
    draft.last_cast.ability = label
    if route and result.get("operation", route["operation"]):
        turn.commit(draft, result.get("operation", route["operation"]))
    receipts = []
    for key, n in changes.items():
        seq, left = stock[key]
        receipt = PoolReceipt(
            native=row.player_sheet.native_world_id,
            pc=row.player_sheet.pc_id,
            pool=physical(key),
            actor=row.id,
            reading=reading,
            sequence=seq + 1,
            starting=left if left is not None else 0,
            remaining=n,
            operation="cast" if route else "rest" if x.occurrence else "set",
        )
        paid_slots.replace(draft, receipt)
        receipts.append(receipt)
    draft.funding_history.append(
        FundingEvent(
            revision=saved.revision + 1,
            cast=x.cast,
            actor=row.id,
            label=label,
            choice=x.choice,
            occurrence=x.occurrence,
            sources=route["sources"]
            if route
            else sorted(
                set(grants)
                | (
                    {independent.owner}
                    if independent and independent.key in changes
                    else set()
                )
            ),
            round=draft.round,
            cursor=draft.effects.cursor if draft.effects else 0,
            placement=saved.placement,
            receipts=receipts,
            unknown=[physical(k) for k in changes if stock[k][1] is None],
            elapsed=x.elapsed,
            face=x.face,
        )
    )
    return draft


def undo(conn, saved, cast, draft):
    prior = saved.draft.funding_history
    if (
        not prior
        or prior[-1].revision != saved.revision
        or prior[-1].cast != cast
        or prior[-1].undone
    ):
        return
    event = draft.funding_history[-1]
    for r in event.receipts:
        refund = paid_slots.refund(conn, saved, r)
        refund.unrecorded = r.pool in event.unknown
        paid_slots.replace(draft, refund)
    event.undone = True


def use(scope, version, saved, x, authorize, principal):
    from . import immediate
    from .combat_cast import _standard

    check(saved.placement and saved.placement.binding_version == version and principal)
    row = immediate.member(saved.draft, x.actor)
    sheet = immediate.pinned(scope, row)
    with checked_unit_of_work() as conn:
        immediate.confirm_pins(conn, scope, saved, x)
        check(_standard(conn, scope.world_id, saved.encounter_id) == saved)
        state = bind(conn, scope, sheet, principal.subject)
        check(state, "Accept this sheet revision in Players first.")
        from .player_inventory import stock

        rows = stock.db.history(
            scope, version, sheet.pc_id, saved.placement.campaign, conn=conn
        )
        turn = action_economy.Turn(saved, x.actor, vars(sheet.sheet), rows, x.cast)
        from .combat_equipment import Contributions
        equipment = Contributions(scope, version, principal, saved, conn)
        draft = settle(saved, row, x, turn, state, equipment=equipment)
        if isinstance(draft, dict):
            authorize()
            return draft
        return cast_commit.save(conn, saved, draft, authorize)
