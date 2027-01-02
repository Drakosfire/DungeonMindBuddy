"""Explicit local-operator experiments. No URL, header, environment or model selects a variant."""
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from application_state.agent_conversation.jev_retrieval_contract import OpeningPresentation
from application_state.agent_conversation.response_prompt import VOICE, ResponsePrompt, ResponsePromptComponent


Section = Annotated[str, Field(min_length=1, max_length=2048, pattern=r"[^\s]")]


class ReviewLimits(BaseModel):
    """Additional ceilings on optional reviews, never a grant or a new deadline for delivery."""
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    calls: int = Field(default=2, ge=0, le=2)
    reads: int = Field(default=2, ge=1, le=2)
    output_tokens: int = Field(default=1024, ge=128, le=1024)
    admission_ms: int | None = Field(default=None, ge=1, le=60000)
    effort: Literal["minimal", "low", "medium"] = "low"

    @property
    def final_first_batch(self):
        return self.reads == 1 or self.calls == 0

    @model_validator(mode="after")
    def supported(self):
        if self.calls == 0:
            if self.model_fields_set - {"calls", "reads"}:
                raise ValueError("Inactive review options")
        if "admission_ms" in self.model_fields_set and self.admission_ms is None:
            raise ValueError("Missing review deadline")
        return self


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, hide_input_in_errors=True)

    version: Literal["world_experiment_v1"]
    creative_decisions: bool = Field(default=False, exclude_if=lambda value: not value)
    writer_voice: str = Field(default=VOICE.text, min_length=1, max_length=4096)

    review: ReviewLimits | None = Field(default=None, exclude_if=lambda value: value is None)
    writer_effort: Literal["minimal", "low", "medium"] | None = Field(default=None, exclude_if=lambda value: value is None)
    opening: OpeningPresentation | None = Field(default=None, exclude_if=lambda value: value is None)
    synthesis: Section | None = Field(default=None, exclude_if=lambda value: value is None)
    reasoning: Section | None = Field(default=None, exclude_if=lambda value: value is None)
    review_read_description: Section | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def validate_sections(self):
        if any(getattr(self, k) is None for k in self.model_fields_set & {"writer_effort", "review"}):
            raise ValueError("Missing stage settings")
        if self.review is not None:
            if self.review == ReviewLimits():
                raise ValueError("Unchanged review settings")
            if not self.review.calls and (self.reasoning or self.review_read_description):
                raise ValueError("Inactive review section")
        if "opening" in self.model_fields_set and self.opening is None:
            raise ValueError("Missing opening settings")
        for name in self.model_fields_set & {"reasoning", "synthesis", "review_read_description"}:
            value = getattr(self, name)
            if value is None or "\x00" in value or not value.strip():
                raise ValueError("Missing experiment section")
        if self.review_read_description is not None:
            from .pi_evidence_review import READ
            if self.review_read_description == READ["description"]:
                raise ValueError("Redundant tool override")
        if not self.writer_voice.strip() or "\x00" in self.writer_voice:
            raise ValueError("Invalid writer voice")
        if "writer_voice" in self.model_fields_set and self.writer_voice == VOICE.text:
            raise ValueError("Redundant writer override")
        return self

    def digest(self):
        payload = json.dumps(self.model_dump(), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return sha256(payload.encode()).hexdigest()


def _local():
    if (os.environ.get("DMB_DEPLOYMENT_ENVIRONMENT") != "local"
            or os.environ.get("DMB_AUTH_MODE") != "local_operator"):
        raise ValueError("World experiments require explicit local operator mode")


@dataclass(frozen=True)
class _Run:
    profile: Profile
    digest: str
    world_id: str
    observe: object = None


def install(app, *, world_id: str, manifest: dict, observe=None) -> str:
    """Trusted fixture bootstrap only, before starting the local ASGI application."""
    _local()
    if not isinstance(world_id, str) or not world_id.strip() or type(manifest) is not dict:
        raise ValueError("Expected one fixture World and a manifest")
    if getattr(app.state, "world_experiment", None) is not None or app.middleware_stack is not None:
        raise ValueError("Configure one experiment before serving")
    if observe is not None and not callable(observe):
        raise ValueError("Invalid private observation callback")
    profile = Profile.model_validate(manifest)
    digest = profile.digest()
    app.state.world_experiment = _Run(profile, digest, world_id, observe)
    return digest


def bind(app, principal, body, trace):
    """Bind after authentication on the actual turn worker, including streamed requests."""
    run = getattr(app.state, "world_experiment", None)
    if run is None:
        return
    _local()
    if (not isinstance(run, _Run) or getattr(principal, "auth_method", None) not in ("local_operator", "local_session")
            or principal.role != "gm" or not body.world_question
            or getattr(body.owner_scope, "world_id", None) != run.world_id):
        raise ValueError("Experiment outside registered World operator scope")
    trace.world_experiment = run


def writer_prompt(trace, prompt: ResponsePrompt | None) -> ResponsePrompt | None:
    run = getattr(trace, "world_experiment", None)
    if run is None or (run.profile.writer_voice == VOICE.text and run.profile.synthesis is None):
        return prompt
    _local()
    if prompt is None or prompt.components.count(VOICE) != 1:
        raise ValueError("Writer voice unavailable for this prompt")
    components = prompt.components
    if run.profile.writer_voice != VOICE.text:
        replacement = ResponsePromptComponent("voice", "local-v1", run.profile.writer_voice)
        components = tuple(replacement if item == VOICE else item for item in components)
    if run.profile.synthesis is not None:
        components += (ResponsePromptComponent("synthesis", "local-v1", run.profile.synthesis),)
    return ResponsePrompt(components)


def review_prompt(trace):
    from .pi_evidence_review import INSTRUCTIONS, READ
    run = getattr(trace, "world_experiment", None)
    if run is None:
        return INSTRUCTIONS, READ
    _local()
    instructions, tool = INSTRUCTIONS, READ
    if run.profile.reasoning is not None:
        instructions += "\n\n" + run.profile.reasoning
    if run.profile.review_read_description is not None:
        tool = dict(READ, description=run.profile.review_read_description)
    return instructions, tool


def configure_opening(trace, fields):
    run = getattr(trace, "world_experiment", None)
    if run is None or run.profile.opening is None:
        return
    _local()
    if fields.get("source_scope") != "optional_v1":
        raise ValueError("Opening override requires an ordinary World question")
    fields["presentation"] = run.profile.opening
    if not run.profile.opening.optional_lookup:
        del fields["source_scope"]
        fields.pop("inventory_menu", None)


def stage_settings(trace):
    run = getattr(trace, "world_experiment", None)
    if run is not None:
        _local()
        return run.profile
    return None


def review_limits(trace):
    profile = stage_settings(trace)
    return profile.review if profile and profile.review else ReviewLimits()


def creative_access(adapter):
    scope = creative_scope(adapter)
    if scope is None:
        return None
    from application_state.agent_conversation.creative_grounding import Grounding
    from application_state.agent_conversation.conversation_objective import actor_key
    from .native_statement_clause_reads import revision_readers

    principal = adapter.native_principal
    if principal is None or actor_key(principal.subject) != scope.actor:
        return None
    return Grounding(scope, revision_readers(principal))


def creative_scope(adapter):
    """Only a verified owner or the explicitly installed local study."""
    from application_state.agent_conversation.service import ConversationAdmission
    from application_state.agent_conversation.conversation_objective import actor_key
    from application_state.agent_conversation.creative_decisions import decision_scope
    from .hosted_native_graph_access import HostedOwnerGraphPrincipal

    admission = getattr(getattr(adapter, "request", None), "_admission", None)
    principal = getattr(adapter, "native_principal", None)
    if (not isinstance(admission, ConversationAdmission) or getattr(principal, "role", None) != "gm"
            or actor_key(principal.subject) != admission.actor):
        return None
    if isinstance(principal, HostedOwnerGraphPrincipal):
        if (principal.auth_method != "hosted_owner" or not principal.dms_subject
                or principal.subject != f"hosted_dms:{principal.dms_subject}"
                or principal.managed_world_id != admission.world_id):
            return None
        return decision_scope(admission.world_id, admission.actor, hosted=True)
    run = getattr(getattr(adapter, "trace", None), "world_experiment", None)
    if (not isinstance(run, _Run) or not run.profile.creative_decisions
            or principal.auth_method not in ("local_operator", "local_session")
            or admission.world_id != run.world_id):
        return None
    return decision_scope(run.world_id, admission.actor, hosted=False)
