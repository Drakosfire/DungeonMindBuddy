"""Read the recorded World or Run preparation without initiating a Core read."""

from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator

from application_state.world_mechanics.types import MechanicsLocator
from .build_related_pages import PagePointer
from .native_corpus import NativeCorpusAuthorityV1
from .native_context import Digest, NativePlayWorldPendingV1
from .native_plan_assertions import NativeGraphQueryV4, NativePlanQueryV2
from .native_plan_statements import NativePlanQueryUnavailableV1
from .native_statement_input import Strict
from .types import NativeCorpusUnavailableV1
from .rules_authority_types import canonical_sha256


from .first_read import FirstRead


class NativePlaySourceStartedV1(Strict):
    first_read: FirstRead | None = Field(default=None, exclude_if=lambda value: value is None)
    kind: Literal["native_play_source_started_v1"] = "native_play_source_started_v1"
    event_id: UUID
    sequence: int = Field(ge=0, strict=True)
    intent_event_id: UUID
    pending_sha256: Digest


class WorldSessionPointer(Strict):
    run_id: UUID
    review_revision: int = Field(strict=True, ge=1)
    title: str = Field(min_length=1, max_length=240)
    ended_at: AwareDatetime
    source_count: int = Field(strict=True, ge=0)


class WorldSessionCatalog(Strict):
    world_id: str = Field(min_length=1)
    sessions: tuple[WorldSessionPointer, ...] = Field(max_length=20)

    @model_validator(mode="after")
    def distinct_runs(self):
        if len({row.run_id for row in self.sessions}) != len(self.sessions):
            raise ValueError("Completed sessions must identify distinct Runs")
        return self


class WorldSheetPointer(Strict):
    world_id: str
    name: str = Field(min_length=1)
    draft_id: UUID
    locator: MechanicsLocator



class NativePlaySourceSettledV1(Strict):
    kind: Literal["native_play_source_settled_v1"] = "native_play_source_settled_v1"
    event_id: UUID
    sequence: int = Field(ge=0, strict=True)
    started_event_id: UUID
    authority: NativeCorpusAuthorityV1 | NativeCorpusUnavailableV1
    query: NativeGraphQueryV4 | NativePlanQueryV2 | NativePlanQueryUnavailableV1
    comparison_producer_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$",
                                                  exclude_if=lambda value: value is None)
    creative_page_sha256: Digest | None = Field(default=None, exclude_if=lambda value: value is None)
    # Host-only offer captured once after a World evidence decision.
    world_sheets: tuple[WorldSheetPointer, ...] = Field(default=(), exclude_if=lambda entries: not entries)
    world_sessions: WorldSessionCatalog | None = Field(default=None, exclude_if=lambda value: value is None)
    world_pages: tuple[PagePointer, ...] = Field(default=(), exclude_if=lambda pages: not pages)


def creative_build_lookup(execution):
    """The writer already asked for a source. Page orientation only labels an existing offer."""
    from .first_read import creative_discussion
    from .native_execution import orientation_origin

    start = next((e for e in execution.events if type(e) is NativePlaySourceStartedV1), None)
    if start is None or not start.first_read or not creative_discussion(execution):
        return False
    opening = execution.model_copy(update={"events": execution.events[:start.sequence]})
    return orientation_origin(opening) == "build"


def is_comparison_page(execution, artifact, revision):
    from .build_source_free import page_producer_digest
    producer = next((e.comparison_producer_sha256 for e in execution.events
                     if type(e) is NativePlaySourceSettledV1), None)
    return producer is not None and producer == page_producer_digest(
        execution.policy.action.intent, artifact, revision)


def world_page_only(execution):
    from .native_retrieval import NativeRetrievalSelectedV1
    return any(
        type(e) is NativeRetrievalSelectedV1 and e.core_focus == "page" for e in execution.events)


def play_source_state(receipt, execution):
    """Join the exact pending receipt to settled intent and its Core result."""
    from .native_retrieval import NativePlayIntentSelectedV1, NativeRetrievalAuthorizedV1, NativeRetrievalSelectedV1
    from .types import ProviderAttemptAuthorizedEventV1

    events = execution.events
    started = [event for event in events if type(event) is NativePlaySourceStartedV1]
    settled = [event for event in events if type(event) is NativePlaySourceSettledV1]
    pending = receipt.native_query
    if type(pending) is not NativePlayWorldPendingV1:
        if started or settled:
            raise ValueError("Source preparation requires a pending discussion")
        return None
    action = execution.policy.action
    world = action.surface_id == "world"
    if action.surface_id not in ("world", "play") or pending.question != action.intent.message:
        raise ValueError("Pending discussion source differs from its submitted question")
    # World uses the ordinary retrieval codec for both intent and later reads.
    if world:
        choices = [event for event in events if type(event) is NativeRetrievalSelectedV1][:1]
    else:
        choices = [event for event in events if type(event) is NativePlayIntentSelectedV1]
    if len(started) > 1 or len(settled) > 1 or len(choices) > 1:
        raise ValueError("Discussion source preparation requires one exact intent and settlement")
    attempts = [event for event in events if isinstance(event, ProviderAttemptAuthorizedEventV1)]
    if attempts and (type(attempts[0]) is not NativeRetrievalAuthorizedV1
                     or bool(attempts[0].play_intent_opening) == world):
        raise ValueError("Pending discussion source requires an intent-only first attempt")
    if attempts and attempts[0].domain_step == "domain_v1":
        # The vote is accounted as a provider call but cannot select a source.
        from .domain_history import check_domain_history
        check_domain_history(events, "world" if world else "play")
        attempts = attempts[1:]
    from .first_read import witness
    native = witness(execution)
    if started:
        start = started[0]
        if (not choices or start.intent_event_id != choices[0].event_id
                or start.sequence <= choices[0].sequence or (not world and choices[0].defers_source_reads)
                or choices[0].operation != ("finish_retrieval" if native else "discover_more")
                or start.pending_sha256 != canonical_sha256(pending)):
            raise ValueError("Discussion source preparation requires its actual source intent")
    if settled:
        result = settled[0]
        if result.creative_page_sha256 and not (
                world and native and creative_build_lookup(execution)):
            raise ValueError("Creative page label requires a Build research request")
        if result.comparison_producer_sha256 and not (
                world and choices and choices[0].core_focus == "comparison"):
            raise ValueError("Current page marker requires a World comparison")
        page_only = world and world_page_only(execution)
        if page_only != (getattr(result.query, "reason", None) == "current_page_only"):
            raise ValueError("Focused World read changed its source scope")
        if page_only:
            from .build_source_free import _check_scoped_page_events
            if (result.world_sheets or result.world_sessions or result.world_pages
                    or (action.intent.surface_id != "build" or not action.intent.origin_work)):
                raise ValueError("Focused Page settlement requires only the saved Build origin")
            _check_scoped_page_events(events, action.intent, producer=result.query.page_producer_sha256)
        native_authority = getattr(result.query, "authority", result.query)
        if (not started or result.started_event_id != started[0].event_id
                or result.sequence <= started[0].sequence
                or result.authority.managed_world_id != pending.managed_world_id
                or native_authority.managed_world_id != pending.managed_world_id):
            raise ValueError("Discussion source settlement differs from its exact pending World")
        if isinstance(result.query, NativePlanQueryV2) and (
                result.query.question != pending.question or native_authority.scope_mode != "world"
                or native_authority.campaign_id is not None or native_authority.session_id is not None):
            raise ValueError("Discussion Graph settlement differs from its pending World question")
        if isinstance(result.query, NativePlanQueryV2) and (
                type(result.authority) is not NativeCorpusAuthorityV1
                or any(getattr(result.authority, field) != getattr(native_authority, field) for field in (
                    "native_world_id", "binding_version", "revision_id", "domain_ref", "profile_ref",
                    "acquisition_epoch"))):
            raise ValueError("Discussion source and Graph settlement pins differ")
    if native:
        attempts = [a for a in attempts if a.provider_attempt_id != native.provider_attempt_id]
    if len(attempts) > 1:
        source_free = (choices and choices[0].operation == "finish_retrieval"
                       and not started and not settled)
        if not source_free and (not settled or settled[0].sequence >= attempts[1].sequence):
            raise ValueError("Discussion retrieval requires settled source preparation")
    return settled[0] if settled else None
