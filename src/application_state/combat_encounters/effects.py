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
    ends_on_success: bool

    @model_validator(mode="after")
    def check_instruction(self):
        if (self.timing == "round") != (self.whose == "round"):
            raise ValueError("Round timing is independent of creature turns")
        if self.ends_on_success and self.action != "save":
            raise ValueError("Only a successful save can end an effect here")
        return self


class OngoingEffect(_State):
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
    end_queued_for: Identity | None = Field(default=None, exclude_if=lambda value: value is None)
    round_queued: bool = Field(default=False, exclude_if=lambda value: not value)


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


class EncounterEffects(_State):
    active: list[OngoingEffect] = Field(max_length=100)
    pending: list[EffectPrompt] = Field(max_length=500)
    recent: list[EffectReceipt] = Field(max_length=100)
    review_summons: list[Identity] = Field(max_length=100)
    # Back moves the cursor without rewinding the processed boundary.
    cursor: Counter
    processed: Counter

    def check_roster(self, actors: set[str]) -> None:
        def actor_refs(ids):
            if len(set(ids)) != len(ids) or not actors.issuperset(ids):
                raise ValueError("Effect links must uniquely reference encounter actors")

        actor_refs(self.review_summons)
        effects = {effect.id: effect for effect in self.active}
        if len(effects) != len(self.active):
            raise ValueError("Duplicate effect ID")
        concentrating = set()
        for effect in self.active:
            actor_refs([effect.source_id])
            actor_refs(effect.target_ids)
            actor_refs(effect.summon_ids)
            if effect.instructions and not effect.target_ids:
                raise ValueError("Recurring instructions need a target")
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
