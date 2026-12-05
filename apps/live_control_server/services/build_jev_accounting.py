"""Experimental host accounting; explicitly not an exact Jev tokenizer contract."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from typing import Callable

from application_state.agent_conversation.build_decision_context import (
    DEFAULT_QUESTION, DEFAULT_REQUEST, POLICY, SELECTION, LONG_LIMIT, selected_mode, phase,
)


class DecisionCapacityError(ValueError):
    """Content-free refusal of a prepared decision at its configured capacity."""

    def __init__(self, message: str, *, code: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class DecisionCapacity:
    phase_name: str | None
    request_tokens: int
    question_tokens: int

    @property
    def mode(self) -> str:
        return selected_mode(self.phase_name, self.request_tokens, self.question_tokens, policy=POLICY)


@dataclass(frozen=True)
class ExperimentalAccounting:
    """Trusted caller supplies an already loaded, offline o200k counter.

    No tokenizer installation, network loading, fallback or provider invocation
    occurs here. This opt-in estimate must not populate guaranteed-bound fields.
    """

    tokenizer_version: str
    count_tokens: Callable[[str], int] = field(repr=False, compare=False)

    def __post_init__(self):
        if (
            not isinstance(self.tokenizer_version, str)
            or not self.tokenizer_version.strip()
            or not callable(self.count_tokens)
        ):
            raise ValueError("offline tokenizer implementation required")

    @property
    def descriptor(self) -> dict:
        return {
            "policy": POLICY,
            "tokenizer": "tiktoken",
            "tokenizer_version": self.tokenizer_version,
            "encoding": "o200k_base",
            "multiplier": 2,
            "reserve": 4096,
            "raw_wire_limit_bytes": None,
            "question_limit_tokens": 32_000,
            "request_limit_tokens": 64_000,
            "guaranteed_upper_bound": False,
            "long_question_limit_tokens": LONG_LIMIT,
            "long_request_limit_tokens": LONG_LIMIT,
            "context_selection_policy": SELECTION,
        }

    def estimate(self, value: object) -> int:
        text = json.dumps(
            value, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        )
        count = self.count_tokens(text)
        if type(count) is not int or count < 0:
            raise ValueError("invalid offline tokenizer count")
        return 2 * count + 4096

    def _question_estimates(self, body: dict):
        for name, question in body["questions"].items():
            yield self.estimate({"model": body["model"], "state": body["state"],
                "questions": {name: question}})

    def question_estimate(self, body: dict) -> int:
        return max(self._question_estimates(body))

    def context_mode(self, body: dict, *, host_phase=None) -> str:
        return self.measure_capacity(body, host_phase=host_phase).mode

    def measure_capacity(self, body: dict, *, host_phase=None) -> DecisionCapacity:
        return DecisionCapacity(
            phase(body, host_phase=host_phase), self.estimate(body), self.question_estimate(body),
        )

    def validate(
        self, body: dict, raw: bytes, *, context_mode: str = "default", host_phase=None,
        require_selected_mode: bool = False, measured: DecisionCapacity | None = None,
    ) -> DecisionCapacity:
        """Check limits using the exact measurements of this request."""
        if host_phase is None and body["state"].get("context_accounting") != self.descriptor:
            raise ValueError("Decision experimental accounting descriptor differs")
        if context_mode not in {"default", "long_context"}:
            raise ValueError("Invalid decision context mode")
        check_mode = require_selected_mode or context_mode == "long_context"
        question_limit = LONG_LIMIT if context_mode == "long_context" else DEFAULT_QUESTION
        request_limit = LONG_LIMIT if context_mode == "long_context" else DEFAULT_REQUEST
        if check_mode:
            capacity = measured or self.measure_capacity(body, host_phase=host_phase)
            if capacity.mode != context_mode:
                if require_selected_mode:
                    raise ValueError("Prepared context mode differs from exact frozen request")
                raise ValueError("Long context differs from exact phase/capacity policy")
            phase_name = capacity.phase_name
            request_tokens = capacity.request_tokens
            question_tokens = capacity.question_tokens
        else:
            phase_name = phase(body, host_phase=host_phase) if host_phase is not None else None
            request_tokens = None
            question_tokens = 0
            for tokens in self._question_estimates(body):
                question_tokens = max(question_tokens, tokens)
                if question_tokens > question_limit:
                    break
        if question_tokens > question_limit:
            raise DecisionCapacityError(
                "Decision per-question context exceeds experimental estimate",
                code="decision_question_capacity_exceeded",
            )
        if request_tokens is None:
            request_tokens = self.estimate(body)
        if request_tokens > request_limit:
            raise DecisionCapacityError("Decision request context exceeds experimental estimate", code="decision_request_capacity_exceeded")
        return DecisionCapacity(phase_name, request_tokens, question_tokens)
