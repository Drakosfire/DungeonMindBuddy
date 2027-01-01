"""Bind a single accepted occurrence. No client-provided damage or attack totals."""

import json
import re
from hashlib import sha256
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator

from application_state.combat_encounters import access
from application_state.combat_encounters import repository as repo
from application_state.combat_encounters.types import CombatEncounterRecord
from application_state.errors import ApplicationStateConflictError as Conflict
from application_state.unit_of_work import checked_unit_of_work
from scripts.combat_attacks import attack_snapshot, digest, interaction_snapshot

from . import attack_worker, paid_slots, recovery_cast, save_cast, temporary_cast
from . import character_storage as storage
from .character_binding import Gap, _Fields


class TypeAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    tag: str = Field(min_length=1, max_length=80)
    matches: bool


class Ruling(BaseModel):
    sees_attacker: bool | None = Field(None, strict=True,exclude_if=lambda v:v is None)
    distance_ft: int | None = Field(None,ge=0,le=2147483647,exclude_if=lambda v:v is None)
    defenses: (
        dict[str, Literal["normal", "resistance", "immunity", "vulnerability"]] | None
    ) = Field(None, max_length=2, exclude_if=lambda v: v is None)
    type_answer: TypeAnswer | None = Field(None, exclude_if=lambda v: v is None)
    remove: str | None = Field(
        None, min_length=1, max_length=80, exclude_if=lambda v: v is None
    )
    model_config = ConfigDict(extra="forbid", strict=True)
    cover: Literal["none", "half", "three_quarters", "total"] | None = Field(
        None, exclude_if=lambda v: v is None
    )
    modifier: int | None = Field(None, ge=-100, le=100, exclude_if=lambda v: v is None)
    advantage: bool = False
    disadvantage: bool = False
    condition_immune: bool = Field(False, strict=True, exclude_if=lambda v: not v)
    defense: Literal["normal", "resistance", "immunity", "vulnerability"] = "normal"
    save: int | None = Field(None, ge=-100, le=100)
    scope: Literal["monster", "character"]


class Armor(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: int = Field(gt=0)
    armor: Literal[True]


class Sight(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: int = Field(gt=0)
    sight: str = Field(min_length=1, max_length=128)
    distance_feet: int = Field(ge=0, le=2_147_483_647)


class Settlement(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: int = Field(gt=0)
    advantage: bool = False
    disadvantage: bool = False
    settle: str = Field(min_length=1, max_length=128)
    scope: Literal["monster", "character"]
    defense: Literal["normal", "resistance", "immunity", "vulnerability"]
    save: int | None = Field(None, ge=-100, le=100)
    answers: list[dict] = Field(max_length=3)


class Undo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: int = Field(gt=0)
    undo: UUID


class Offers(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: int = Field(gt=0)
    actor: str = Field(min_length=1, max_length=128)
    offers: str = Field(pattern=r"^[a-f0-9]{64}$")


class Attempt(BaseModel):
    ready: str | None = Field(None,min_length=1,max_length=160,exclude_if=lambda v:v is None)
    triggered: str | None = Field(None,min_length=1,max_length=128,exclude_if=lambda v:v is None)
    label_review: str | None = Field(
        default=None, pattern=r"^[a-f0-9]{64}$", exclude_if=lambda v: v is None
    )
    origin_ability: str | None = Field(
        default=None, min_length=1, max_length=32, exclude_if=lambda v: v is None
    )
    slot: int | None = Field(
        default=None, strict=True, ge=1, le=9, exclude_if=lambda v: v is None
    )
    payer: str | None = Field(default=None, min_length=1, max_length=128, exclude_if=lambda v: v is None)
    sequences: dict[str, StrictInt] | None = Field(
        default=None, max_length=10, strict=True, exclude_if=lambda v: v is None
    )
    adjust: dict[str, StrictInt] | None = Field(
        default=None, max_length=10, strict=True, exclude_if=lambda v: v is None
    )
    commit: bool = False
    model_config = ConfigDict(extra="forbid")
    revision: int = Field(gt=0)
    actor: str = Field(min_length=1, max_length=128)
    version: str = Field(pattern=r"^[a-f0-9]{64}$")
    occurrence: str = Field(min_length=1, max_length=256)
    cast: UUID
    roll_mode: Literal["shared", "individual"] | None = Field(
        None, exclude_if=lambda v: v is None
    )
    targets: list[str] = Field(default_factory=list, max_length=11)
    rulings: dict[str, Ruling] = Field(default_factory=dict, max_length=11)
    willing: bool = Field(False, strict=True, exclude_if=lambda v: not v)
    consume_material: bool = Field(False, strict=True, exclude_if=lambda v: not v)
    requirements_checked: bool = Field(False, strict=True, exclude_if=lambda v: not v)
    selected: bool = False
    sequential_srd: bool = False
    reviewed: dict[str, Literal["neutral", "spell_bless", "spell_bane"]] = Field(
        default_factory=dict, max_length=100
    )
    answers: list[dict] = Field(default_factory=list, max_length=24)


    @field_validator("targets")
    @classmethod
    def distinct_extended_selection(cls, targets):
        if len(targets) > 9 and len(set(targets)) != len(targets):
            raise ValueError("Only unique grant recipients can exceed nine targets")
        return targets


def _attack_catalog():
    raw = (attack_worker.BUNDLE / "catalog.json").read_bytes()
    if (
        sha256(raw).hexdigest()
        != "8e80b57ce82693d960ec1b3caf0f2bf9e12c06d0bc3a3f6832df0f84f0fbcf03"
    ):
        raise Conflict("Changed rules catalog")
    return json.loads(raw)


def applicability(saved, attempt, spec, grant, pools):
    actor = next((e for e in saved.draft.entities if e.id == attempt.actor), None)
    if not actor or actor.defeated or actor.waiting_to_enter:
        return {"status": "hold", "reason": "the caster’s participation"}
    if saved.draft.effects and saved.draft.effects.pending:
        return {"status": "hold", "reason": "outstanding checks"}
    if pools and not paid_slots.turn(saved.draft, attempt.actor):
        return {"status": "hold", "reason": "the caster’s turn"}
    if spec.get("recovery") and not spec.get("removal"):
        try:
            recovery_cast.caster_check(saved, attempt, actor)
        except Conflict as exc:
            return {"status": "hold", "reason": str(exc)}
        token = recovery_cast.review_key(saved, attempt, actor)
        if token and not attempt.label_review:
            if grant.get("turn_spends"):
                quote = attack_worker.ask(
                    {
                        "save_quote": recovery_cast.quote_payload(
                            saved, attempt, spec, grant
                        )
                    }
                )
                if quote.get("status") == "hold":
                    return quote
            return {"status": "review", "labels": actor.conditions, "token": token}
        if token != attempt.label_review:
            raise Conflict("Recheck caster conditions.")
    elif actor.conditions:
        return {"status": "hold", "reason": "the caster’s unresolved conditions"}
    if any(e.roll_grant and e.roll_grant.retry and actor.id in e.target_ids for e in (saved.draft.effects.active if saved.draft.effects else [])):
        return {"status":"hold","reason":"Incapacitated"}
    if grant.get("status") == "choice":
        return grant
    if pools and all(r["remaining"] == 0 for r in pools):
        return {"status": "empty", "reason": "No slots left"}
    return None


def sheet_status(pair, sheet):
    """Stable occurrence evidence only. No live balance or turn authority."""
    if not pair or pair[1].interpretation.review != "accepted" or sheet.get("level") is None:
        return {}
    query = Offers(actor="inspection", revision=1, offers=pair[1].interpretation.version)
    projection = available(pair, sheet, query)
    status = {r["occurrence"]: "bound" for r in projection["rows"]}
    for span in _Fields(*pair).spans:
        if re.fullmatch(r"spellName[0-9]+", span.locator.field or ""):
            status.setdefault(span.id, "inspection")
    return status


def available(pair, sheet, query, context=None, account=None):
    """Read-only, occurrence-keyed. Rebind against the saved pin on every cast."""
    if (
        not pair
        or pair[1].interpretation.review != "accepted"
        or pair[1].interpretation.version != query.offers
    ):
        raise Conflict("Reopen the accepted character sheet.")
    rows = []
    holds = []
    fields = _Fields(*pair)
    for span in fields.spans:
        if not re.fullmatch(r"spellName[0-9]+", span.locator.field or ""):
            continue
        probe = Attempt(
            actor=query.actor,
            revision=query.revision,
            version=query.offers,
            occurrence=span.id,
            cast=UUID(int=0),
        )
        try:
            spec, source, grant = bind(pair, sheet, probe)
        except Conflict as exc:
            if not isinstance(
                exc.__cause__, (KeyError, TypeError, ValueError, StopIteration)
            ):
                raise
            if context and any(
                r["name"] == span.text.strip()
                for r in _attack_catalog()["rows"] + save_cast.catalog()
            ):
                holds.append(
                    {
                        "occurrence": span.id,
                        "name": span.text.strip(),
                        "paid": False,
                        "state": "facts",
                        "reason": "Check the grant, printed stats and slots in Players.",
                    }
                )
            continue
        row = {"occurrence": span.id, "name": spec["name"], "paid": "slots" in spec}
        if context:
            saved, conn, pin = context
            from . import prepared_magic
            if account and prepared_magic.supported(spec, account):
                if held := prepared_magic.offer(saved.draft, probe, spec):
                    reason = account.reason("respond")
                    rows.append(dict(row,state="hold",reason=reason) if reason else dict(row,held=held))
                    continue
            pools = (
                paid_slots.for_spell(conn, pin, spec) if "caps" in spec else []
            )
            if pools:
                paid_slots.apply(saved, pin, probe, pools, grant)
            if account:
                grant["turn_spends"]=int(account.balances["slot"]["left"]==0)
                if reason:=account.reason(account.spell(spec)):
                    row.update(state="hold",reason=reason)
                    rows.append(row)
                    continue
            decision = applicability(saved, probe, spec, grant, pools)
            if not decision and grant.get("turn_spends"):
                try:
                    quote = evaluate(
                        saved,
                        probe.model_copy(update={"sequential_srd": True}),
                        (spec, source, grant),
                    )
                except Conflict:
                    decision = {
                        "status": "hold",
                        "reason": "active effects and casting requirements",
                    }
                else:
                    if quote.get("status") == "hold":
                        decision = quote
            if decision:
                row.update(state=decision["status"], reason=decision.get("reason"))
        rows.append(row)
    return {"status": "offers", "rows": rows, "holds": holds}


def _has_independent(ranks, level):
    from . import progression
    try:
        return bool(progression._capacity(tuple(sorted(ranks.items())), level).independent)
    except progression._Unsupported as exc:
        raise Gap("Check the class split") from exc


def bind(pair, sheet, attempt):
    if (
        not pair
        or pair[1].interpretation.review != "accepted"
        or pair[1].interpretation.version != attempt.version
    ):
        raise Conflict("Reopen the accepted character sheet.")
    fields = _Fields(*pair)
    catalog = _attack_catalog()
    try:
        span = next(s for s in fields.spans if s.id == attempt.occurrence)
        index = re.fullmatch(r"spellName(\d+)", span.locator.field)
        if not index:
            raise Gap

        def read(key):
            return fields.field("spell" + key, span.page).text.strip()

        name = read("Name" + index[1])
        source = read("Source" + index[1])
        reference = read("Page" + index[1])
        (spec,) = (
            r
            for r in catalog["rows"] + save_cast.catalog()
            if r["name"] == name and reference in r["references"]
        )
        cls = read("CastingClass0")
        prior = [
            item
            for item in spec["grants"]
            if item["caster"] == cls.lower() and item["source"] == source
        ]
        classes = sheet["classes"].strip()
        ranks = {}
        for token in re.split(r"[,/+]", classes):
            part = re.fullmatch(r"([^0-9]+?)\s+([1-9][0-9]?)", token.strip())
            if not part:
                raise Gap("Class levels")
            class_name, count = part.groups()
            class_name = class_name.lower()
            if not class_name or class_name in ranks:
                raise Gap("Class levels")
            ranks[class_name] = int(count)
        rank = ranks[cls.lower()]
        level = sum(ranks.values())
        if sheet.get("level") not in (None, level) or not 1 <= level <= 20:
            raise Gap
        mixed = len(ranks) > 1
        if mixed or any(s.locator.field == "CLASS  LEVEL" for s in fields.spans):
            if fields.field("CLASS  LEVEL").text.strip() != classes:
                raise Gap("Check class ranks")
        ability = read("CastingAbility0").lower()
        origin = source.lower() != cls.lower() and not prior
        if attempt.origin_ability is not None and not origin:
            raise Gap("Unexpected choice")
        ordinary = source == cls.title()
        if prior and not mixed:
            (profile,) = prior
        elif mixed and ordinary and ("slots" not in spec or _has_independent(ranks, level)):
            # The historical mixed grant can describe only one shared
            # schedule. Use the qualified source and its account choices.
            profile = None
        else:
            extra = {}
            if mixed:
                extra["progression"] = {
                    "proficiency": int(fields.field("ProfBonus").text),
                    "slots": paid_slots.capacities(
                        fields, span.page, {"slots": range(1, 10)}
                    ),
                }

            if origin:
                from .origin_occurrence import evidence

                extra["origin"] = evidence(
                    fields,
                    sheet,
                    span,
                    source,
                    int(read("SaveHit" + index[1])),
                    attempt.origin_ability,
                    catalog["rows"] + save_cast.catalog(),
                )
            decision = attack_worker.ask(
                {
                    "permission": {
                        **extra,
                        "action": spec["action"],
                        "source": source,
                        "caster": cls.lower(),
                        "ability": ability,
                        "level": level,
                        "classes": ranks,
                    }
                }
            )
            if decision.get("status") == "choice" and origin:
                if attempt.origin_ability is not None or not decision.get("abilities"):
                    raise Gap("Unexpected ability prompt")
                # Do not offer an unresolved choice if the printed attack,
                # scaling or another shared prerequisite would reject it.
                for option in decision["abilities"]:
                    bind(
                        pair,
                        sheet,
                        attempt.model_copy(update={"origin_ability": option}),
                    )
                return spec, source, decision
            if decision.get("status") == "hold":
                if not ordinary:
                    raise Gap("Unqualified grant")
                profile = None
            elif decision.get("status") == "qualified":
                profile = decision["grant"]
            else:
                raise Conflict("Check the installed class permissions.")
            if origin:
                ability = profile["ability"][:3].lower()
        values = None
        prepared = "spellPrepared" + index[1]
        if ordinary:
            from . import class_occurrence

            profile, values = class_occurrence.ordinary(
                fields, sheet, span.page, index[1], cls.lower(), ranks, ability, spec,
                profile if profile and "rank" not in profile else None,
            )
        elif not origin and "slots" in spec and any(
            s.page == span.page and s.locator.field == prepared for s in fields.spans
        ):
            if fields.field(prepared, span.page).text.strip().lower() not in {"yes", "true", "1", "prepared", "on"}:
                raise Gap("Preparation")
        spec = {**spec, **profile}
        if attempt.payer is not None and (
            attempt.slot is None or attempt.triggered or "payment_options" not in spec
        ):
            raise Gap("Unexpected spell account")
        if "slots" in spec:
            if attempt.selected:
                raise Gap("Review this grant")
            if options := spec.get("payment_options"):
                caps = {}
                for tier, capacity in options.values():
                    caps[tier] = max(caps.get(tier, 0), capacity)
                if attempt.slot is not None and not attempt.triggered:
                    if attempt.payer not in options:
                        raise Gap("Select a verified spell account")
                    tier, capacity = options[attempt.payer]
                    if tier != attempt.slot:
                        raise Gap("Check the selected account")
                    caps[tier] = capacity
                spec["caps"] = caps
            else:
                spec["caps"] = paid_slots.capacities(fields, span.page, spec)
        elif any(
            v is not None for v in (attempt.slot, attempt.adjust, attempt.sequences)
        ):
            raise Gap("Cantrip")
        if spec.get("roll_grant"):
            if (
                (values is None and (mixed or not prior))
                or ability != spec["ability"][:3].lower()
                or not 1 <= level <= 20
            ):
                raise Gap("Review the casting grant")
            dc = int(read("SaveDC0"))
            if not 1 <= dc <= 100:
                raise Gap("Check the printed save DC")
            return spec, source, dict(action=spec["action"], dc=dc,
                                      occurrence=attempt.occurrence, version=attempt.version)
        if spec.get("temporary") or spec.get("removal") or spec.get("timed"):
            if ability != spec["ability"][:3].lower() or not 1 <= level <= 20:
                raise Gap
            return (
                spec,
                source,
                {
                    "action": spec["action"],
                    "occurrence": attempt.occurrence,
                    "version": attempt.version,
                },
            )
        if spec.get("recovery"):
            score = sheet["abilities"][ability]
            if (
                ability != spec["ability"][:3].lower()
                or type(score) is not int
                or not 1 <= score <= 30
                or not 1 <= level <= 20
            ):
                raise Gap
            return (
                spec,
                source,
                {
                    "action": spec["action"],
                    "score": score,
                    "occurrence": attempt.occurrence,
                    "version": attempt.version,
                },
            )
        if "save" in spec:
            dc = int(read("SaveDC0"))
            if (
                attempt.selected
                or not 1 <= level <= 20
                or ability != spec["ability"][:3].lower()
                or not 1 <= dc <= 100
            ):
                raise Gap
            return (
                spec,
                source,
                {
                    "level": level,
                    "dc": dc,
                    "selections": [],
                    "printed_damage_bonus": 0,
                    "action": spec["action"],
                    "occurrence": attempt.occurrence,
                    "version": attempt.version,
                },
            )
        prof = int(fields.field("ProfBonus").text)
        bonus = int(read("SaveHit" + index[1]) if origin else read("AtkBonus0"))
        if (
            ability != spec["ability"][:3].lower()
            or int(read("SaveHit" + index[1])) != bonus
        ):
            raise Gap
        score = sheet["abilities"][ability]
        if values is not None:
            if values.attack != bonus:
                raise Gap("Check printed attack")
        elif not isinstance(score, int) or (score - 10) // 2 + prof != bonus:
            raise Gap
        lines = [
            s for s in sheet["attacks"].splitlines() if s.split("·")[0].strip() == name
        ]
        if len(lines) != 1:
            raise Gap
        attack = re.fullmatch(
            re.escape(name)
            + r"\s*·\s*([+-]?\d+)\s*·\s*(\d+)d(\d+)([+-]\d+)?\s+"
            + re.escape(spec["type"]),
            lines[0].strip(),
            re.IGNORECASE,
        )
        if not attack or int(attack[1]) != bonus:
            raise Gap
        program = json.loads((attack_worker.BUNDLE / "attacks.json").read_bytes())
        if program["canonical_sha256"] != catalog["pin"]:
            raise Gap("Mismatched release")
        step = next(
            r["steps"][0]
            for r in program["decision"]["routes"]
            if r["id"] == spec["action"]
        )
        if any(step.get(k) != spec.get(k) for k in ("on_hit", "delayed", "miss")):
            raise Gap("Mismatched hit effect")
        dice = step["dice"]
        if step["scale"] == "dice" and step["growth"]["basis"] == "character":
            dice = next(
                n
                for minimum, n in reversed(step["growth"]["tiers"])
                if level >= minimum
            )
        if (int(attack[2]), int(attack[3])) != (dice, step["sides"]):
            raise Gap
        fixed = int(attack[4] or 0)
        if fixed and (
            "feature" not in spec or fixed != bonus - prof or rank < step["minimum"]
        ):
            raise Gap("Unexpected attack modifier")
    except (KeyError, TypeError, ValueError, StopIteration) as exc:
        raise Conflict(
            "Check the attack, class, grant and source on the accepted sheet."
        ) from exc
    if attempt.selected and ("feature" not in spec or not fixed):
        raise Conflict("Check selected feature.")
    return (
        spec,
        source,
        {
            "occurrence": digest([attempt.occurrence, attempt.version, source]),
            "action": spec["action"],
            "source": profile["caster"]
            if source.lower() == profile["caster"]
            else source,
            "level": level,
            "class_level": rank,
            "ability": spec["ability"],
            "modifier": bonus - prof,
            "proficiency": prof,
            "printed_attack": bonus,
            "printed_damage_bonus": fixed,
            "selections": {spec["feature"]: [spec["action"]]}
            if attempt.selected
            else {},
            "remaining": {},
            "turn_spends": 0,
        },
    )


def _timed_policies():
    policies = {
        (r["program"], r["action"]): r.get("save", {}).get("on_failure")
        for r in save_cast.catalog()
        if r.get("save", {}).get("on_failure", {}).get("kind") != "next_attack"
    }
    for row in _attack_catalog()["rows"]:
        rider = row.get("on_hit", {})
        if rider.get("kind") == "condition":
            policies[digest(rider), row["action"]] = rider
    return policies


def _blocked_recovery(state):
    blocked = set()
    if not state or not any(e.prevention for e in state.active):
        return blocked
    programs = {r["action"]: r.get("on_hit") for r in _attack_catalog()["rows"]}
    for effect in state.active:
        term = effect.prevention
        if not term:
            continue
        expected = programs.get(term.action)
        if (
            not expected
            or digest(expected) != term.program
            or term.model_dump(exclude={"action", "program", "source_turn_started"})
            != expected
        ):
            raise Conflict("Check the active restriction program.")
        if term.operation == "regain_hp":
            blocked.update(effect.target_ids)
    return blocked


def evaluate(saved, attempt, binding, *, equipment=None):
    spec, source, grant = binding
    actor = attempt.actor
    rows = {row.id: row for row in saved.draft.entities}
    if actor not in rows or rows[actor].defeated:
        raise Conflict("Caster unavailable")
    from . import roll_cast
    from .combat_equipment import roll_modifier

    if spec.get("roll_grant"):
        return roll_cast.resolve(saved, attempt, spec, grant, rows, equipment=equipment)
    if len(attempt.targets) > 9 or len(attempt.rulings) > 7:
        raise Conflict("Check target count.")
    if spec.get("timed"):
        from . import timed_cast

        return timed_cast.resolve(saved, attempt, spec, grant, rows)
    if attempt.willing or attempt.consume_material:
        raise Conflict("Unexpected touch confirmation.")
    if len(attempt.targets) > 7:
        raise Conflict("Check targets")
    mixed = spec.get("save", {}).get("mixed")
    for ruling in attempt.rulings.values():
        if mixed:
            if ruling.defense != "normal" or set(ruling.defenses or {}) != set(
                mixed["types"]
            ):
                raise Conflict("Check defenses for each damage type.")
        elif ruling.defenses is not None:
            raise Conflict("Unexpected typed defenses.")
    if not spec.get("save", {}).get("type_save") and any(
        r.type_answer is not None for r in attempt.rulings.values()
    ):
        raise Conflict("Unexpected creature type.")
    if not spec.get("removal") and any(
        r.remove is not None for r in attempt.rulings.values()
    ):
        raise Conflict("Unexpected condition choice.")
    if spec.get("recovery") and len(attempt.targets) > 6:
        raise Conflict("Check healing recipients")
    if not spec.get("recovery") and (
        (len(attempt.targets) > 4 and not spec.get("save", {}).get("selection"))
        or attempt.roll_mode is not None
    ):
        raise Conflict("Check targets")
    if not spec.get("save", {}).get("direct") and any(
        r.cover is not None for r in attempt.rulings.values()
    ):
        raise Conflict("Unexpected cover ruling.")
    hit_condition = spec.get("on_hit", {}).get("kind") == "condition"
    if not hit_condition and any(r.condition_immune for r in attempt.rulings.values()):
        raise Conflict("Unexpected condition immunity.")
    condition = spec.get("save", {}).get("on_failure")
    if condition and condition.get("kind") == "next_attack":
        condition = None
    if condition and any(
        r.defense not in ("normal", "immunity") or r.save is not None
        for r in attempt.rulings.values()
    ):
        raise Conflict("Check condition immunity.")
    targets = set(attempt.targets)
    if targets != set(attempt.rulings) or any(
        k not in rows or rows[k].defeated for k in targets
    ):
        raise Conflict("Check targets")
    if spec.get("save", {}).get("on_death") and (
        any(rows[k].companion_card for k in targets)
        or any(
            targets.intersection(effect.summon_ids)
            for effect in (saved.draft.effects.active if saved.draft.effects else [])
        )
    ):
        raise Conflict("Resolve summoned creatures manually for this cast.")
    if not attempt.sequential_srd:
        raise Conflict("Choose the sequential SRD ruling.")
    blocked = _blocked_recovery(saved.draft.effects)
    if spec.get("temporary"):
        return temporary_cast.resolve(saved, attempt, spec, grant, rows[actor])
    if spec.get("removal"):
        from . import condition_recovery

        return condition_recovery.resolve(
            saved, attempt, spec, grant, rows, _timed_policies(), blocked
        )
    if spec.get("recovery"):
        return recovery_cast.resolve(saved, attempt, spec, grant, rows, blocked)
    if grant["printed_damage_bonus"] and not attempt.selected:
        return {
            "status": "feature",
            "bonus": grant["printed_damage_bonus"],
            "feature": spec["feature"].replace("_", " ").title(),
        }
    record = saved.model_dump(mode="json", by_alias=True)
    facts = {
        "record_digest": digest(record),
        "ruleset": "srd-5.2.1",
        "actors": {},
        "effects": {},
    }
    flags = {}
    saves = {}
    for k in targets | {actor}:
        rule = attempt.rulings.get(k)
        item = {"features_complete": True, "defenses_complete": True}
        if k == actor:
            item["features"] = list(grant["selections"])
        if rule:
            flags[k] = rule.model_dump(include={"advantage", "disadvantage", "scope"})
            if hit_condition:
                flags[k]["condition_immune"] = rule.condition_immune
            if rule.save is not None:
                saves[k] = {
                    "constitution": roll_modifier(
                        equipment, k, "saving_throw", rule.save
                    )
                }
            if mixed:
                item["adjustments"] = [
                    {
                        "key": f"typed-{i}",
                        "kind": rule.defenses[kind],
                        "damage_types": [kind],
                    }
                    for i, kind in enumerate(mixed["types"])
                    if rule.defenses[kind] != "normal"
                ]
            elif not condition and rule.defense != "normal":
                item["adjustments"] = [
                    {
                        "key": "adjudicated",
                        "kind": rule.defense,
                        "damage_types": [spec["type"]],
                    }
                ]
        facts["actors"][k] = item
    state = saved.draft.effects
    automatic, ranks = roll_cast.bindings(state)
    next_attacks = []
    sources = {}
    recipients = {}
    sight_blocked = set()
    policies = None
    relevant = set()
    for effect in state.active if state else []:
        if effect.capability:
            if effect.concentration:
                facts["effects"][effect.id]={"rule":"reviewed:maintenance-only"}
            if (effect.capability.kind=="link" and effect.source_id==actor and "save" not in spec
                    and targets.intersection(effect.target_ids)):
                raise Conflict("Resolve the additional damage on this spell attack at the table.")
            continue
        if effect.standard:
            if effect.concentration:
                facts["effects"][effect.id]={"rule":"reviewed:maintenance-only"}
            continue
        if effect.activation:
            continue
        if effect.roll_grant and effect.roll_grant.armor:
            if effect.concentration:
                facts["effects"][effect.id] = {"rule":"reviewed:maintenance-only"}
            continue
        if effect.id in automatic:
            facts["effects"][effect.id] = {"rule": automatic[effect.id]}
            continue
        if roll := effect.next_attack:
            if "save" not in spec:
                if state.replay_locked:
                    raise Conflict("Unlock this turn before rolling.")
                term = roll.model_dump(exclude={"action", "program", "turn_started"})
                if digest(term) != roll.program:
                    raise Conflict("Check the next attack modifier.")
                next_attacks.append(
                    {
                        "id": effect.id,
                        "target": effect.target_ids[0],
                        "action": roll.action,
                        "program": roll.program,
                    }
                )
            continue
        if effect.prevention or effect.terrain or effect.delayed:
            continue
        if effect.roll_grant and effect.roll_grant.retry:
            if actor in effect.target_ids:
                raise Conflict("The caster is incapacitated.")
            facts["effects"][effect.id]={"rule":"reviewed:maintenance-only"}
            for target in effect.target_ids:
                if target in targets:
                    recipients.setdefault(target,[]).append(effect.roll_grant.program)
                    sources.setdefault(target,[]).append(effect.roll_grant.program)
            continue
        if term := effect.condition:
            if policies is None:
                policies = _timed_policies()
            policy = policies.get((term.program, term.action))
            if (
                not policy
                or policy["name"] != term.name
                or policy["until"] != term.until
            ):
                raise Conflict("Check the active condition program.")
            if policy.get("cannot_see"):
                sight_blocked.update(effect.target_ids)
            for recipient in effect.target_ids:
                sources.setdefault(recipient, []).append(term.program)
            continue
        if effect.source_id not in targets and not (
            set(effect.target_ids) & (targets | {actor})
        ):
            continue
        if (
            not condition
            and targets.intersection(effect.target_ids)
            and effect.stages
            and effect.stages.ends_on_damage
        ):
            raise Conflict("Resolve damage to this staged effect manually.")
        relevant.add(effect.id)
        role = attempt.reviewed.get(effect.id)
        if role and role != "neutral":
            if not effect.concentration:
                raise Conflict("Check the source of this effect.")
            facts["effects"][effect.id] = {"rule": role}
        elif effect.source_id in targets and effect.concentration:
            facts["effects"][effect.id] = {"rule": "reviewed:maintenance-only"}
    if targets and (
        relevant != set(attempt.reviewed)
        or any(rows[i].conditions for i in targets | {actor})
    ):
        raise Conflict(
            "Resolve relevant conditions or check active effects before casting."
        )
    save = spec.get("save", {})
    if actor in sight_blocked and (
        "visible" in save.get("mixed", {}).get("requirements", [])
        or save.get("visible")
        or save.get("direct", {}).get("visible")
        or save.get("selection", {}).get("first_visible_required")
    ):
        raise Conflict("The caster cannot see. Check sight before targeting.")
    if "save" in spec and state:
        # The simultaneous resolver requires a rule identity for every active
        # effect. Only explicitly reviewed neutral or unrelated effects can be
        # represented without a roll contribution.
        for effect in state.active:
            facts["effects"].setdefault(
                effect.id, {"rule": "reviewed:maintenance-only"}
            )
    context = {
        "record_digest": digest(record),
        "review_digest": digest(facts),
        "ranks": ranks,
        "conditions": {k: ["unknown"] * len(r.conditions) for k, r in rows.items()},
    }
    base = interaction_snapshot(record, facts, context)
    if "save" in spec:
        if save.get("perception") and state and state.replay_locked:
            raise Conflict("Unlock this turn before casting.")
        if rows[actor].waiting_to_enter or (state and state.pending):
            raise Conflict("Resolve pending turns first.")
        # Preserve concentration ownership and the pinned original record.
        # Neutral effects supply no roll modifiers to their recipients.
        for effect in base["base"]["effects"].values():
            if effect["rule"] == "reviewed:maintenance-only":
                effect["targets"] = []
        if recipients:
            base["recipient_grants"]=recipients
        from . import standard_actions
        standard_actions.check_sight(saved.draft,save,attempt.targets)
        evading = {id:standard_actions.dodge_speed(saved.draft,rows[id]) for id in targets if standard_actions.dodging(saved.draft, rows[id])}
        return save_cast.resolve(
            base,
            attempt,
            spec,
            grant,
            [
                k
                for k, r in rows.items()
                if not r.defeated
                and not r.waiting_to_enter
                and not r.conditions
                and base["base"]["actors"][k]["hp"]
                and base["base"]["actors"][k]["maximum"]
            ],
            evading=evading,
            equipment=equipment,
        )
    reviewed = {
        "snapshot": digest(base),
        "actor": actor,
        "origin": base["base"]["actors"][actor]["origin"],
        "grant": grant,
        "save_bonuses": saves,
    }
    snap = attack_snapshot(record, facts, context, reviewed)
    x = snap["interaction"]
    x["base"]["effects"] = {
        k: v for k, v in x["base"]["effects"].items() if k in facts["effects"]
    }
    for effect in x["base"]["effects"].values():
        if effect["rule"] == "reviewed:maintenance-only":
            effect["targets"] = []
    x["spans"] = {k: v for k, v in x["spans"].items() if k in facts["effects"]}
    snap["review"]["snapshot"] = digest(x)
    for actor_id, ac in snap["ac"].items():
        if ac is not None:
            snap["ac"][actor_id], _ = roll_cast.armor_input(
                state, actor_id, ac, equipment if actor_id in targets else None
            )
    armor = roll_cast.armor_sources(state)
    if armor and "save" not in spec:
        snap["review"]["armor_grants"] = armor
    from . import standard_actions
    once={}
    if state and any(e.standard for e in state.active):
        if not targets <= flags.keys():
            raise Conflict("Check each target before resolving.")
        for k in targets:
            ruling=attempt.rulings[k]
            _,dis,links=standard_actions.attack_modifiers(saved.draft,rows[actor],rows[k],
                ruling.sees_attacker,None if ruling.distance_ft is None else ruling.distance_ft<=5,sequential=True)
            flags[k]["disadvantage"] |= dis
            if standard_actions.terms(saved.draft,k,"prone") and ruling.distance_ft<=5:
                flags[k]["advantage"]=True
            for link in links:
                effect=next(e for e in state.active if e.id==link)
                if not effect.standard:
                    continue
                once[link]=({"outgoing":actor,"mode":"disadvantage"} if effect.standard.kind=="outgoing"
                            else actor if effect.standard.kind=="hidden" else k)
        if once:
            snap["review"]["once"]=dict(once)
    if next_attacks:
        snap["review"]["next_attacks"] = next_attacks
    if recipients:
        distances={k:attempt.rulings[k].distance_ft for k in recipients}
        if None in distances.values():
            raise Conflict("Enter the distance to each affected target.")
        snap["review"].update(recipient_grants=recipients,distance_ft=distances)
    if sources:
        snap["review"]["condition_sources"] = sources
    data = {
        "snapshot": snap,
        "expected": digest(snap),
        "cast": str(attempt.cast),
        "ordered": True,
        "ledger": [],
        "eligible": flags
        or {
            k: {"advantage": False, "disadvantage": False, "scope": "character"}
            for k, r in rows.items()
            if not r.defeated and not r.waiting_to_enter and not r.conditions
        },
        "answers": [],
    }
    first = attack_worker.ask(data)
    # RulesEngine skips a singleton choice. Surface the same slot step to
    # the client so its normal auto-selection pins the balance sequences.
    # The worker still expects targets first in this case.
    if "caps" in spec and first.get("decision", {}).get("kind") == "targets":
        options = [
            level for level in spec["slots"] if grant["remaining"].get(str(level), 0)
        ]
        if len(options) != 1 or (
            attempt.slot is not None and attempt.slot not in options
        ):
            raise Conflict("Slot is unavailable.")
        if attempt.slot is None:
            if attempt.targets or attempt.answers:
                raise Conflict("Reopen the spell to confirm the available slot.")
            return {
                "status": "ask",
                "decision": {"kind": "slot", "options": options},
                "request": "slot",
            }
    if first.get("decision", {}).get("kind") == "slot":
        if attempt.slot is None:
            return first
        if attempt.slot not in first["decision"]["options"]:
            raise Conflict("Slot is unavailable.")
        data["answers"].append({"request": first["request"], "value": attempt.slot})
        first = attack_worker.ask(data)
    if first.get("decision", {}).get("kind") != "targets":
        return first
    rider = spec.get("on_hit")
    if rider or spec.get("delayed"):
        if state and (state.pending or state.replay_locked):
            raise Conflict("Resolve pending decisions or return to the current turn.")
        if targets and not attempt.requirements_checked:
            raise Conflict("Confirm casting range and components.")
        first["decision"].update(
            **(
                {"on_hit": rider}
                if rider
                else {"delayed": spec["delayed"], "miss": spec["miss"]}
            ),
            range=spec["range"],
            components=spec["components"],
        )
    if not targets:
        if attempt.answers:
            raise Conflict("Choose targets again")
        return dict(
            first, grant=source, damage_type=spec["type"], bonus=grant["printed_attack"]
        )
    data["answers"] += [
        {"request": first["request"], "value": attempt.targets},
        *attempt.answers,
    ]
    result = attack_worker.ask(data)
    if result.get("status") == "proposal":
        remaining = {e.id: e for e in state.active if e.next_attack} if state else {}
        for event in result["events"]:
            if spec.get("delayed") or "delayed" in event:
                from .delayed_damage import checked

                checked(
                    attempt,
                    spec,
                    [event["target"]] if event["hit"] else [],
                    [event["delayed"]] if "delayed" in event else [],
                    event["critical"],
                )
                if event["hit"]:
                    event["effect_label"] = spec["name"]
                else:
                    event["miss_damage"] = True
            due = {
                key
                for key, e in remaining.items()
                if e.target_ids[0]
                == (actor if e.next_attack.role == "attacker" else event["target"])
            }
            for link,who in list(once.items()):
                if isinstance(who,dict) or who in (actor,event["target"]):
                    due.add(link)
                    del once[link]
            if event.get("consumed", []) != sorted(due):
                raise Conflict("Check the attack modifiers before applying this roll.")
            for key in due:
                remaining.pop(key,None)
            expected = None
            if (
                rider
                and event["hit"]
                and not attempt.rulings[event["target"]].condition_immune
            ):
                expected = {
                    "action": spec["action"],
                    "source": actor,
                    "target": event["target"],
                    "change": rider,
                    **(
                        {"program": digest(rider)}
                        if hit_condition or rider["kind"] in {"prevent", "next_attack"}
                        else {}
                    ),
                }
            if ("timed_effect" in event) != (expected is not None) or event.get(
                "timed_effect"
            ) != expected:
                raise Conflict("Mismatched hit effect")
            if expected:
                event["effect_label"] = spec["name"]
    return result


def _standard(conn, world, encounter_id, run=None):
    access.guard(conn, world_id=world, encounter_id=encounter_id, scope=run)
    saved = repo.get_encounter(conn, world_id=world, encounter_id=encounter_id)
    if (
        not isinstance(saved, CombatEncounterRecord)
        or conn.execute(
            "SELECT 1 FROM combat.scene_template WHERE encounter_id=%s",
            (encounter_id,),
        ).fetchone()
    ):
        raise Conflict("Open a saved standard encounter.")
    from application_state.combat_encounters.service import _require_integrity

    _require_integrity(saved)
    return saved


def saved_light(scope, version, principal, encounter_id, request, authorize):
    from .combat_illumination import observe

    def load():
        with checked_unit_of_work() as conn:
            return _standard(conn, scope.world_id, encounter_id, request.run)

    saved = load()
    result = observe(scope, version, principal, saved, request)
    authorize()
    if load() != saved:
        raise Conflict("Encounter changed. Refresh lights.")
    return result


def handle(scope, owner, encounter_id, attempt, authorize, binding_version=None, *, principal=None):
    world = scope.world_id
    with checked_unit_of_work() as conn:
        saved = _standard(conn, world, encounter_id)
        from . import cast_commit
        from .combat_equipment import Contributions
        equipment = Contributions(scope, binding_version, principal, saved, conn)
        if isinstance(attempt, Armor):
            from .combat_equipment import display
            if attempt.revision != saved.revision:
                raise Conflict("Refresh before checking AC.")
            reply = display(saved, equipment)
            authorize()
            return reply
        if isinstance(attempt, Sight):
            from .timed_cast import sight

            reply = sight(saved, attempt)
            authorize()
            return reply
        if isinstance(attempt, Settlement):
            from .delayed_damage import settle

            reply = settle(saved, attempt, equipment=equipment)
            authorize()
            return reply
        from .action_economy import Decision, Inspect
        if isinstance(attempt, Decision) and attempt.revision+1==saved.revision and any(
                r.event==str(attempt.cast) and r.operation==digest(attempt.model_dump(mode="json"))
                for r in saved.draft.expenditures):
            authorize()
            return dict(status="saved",record=saved.model_dump(mode="json",by_alias=True))
        last = saved.draft.last_cast
        if last and last.revision == saved.revision:
            if isinstance(attempt, Undo):
                if (
                    last.undone
                    and last.cast == attempt.undo
                    and attempt.revision + 1 == saved.revision
                ):
                    authorize()
                    return {
                        "status": "saved",
                        "record": saved.model_dump(mode="json", by_alias=True),
                    }
            elif isinstance(attempt, Attempt) and last.cast == attempt.cast:
                if not last.undone and last.request == digest(
                    attempt.model_dump(mode="json")
                ):
                    authorize()
                    return {
                        "status": "saved",
                        "record": saved.model_dump(mode="json", by_alias=True),
                    }
                raise Conflict("Cast already handled.")
        if saved.revision != attempt.revision:
            raise Conflict("Encounter changed. Reload before casting.")
        if isinstance(attempt, Undo):
            if last and last.item_pc and last.cast == attempt.undo and not last.undone:
                from .player_inventory import stock
                stock.refund(conn,scope,saved,last)
            refund = (
                paid_slots.refund(conn, saved, last.payment)
                if last
                and last.payment
                and last.cast == attempt.undo
                and last.revision == saved.revision
                and not last.undone
                else None
            )
            from . import funding
            draft = cast_commit.undo(saved, attempt.undo, refund)
            funding.undo(conn, saved, attempt.undo, draft)
            return cast_commit.save(conn, saved, draft, authorize)
        row = next((a for a in saved.draft.entities if a.id == attempt.actor), None)
        if row and row.rule_actor and isinstance(attempt, (Inspect, Decision)):
            from .action_economy import Turn
            from .creature_actions import verify_pin

            verify_pin(saved, row)
            account = Turn(saved, row.id, {}, [], getattr(attempt, "cast", "inspect"))
            if isinstance(attempt, Inspect):
                authorize()
                return dict(status="allowances", economy=account.summary())
            return cast_commit.save(conn, saved, account.adjudicate(attempt), authorize)
        sheet = row and row.player_sheet
        if not sheet or sheet.native_world_id != scope.native_world_id:
            raise Conflict("Reopen the pinned sheet.")
        pin = storage.Pin(
            **scope.model_dump(),
            pc_id=sheet.pc_id,
            revision=sheet.revision,
            owner_id=owner,
        )
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
            ("players:" + world,),
        )
        found = conn.execute(
            "SELECT sheet FROM public.player_sheet_revision WHERE world_id=%s AND native_world_id=%s AND pc_id=%s AND revision=%s AND operation_id=%s",
            (*pin.params()[:4], sheet.operation_id),
        ).fetchone()
        if not found:
            raise Conflict("Pinned sheet changed.")
        from .action_economy import Turn
        from .player_inventory import stock
        prior=[]
        if saved.placement and binding_version is not None:
            prior=stock.db.history(scope,binding_version,pin.pc_id,saved.placement.campaign,conn=conn)
        trigger=getattr(attempt,"triggered",None)
        if isinstance(attempt, Offers):
            from .standard_actions import terms
            trigger = next((e.id for e in terms(saved.draft, attempt.actor, "held") if e.standard.spell), None)
        account=Turn(saved,attempt.actor,found[0],prior,getattr(attempt,"cast","inspect"),trigger=trigger)
        if isinstance(attempt, Inspect):
            authorize()
            return dict(status="allowances",economy=account.summary())
        if isinstance(attempt, Decision):
            return cast_commit.save(conn,saved,account.adjudicate(attempt),authorize)
        pair = storage._history(conn, pin)
        if isinstance(attempt, Offers):
            reply = available(pair, found[0], attempt, (saved, conn, pin),account)
            authorize()
            return reply
        binding = bind(pair, found[0], attempt)
        spec, _, grant = binding
        from . import prepared_magic
        if (trigger or attempt.ready is not None) and attempt.adjust is not None:
            raise Conflict("Manage slots separately.")
        rows = []
        if "caps" in spec and not trigger:
            rows = paid_slots.for_spell(conn, pin, spec)
            updated = paid_slots.apply(saved, pin, attempt, rows, grant)
            if updated:
                return cast_commit.save(conn, saved, updated, authorize)
        operation=account.spell(spec)
        grant["turn_spends"]=int(account.balances["slot"]["left"]==0)
        if trigger:
            operation=prepared_magic.unlock(saved,attempt,spec,account,grant)
        if reason:=account.reason(operation):
            authorize()
            return dict(status="hold",reason=reason,pools=rows)
        decision = applicability(saved, attempt, spec, grant, rows)
        if decision and decision["status"] != "empty":
            authorize()
            if decision["status"] == "hold" and rows:
                decision["pools"] = rows
            return decision
        try:
            result = evaluate(saved, attempt, binding, equipment=equipment)
            if attempt.ready is not None:
                draft=prepared_magic.prepare(saved,pin,attempt,spec,account,rows,result)
                return cast_commit.save(conn,saved,draft,authorize)
            if (not trigger and prepared_magic.supported(spec,account)
                and prepared_magic.can_prepare(saved.draft,attempt.actor)
                and result.get("decision",{}).get("kind")=="targets"):
                result["decision"]["can_ready"]=True
            if attempt.commit and result.get("status") == "proposal":
                prepared_magic.finish(saved.draft,attempt,spec,result)
                payment = (
                    paid_slots.charge(saved, pin, attempt, rows, result)
                    if rows
                    else None
                )
                from .standard_actions import finish_cast
                if not trigger:
                    finish_cast(saved.draft,attempt.actor,spec,result)
                draft = cast_commit.change(saved, attempt, result, payment)
                account.commit(draft,operation)
                return cast_commit.save(conn, saved, draft, authorize)
        except (ValueError, TypeError) as exc:
            raise Conflict(
                "Check actor facts and resolve pending effects before casting."
            ) from exc
        authorize()
        return dict(result, pools=rows) if rows else result
