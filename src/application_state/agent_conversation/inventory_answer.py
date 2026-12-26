"""Render and verify a saved name lookup directly from its authorized selection."""
from uuid import uuid4
import re
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class InventoryQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    records: Literal["pages", "statblocks", "both"]
    terms: tuple[str, ...]
    output: Literal["names", "count"]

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
    names: tuple[str, ...] | None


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
            if (row.matched > row.searched or (row.names is None) != (self.query.output == "count")
                    or row.names is not None and len(row.names) != row.matched):
                raise ValueError("Inconsistent inventory result")
        return self


def literal(value):
    # Catalog strings and query terms are data, including Markdown syntax.
    return re.sub(r"([\\`*_{}\[\]()<>#+.!|~&\-])", r"\\\1", " ".join(value.split()))


def render(inventory):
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
            or opening.world_action not in ("find", "list") or opening.inventory != "local_v1"
            or result.world_id != execution.policy.action.intent.world_id):
        raise ValueError("Inventory answer requires this World’s typed lookup")
    if opening.inventory_query == "clarify":
        if result.results or result.query.terms:
            raise ValueError("An unresolved request cannot return matches")
    elif opening.inventory_query is not None and (opening.inventory_query != result.query or not result.results):
        raise ValueError("Inventory result differs from the admitted arguments")
    if opening.inventory_query != "clarify" and (
            (opening.world_action == "find" and not result.query.terms) != (not result.results)):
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
