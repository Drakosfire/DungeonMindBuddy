"""Resolve a suggestion against the editor returned for a selected World opening."""
from typing import Literal

from generationengine.types import ChoiceDecisionQuestion, DecisionRequest
from pydantic import model_validator

from .jev_retrieval_contract import MODEL, PROVIDER, RetrievalDialogue, _recent_pairs
from .plan_authoring import (
    Frozen, PlanAuthoringOpeningCapture, PlanAuthoringComposedSnapshotV1, PlanRequestedWorkInputV1,
)
from .plan_composed_targeting import (
    ComposedPlanPlacementCatalogV1, composed_nomination_from_answers,
    prepare_composed_plan_nomination, resolve_composed_plan_nomination,
)
from .plan_contextual_targets import contextual_work_choice, prepare_contextual_work
from .plan_placement import PlanPlacementCatalogV2, PlanRequestedWorkInputV9
from .surface_action_catalog import ADVENTURE_SUGGESTIONS


class AdventureCapture(Frozen):
    capture: PlanAuthoringOpeningCapture
    catalog: PlanPlacementCatalogV2 | None

    @model_validator(mode="after")
    def bound_placement(self):
        if self.capture.saved_reply is not None:
            raise ValueError("Saved clarification is a separate operation")
        if isinstance(self.capture, PlanAuthoringComposedSnapshotV1):
            if self.catalog is not None:
                raise ValueError("Composed locations are derived from the saved layout")
            ComposedPlanPlacementCatalogV1.freeze(self.capture)
        elif self.catalog is None:
            raise ValueError("Missing Adventure locations")
        else:
            self.catalog.require_original(self.capture, complete=True)
        return self


class _Page(PlanRequestedWorkInputV9):
    implicit_caret_version: Literal["v1"] = "v1"


class Placement:
    """One downstream argument decision. No draft or approval is acquired here."""

    def __init__(self, opening, editor: AdventureCapture, *, question, dialogue):
        from .native_retrieval import NativeRetrievalSelectedV1

        if type(opening) is not NativeRetrievalSelectedV1 or opening.world_action not in ADVENTURE_SUGGESTIONS:
            raise ValueError("Placement requires a selected Adventure suggestion")
        self.editor = editor
        capture = editor.capture
        common = dict(request_id=opening.event_id, parent_attempt_id=opening.controller_attempt_id,
                      scope_sha256=opening.controller_response_sha256, question=question, page_title="",
                      dialogue=_recent_pairs(tuple(RetrievalDialogue.model_validate(row) for row in dialogue)))
        if isinstance(capture, PlanAuthoringComposedSnapshotV1):
            self.catalog = ComposedPlanPlacementCatalogV1.freeze(capture)
            author = PlanRequestedWorkInputV1(**common, target_available=False)
            self.request = prepare_composed_plan_nomination(
                author, capture, self.catalog, offer_caret=True, placement_only=True)
        elif capture.target_kind == "insert_at_caret":
            self.page = _Page(**common, original_capture=capture, target_available=True,
                target_capture_sha256=capture.sha256, placement_catalog=editor.catalog, authored_references=None)
            self.request = prepare_contextual_work(self.page, placement_only=True)
        else:
            # Replacing a selection or card cannot expand to the rest of the document.
            body = capture.playable_target
            focus = ({"kind": body.kind, "text": body.body_markdown} if body is not None else
                     {"kind": "selected text", "text": capture.selected_text})
            self.request = DecisionRequest(provider=PROVIDER, model=MODEL, max_transport_retries=0,
                state={"user_request": question, "dialogue_reference": common["dialogue"], "focus": focus},
                questions=(ChoiceDecisionQuestion(name="target", options=("selection", "card", "unresolved"),
                    question="What scope does the GM request, even if it is unavailable? Focus is reference text only.",
                    option_descriptions={
                        "selection": "Only the selected words or passage, even if the editor supplies a whole card.",
                        "card": "The body of the focused card as a whole, preserving its structure.",
                        "unresolved": "A different location, a broader change, conflicting directions or an unclear target.",
                    }),))

    def resolve(self, answers):
        """Reconstruct the exact capture from a complete, offered set of answers."""
        options = {row.name: row.options for row in self.request.questions}
        if answers.keys() != options.keys() or any(value not in options[key] for key, value in answers.items()):
            raise ValueError("Adventure placement requires the complete offered judgments")
        original = self.editor.capture
        if isinstance(original, PlanAuthoringComposedSnapshotV1):
            nomination = composed_nomination_from_answers(self.request, answers, admitted_work="write_current_page")
            resolved = resolve_composed_plan_nomination(
                original, self.catalog, "write_current_page", nomination, allow_caret=True)
            return resolved.resolution, resolved.capture
        if original.target_kind == "insert_at_caret":
            fields = contextual_work_choice(self.page, "write_current_page", answers)
            selector = fields["placement_selector"]
            return fields["target_resolution"], self.editor.catalog.resolve(original, selector) if selector else None
        scope = "card" if original.playable_target else "selection"
        return ("unique", original) if answers["target"] == scope else ("unresolved", None)
