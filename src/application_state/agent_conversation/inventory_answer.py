"""Render and verify a saved name lookup directly from its authorized selection."""
from uuid import uuid4
import re


def literal(value):
    # Catalog strings and query terms are data, including Markdown syntax.
    return re.sub(r"([\\`*_{}\[\]()<>#+.!|~&\-])", r"\\\1", " ".join(value.split()))


def render(inventory):
    if not inventory.results:
        return "Which name should I look for?"
    terms = " or ".join(f"“{literal(term)}”" for term in inventory.query.terms)
    suffix = f" matching {terms}" if terms else ""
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
            lines.append(f"Saved {label}{suffix} — {row.matched} of {row.searched}.")
            if row.names:
                lines.extend(f"- {literal(name)}" for name in row.names)
    return "\n\n".join(lines)


def completion_for(context, execution, opening):
    from .build_draft_answer import DraftDiscussionV1
    from .native_completion import SurfaceNativeCompletionV1
    from .native_retrieval import InventoryResult, NativeRetrievalSelectedV1

    if (execution.policy.action.surface_id != "world" or type(opening) is not NativeRetrievalSelectedV1
            or opening.world_action not in ("find", "list") or type(opening.inventory) is not InventoryResult
            or opening.inventory.world_id != execution.policy.action.intent.world_id):
        raise ValueError("Inventory answer requires this World’s typed lookup")
    return SurfaceNativeCompletionV1(
        surface_id=execution.policy.action.intent.surface_id, context_receipt_sha256=context.context_receipt_sha256,
        producing_provider_attempt_id=opening.controller_attempt_id, answer_context_status="discussion",
        answer_segments=[DraftDiscussionV1(kind="discussion", text=render(opening.inventory))], collaboration=None,
        saved_source_citations=[], native_body_citations=[], native_clause_citations=[], native_assertion_citations=[])


def validate_binding(execution, binding):
    from .native_retrieval import InventoryResult, NativeRetrievalSelectedV1

    events = execution.events
    selection = events[-2] if len(events) >= 2 else None
    if (events[-1] != binding or type(selection) is not NativeRetrievalSelectedV1
            or type(selection.inventory) is not InventoryResult
            or binding.inventory_selection != selection.event_id
            or binding.provider_attempt_id != selection.controller_attempt_id
            or binding.revision_receipt or binding.revision_replay or binding.revision_no_change
            or binding.claim_graph_event_ids):
        raise ValueError("Inventory answer differs from the selected operation")
    return selection


def bind(turn):
    from . import types as t

    execution = turn.graph_context_execution
    opening = execution.events[-1]
    completion = completion_for(turn.graph_context_receipt, execution, opening)
    binding = t.CompletionBindingEventV1(kind="completion_binding", event_id=uuid4(),
        sequence=len(execution.events), provider_attempt_id=opening.controller_attempt_id,
        completion_sha256=t.canonical_sha256(completion), claim_graph_event_ids={}, inventory_selection=opening.event_id)
    execution = execution.model_copy(update={"events": [*execution.events, binding]})
    validate_binding(execution, binding)
    return execution, completion
