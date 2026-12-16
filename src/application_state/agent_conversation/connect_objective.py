"""Host-only identity gap in a directed Graph Connect request."""
from typing import Literal
from uuid import UUID, uuid5

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .objective_evidence import ObjectiveGap


class Participant(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    object_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    kind: str = ""
    detail: str = Field(default="", max_length=200)

    def label(self):
        return " · ".join(filter(None, (self.name, self.kind, self.detail)))


class PendingIdentity(ObjectiveGap):
    """The question turn identifies this revision. Only one endpoint remains open."""

    native_world_id: str
    binding_version: int
    missing: Literal["source", "target"]
    fixed: Participant
    predicate: str = Field(min_length=1, max_length=64)
    alternatives: tuple[Participant, ...]
    rejected: tuple[str, ...] = ()
    no_match: bool = False

    @model_validator(mode="after")
    def distinct_participants(self):
        ids = {item.object_id for item in self.alternatives}
        if self.no_match and (ids or not self.searches):
            raise ValueError("Only an empty search can have no match")
        if (not self.rejected and len(ids) < 2) or ids.intersection(self.rejected):
            raise ValueError("Invalid set of Connect choices")
        if len(ids) != len(self.alternatives) or self.fixed.object_id in ids:
            raise ValueError("Connect alternatives must identify distinct objects")
        return self

    def reject(self, turn_id):
        if not self.alternatives:
            raise ValueError("No choices to reject")
        return self.model_copy(update=dict(question_turn=turn_id, alternatives=(), no_match=False,
            rejected=(*self.rejected, *(p.object_id for p in self.alternatives))))

    def searched(self, turn_id, hint, choices, revision):
        if self.alternatives or not self.rejected:
            raise ValueError("A new hint is required")
        observation = self.observe(turn_id, hint, revision, found=bool(choices))
        return PendingIdentity.model_validate({**self.model_dump(), **observation,
            "alternatives": choices, "no_match": not choices})

    def successor(self, turn, change, pending):
        if change == "reject":
            return self.reject(turn.turn_id)
        if change == "search":
            return self.searched(turn.turn_id, turn.user_text, pending.alternatives, pending.revision_id)
        return super().successor(turn, change, pending)

    def display(self, person):
        if person.detail or sum(p.name.casefold() == person.name.casefold() for p in self.alternatives) > 1:
            return person.label()
        return person.name

    def choice_key(self, person):
        return str(uuid5(self.question_turn, person.object_id))

    def selection(self, *, question_turn, key, turn_id):
        if question_turn != self.question_turn:
            raise ValueError("Stale Connect answer")
        for person in self.alternatives:
            if self.choice_key(person) == key:
                return Continuation(question_turn=question_turn, turn_id=turn_id,
                                    change="select", participant=person.object_id)
        raise ValueError("Identity was not offered")

    @property
    def gap(self):
        return self.missing + "_identity"

    def card(self):
        names = [p.name for p in self.alternatives]
        shared = next((name for name in names if all(n in (name, "The " + name) for n in names)), None)
        if not names:
            prompt = "Who or what should I look for?"
        elif len(names) == 1:
            prompt = f"Did you mean {names[0]}?"
        else:
            prompt = f"Which {shared or 'record'} do you mean?"
        left, right = ("…", self.fixed.name) if self.missing == "source" else (self.fixed.name, "…")
        return dict(question_turn=str(self.question_turn), prompt=prompt,
                    preview=f"{left} → {self.predicate.replace('_', ' ')} → {right}",
                    consequence="Choose a match to save this connection." if names else "",
                    mode="choose" if names else "search",
                    **({"no_match": True} if self.no_match else {}),
                    choices=[dict(key=self.choice_key(person), name=person.name, kind=person.kind or "object",
                                  detail=person.detail, view=dict(path="/graph", parameter="node", id=person.object_id))
                             for person in self.alternatives])

    def resolve(self, *, question_turn: UUID, object_id: str) -> tuple[str, str, str]:
        if question_turn != self.question_turn:
            raise ValueError("Stale Connect answer")
        if not any(item.object_id == object_id for item in self.alternatives):
            raise ValueError("Identity was not offered")
        if self.missing == "source":
            return object_id, self.predicate, self.fixed.object_id
        return self.fixed.object_id, self.predicate, object_id


class Continuation(BaseModel):
    """A bounded decision for this particular claim, never a new write grant."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    question_turn: UUID
    turn_id: UUID
    change: Literal["select", "reverse", "role", "unresolved", "cancel", "reject", "search"]
    participant: str | None = None
    replacement: str | None = Field(default=None, min_length=1, max_length=64, exclude_if=lambda v: v is None)

    def validate_for(self, pending, turn_id):
        if pending is None or self.question_turn != pending.question_turn or self.turn_id != turn_id:
            raise ValueError("Stale Connect continuation")
        if (self.change == "role") != (self.replacement is not None):
            raise ValueError("Only a role correction supplies a new relationship")
        if (self.change == "reject" and not pending.alternatives) or (self.change == "search" and pending.alternatives):
            raise ValueError("Wrong Connect question state")
        if self.change in {"cancel", "unresolved", "reject", "search"}:
            if self.participant is not None:
                raise ValueError("No identity may be selected")
        elif self.change in {"select", "reverse", "role"}:
            pending.resolve(question_turn=self.question_turn, object_id=self.participant)
        else:
            raise ValueError("Unknown Connect continuation")


def begin(conn, turn):
    conn.execute("INSERT INTO agent.turn_graph_write (turn_id, root_turn_id) VALUES (%s, %s)",
                 (turn.turn_id, turn.turn_id))
