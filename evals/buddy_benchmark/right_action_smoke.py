"""Classify provider smoke from the attempt-scoped receipts emitted by Buddy."""

from hashlib import sha256
import json


_ACTIONS = {
    "controller": {"opening_validated", "work_validated"},
    "writer": {"reply_completed"},
}
_INVALID_CODES = {
    "invalid_decision_do_not_replay": "controller",
    "plan_writer_response_incomplete": "writer",
    "plan_writer_response_model_mismatch": "writer",
    "plan_writer_unexpected_output": "writer",
}


def provider_receipt(directory, roles):
    files = {}
    pins = {}
    for name in ("context-trace", "answer-http", "clarification-observation", "request"):
        path = directory / f"{name}.json"
        if path.is_file():
            data = path.read_bytes()
            files[name] = json.loads(data)
            pins[name] = {"path": str(path), "sha256": sha256(data).hexdigest()}
    envelope = files.get("context-trace", {})
    context = envelope.get("body", {}) if envelope.get("http_status") == 200 else {}
    attempts = context.get("attempts", [])
    terminal = files.get("answer-http", {})
    body = terminal.get("body", {})
    answer = body.get("answer", {})
    detail = body.get("detail")
    code = answer.get("code")
    if code is None and isinstance(detail, dict):
        code = detail.get("code")
    trace = answer.get("trace") or {}
    status = {}
    for role, route in roles.items():
        wanted = (route["provider"], route["model"])
        outcomes = []
        actions = []
        authorized_attempts = set()
        for attempt in attempts:
            if attempt.get("turn_id") != context.get("turn_id"):
                continue
            for event in attempt["observations"]:
                if (event["kind"] == "provider_call"
                        and (event["provider"], event["model"]) == wanted):
                    outcomes.append(event["outcome"])
            received = {event["provider_attempt_id"] for event in attempt["observations"]
                        if event["kind"] == "provider_call" and event["outcome"] == "response_received"
                        and event["provider_attempt_id"] and (event["provider"], event["model"]) == wanted}
            authorized = {event["provider_attempt_id"] for event in attempt["observations"]
                          if event["kind"] == "provider_call" and event["outcome"] == "authorized"
                          and event["provider_attempt_id"] and (event["provider"], event["model"]) == wanted}
            authorized_attempts.update(authorized)
            actions.extend(row["action"] for row in (attempt.get("decision_actions") or [])
                           if row["provider_attempt_id"] in received & authorized)
        call_rows = [row for row in trace.get("model_calls", [])
                     if (row["provider"], row.get("requested_model")) == wanted]
        if _INVALID_CODES.get(code) == role:
            verdict = "invalid_output"
        elif "failed" in outcomes or any(row.get("status") == "error" for row in call_rows):
            verdict = "provider_failure"
        elif "denied" in outcomes:
            verdict = "route_denied"
        elif _ACTIONS[role].intersection(actions):
            verdict = "valid_decision" if role == "controller" else "valid_output"
        else:
            verdict = "unverified"
        status[role] = {
            "provider": wanted[0], "requested_model": wanted[1], "status": verdict,
            "authorized_attempts": len(authorized_attempts),
            "returned_models": sorted({row["response_model"] for row in call_rows if row.get("response_model")}),
        }
    return status, pins, files


def classify_smoke(directory, roles):
    routes, pins, files = provider_receipt(directory, roles)
    observation = files.get("clarification-observation", {})
    terminal = files.get("answer-http", {})
    context = files.get("context-trace", {}).get("body", {})
    attempts = context.get("attempts", [])
    request = files.get("request", {})
    body = terminal.get("body", {})
    lifecycle_valid = (
        observation.get("case_id") == "CLARIFY-1" and observation.get("turn_posts") == 1
        and observation.get("lifecycle_status") == "completed"
        and terminal.get("http_status") == 200 and body.get("answer", {}).get("status") == "ok"
        and request.get("turn_id") and request["turn_id"] == body.get("turn_id")
        and (request.get("owner_scope") or {}).get("world_id") == context.get("world_id")
        and len(attempts) == 1 and attempts[0]["capture_status"] == "complete"
        and attempts[0]["terminal_status"] == "completed"
        and observation.get("turn_id") == context.get("turn_id") == attempts[0]["turn_id"]
        and attempts[0].get("conversation_id") == (body.get("conversation") or {}).get("conversation_id")
        and all(route["authorized_attempts"] == 1 for route in routes.values())
    )
    outcomes = {route["status"] for route in routes.values()}
    if "invalid_output" in outcomes:
        status = "invalid_output"
    elif "provider_failure" in outcomes:
        status = "provider_failure"
    elif "route_denied" in outcomes:
        status = "route_denied"
    elif lifecycle_valid and outcomes == {"valid_decision", "valid_output"}:
        status = "passed"
    else:
        status = "unverified"
    return {"case": "CLARIFY-1", "status": status, "routes": routes, "evidence": pins}
