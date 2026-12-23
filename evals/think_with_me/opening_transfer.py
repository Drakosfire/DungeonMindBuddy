"""Offline construction and wire assertions only. No transport or scores."""
import json
from hashlib import sha256

from application_state.agent_conversation.jev_retrieval_contract import (
    NativeRetrievalDecisionInputV2,
    OpeningPresentation,
    prepare_decision,
)


def _encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


def _wire(decision):
    if (decision.provider, decision.model, decision.max_transport_retries) != (
        "typesafe", "jev-1.14.0", 0
    ):
        raise ValueError("Unexpected decision settings")
    questions = {}
    for q in decision.questions:
        if q.name in questions or set(q.options) != set(q.option_descriptions):
            raise ValueError("Unbound opening menu")
        questions[q.name] = dict(
            type="choice", instructions=q.question,
            criteria={key: q.option_descriptions[key] for key in q.options},
        )
    if list(questions) not in (
        ["requested_work", "source_scope"],
        ["requested_work", "source_scope", "requested_result"],
    ):
        raise ValueError("Unexpected World questions")
    return _encode(dict(state=decision.state, model=decision.model, questions=questions))


def construct(parent, *, archived_sha256, evidence):
    """Return the candidate only if the proposed wire changes one criterion.

    The caller owns archived Send identity and registration. A reconstructed
    parent cannot attest historical host authorization.
    """
    if type(parent) is not NativeRetrievalDecisionInputV2 or parent.presentation is not None:
        raise ValueError("Expected an unmodified World decision")
    if not isinstance(evidence, str) or not evidence.strip() or "\x00" in evidence:
        raise ValueError("Missing evidence guidance")
    original = parent.model_dump(mode="json", by_alias=True)
    baseline = NativeRetrievalDecisionInputV2.model_validate(original)
    wire = _wire(prepare_decision(baseline))
    if sha256(wire).hexdigest() != archived_sha256:
        raise ValueError("Opening differs from retained bytes")
    candidate = NativeRetrievalDecisionInputV2.model_validate({
        **original, "presentation": OpeningPresentation(evidence=evidence)
    })
    decision = prepare_decision(candidate)
    expected = json.loads(wire)
    expected["questions"]["requested_work"]["criteria"]["read_source"] += " " + evidence
    if _wire(decision) != _encode(expected):
        raise ValueError("Additional opening change")
    return candidate, decision, _encode(expected)


def verify_body(actual, expected):
    if type(actual) is not bytes or not actual or actual != expected:
        raise ValueError("SDK opening differs from expected bytes")
