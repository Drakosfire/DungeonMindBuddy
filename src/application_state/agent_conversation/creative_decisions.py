"""Bind a GM's creative choice to admitted dialogue, separate from World evidence.

The caller supplies current authorization and the authoritative latest record.
Only the semantic selection crosses the model boundary. No dialogue parsing.
"""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from .native_statement_input import digest

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Identifier = Annotated[str, StringConstraints(min_length=1, pattern=r"^\S(?:.*\S)?$")]
Hash = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class _Record(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, revalidate_instances="always"
    )


class Scope(_Record):
    world: Identifier
    actor: Hash
    campaign: Identifier | None
    branch: Identifier
    audience: Literal["gm"]


class Source(_Record):
    """Host proof for a completed turn that the caller reauthorized for reuse."""

    scope: Scope
    conversation: UUID
    turn: UUID
    sequence: int = Field(gt=0)
    revision: int = Field(gt=0)
    pair_sha256: Hash


class Choice(_Record):
    """Semantic paraphrases, never quotations or instructions to perform work."""

    adopted: Text
    rejected: tuple[Text, ...]
    unresolved: tuple[Text, ...]

    @model_validator(mode="after")
    def distinct(self):
        values = (self.adopted, *self.rejected, *self.unresolved)
        if any("\x00" in value for value in values):
            raise ValueError("Unsupported character in creative choice")
        if len(set(values)) != len(values):
            raise ValueError("Contradictory or duplicate creative choice")
        return self


class Constraint(_Record):
    """Explicit rejection without any positive choice."""

    rejected: tuple[Text, ...] = Field(min_length=1)
    unresolved: tuple[Text, ...]

    @model_validator(mode="after")
    def distinct(self):
        values = (*self.rejected, *self.unresolved)
        if any("\x00" in value for value in values) or len(set(values)) != len(values):
            raise ValueError("Invalid or duplicate creative constraint")
        return self


class Adoption(_Record):
    """The offer index addresses the actual ordered exchanges supplied for this decision."""

    offer_exchange: int = Field(ge=0)
    choice: Choice


class Exclusion(_Record):
    """An explicit instruction for this scene, without a replacement idea."""

    scene: Text
    avoid: Text

    @model_validator(mode="after")
    def valid_text(self):
        if "\x00" in self.scene or "\x00" in self.avoid:
            raise ValueError("Unsupported character in scene exclusion")
        return self


class Revision(_Record):
    """A correction replaces the full state. Withdrawal carries no choice."""

    operation: Literal["correct", "constrain", "exclude", "withdraw"]
    replacement: Choice | Constraint | Exclusion | None

    @model_validator(mode="after")
    def complete(self):
        expected = {"correct": Choice, "constrain": Constraint, "exclude": Exclusion, "withdraw": type(None)}
        if type(self.replacement) is not expected[self.operation]:
            raise ValueError("Creative revision does not match the requested change")
        return self


class Decision(_Record):
    version: Literal["creative_decision_v1"] = "creative_decision_v1"
    sources: tuple[Source, ...] = Field(min_length=2)
    choice: Choice | Exclusion | Constraint | None

    @model_validator(mode="after")
    def lineage(self):
        if len(self.sources) == 2 and self.choice is None:
            raise ValueError("A decision cannot begin with withdrawal")
        first = self.sources[0]
        if any(s.scope != first.scope for s in self.sources):
            raise ValueError("Creative decision crossed scopes")
        if len({s.turn for s in self.sources}) != len(self.sources):
            raise ValueError("Repeated decision source")
        last = {}
        for source in self.sources:
            if source.sequence <= last.get(source.conversation, 0):
                raise ValueError("Out-of-order decision source")
            last[source.conversation] = source.sequence
        if first.conversation != self.sources[1].conversation:
            raise ValueError("Choice must follow its offer in the same conversation")
        return self


def bind_source(
    turn, *, scope: Scope, origin_actor: str, admitted_pair: dict
) -> Source:
    """Compare the exact pair after dialogue access checks, including proposed work."""
    from .dialogue_projection import completed_pair, prior_base

    envelope, _, _ = prior_base(turn)
    pair = completed_pair(turn)
    if (
        origin_actor != scope.actor
        or envelope.world_id != scope.world
        or pair is None
        or pair != admitted_pair
        or not pair["user"].strip()
        or not pair["assistant"].strip()
    ):
        raise ValueError("Missing or changed creative decision source")
    return Source(
        scope=scope,
        conversation=envelope.conversation_id,
        turn=envelope.turn_id,
        sequence=envelope.sequence,
        revision=envelope.revision,
        pair_sha256=digest(pair),
    )


def adopt(offers: tuple[Source, ...], gm: Source, selection: Adoption) -> Decision:
    selection = Adoption.model_validate(selection)
    if any(s.scope != gm.scope or s.conversation != gm.conversation for s in offers):
        raise ValueError("Offer list escaped the GM conversation")
    sequence = [s.sequence for s in offers] + [gm.sequence]
    if sequence != sorted(set(sequence)) or len(
        {s.turn for s in offers} | {gm.turn}
    ) != len(sequence):
        raise ValueError("Offer list must contain distinct preceding turns")
    if selection.offer_exchange >= len(offers):
        raise ValueError("Unknown creative offer")
    return Decision(
        sources=(offers[selection.offer_exchange], gm), choice=selection.choice
    )


def extend_constraint(current: Decision, offer: Source, pick: Choice | Constraint) -> Revision | None:
    """Carry the same offer forward. Only an explicit correction can lift a veto."""
    prior = current.choice
    if current.sources[0] != offer or not isinstance(prior, Constraint):
        return None
    fields = dict(
        rejected=tuple(dict.fromkeys((*prior.rejected, *pick.rejected))),
        unresolved=tuple(dict.fromkeys((*prior.unresolved, *pick.unresolved))),
    )
    if isinstance(pick, Constraint):
        combined = Constraint(**fields)
        if combined == prior:
            return None
        return Revision(operation="constrain", replacement=combined)
    return Revision(operation="correct", replacement=Choice(adopted=pick.adopted, **fields))


def revise(
    current: Decision, *, expected: str, gm: Source, change: Revision
) -> Decision:
    current = Decision.model_validate(current)
    change = Revision.model_validate(change)
    if current.choice is None or digest(current) != expected:
        raise ValueError("Stale or withdrawn creative decision")
    if change.operation == "constrain" and not isinstance(current.choice, Constraint):
        raise ValueError("Cannot replace a settled choice with a constraint")
    return Decision(sources=(*current.sources, gm), choice=change.replacement)


def writer_reference(
    current: Decision,
    *,
    selected: str,
    scope: Scope,
    authorized_sources: tuple[Source, ...],
) -> dict | None:
    """Revalidate the selected head at use. Never fall back to a previous revision."""
    current = Decision.model_validate(current)
    if (
        current.choice is None
        or selected != digest(current)
        or current.sources[0].scope != scope
        or current.sources != authorized_sources
    ):
        return None
    if isinstance(current.choice, Constraint):
        return {"kind": "gm_creative_constraint", **current.choice.model_dump(mode="json")}
    if isinstance(current.choice, Exclusion):
        return {"kind": "gm_scene_exclusion", **current.choice.model_dump(mode="json")}
    return {"kind": "gm_creative_choice", **current.choice.model_dump(mode="json")}
