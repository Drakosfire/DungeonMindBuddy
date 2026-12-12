"""Assess extracted claims against exact source blocks before automatic publication."""

from hashlib import sha256
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from application_state.ingest.document_publication import read_publication_assessment, save_publication_assessment
from apps.live_control_server.services.build_jev_source_assessment import RULES
from apps.live_control_server.models.extract_promote import ExactRunReviewAssertion
from graph_memory.graph_reference_text import mask_graph_reference_destinations as model_visible_passage

_MAX_ASSESSMENT_BYTES = 48_000


class _Judgment(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    index: int = Field(ge=0)
    verdict: Literal["entailed", "contradicted", "not_supported", "uncertain"]


class _Response(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    judgments: list[_Judgment]


_INSTRUCTIONS = (
    RULES + " Grade each claim independently using its own passages. Require direct support inside the cited exact"
    " excerpts. Surrounding blocks may disambiguate the excerpts or reveal qualifications, but cannot serve as"
    " uncited support. A match in topic or mention of the same"
    " names is insufficient. For a directed relationship verify both endpoints, their roles and the exact predicate."
    " In particular, 'near' does not mean 'located in'. Do not promote speculation, plans, conditions,"
    " negated claims or reports of belief into positive facts. Use only the four verdicts in the schema."
)


def assessment_passages(source_bytes: bytes, assertion: ExactRunReviewAssertion) -> list[str]:
    """Use whole verified source blocks so an anchor cannot clip a negation or qualification."""
    lines = source_bytes.decode("utf-8").splitlines(keepends=True)
    return list(dict.fromkeys(
        "".join(lines[item.start_line - 1:item.end_line]) for item in assertion.evidence
        if item.start_line is not None and item.end_line is not None
        and 1 <= item.start_line <= item.end_line <= len(lines)
    ))


def _instructions_for_claims(body: str) -> str:
    if any(row["assertion"].get("requires_played_occurrence") for row in json.loads(body)):
        return _INSTRUCTIONS + " When an assertion requires a played occurrence, require that the event itself happened."
    return _INSTRUCTIONS


def _request_assessment(model_id: str, body: str) -> dict:
    from openai import OpenAI

    from graph_memory.extraction.category_candidate_graph_extractor import _usage_from_response
    from llm.planner_pricing import usage_cost_usd

    response = OpenAI(timeout=60, max_retries=0).responses.parse(
        model=model_id, instructions=_instructions_for_claims(body), input=body, text_format=_Response, store=False,
    )
    if response.status != "completed" or response.output_parsed is None:
        raise ValueError("Markdown source assessment did not return a complete typed response")
    usage = _usage_from_response(response)
    cost = usage_cost_usd(
        model_id=model_id, input_tokens=usage["input_tokens"], output_tokens=usage["output_tokens"],
        cached_tokens=usage["cached_tokens"],
    )
    return {
        "response": response.output_parsed.model_dump(mode="json"), "usage": usage,
        "cost": cost, "requested_model": model_id, "returned_model": response.model,
    }


def assess_markdown_claims(work_id: int, model_id: str, claims: list[dict]) -> list[str]:
    """Send only claim content, matching source text and request-local indexes."""
    verdicts = ["uncertain"] * len(claims)
    batch = []
    size = 0
    for position, claim in enumerate(claims):
        claim_bytes = len(json.dumps(claim, ensure_ascii=False).encode("utf-8")) + 32
        if claim_bytes > _MAX_ASSESSMENT_BYTES:
            continue
        if len(batch) == 12 or size + claim_bytes > _MAX_ASSESSMENT_BYTES:
            _assess_batch(work_id, model_id, batch, verdicts)
            batch, size = [], 0
        batch.append((position, claim))
        size += claim_bytes
    if batch:
        _assess_batch(work_id, model_id, batch, verdicts)
    return verdicts


def _assess_batch(work_id, model_id, batch, verdicts):
    data = [{"index": index, **claim} for index, (_, claim) in enumerate(batch)]
    body = json.dumps(data, ensure_ascii=False, sort_keys=True)
    request_sha256 = sha256(json.dumps({
        "instructions": _instructions_for_claims(body), "schema": _Response.model_json_schema(), "input": body, "model": model_id,
    }, sort_keys=True).encode()).hexdigest()
    previous = read_publication_assessment(work_id, request_sha256)
    receipt = previous if previous is not None else _request_assessment(model_id, body)
    parsed = _Response.model_validate(receipt["response"])
    ordered = {judgment.index: judgment.verdict for judgment in parsed.judgments}
    if len(parsed.judgments) != len(batch) or set(ordered) != set(range(len(batch))):
        raise ValueError("Markdown source assessment did not account for every claim exactly once")
    if previous is None:
        save_publication_assessment(work_id, request_sha256, receipt)
    for index, (position, _) in enumerate(batch):
        verdicts[position] = ordered[index]
