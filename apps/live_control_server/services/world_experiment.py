"""Explicit local-operator experiments. No URL, header, environment or model selects a variant."""
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from application_state.agent_conversation.response_prompt import VOICE, ResponsePrompt, ResponsePromptComponent


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, hide_input_in_errors=True)

    version: Literal["world_experiment_v1"]
    writer_voice: str = Field(default=VOICE.text, min_length=1, max_length=4096)

    @model_validator(mode="after")
    def validate_voice(self):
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
    if run is None or run.profile.writer_voice == VOICE.text:
        return prompt
    _local()
    if prompt is None or prompt.components.count(VOICE) != 1:
        raise ValueError("Writer voice unavailable for this prompt")
    replacement = ResponsePromptComponent("voice", "local-v1", run.profile.writer_voice)
    return ResponsePrompt(tuple(replacement if item == VOICE else item for item in prompt.components))
