"""Frozen Adventure sheet choices. Only a complete answer can produce a request."""
from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Literal
from unicodedata import normalize
from uuid import UUID, uuid5

from pydantic import BaseModel, ConfigDict, StrictInt, model_validator

from application_state.combat_encounters.scene_roster import (
    ExpectedEncounter, PlanScenePin, PrepareSceneRosterRequest, SceneRosterRow,
)
from .objective_evidence import ObjectiveGap
from .types import SavedSceneReply


@dataclass(frozen=True)
class SheetChoice:
    name: str
    row: SceneRosterRow


@dataclass(frozen=True)
class RosterGap:
    quote: str
    count: int
    reason: Literal["missing", "ambiguous", "unresolved"]
    choices: tuple[SheetChoice, ...]
    binding: str

    @staticmethod
    def passage(body_sha256, label, count, start, end, raw):
        # Preserve the full-card projection made at selection. A standalone
        # fragment can lose reference definitions elsewhere on the card.
        values = [body_sha256, label, count, start, end, raw]
        return sha256(json.dumps(values, separators=(",", ":")).encode()).hexdigest()


@dataclass(frozen=True)
class RosterReview:
    """Host-only. These matches are provisional and cannot be passed to prepare."""
    operation_id: UUID
    pin: PlanScenePin
    expected: ExpectedEncounter | None
    title: str
    body_sha256: str
    matches: tuple[SheetChoice, ...]
    gaps: tuple[RosterGap, ...]
    composition_supported: bool

    def with_answers(self, choices: dict[str, int]) -> PrepareSceneRosterRequest:
        """Resolve verified GM picks against this host-held offer. No new aliases or card."""
        if (not self.composition_supported or not self.gaps
                or set(choices) != {gap.quote for gap in self.gaps}):
            raise ValueError("Unresolved roster evidence")
        rows = [match.row for match in self.matches]
        for gap in self.gaps:
            index = choices[gap.quote]
            if (gap.reason != "ambiguous" or len(gap.choices) < 2
                    or type(index) is not int or not 0 <= index < len(gap.choices)):
                raise ValueError("Expected a choice among offered sheets")
            rows.append(gap.choices[index].row)
        return PrepareSceneRosterRequest(operation_id=self.operation_id, pin=self.pin, expected=self.expected,
            body_sha256=self.body_sha256, title=self.title, rows=tuple(sorted(rows, key=lambda row: row.start)))


def name_key(name):
    return " ".join(normalize("NFKC", name).casefold().split())


class SheetReply(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    question_turn: UUID
    turn_id: UUID
    change: Literal["select", "unresolved", "cancel", "reject"]
    key: UUID | None = None

    def validate_for(self, pending, turn_id):
        if (not isinstance(pending, PendingRoster) or self.turn_id != turn_id
                or self.question_turn != pending.question_turn or turn_id == self.question_turn):
            raise ValueError("Stale roster answer")
        if self.change == "select":
            if self.key not in pending.keys():
                raise ValueError("Sheet was not offered")
        elif self.key is not None:
            raise ValueError("Only a selection carries a sheet")


class PendingRoster(ObjectiveGap):
    """Retain the original offer and preceding choices across World navigation."""

    review: RosterReview
    saved_scene: SavedSceneReply | None = None
    picks: tuple[StrictInt, ...] = ()

    @model_validator(mode="after")
    def check_offer(self):
        review = self.review
        if self.saved_scene and not self.saved_scene.matches(review.pin):
            raise ValueError("Saved scene changed before clarification")
        if self.question_turn == self.origin_turn and self.picks:
            raise ValueError("An initial question cannot contain prior selections")
        if (self.origin_turn != review.operation_id or self.revision_id != review.body_sha256
                or self.searches or not review.composition_supported
                or len(self.picks) >= len(review.gaps)
                or len({gap.quote for gap in review.gaps}) != len(review.gaps)):
            raise ValueError("Invalid roster offer")
        for index, gap in enumerate(review.gaps):
            labels = [name_key(option.name) for option in gap.choices]
            if (gap.reason != "ambiguous" or len(labels) < 2 or not all(labels)
                    or len(set(labels)) != len(labels)
                    or len({choice.row.locator.statblock_id for choice in gap.choices}) != len(labels)):
                raise ValueError("No distinguishable set of saved sheets")
            first = gap.choices[0].row
            if (first.end - first.start != len(first.quote)
                    or gap.binding != gap.passage(review.body_sha256, gap.quote, gap.count,
                                                  first.start, first.end, first.quote)
                    or any((row.start, row.end, row.quote, row.count) !=
                           (first.start, first.end, first.quote, gap.count)
                           for row in (choice.row for choice in gap.choices))):
                raise ValueError("Sheet choices must identify the displayed card passage and count")
            if index < len(self.picks) and not 0 <= self.picks[index] < len(labels):
                raise ValueError("Invalid preceding sheet choice")
        return self

    @property
    def current(self):
        return self.review.gaps[len(self.picks)]

    def keys(self):
        return tuple(uuid5(self.question_turn, choice.row.model_dump_json()) for choice in self.current.choices)

    def selection(self, *, question_turn, key, turn_id):
        reply = SheetReply(question_turn=question_turn, turn_id=turn_id, change="select", key=key)
        reply.validate_for(self, turn_id)
        return reply

    def advance(self, turn_id, decision):
        decision.validate_for(self, turn_id)
        if decision.change == "unresolved":
            return self.model_copy(update={"question_turn": turn_id})
        if decision.change != "select":
            raise ValueError("No roster selection")
        picks = (*self.picks, self.keys().index(decision.key))
        if len(picks) < len(self.review.gaps):
            return self.model_copy(update={"question_turn": turn_id, "picks": picks})
        request = self.review.with_answers(dict(zip((g.quote for g in self.review.gaps), picks, strict=True)))
        return request.model_copy(update={"operation_id": turn_id})

    def successor(self, turn, decision, pending):
        return self.advance(turn.turn_id, decision)

    def card(self, *, preview=False):
        if preview:
            raise ValueError("A preview cannot authorize preparation")
        group = self.current
        last = len(self.picks) + 1 == len(self.review.gaps)
        return dict(question_turn=str(self.question_turn), mode="choose",
            prompt="Which saved sheet should I use?", preview=group.quote,
            consequence=("Choosing a sheet prepares the roster. Combat stays stopped." if last else
                         "I’ll keep this choice while we identify the other groups."),
            choices=[dict(key=str(key), name=option.name, kind="saved sheet", detail="", view=None)
                     for key, option in zip(self.keys(), group.choices, strict=True)])
