"""Verified immediate attacks in standard Combat. A reply never moves initiative."""

from functools import cache, lru_cache
from hashlib import sha256
import json
import subprocess
import unicodedata
from typing import Literal
from uuid import UUID
from pydantic import Field
from application_state import player_sheets
from application_state.combat_encounters.placement import Closed
from application_state.combat_encounters.types import Expenditure
from application_state.errors import ApplicationStateConflictError as Conflict
from application_state.unit_of_work import checked_unit_of_work
from scripts.combat_actor_snapshot import digest
from . import funding, standard_actions, activations, interventions, action_economy as economy, attack_worker, cast_commit, combat_inventory
from .combat_corpus_sheets import claims_registered_sheet, read_attached_sheet
from .player_inventory import capabilities

PIN = "504b81e2727e3f87cb8fe08a883a4a91d4cc3c169ed3d14a980eee43c570b813"


class Selection(Closed):
    owner: str = Field(min_length=1, max_length=128)
    grant: str = Field(min_length=1, max_length=128)
    signal: Literal["see", "hear"] | None = None
    optional: bool = Field(default=False, strict=True)
    nearby: str | None = None


class Inspect(Closed):
    revision: int = Field(gt=0, strict=True)
    actor: str
    directions: Literal[True]
    recipient: str | None = None


class Decline(Closed):
    revision: int = Field(gt=0, strict=True)
    cast: UUID
    actor: str
    direction: Selection
    decline: Literal[True]
    commit: Literal[True]

    @property
    def targets(self):
        return []


def ensure(ok, msg="This offer changed. Reopen the sheet."):
    if not ok:
        raise Conflict(msg)


@cache
def release():
    raw = (attack_worker.BUNDLE / "immediate.json").read_bytes()
    ensure(sha256(raw).hexdigest() == PIN)
    return json.loads(raw)


def match(rule, pages, ranks):
    if (
        not ranks.get(rule["class"])
        or rule.get("level", ranks[rule["class"]]) != ranks[rule["class"]]
    ):
        return False
    index = rule["page"] - 1
    if index >= len(pages):
        return False
    lines = pages[index].splitlines()
    columns = [
        unicodedata.normalize("NFKC", " ".join(row[start:end] for row in lines)).split()
        for start, end in rule["columns"]
    ]
    return bool(rule["passages"]) and all(
        sum(
            sha256(" ".join(words[i : i + n]).encode()).hexdigest() == pin
            for words in columns
            for i in range(len(words) - n + 1)
        )
        == 1
        for n, pin in rule["passages"]
    )


@lru_cache(maxsize=64)
def verified(world, pc, revision, operation, pin, ranks, release_pins):
    # Only immutable, already authorized sources. Never cache PDF contents.
    source = player_sheets.source(
        player_sheets.Scope(world_id=world[0], native_world_id=world[1]), pc, revision
    )
    ensure(
        source and sha256(source).hexdigest() == pin,
        "Check the original sheet in Players.",
    )
    try:
        pages = (
            subprocess.run(
                ["pdftotext", "-layout", "-", "-"],
                input=source,
                capture_output=True,
                check=True,
                timeout=4,
            )
            .stdout.decode()
            .split("\f")
        )
    except (OSError, subprocess.SubprocessError, UnicodeError) as exc:
        raise Conflict("Could not read the printed feature. Reopen the sheet.") from exc
    from .character_features import occurrences, resolve

    def test(rule):
        return match(rule, pages, dict(ranks))

    bindings = {k: row["source"] for k, row in activations.profiles().items()}
    eligible = resolve(occurrences(pages), dict(ranks), bindings)
    return (
        [
            k
            for k, g in release()["grants"].items()
            if "class" in g["source"] and test(g["source"])
        ],
        next((r for r in release()["riders"] if test(r)), None),
        [k for k, row in interventions.profiles().items() if test(row["source"])],
        [k for k in eligible if "requires" not in bindings[k] or test(bindings[k]["requires"])],
    )


def _features(scope, sheet):
    return verified(
        scope.params(),
        sheet.pc_id,
        sheet.revision,
        sheet.operation_id,
        sheet.digest,
        tuple(economy.ranks_for(vars(sheet.sheet)).items()),
        (PIN, activations.PIN, activations.SOURCE),
    )


def evidence(scope, sheet):
    return _features(scope, sheet)[:2]


def adjustment(scope, sheet):
    ranks = economy.ranks_for(vars(sheet.sheet))
    if not any(ranks.get(r["source"]["class"]) == r["source"]["level"]
               for r in interventions.profiles().values()):
        return None
    verified_grants = _features(scope, sheet)[2]
    return verified_grants[0] if len(verified_grants) == 1 else None


def pinned(scope, row):
    p = row.player_sheet
    ensure(p and p.native_world_id == scope.native_world_id)
    records = player_sheets.history(scope, p.pc_id)
    ensure(
        records
        and (records[0].revision, records[0].operation_id)
        == (p.revision, p.operation_id),
        "Refresh the participant’s pinned sheet.",
    )
    return records[0]


def allies(a, b):
    return "neutral" not in (a.team, b.team) and (a.team == "enemy") == (
        b.team == "enemy"
    )


def member(draft, id):
    row = next((a for a in draft.entities if a.id == id), None)
    ensure(
        row and not row.defeated and not row.waiting_to_enter and type(row.hp) is int and row.hp > 0,
        "Choose an active participant with HP.",
    )
    return row


def owner_data(scope, version, saved, owner):
    ensure(
        saved.placement
        and saved.placement.binding_version == version,
        "Choose a saved, placed turn.",
    )
    if owner.player_sheet:
        sheet = pinned(scope, owner)
        entries, _ = evidence(scope, sheet)
        rows = []
        if entries:
            rows, _ = combat_inventory.reviews(scope, version, sheet.pc_id, saved.placement)
        return entries, vars(sheet.sheet), rows
    if claims_registered_sheet(owner):
        source = read_attached_sheet(world_id=scope.world_id, entity=owner)
        fp = sha256(source.markdown.encode()).hexdigest()
        return (
            [
                k
                for k, g in release()["grants"].items()
                if g["source"].get("markdown") == fp
            ],
            {},
            [],
        )
    return [], {}, []


class Direction:
    def __init__(self, saved, owner, data, grant, event):
        entries, stats, rows = data
        ensure(grant in entries, "No verified ability on this sheet.")
        g = release()["grants"][grant]
        self.key = grant
        self.owner = owner
        self.stats = stats
        self.program = g["program"]["ports"]["offer"]
        self.op = g["operation"]
        self.account = t = economy.Turn(
            saved, owner.id, stats, rows, event, granted=[g["feature"]]
        )
        self.resource = self.program["cost"].get("resource")
        self.left = None
        if self.resource:
            self.left = interventions.remaining(t, "dice", self.resource)
        self.view = dict(
            grant=grant,
            name=g["name"],
            remaining=self.left,
            resource=self.resource,
            signal=self.program["recipient"].get("any_signal"),
            action=self.program["cost"].get("action"),
            advantage=self.program.get("advantage", False),
            hold="No dice left." if self.left == 0 and not t.replay else t.reason(self.op),
            attacks=t.summary()["attacks"],
        )

    def select(self, saved, recipient, choice):
        from .combat_items import actor, check_effects

        ensure(not self.view["hold"], self.view["hold"])
        ensure(
            recipient.id != self.owner.id
            and recipient.player_sheet
            and self.owner.player_sheet != recipient.player_sheet
        )
        ensure(
            not self.program["recipient"].get("ally") or allies(self.owner, recipient),
            "Choose an ally.",
        )
        if self.view["signal"]:
            ensure(
                choice.signal in self.view["signal"],
                "Choose how the willing ally sees or hears the direction.",
            )
        self.choice = choice
        self.body = actor(self.owner)
        self.body.update(can_act=True, **economy.weapon_profile(self.stats))
        check_effects(
            saved.draft.effects,
            {r.id: r for r in saved.draft.entities},
            self.owner,
            recipient,
            "melee",
        )

    def bind(self, data, recipient, account, *, rider=None, attempt=None, saved=None):
        t = self.account
        q = data["snapshot"]
        who = recipient.id
        turn = q["turn"]
        owner = self.owner.id
        ledger = q["ledger"]
        r = q["actors"][who]
        r["can_react"] = not account.reason("respond")
        q["actors"][owner] = self.body
        q.update(
            owner=owner,
            grant=dict(
                actor=owner, action=self.key, revision=q["revision"], eligible=True
            ),
            ally=allies(self.owner, recipient),
            willing=True,
            observed={self.choice.signal: True} if self.choice.signal else {},
        )
        ledger.update(
            owner=owner,
            reactions={who: dict(start=turn, last=0 if r["can_react"] else turn)},
            available={},
            turn_use={who: 0},
        )
        data.update(
            intent="immediate", grant=self.key, accept=bool(attempt), release=PIN
        )
        spend = t.choices[self.op][0]["receipts"][0]
        if self.resource:
            cost = self.resource
            ledger["pools"] = {
                cost["key"]: dict(
                    owner=owner,
                    remaining=self.left,
                    capacity=cost["capacity"],
                    sides=cost["sides"],
                )
            }
        if self.program["cost"]["activation"] == "replace":
            q.update(parent=spend["parent"], index=spend["sequence"] - 1)
            ledger["attack"] = dict(
                kind="Attack",
                active=True,
                id=spend["parent"],
                limit=spend["capacity"],
                used=q["index"],
                turn=turn,
                replaceable=True,
                maneuver_used=False,
            )
        else:
            q.pop("parent", None)
            q.pop("index", None)
            ledger["available"][self.program["cost"]["action"]] = True
        if not attempt:
            return
        ensure(
            attempt.target != owner and "extra" not in data,
            "Choose another target or a base weapon.",
        )
        r["attack_program"] = capabilities.bundle()["bindings"][data["definition"]][
            "program"
        ]
        if self.choice.optional:
            ensure(
                rider
                and not any(
                    e.turn == t.windows["turn"] and e.operation == "turn contribution"
                    for e in account.receipts
                ),
                "That extra damage is unavailable on this turn.",
            )
            r.update(
                rider=True,
                rider_level=rider["level"],
                rider_dice=self.program["optional"]["levels"][str(rider["level"])],
            )
            data["optional"] = True
            if self.choice.nearby:
                ally = member(saved.draft, self.choice.nearby)
                ensure(
                    allies(ally, recipient)
                    and ally.id not in (who, attempt.target)
                    and not ally.conditions,
                    "Check the nearby ally.",
                )
                from .combat_items import actor, check_effects

                if ally.id != owner:
                    check_effects(
                        saved.draft.effects,
                        {a.id: a for a in saved.draft.entities},
                        ally,
                        recipient,
                        "melee",
                    )
                    q["actors"][ally.id] = actor(ally)
                q["nearby"] = {
                    attempt.target: dict(
                        id=ally.id,
                        feet=self.program["optional"]["feet"],
                        allied=True,
                        incapacitated=False,
                    )
                }

    def commit(self, draft, result, who):
        ensure(result["resume"]["owner"] == self.owner.id)
        self.account.commit(draft, self.op)
        if result.get("strike", {}).get("damage", {}).get("optional"):
            t = self.account
            draft.expenditures.append(
                Expenditure(
                    actor=who,
                    event=t.event,
                    pool="response",
                    operation="turn contribution",
                    window=t.windows["turn"],
                    units=0,
                    own=economy.turns(t.saved, who)["own"],
                    turn=t.windows["turn"],
                )
            )


def confirm_pins(conn, scope, saved, x):
    """Recheck both owners inside the same serialization boundary as sheet append."""
    conn.execute(
        "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
        ("players:" + scope.world_id,),
    )
    seen = set()
    for actor in ((x.direction.owner, x.actor) if x.direction else (x.actor,)):
        row = member(saved.draft, actor)
        p = row.player_sheet
        if p is None:
            ensure(x.direction and actor == x.direction.owner)
            continue
        ensure(p.native_world_id == scope.native_world_id and p.pc_id not in seen)
        seen.add(p.pc_id)
        current = conn.execute(
            "SELECT revision,operation_id FROM public.player_sheet_revision WHERE world_id=%s AND native_world_id=%s AND pc_id=%s ORDER BY revision DESC LIMIT 1",
            (*scope.params(), p.pc_id),
        ).fetchone()
        ensure(
            current == (p.revision, p.operation_id),
            "Participant sheet changed. Reopen the encounter.",
        )


def prepare(scope, version, saved, x):
    ensure(x.direction.owner == saved.draft.active_turn_entity_id, "Use the directing character’s turn.")
    owner = member(saved.draft, x.direction.owner)
    recipient = member(saved.draft, x.actor)
    offer = Direction(
        saved,
        owner,
        owner_data(scope, version, saved, owner),
        x.direction.grant,
        x.cast,
    )
    offer.select(saved, recipient, x.direction)
    return offer


def inspect(scope, version, saved, actor):
    if not saved.placement:
        return []
    row = member(saved.draft, actor)
    return _directions(saved, row, owner_data(scope, version, saved, row))


def _directions(saved, row, data):
    actor = row.id
    from . import combat_items as items

    offers = []
    actors = {a.id: a for a in saved.draft.entities}
    for grant in data[0]:
        o = Direction(saved, row, data, grant, "inspect")
        if saved.draft.active_turn_entity_id != actor:
            offers.append(dict(o.view, hold="Available on their turn", choices=[]))
            continue
        choices = []
        try:
            items.actor(row)
            if saved.draft.effects and saved.draft.effects.pending:
                items.check_effects(saved.draft.effects, actors, row, row, "melee")
        except Conflict as e:
            o.view["hold"] = str(e)
        for a in saved.draft.entities:
            if (
                a.id == actor
                or not a.player_sheet
                or a.waiting_to_enter
                or a.defeated
                or type(a.hp) is not int or a.hp <= 0
            ):
                continue
            if o.program["recipient"].get("ally") and not allies(row, a):
                continue
            reaction = economy.Turn(
                saved, a.id, {}, [], "inspect-response", trigger="offer"
            )
            hold = reaction.reason("respond")
            try:
                items.actor(a)
                items.check_effects(saved.draft.effects, actors, row, a, "melee")
            except Conflict as e:
                hold = str(e)
            choices.append(dict(actor=a.id, hold=hold))
        offers.append(dict(**o.view, choices=choices))
    return offers


def _player_options(scope, version, saved, row, principal=None):
    """One current sheet and custody read for the open actor's turn controls."""
    ensure(saved.placement.binding_version == version, "Choose a saved, placed turn.")
    sheet = pinned(scope, row)
    entries, _, _, keys = _features(scope, sheet)
    stats = vars(sheet.sheet)
    rows, _ = combat_inventory.reviews(scope, version, sheet.pc_id, saved.placement)
    grants = _directions(saved, row, (entries, stats, rows))
    abilities = [
        activations.quote(saved, row.id, key, stats, rows, "inspect-activation")[1]
        for key in keys
    ]
    turn = economy.Turn(saved, row.id, stats, rows, "inspect", granted=list(keys))
    return dict(
        status="directions",
        grants=grants,
        abilities=abilities,
        funding=funding.view(scope,sheet,principal,turn),
        economy=turn.summary(),
        menu=dict(status="standard", **standard_actions.inspect(turn, row, stats, keys)),
    )


def handle(scope, version, encounter_id, x, authorize, principal=None):
    from .combat_cast import _standard
    from .combat_items import actor

    with checked_unit_of_work() as conn:
        saved = _standard(conn, scope.world_id, encounter_id)
    last = saved.draft.last_cast
    if isinstance(x, (Decline, funding.Use, activations.Use, standard_actions.Use)) and last and last.cast == x.cast:
        ensure(
            not last.undone
            and last.revision == saved.revision
            and last.request == digest(x.model_dump(mode="json"))
        )
        authorize()
        return dict(status="saved", record=saved.model_dump(mode="json", by_alias=True))
    ensure(saved.revision == x.revision)
    if isinstance(x, funding.Use):
        return funding.use(scope,version,saved,x,authorize,principal)
    if isinstance(x, Inspect):
        if saved.placement and not x.recipient:
            row = member(saved.draft, x.actor)
            if row.player_sheet:
                reply = _player_options(scope, version, saved, row, principal)
                authorize()
                return reply
        grants = inspect(scope, version, saved, x.actor)
        if x.recipient:
            ensure(
                any(
                    c["actor"] == x.recipient and not c["hold"]
                    for g in grants if not g["hold"]
                    for c in g["choices"]
                )
            )
            sheet = pinned(scope, member(saved.draft, x.recipient))
            request = combat_inventory.Request(
                expected_revision=saved.revision,
                pc_id=sheet.pc_id,
                revision=sheet.revision,
                operation_id=sheet.operation_id,
            )
            view = combat_inventory.read(scope, version, principal, saved, request)
            _, rider = evidence(scope, sheet)
            if rider and not any(
                e.actor == x.recipient
                and not e.voided
                and e.turn == economy.turns(saved, x.actor)["turn"]
                and e.operation == "turn contribution"
                for e in saved.draft.expenditures
            ):
                view["rider"] = rider["name"]
                bundle = capabilities.bundle()
                traits = release()["grants"][next(g["grant"] for g in grants if not g["hold"])]["program"]["ports"]["offer"]["optional"]["traits"]
                view["riderWeapons"] = [
                    key for key, record in bundle["bindings"].items()
                    if "weapon" in record and set(traits).intersection(
                        bundle["programs"][record["program"]]["ports"]["offer"]["weapons"][record["weapon"]]["traits"]
                    )
                ]
            authorize()
            return dict(status="loadout", view=view)
        abilities = activations.inspect(scope, version, saved, x.actor)
        authorize()
        return dict(status="directions", grants=grants, abilities=abilities)
    if isinstance(x, standard_actions.Use) and x.form in ("travel", "posture") and not member(saved.draft, x.actor).player_sheet:
        from . import creature_posture
        draft = creature_posture.movement(saved, x)
        with checked_unit_of_work() as conn:
            ensure(_standard(conn, scope.world_id, encounter_id) == saved)
            return cast_commit.save(conn, saved, draft, authorize)
    if isinstance(x, (standard_actions.Inspect, standard_actions.Use)):
        ensure(saved.placement and saved.placement.binding_version == version,
               "Place the encounter in fictional time first.")
        row = member(saved.draft, x.actor)
        sheet = pinned(scope, row)
        stats = vars(sheet.sheet)
        rows, _ = combat_inventory.reviews(scope, version, sheet.pc_id, saved.placement)
        keys = ()
        if isinstance(x, standard_actions.Inspect) or x.grant:
            try:
                keys = _features(scope, sheet)[3]
            except Conflict:
                if isinstance(x, standard_actions.Use):
                    raise
        if isinstance(x, standard_actions.Inspect):
            turn = economy.Turn(saved, x.actor, stats, rows, "inspect", granted=list(keys))
            view = standard_actions.inspect(turn, row, stats, keys)
            authorize()
            return dict(status="standard", **view)
        try:
            from .combat_equipment import Contributions
            equipment = Contributions(scope, version, principal, saved)
            draft = standard_actions.settle(saved, x, stats, rows, keys, equipment=equipment)
            if isinstance(draft,dict):
                authorize()
                return draft
        except (ValueError, TypeError) as exc:
            raise Conflict("Check the action and its target. Nothing was spent.") from exc
    elif isinstance(x, activations.Use):
        draft = activations.use(scope, version, saved, x)
    if isinstance(x, (activations.Use, standard_actions.Use)):
        with checked_unit_of_work() as conn:
            ensure(_standard(conn, scope.world_id, encounter_id) == saved)
            confirm_pins(conn, scope, saved, x)
            if isinstance(x, standard_actions.Use):
                equipment.before_save(conn)
            return cast_commit.save(conn, saved, draft, authorize)
    offer = prepare(scope, version, saved, x)
    recipient = member(saved.draft, x.actor)
    pinned(scope, recipient)
    ensure(not x.direction.optional and not x.direction.nearby)
    turn = (saved.draft.effects.cursor if saved.draft.effects else 0) + 1
    account = economy.Turn(saved, x.actor, {}, [], x.cast, trigger=str(x.cast))
    data = dict(
        answers=[],
        snapshot=dict(
            turn=turn,
            expected=x.revision,
            revision=x.revision,
            cursor=turn,
            recipient=x.actor,
            actors={x.actor: actor(recipient)},
            event=str(x.cast),
            sources=[],
            ledger=dict(turn=turn, cursor=turn, revision=x.revision, resolved=[]),
        ),
    )
    offer.bind(data, recipient, account)
    result = attack_worker.ask(dict(item=data))
    ensure(result.get("status") == "settled" and result.get("accepted") is False)
    draft = cast_commit.change(
        saved,
        x,
        dict(
            events=[], ended=[], cast=str(x.cast), artifact=PIN, receipt=digest(result)
        ),
    )
    offer.commit(draft, result, x.actor)
    with checked_unit_of_work() as conn:
        ensure(_standard(conn, scope.world_id, encounter_id) == saved)
        confirm_pins(conn, scope, saved, x)
        return cast_commit.save(conn, saved, draft, authorize)
