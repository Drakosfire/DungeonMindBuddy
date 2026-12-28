"""Render and verify a saved name lookup directly from its authorized selection."""
from uuid import UUID, uuid4
import re
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class InventoryQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    records: Literal["pages", "statblocks", "both"]
    # [] is meaningful. A blank item is never a valid search string.
    terms: tuple[Annotated[str, Field(pattern=r"\S")], ...]

    @field_validator("terms")
    @classmethod
    def nonempty(cls, terms):
        if any(not term.strip() for term in terms):
            raise ValueError("Blank inventory term")
        return terms


class InventoryMatches(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    searched: int = Field(ge=0, strict=True)
    matched: int = Field(ge=0, strict=True)
    names: tuple[str, ...]


class InventoryResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    world_id: str
    query: InventoryQuery
    results: dict[Literal["pages", "statblocks"], InventoryMatches | None]

    @model_validator(mode="after")
    def check_scope(self):
        keys = {"pages", "statblocks"} if self.query.records == "both" else {self.query.records}
        if not self.query.terms and not self.results:
            return self
        if self.results.keys() != keys:
            raise ValueError("Wrong inventory scope")
        for row in self.results.values():
            if row is None:
                continue
            if row.matched > row.searched or len(row.names) != row.matched:
                raise ValueError("Inconsistent inventory result")
        return self


def literal(value):
    # Catalog strings and query terms are data, including Markdown syntax.
    return re.sub(r"([\\`*_{}\[\]()<>#+.!|~&\-])", r"\\\1", " ".join(value.split()))


class LineupResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    world_id: str
    encounter_id: UUID
    revision: int = Field(strict=True, gt=0)
    title: str | None
    names: tuple[str, ...] | None

    @model_validator(mode="after")
    def require_complete_lineup(self):
        if (self.title is None) != (self.names is None):
            raise ValueError("Partial saved lineup")
        return self


def render(inventory):
    if isinstance(inventory, LineupResult):
        if inventory.names is None:
            return "I couldn’t verify that saved lineup. Reopen the encounter to check the latest roster."
        heading = (f"Saved lineup for {literal(inventory.title)} (revision {inventory.revision})"
                   f" — {len(inventory.names)} combatant{'' if len(inventory.names) == 1 else 's'}.")
        return "\n".join([heading, *(f"- {literal(name)}" for name in inventory.names)])
    if not inventory.results:
        return "Which name should I look for?"
    terms = " or ".join(f"“{literal(term)}”" for term in inventory.query.terms)
    suffix = f" matching {terms}" if terms else ""
    pages = inventory.results.get("pages")
    sheets = inventory.results.get("statblocks")
    if terms and pages and sheets and not pages.matched and not sheets.matched:
        return (f"I found no matches for {terms} in {pages.searched} saved page titles "
                f"or {sheets.searched} statblock names.")
    lines = []
    for kind, label in (("pages", "page titles"), ("statblocks", "statblock names")):
        if kind not in inventory.results:
            continue
        row = inventory.results[kind]
        if row is None:
            lines.append(f"I couldn’t check saved {label}.")
        elif not row.matched:
            lines.append(f"No saved {label}{suffix} ({row.searched} checked).")
        else:
            summary = f"Saved {label}{suffix} — {row.matched} of {row.searched}."
            if row.names:
                summary += "\n" + "\n".join(f"- {literal(name)}" for name in row.names)
            lines.append(summary)
    return "\n\n".join(lines)


def completion_for(context, execution, opening, result):
    from .build_draft_answer import DraftDiscussionV1
    from .native_completion import SurfaceNativeCompletionV1
    from .native_retrieval import NativeRetrievalSelectedV1

    if (execution.policy.action.surface_id != "world" or type(opening) is not NativeRetrievalSelectedV1
            or opening.world_action not in ("find", "list", "read_saved_lineup") or opening.inventory != "local_v1"
            or result.world_id != execution.policy.action.intent.world_id):
        raise ValueError("Inventory answer requires this World’s typed lookup")
    if opening.world_action == "read_saved_lineup":
        pin = execution.policy.action.intent.saved_lineup
        if (not isinstance(result, LineupResult) or pin is None
                or result.encounter_id != pin.encounter_id or result.revision != pin.revision):
            raise ValueError("Lineup differs from original encounter")
    elif not isinstance(result, InventoryResult):
        raise ValueError("Expected catalog results")
    elif opening.inventory_query is not None and result.query != opening.inventory_query:
        raise ValueError("Catalog result differs from the selected arguments")
    elif (opening.world_action == "find" and not result.query.terms) != (not result.results):
        raise ValueError("Missing or unrequested inventory results")
    return SurfaceNativeCompletionV1(
        surface_id=execution.policy.action.intent.surface_id, context_receipt_sha256=context.context_receipt_sha256,
        producing_provider_attempt_id=opening.controller_attempt_id, answer_context_status="discussion",
        answer_segments=[DraftDiscussionV1(kind="discussion", text=render(result))], collaboration=None,
        saved_source_citations=[], native_body_citations=[], native_clause_citations=[], native_assertion_citations=[])


def validate_binding(execution, binding):
    from .native_retrieval import NativeRetrievalSelectedV1

    events = execution.events
    selection = events[-2] if len(events) >= 2 else None
    if (events[-1] != binding or type(selection) is not NativeRetrievalSelectedV1
            or selection.inventory != "local_v1"
            or binding.inventory_result is None
            or binding.provider_attempt_id != selection.controller_attempt_id
            or binding.revision_receipt or binding.revision_replay or binding.revision_no_change
            or binding.claim_graph_event_ids):
        raise ValueError("Inventory answer differs from the selected operation")
    return selection


def bind(turn, result):
    from . import types as t

    execution = turn.graph_context_execution
    opening = execution.events[-1]
    completion = completion_for(turn.graph_context_receipt, execution, opening, result)
    binding = t.CompletionBindingEventV1(kind="completion_binding", event_id=uuid4(),
        sequence=len(execution.events), provider_attempt_id=opening.controller_attempt_id,
        completion_sha256=t.canonical_sha256(completion), claim_graph_event_ids={}, inventory_result=result)
    execution = execution.model_copy(update={"events": [*execution.events, binding]})
    validate_binding(execution, binding)
    return execution, completion


def read_lineup(conn, intent, authorize_current_access):
    from application_state.combat_encounters.roster_evidence import LineupChanged, RosterTarget, read_saved_lineup
    from application_state.combat_encounters.scene_template_types import PlanScenePin
    from application_state.content.playable_admission import admit_playable_revision
    from application_state.errors import ApplicationStateConflictError as Conflict

    def authorize(world):
        if authorize_current_access(world) is not True:
            raise Conflict("Lost access to encounter")

    pin = intent.saved_lineup
    if pin is None:
        raise Conflict("Missing original lineup")
    card = None
    if intent.surface_id == "plan":
        origin = intent.origin_work
        work = origin.work
        admitted = admit_playable_revision(conn, work.object_id, work.expected_revision_n,
            work.expected_content_sha256, expected_world_id=intent.world_id, require_current=True, require_clean=True)
        if admitted.work_object.object_revision != work.expected_revision:
            raise Conflict("Adventure changed since Send")
        card = PlanScenePin(document_id=work.object_id, scene_id=origin.playable_target.id,
            revision_n=work.expected_revision_n, content_sha256=work.expected_content_sha256,
            work_revision_id=admitted.work_revision.work_revision_id)
    target = RosterTarget(world_id=intent.world_id, encounter=pin.model_dump(), card=card)
    try:
        row = read_saved_lineup(conn, world_id=intent.world_id, target=target, authorize=authorize)
    except LineupChanged:
        authorize(intent.world_id)
        return LineupResult(world_id=intent.world_id, **pin.model_dump(), title=None, names=None)
    if row.target != target:
        raise Conflict("Wrong encounter")
    return LineupResult(world_id=intent.world_id, **pin.model_dump(), title=row.title, names=row.names)
