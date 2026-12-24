"""Deterministic provider transports for the disposable fixture website."""

from __future__ import annotations

import json

import httpx
import httpx2


ANSWER = "A second lantern flashes from the far end of the quay."
FAILURE_PROMPT = "Fixture: simulate an incomplete provider reply."
FIXTURE_KEY = "fixture-only"


class FixtureDecision(httpx2.AsyncBaseTransport):
    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content)
        selections = {
            "requested_work": "discuss",
            "requested_result": "answer_in_chat",
            "source_scope": "exclude",
            "operation": "finish_retrieval",
            "post_read_plan": "finish_if_selected_reads_succeed",
        }
        answers = {}
        for name, question in body["questions"].items():
            choice = "exclude" if name.startswith("candidate_") else selections.get(name)
            if choice is None or choice not in question["criteria"]:
                raise ValueError("The fixture does not implement this decision stage")
            answers[name] = {
                "type": "choice", "choice": choice, "confidence": 1.0,
                "probabilities": {key: float(key == choice) for key in question["criteria"]},
            }
        return httpx2.Response(200, request=request, json={
            "model": body["model"], "answers": answers,
            "usage": {"input_tokens": 31, "output_tokens": 7},
        })


class FixtureWriter(httpx.AsyncBaseTransport):
    def __init__(self, *, incomplete: bool):
        self.incomplete = incomplete

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        schema = body["text"]["format"]["schema"]["properties"]["schema"]["const"]
        if body["tools"]:
            raise ValueError("The fixture writer does not execute tools")
        text = json.dumps({
            "schema": schema,
            "answer_segments": [{"kind": "proposal", "label": "invented_idea", "text": ANSWER}],
            "limitations": [],
            "requested_detail_gaps": [],
        })
        item = {
            "type": "message", "id": "fixture-message", "role": "assistant", "status": "completed",
            "content": [{"type": "output_text", "text": text, "annotations": []}],
        }
        result = {
            "id": "fixture-response", "object": "response", "created_at": 1, "model": body["model"],
            "status": "completed", "output": [item],
            "usage": {
                "input_tokens": 31, "output_tokens": 7, "total_tokens": 38,
                "input_tokens_details": {"cached_tokens": 0},
                "output_tokens_details": {"reasoning_tokens": 0},
            },
        }
        if self.incomplete:
            result.update(
                status="incomplete", output=[], incomplete_details={"reason": "max_output_tokens"},
            )
        if not body.get("stream"):
            return httpx.Response(200, request=request, json=result)

        frames = []
        if not self.incomplete:
            frames.extend([
                {"type": "response.output_item.added", "output_index": 0,
                 "item": {**item, "status": "in_progress", "content": []}},
                {"type": "response.output_text.delta", "item_id": item["id"], "output_index": 0,
                 "content_index": 0, "delta": text},
            ])
        frames.append({"type": f"response.{result['status']}", "response": result})
        content = "".join(
            "data: " + json.dumps({**frame, "sequence_number": index}) + "\n\n"
            for index, frame in enumerate(frames)
        )
        return httpx.Response(
            200, request=request, headers={"content-type": "text/event-stream"}, content=content,
        )


def turn_runtime(request):
    from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError
    from apps.live_control_server.services.play_jev_harness import WorldPiRuntime

    if not request.world_question:
        raise AgentTurnServiceError(
            "The offline fixture supports World discussion.",
            code="fixture_turn_not_supported", status_code=409, provider_dispatched=False,
        )
    return WorldPiRuntime(
        decision_transport=FixtureDecision(),
        writer_transport=FixtureWriter(incomplete=request.message.strip() == FAILURE_PROMPT),
        decision_api_key=FIXTURE_KEY, writer_api_key=FIXTURE_KEY,
    )
