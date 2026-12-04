"""Host-only provenance for a bounded neighborhood read."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class NeighborhoodReplayHop(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    relationship_id: str = Field(min_length=1, max_length=256)
    from_node_id: str = Field(min_length=1, max_length=256)
    to_node_id: str = Field(min_length=1, max_length=256)
    predicate: str | None = Field(default=None, min_length=1, max_length=256, exclude_if=lambda value: value is None)
    predicate_direction: Literal["incoming", "outgoing"] | None = Field(default=None, exclude_if=lambda value: value is None)


class NeighborhoodReplay(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    hops: list[NeighborhoodReplayHop] = Field(max_length=512)
    object_limit_pruned_ids: list[str] = Field(max_length=32)
    object_limit_pruned_count: int = Field(strict=True, ge=0)

    @model_validator(mode="after")
    def validate_inventory(self):
        identities = [hop.relationship_id for hop in self.hops]
        pruned = self.object_limit_pruned_ids
        if len(identities) != len(set(identities)):
            raise ValueError("Duplicate discovery relationship")
        if len(pruned) != len(set(pruned)) or len(pruned) > self.object_limit_pruned_count:
            raise ValueError("Invalid neighborhood pruning sample")
        return self


class ExcludedReplayCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    handle: str = Field(min_length=1, max_length=256)
    label: str = Field(min_length=1, max_length=256)
    kind: str = Field(min_length=1, max_length=128)


class RetrievalExclusionReplay(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    candidates: list[ExcludedReplayCandidate] = Field(max_length=32)
    total: int = Field(strict=True, ge=0)


class ReplayExclusionStep(RetrievalExclusionReplay):
    sequence: int = Field(strict=True, ge=0)


def replay_exclusion_steps(execution, *, start, stop):
    """Read explicit selected-event metadata inside this trace's attempt."""
    if not isinstance(execution, dict):
        return []
    return [
        ReplayExclusionStep(sequence=event["sequence"], **event["exclusion_replay"])
        for event in execution.get("events", [])
        if event["kind"] in {
            "native_plan_opening_selected_v1", "native_retrieval_selected_v1",
            "native_retrieval_selected_v2", "plan_jev_retrieval_selected_v1",
        }
        and start <= event["sequence"] and (stop is None or event["sequence"] < stop)
        and event.get("exclusion_replay") is not None
    ]


class ReplayRetrievalIntent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    options: list[str] = Field(max_length=8)
    selected: str


def replay_retrieval_intent(execution, *, start, stop):
    """Join a saved retrieval settlement to the decision that admitted it."""
    if not isinstance(execution, dict):
        return None
    from .build_intentional_response import RECORDED_SOURCE_NEED_OPTIONS
    from .native_plan_graph_need import GRAPH_NEED_MENUS
    from .surface_action_catalog import opening_action_menu

    events = {}
    for event in execution.get("events", ()):
        if event["sequence"] < start or (stop is not None and event["sequence"] >= stop):
            continue
        kind = event["kind"]
        if kind == "native_build_source_settled_v1":
            choice = events.get(event["work_event_id"], {})
            if choice.get("kind") == "build_requested_work_resolved_v1":
                selected = choice["resolution"].get("source_scope")
                if selected in RECORDED_SOURCE_NEED_OPTIONS:
                    # The saved resolution proves the selection, not the offered menu.
                    return ReplayRetrievalIntent(options=[selected], selected=selected)
        elif kind == "native_play_source_settled_v1":
            started = events.get(event["started_event_id"], {})
            choice = events.get(started.get("intent_event_id"), {})
            if started.get("kind") == "native_play_source_started_v1" and choice.get("kind") == "native_play_intent_selected_v1":
                options = opening_action_menu("play")
                selected = choice.get("requested_work")
                if selected in options:
                    return ReplayRetrievalIntent(options=list(options), selected=selected)
        elif kind == "native_plan_graph_query_settled_v1":
            started = events.get(event["started_event_id"], {})
            grant = events.get(started.get("authorization_event_id"), {})
            choice = events.get(grant.get("need_event_id"), {})
            if (started.get("kind") == "native_plan_graph_query_started_v1"
                    and grant.get("kind") == "native_plan_graph_query_authorized_v1"
                    and choice.get("kind") == "native_plan_graph_need_observed_v1"
                    and choice.get("choice") == "require_graph"):
                parent = choice.get("parent")
                options = (GRAPH_NEED_MENUS.get(parent.get("exclusion_guidance_version"))
                           if isinstance(parent, dict) else None)
                return ReplayRetrievalIntent(options=list(options or ("require_graph",)), selected="require_graph")
        if "event_id" in event:
            events[event["event_id"]] = event
    return None


class EffectiveRetrievalSelection(BaseModel):
    """Non-authoritative projection of a durable host selection."""
    model_config = ConfigDict(extra="forbid", frozen=True)
    sequence: int = Field(strict=True, ge=0)
    controller_attempt_id: str = Field(min_length=1, max_length=64)
    operation: str = Field(pattern=r"^(select_candidates|discover_more|finish_retrieval)$")
    selected_count: int = Field(strict=True, ge=0)


def effective_retrieval_selections(execution, *, start, stop):
    """Project actual selection events within one attempt, never model votes."""
    if not isinstance(execution, dict):
        return []
    return [
        EffectiveRetrievalSelection(
            sequence=event["sequence"],
            controller_attempt_id=str(event["controller_attempt_id"]),
            operation=event["operation"],
            selected_count=len(event["selected_handles"]),
        )
        for event in execution.get("events", [])
        if event.get("kind") in {"native_retrieval_selected_v1",
                                 "native_retrieval_selected_v2",
                                 "plan_jev_retrieval_selected_v1",
                                 "native_plan_opening_selected_v1",
                                 "native_plan_opening_selected_v2",
                                 "native_plan_opening_selected_v3"}
        and event.get("operation") is not None
        and start <= event["sequence"] and (stop is None or event["sequence"] < stop)
    ]
