"""GM-authored encounter effects. No executable rules or external identities."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Identity = Annotated[str, Field(min_length=1, max_length=128, pattern=r"\S")]
Label = Annotated[str, Field(min_length=1, max_length=160, pattern=r"\S")]
Counter = Annotated[int, Field(ge=0, le=2_147_483_647)]
Action = Literal["damage", "healing", "save", "reminder"]
Timing = Literal["start", "end", "round"]


class _State(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class EffectInstruction(_State):
    action: Action
    timing: Timing
    whose: Literal["source", "target", "each", "round"]
    instruction: Label
    amount: str = Field(max_length=40)
    dc: int | None = Field(ge=0, le=9999)
    ends_on_success: bool | Literal["recipient"]

    @model_validator(mode="after")
    def check_instruction(self):
        if (self.timing == "round") != (self.whose == "round"):
            raise ValueError("Round timing is independent of creature turns")
        if self.ends_on_success and self.action != "save":
            raise ValueError("Only a successful save can end an effect here")
        return self


class SaveStages(_State):
    phase: Literal["first", "repeat", "final"]
    initial: Label
    final: Label
    ends_on_damage: bool


class SpeedChange(_State):
    action: Identity
    kind: Literal["reduce_speed"]
    feet: int = Field(ge=1, le=100)
    include_special: Literal[True]
    expires: Literal["source_next_start"]


class ElapsedSpeed(_State):
    """Count complete initiative cycles independently of retained history."""
    action: Identity
    kind: Literal["increase_speed"]
    feet: int = Field(ge=1, le=100)
    include_special: Literal[True]
    expires: Literal["elapsed"]
    remaining_cycles: int = Field(ge=1, le=2_147_483_647)
    awaiting_source: bool


class ElapsedSense(_State):
    action: Identity
    program: str = Field(pattern=r"^[0-9a-f]{64}$")
    feet: int = Field(ge=1, le=2_147_483_647)
    remaining_cycles: int = Field(ge=1, le=2_147_483_647)
    awaiting_source: bool


class TimedCondition(_State):
    action: Identity
    program: str = Field(pattern=r"^[0-9a-f]{64}$")
    name: Label
    until: Literal["end_caster_next_turn"]
    source_turn_started: bool


class HitPrevention(_State):
    action: Identity
    program: str = Field(pattern=r"^[0-9a-f]{64}$")
    kind: Literal["prevent"]
    operation: Literal["regain_hp", "opportunity_attack"]
    expires: Literal["source_next_end", "target_next_start"]
    source_turn_started: bool

    @model_validator(mode="after")
    def check_clock(self):
        source = self.expires == "source_next_end"
        if (self.operation == "regain_hp") != source or (self.source_turn_started and not source):
            raise ValueError("Incompatible prevention clock")
        return self


class GroundEffect(_State):
    action: Identity
    program: str = Field(pattern=r"^[0-9a-f]{64}$")
    terrain: Literal["Difficult Terrain"]
    substrate: Literal["ground_in_cylinder"]
    ends: Literal["end_of_casters_next_turn"]
    extra_foot_per_foot: int = Field(ge=1, le=100)
    source_turn_started: bool


class NextAttack(_State):
    action: Identity
    program: str = Field(pattern=r"^[0-9a-f]{64}$")
    kind: Literal["next_attack"]
    role: Literal["attacker", "defender"]
    mode: Literal["advantage", "disadvantage"]
    until: Literal["end_of_casters_next_turn", "end_of_recipients_next_turn"]
    turn_started: bool

    @model_validator(mode="after")
    def check_direction(self):
        incoming = self.role == "defender"
        if incoming != (self.mode == "advantage") or incoming != (
            self.until == "end_of_casters_next_turn"
        ):
            raise ValueError("Incompatible next attack modifier")
        return self


class LaterDamage(_State):
    id: str = Field(pattern=r"^[0-9a-f]{64}$")
    cast: Identity
    source: Identity
    target: Identity
    action: Identity
    slot: int = Field(ge=1, le=9)
    program: str = Field(pattern=r"^[0-9a-f]{64}$")
    critical: bool
    count: int = Field(ge=1, le=100)
    sides: int = Field(ge=2, le=100)
    damage_type: Identity
    when: Literal["end_target_next_turn"]
    turn_started: bool


class Retry(_State):
    condition: Label
    ability: Label
    dc: int = Field(ge=1, le=100)
    bonuses: dict[Identity, int] = Field(max_length=11)


class RollGrant(_State):
    armor: Literal["maintained","elapsed"] | None = Field(default=None, exclude_if=lambda value: value is None)
    retry: Retry | None = Field(default=None, exclude_if=lambda value: value is None)
    action: Identity
    program: str = Field(pattern=r"^[0-9a-f]{64}$")
    remaining_cycles: int = Field(ge=1, le=2_147_483_647)
    awaiting_source: bool


class ActivatedTerm(_State):
    grant: Identity
    proof: str = Field(pattern=r"^[0-9a-f]{64}$")
    event: Identity
    kind: Literal["nonprovoking", "armor"]
    until: Literal["turn_end", "next_start"]
    value: int | None = Field(ge=1, le=100)


class StandardTerm(_State):
    """A consequence with a server-proven source and an independent lifetime."""
    kind: Literal["nonprovoking", "extra_movement", "evasion", "assist_attack",
                  "assist_roll", "hidden", "held", "retry", "grappled", "prone", "stable", "against", "outgoing", "light"]
    until: Literal["turn_end", "next_start", "removed", "elapsed", "next_end"]
    value: Counter | Label | None = None
    choice: Identity | None = None
    trigger: Label | None = None
    spell: Identity | None = None
    intent: Label | None = None
    origin_action: Identity | None = Field(default=None, exclude_if=lambda v: v is None)

    @model_validator(mode="after")
    def consistent(self):
        if self.origin_action is not None and self.kind != "prone":
            raise ValueError("Invalid posture source")
        window = {"light":"turn_end","against":"next_end","outgoing":"next_start","nonprovoking":"turn_end","extra_movement":"turn_end","evasion":"next_start",
                  "assist_attack":"next_start","assist_roll":"next_start","held":"next_start",
                  "retry":"elapsed"}.get(self.kind,"removed")
        if self.until != window or (self.kind == "held") != bool(self.trigger and self.choice):
            raise ValueError("Invalid standard action window")
        if self.kind != "held" and (self.choice or self.trigger) or bool(self.spell) != (self.choice=="cast"):
            raise ValueError("Invalid readied action")
        if bool(self.intent) != (self.kind == "retry"):
            raise ValueError("Invalid influence intent")
        expected = int if self.kind in ("evasion","extra_movement","hidden","retry","grappled") else str if self.kind in ("assist_roll","light","against") else type(None)
        if type(self.value) is not expected:
            raise ValueError("Invalid action value")
        return self


class CapabilityTerm(_State):
    choice: str = Field(pattern=r"^[a-f0-9]{64}$")
    kind: Literal["link", "armor", "light", "skill"]
    expires: int = Field(gt=0)
    value: int | None = None
    detail: Label | None = None


class OngoingEffect(_State):
    capability: CapabilityTerm | None = Field(default=None, exclude_if=lambda value: value is None)
    standard: StandardTerm | None = Field(default=None, exclude_if=lambda value: value is None)
    activation: ActivatedTerm | None = Field(default=None, exclude_if=lambda value: value is None)
    roll_grant: RollGrant | None = Field(default=None, exclude_if=lambda value: value is None)
    delayed: LaterDamage | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    next_attack: NextAttack | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    terrain: GroundEffect | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    prevention: HitPrevention | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    condition: TimedCondition | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    sense: ElapsedSense | None = Field(default=None, exclude_if=lambda value: value is None)
    speed: SpeedChange | ElapsedSpeed | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    stages: SaveStages | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    id: Identity
    name: Label
    source_id: Identity
    target_ids: list[Identity] = Field(max_length=100)
    summon_ids: list[Identity] = Field(max_length=100)
    owner_id: Identity | None
    concentration: bool
    notes: str = Field(max_length=1000)
    rounds_left: int | None = Field(ge=0, le=9999)
    instructions: list[EffectInstruction] = Field(max_length=8)
    # Decisions already issued at the current turn boundary, retained across saves.
    end_queued_for: Identity | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    round_queued: bool = Field(default=False, exclude_if=lambda value: not value)

    @model_validator(mode="after")
    def check_timed(self):
        if self.capability and (
            len(self.target_ids)!=1 or self.summon_ids or self.owner_id or self.instructions
            or self.standard or self.activation or self.rounds_left is None or self.delayed
            or self.next_attack or self.terrain or self.prevention or self.condition
            or self.sense or self.speed or self.stages or self.roll_grant
        ):
            raise ValueError("Invalid funded effect")
        if self.standard and (
            len(self.target_ids)!=1 or self.summon_ids or self.owner_id
            or self.concentration != bool(self.standard.spell) or self.instructions
            or self.rounds_left is not None or self.activation or self.end_queued_for
            or self.round_queued or self.roll_grant or self.delayed or self.next_attack
            or self.terrain or self.prevention or self.condition or self.sense or self.speed or self.stages
        ):
            raise ValueError("Invalid standard consequence")
        if self.activation and (
            self.target_ids != [self.source_id] or self.summon_ids or self.owner_id
            or self.concentration or self.instructions or self.rounds_left is not None
            or self.end_queued_for or self.round_queued or self.roll_grant or self.delayed
            or self.next_attack or self.terrain or self.prevention or self.condition
            or self.sense or self.speed or self.stages
            or (self.activation.kind == "armor") != (self.activation.value is not None)
        ):
            raise ValueError("Invalid self activation")
        retry = self.roll_grant.retry if self.roll_grant else None
        if retry:
            if (not set(self.target_ids) <= retry.bonuses.keys()
                or self.source_id in self.target_ids
                or any(abs(x)>100 for x in retry.bonuses.values())
                or len(self.instructions)!=1):
                raise ValueError("Check the save recipients")
            step=self.instructions[0]
            if (step.action,step.timing,step.whose,step.dc,step.ends_on_success)!=("save","end","target",retry.dc,"recipient"):
                raise ValueError("Check the recurring save boundary")
        if self.roll_grant and (
            self.concentration != (self.roll_grant.armor != "elapsed")
            or (self.roll_grant.armor and (retry or len(self.target_ids)!=1))
            or (not self.roll_grant.armor and self.roll_grant.remaining_cycles>10)
            or not 1 <= len(self.target_ids) <= 11
            or self.summon_ids or self.owner_id or self.stages or (not retry and self.instructions)
            or self.rounds_left is not None or (not retry and self.end_queued_for) or self.round_queued
            or self.sense or self.prevention or self.condition or self.terrain
            or self.speed or self.next_attack or self.delayed
        ):
            raise ValueError("A roll grant needs concentration, recipients and its own clock")
        if due := self.delayed:
            if (
                self.id != "later:" + due.id or self.source_id != due.source
                or self.target_ids != [due.target] or self.owner_id or self.summon_ids
                or self.concentration or self.stages or self.condition or self.next_attack
                or self.speed or self.prevention or self.terrain or self.rounds_left is not None
                or self.round_queued or (self.end_queued_for is not None and
                    (not due.turn_started or self.end_queued_for != due.target))
                or len(self.instructions) != 1
            ):
                raise ValueError("A later roll belongs to a single recipient")
            step = self.instructions[0]
            if (step.action, step.timing, step.whose, step.ends_on_success, step.dc) != (
                "reminder", "end", "target", False, None
            ):
                raise ValueError("Later damage requires a recipient end-turn decision")
        if self.next_attack and (
            self.terrain or self.condition or self.speed or self.prevention
            or self.concentration or self.stages or self.owner_id or self.instructions
            or self.summon_ids or self.rounds_left is not None or len(self.target_ids) != 1
            or self.round_queued or self.end_queued_for
        ):
            raise ValueError("A next attack needs one recipient and its own clock")
        if self.terrain and (
            self.condition or self.speed or self.prevention or self.concentration
            or self.stages or self.owner_id or self.instructions or self.summon_ids
            or self.rounds_left is not None or self.target_ids
        ):
            raise ValueError("Ground has a source clock and no creature recipients")
        if self.condition and (
            self.speed or self.concentration or self.stages or self.owner_id
            or self.instructions or self.summon_ids or self.rounds_left is not None
            or not self.target_ids
        ):
            raise ValueError("A timed condition needs recipients and its own source turn")
        if self.prevention and (self.speed or self.condition):
            raise ValueError("A hit restriction has its own lifetime")
        if self.sense and (
            len(self.target_ids) != 1 or self.end_queued_for or self.round_queued
            or self.speed or self.prevention or self.condition or self.next_attack
            or self.terrain or self.delayed or self.stages or self.owner_id
            or self.concentration or self.instructions or self.summon_ids
            or self.rounds_left is not None
        ):
            raise ValueError("A sense requires one recipient and a separate clock")
        elapsed = isinstance(self.speed, ElapsedSpeed)
        if elapsed and (self.end_queued_for or self.round_queued or not self.target_ids):
            raise ValueError("Elapsed speed needs recipients and a separate clock")
        if (self.speed or self.prevention) and (
            self.concentration
            or self.stages
            or self.owner_id
            or self.instructions
            or self.summon_ids
            or self.rounds_left is not None
            or (not elapsed and len(self.target_ids) != 1)
        ):
            raise ValueError(
                "A timed hit needs one recipient and its own source turn"
            )
        return self


class EffectPrompt(_State):
    """An unresolved decision. A null instruction index denotes damage to the caster."""

    id: Identity
    effect_id: Identity
    actor_id: Identity
    instruction_index: int | None = Field(ge=0, le=7)
    damage: int | None = Field(ge=1, le=999999)
    dc: int | None = Field(ge=0, le=9999)
    amount: str = Field(max_length=40)
    instruction: Label


class EffectReceipt(_State):
    """Historical labels survive expiry and roster removal without live links."""

    id: Identity
    effect_name: Label
    actor_name: Label
    instruction: Label
    result: Literal["applied", "skipped", "success", "failure", "ended"]
    value: int | None = Field(ge=0, le=999999)


class Boundary(_State):
    """Append order gives position. Identity survives Back and roster changes."""
    id: Identity
    kind: Literal["turn.start", "turn.end", "round.end", "effect.applied", "effect.ended"]
    actor: Identity | None
    number: Counter | None

    @model_validator(mode="after")
    def valid_actor(self):
        if (self.kind == "round.end") != (self.actor is None):
            raise ValueError("Only round close omits the actor")
        return self


class Lifetime(_State):
    effect: Identity
    name: Label
    source: Identity
    targets: list[Identity] = Field(max_length=100)
    applied: Counter
    began: Counter
    ended: Counter | None
    stop_after: Counter | None = Field(default=None, exclude_if=lambda value: value is None)


class DecisionRecord(_State):
    id: Identity
    effect: Identity
    step: int = Field(ge=0, le=7)
    at: Counter
    actor: Identity
    result: Literal["pending", "success", "failure", "applied", "skipped", "assumed", "cancelled"]


class MechanicalHistory(_State):
    version: Literal[1]
    stream: Identity
    ticks: list[Boundary] = Field(max_length=4096)
    intervals: list[Lifetime] = Field(max_length=1000)
    decisions: list[DecisionRecord] = Field(max_length=4096)

    def check_links(self, active, pending):
        if len({t.id for t in self.ticks}) != len(self.ticks):
            raise ValueError("Duplicate mechanical tick")
        intervals = {item.effect: item for item in self.intervals}
        if len(intervals) != len(self.intervals):
            raise ValueError("Duplicate effect lifetime")
        if len({i.applied for i in self.intervals}) != len(self.intervals):
            raise ValueError("Shared activation tick")
        for item in self.intervals:
            if not (item.began <= item.applied < len(self.ticks)
                    and self.ticks[item.applied].kind == "effect.applied"
                    and self.ticks[item.applied].actor == item.source
                    and len(set(item.targets)) == len(item.targets)):
                raise ValueError("Invalid mechanical interval")
            if item.stop_after is not None and (item.ended is None or not item.began <= item.stop_after < item.applied):
                raise ValueError("Invalid historical termination")
            if item.ended is None:
                effect = active.get(item.effect)
                if not effect or effect.source_id != item.source or effect.target_ids != item.targets:
                    raise ValueError("Missing active effect")
            elif (item.effect in active or not item.began <= item.ended < len(self.ticks)
                  or self.ticks[item.ended].kind != "effect.ended" or self.ticks[item.ended].actor != item.source):
                raise ValueError("Invalid mechanical end")
        keys = set()
        ids = set()
        prompts = {p.id: p for p in pending}
        for row in self.decisions:
            key = (row.effect, row.step, row.at, row.actor)
            if key in keys or row.id in ids or row.at >= len(self.ticks):
                raise ValueError("Invalid mechanical occurrence")
            ids.add(row.id)
            span = intervals.get(row.effect)
            if not span or row.actor not in span.targets or row.at < span.began:
                raise ValueError("Unbound mechanical decision")
            if row.effect in active and row.step >= len(active[row.effect].instructions):
                raise ValueError("Unknown mechanical step")
            if span.stop_after is not None and row.at > span.stop_after:
                raise ValueError("Decision after historical termination")
            if span.ended is not None and row.at >= span.ended and row.result != "cancelled":
                raise ValueError("Decision after effect termination")
            keys.add(key)
            prompt = prompts.get(row.id)
            if (row.result == "pending") != (prompt is not None) or (prompt and
                (prompt.effect_id, prompt.instruction_index, prompt.actor_id) != (row.effect, row.step, row.actor)):
                raise ValueError("Inconsistent mechanical prompt")
        for prompt in pending:
            if prompt.effect_id in intervals and prompt.instruction_index is not None and prompt.id not in ids:
                raise ValueError("Missing mechanical decision")


class TurnAnchor(_State):
    actor: Identity
    stream: Identity
    id: Identity


class EncounterEffects(_State):
    anchors: list[TurnAnchor] = Field(default_factory=list, max_length=100, exclude_if=lambda v: not v)
    history: MechanicalHistory | None = Field(default=None, exclude_if=lambda value: value is None)
    active: list[OngoingEffect] = Field(max_length=100)
    pending: list[EffectPrompt] = Field(max_length=500)
    recent: list[EffectReceipt] = Field(max_length=100)
    review_summons: list[Identity] = Field(max_length=100)
    # Back moves the cursor without rewinding the processed boundary.
    cursor: Counter
    processed: Counter

    # An explicit GM unlock names one recorded occurrence, never just an actor.
    retcon: Identity | None = Field(default=None, exclude_if=lambda v: v is None)

    @property
    def replay_locked(self):
        return self.cursor < self.processed and not self.retcon

    def latest_actor(self):
        # Back can select an older actor before the forward ticks autosave.
        if self.history:
            for t in reversed(self.history.ticks):
                if t.kind == "turn.start":
                    return t.actor
        return self.anchors[-1].actor if self.anchors else None

    def last_start(self, actor):
        if self.history:
            for t in reversed(self.history.ticks):
                if t.kind == "turn.start" and t.actor == actor:
                    return "start:" + t.id
        return next(("start:" + a.id for a in reversed(self.anchors) if a.actor == actor), "initial")

    def turn_positions(self):
        """The first recorded departure can predate our first recorded start."""
        positions = []
        if self.history:
            for i, tick in enumerate(self.history.ticks):
                if tick.kind == "turn.start" or (not positions and tick.kind == "turn.end"):
                    positions.append(i)
        return positions

    def selected_position(self):
        if self.cursor >= self.processed:
            return None
        positions = self.turn_positions()
        index = len(positions) - 1 - (self.processed - self.cursor)
        return positions[index] if index >= 0 else None

    def check_retcon(self, actor, number):
        if self.retcon is None:
            return
        pos = self.selected_position()
        tick = self.history.ticks[pos] if pos is not None else None
        if not tick or (tick.id, tick.actor, tick.number) != (self.retcon, actor, number):
            raise ValueError("Unlock the recorded actor and turn only")

    def check_roster(self, actors: set[str]) -> None:
        def actor_refs(ids):
            if len(set(ids)) != len(ids) or not actors.issuperset(ids):
                raise ValueError("Effect links must uniquely reference encounter actors")

        actor_refs(self.review_summons)
        effects = {effect.id: effect for effect in self.active}
        if len(effects) != len(self.active):
            raise ValueError("Duplicate effect ID")
        if self.history:
            self.history.check_links(effects, self.pending)
        concentrating = set()
        for effect in self.active:
            actor_refs([effect.source_id])
            actor_refs(effect.target_ids)
            actor_refs(effect.summon_ids)
            if effect.instructions and not effect.target_ids:
                raise ValueError("Recurring instructions need a target")
            if effect.delayed:
                prompts = [p for p in self.pending if p.effect_id == effect.id]
                if len(prompts) > 1 or (prompts and not effect.delayed.turn_started):
                    raise ValueError("Invalid later damage occurrence")
            if effect.concentration:
                if effect.source_id in concentrating:
                    raise ValueError("A caster can concentrate on only one effect")
                concentrating.add(effect.source_id)
            seen = set()
            owner = effect.owner_id
            while owner is not None:
                if owner not in effects or owner in seen:
                    raise ValueError("Missing or cyclic owning effect")
                seen.add(owner)
                owner = effects[owner].owner_id

        for effect in self.active:
            if effect.stages and (not effect.owner_id or len(effect.target_ids) != 1
                                  or len(effect.instructions) != 1 or effect.instructions[0].action != "save"
                                  or not effects[effect.owner_id].concentration):
                raise ValueError("Invalid staged save")
        if self.cursor > self.processed:
            raise ValueError("Unprocessed turn cursor")
        ids = [row.id for row in (*self.pending, *self.recent)]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate effect occurrence")
        for row in self.pending:
            parent = effects.get(row.effect_id)
            if parent is None:
                raise ValueError("Pending occurrence needs an active effect")
            index = row.instruction_index
            if index is None:
                if not parent.concentration or row.actor_id != parent.source_id or row.damage is None:
                    raise ValueError("Invalid concentration check")
            elif (index >= len(parent.instructions) or row.actor_id not in parent.target_ids
                  or row.damage is not None):
                raise ValueError("Invalid recurring occurrence")


def preserve_starts(before, after):
    """A GM may move the cursor. Recorded starts survive replay and checkpoints."""
    from application_state.errors import ApplicationStateConflictError
    old,new=before.effects,after.effects
    def starts(state):
        if not state or not state.history:
            return []
        return [TurnAnchor(actor=t.actor,stream=state.history.stream,id=t.id)
                for t in state.history.ticks if t.kind=="turn.start"]

    if new and new.retcon:
        new.check_retcon(after.active_turn_entity_id, after.round)
        # Unlocking never writes a new past, even before the first spend.
        if (not old or not old.history or old.history.stream != new.history.stream
                or old.processed != new.processed
                or [old.history.ticks[i] for i in old.turn_positions()]
                != [new.history.ticks[i] for i in new.turn_positions()]):
            raise ApplicationStateConflictError("Save the recorded turns before unlocking.")
    prior,current=starts(old),starts(new)
    anchors=old.anchors if old else []
    retained=new.anchors if new else []
    advance=(new.processed if new else 0)-(old.processed if old else 0)
    if anchors == retained and current[:len(prior)] == prior and len(current)-len(prior) <= advance:
        return
    # Export/restart can share an autosave batch with turns on either side.
    # Only a compacted suffix of newly observed starts may change the anchors.
    if new and (not old or not old.history or not new.history or new.history.stream != old.history.stream):
        by_actor = {}
        actors = {e.id for e in after.entities}
        for a in [*anchors, *prior]:
            by_actor.pop(a.actor, None)
            if a.actor in actors:
                by_actor[a.actor] = a
        suffix = [a for a in retained if by_actor.get(a.actor) != a]
        changed = {a.actor for a in suffix}
        kept = [a for a in by_actor.values() if a.actor not in changed]
        if (retained == kept + suffix and len(suffix) == len(changed)
                and changed <= actors
                and len(suffix)+len(current) <= advance):
            return
    raise ApplicationStateConflictError("Turn history changed. Reload before advancing or correcting an allowance.")
