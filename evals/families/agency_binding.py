"""Bind B04 browser, network and durable decisions, never dispatch or infer a grade."""

from contextlib import contextmanager
from hashlib import sha256
import json
import os
from unittest.mock import patch

from evals.buddy_benchmark.artifacts import immutable_save
from evals.buddy_benchmark.browser_capture import build_browser_terminal
from evals.buddy_benchmark.cohort_capture import APP_DSN, readonly
from evals.buddy_benchmark.workflow import first_requested_work
from evals.creative_partner import home_wire
from evals.creative_partner.home_replay import audit_wire, compare
from evals.think_with_me import (
    c3_capture,
    interrupted,
    reload_evidence,
    veto_projection,
)
from evals.think_with_me.reload_evidence import load
from evals.think_with_me.world_projection import payload
from .agency_browser import AgencyJourney
from .agency_cases import schedule
from .agency_smoke import require_smoke


@contextmanager
def scope(job):
    """One isolated B04 process. Scope legacy interruption helpers to this fixture."""
    if job not in schedule():
        raise ValueError("Unregistered B04 job")
    with _turn_scope(job["id"], job["fixture"], 2 if job["smoke"] else 27):
        yield


@contextmanager
def _turn_scope(key, fixture, limit):
    calls = c3_capture.calls

    def account(*args, **kwargs):
        # Reuse the Campaign verifier for the final interrupted writer only.
        # It requires an authorized→failed Luna pair with full usage.
        if kwargs.get("interrupted"):
            kwargs["campaign"] = True
        return calls(*args, **kwargs)

    def code(campaign):
        if campaign:
            raise ValueError("Unexpected campaign dispatch")
        return fixture["surface"] + "_jev_delivery_failure"

    with (
        patch.object(c3_capture, "calls", account),
        patch.object(interrupted, "delivery_code", code),
        patch.object(interrupted, "messages", lambda: {key: fixture["question"]}),
        patch.object(c3_capture, "review_limit", lambda mount: 2),
        patch.object(home_wire, "LIMIT", limit),
    ):
        yield


def retain(directory):
    history = load(directory, "final-history")
    (turn,) = history["turns"]
    with readonly(os.environ[APP_DSN]) as conn:
        (row,) = conn.execute(
            """
        SELECT world_id, conversation_id::text, turn_id::text, attempt, revision,
        agent.reconstruct_plan_execution(turn_id, revision, attempt, graph_context_execution) AS execution
        FROM agent.turn WHERE world_id=%s AND conversation_id=%s AND turn_id=%s AND attempt=1
        """,
            (history["world_id"], history["conversation_id"], turn["turn_id"]),
        ).fetchall()
    immutable_save(directory, "execution", row)


def decision(directory, request, thread, saved, attempt, bindings):
    from application_state.agent_conversation.native_execution import (
        SurfaceNativeExecutionV1,
    )
    from application_state.agent_conversation.types import WorldQuestionIntentV1
    from application_state.agent_conversation.neighborhood_replay import (
        effective_retrieval_selections,
    )

    row = load(directory, "execution")
    e = row["execution"]
    if (
        row["world_id"] != request["owner_scope"]["world_id"]
        or row["conversation_id"] != thread
        or row["attempt"] != 1
        or row["turn_id"] != saved["turn_id"]
        or ("revision" in saved and row["revision"] != saved["revision"])
        or type(row["revision"]) is not int
        or row["revision"] < 1
    ):
        raise ValueError("Unbound stored attempt")
    SurfaceNativeExecutionV1.model_validate(e)
    expected = WorldQuestionIntentV1.model_validate(
        dict(
            world_id=row["world_id"],
            surface_id=request["surface"]["surface_id"],
            surface_instance_id=request["surface"]["instance_id"],
            **{
                k: request[k]
                for k in (
                    "graph_request",
                    "graph_selection",
                    "origin_work",
                    "message",
                    "client_thread_id",
                    "client_work_state",
                    "primary_work",
                )
            },
        )
    )
    if e["policy"]["action"]["intent"] != expected.model_dump(
        mode="json", by_alias=True
    ):
        raise ValueError("Submitted intent differs from stored execution")
    prompts = [o for o in attempt["observations"] if o["kind"] == "prompt_reference"]
    vote = veto_projection.attach(
        "candidate",
        request["message"],
        directory,
        first_requested_work([attempt]),
        [attempt],
        prompts,
        single_loop=True,
    )
    if (
        vote["status"] != "observed"
        or vote["attempt"] != 1
        or bindings[0]["attempt"] != vote["provider_attempt_id"]
        or bindings[0]["binding"] != "digest"
    ):
        raise ValueError("Unbound opening vote")
    selected = [s for s in e["events"] if s["kind"] == "native_retrieval_selected_v1"]
    (original,) = [
        s for s in selected if s["controller_attempt_id"] == vote["provider_attempt_id"]
    ]
    (material,) = [
        m
        for event in attempt["observations"]
        if event["sequence"] == vote["trace_sequence"]
        for m in event["materials"]
        if m["item_id"]
        == "unvalidated-native-retrieval-result:" + vote["provider_attempt_id"]
    ]
    projected = effective_retrieval_selections(
        e, start=attempt["execution_start_sequence"], stop=None
    )
    if (
        original["controller_envelope_sha256"] != bindings[0]["sha256"]
        or original["controller_response_sha256"]
        != sha256(material["text"].encode()).hexdigest()
        or [s.model_dump() for s in projected]
        != attempt["effective_retrieval_selections"]
    ):
        raise ValueError("Changed effective retrieval selections")
    return dict(vote=vote, opening=payload(directory, prompts[0]), selection=original)


def replay(directory, wire, targets, job):
    with scope(job):
        if job["smoke"]:
            require_smoke(directory, wire, targets)
        return _replay(directory, wire, targets, job)


def _replay(directory, wire, targets, job):
    key = job["id"]
    path = directory / key
    journey = AgencyJourney(job, *targets[job["fixture"]["surface"]], path)
    return _audit_turn(directory, wire, job, journey)


def _audit_turn(directory, wire, job, journey):
    key = job["id"]
    path = directory / key
    request = load(path, "request")
    history = load(path, "history-before")
    question = job["fixture"]["question"]
    header = load(path, "submission-header")
    journey.validate(request, history, question, header["prefer"].encode("ascii"))
    stream = load(path, "plan-wire-response")
    response, status = build_browser_terminal(
        bytes.fromhex(stream["raw_body_hex"]),
        stream["status"],
        stream["content_type"],
        request["turn_id"],
    )
    final = load(directory, "final-history")
    (turn,) = final["turns"]
    thread = history["active_conversation_id"]
    if (
        header["client"] != request["turn_id"]
        or history != load(directory, "thread")
        or stream["complete"] is not True
        or load(path, "answer-http") != dict(body=response, status=status)
        or request != load(path, "browser")["submission"]
        or load(path, "browser-posts")["turnPosts"] != [request]
        or final["world_id"] != journey.record["world"]
        or final["active_conversation_id"] != thread
        or final["conversation_id"] != thread
        or turn["sequence"] != 1
        or turn["user_text"] != question
    ):
        raise ValueError("Unbound B04 submission")
    with patch.object(reload_evidence, "immutable_save", compare):
        reload_evidence.finish_group(
            directory, [(key, question)], "candidate", world_host=True, max_reviews=2
        )
    trace = load(path, "context-trace")
    raw = bytes.fromhex(trace["raw_body_hex"])
    if (
        trace["http_status"] != 200
        or sha256(raw).hexdigest() != trace["raw_body_sha256"]
        or json.loads(raw) != trace["body"]
    ):
        raise ValueError("Changed provider trace")
    (attempt,) = trace["body"]["attempts"]
    bindings = audit_wire(wire, load(path, "provider-calls"), attempt["observations"])
    (delivery,) = load(directory, "delivery")
    result = dict(
        case=key, variant=job["variant"], delivery=delivery, bindings=bindings
    )
    if (
        turn["plan_context"]["receipt"]["context_receipt_sha256"]
        != load(directory, "execution")["execution"]["context_receipt_sha256"]
    ):
        raise ValueError("Unbound execution receipt")
    if turn["lifecycle_status"] == "interrupted":
        with patch.object(interrupted, "immutable_save", compare):
            interrupted.retain(
                path, load(directory, "final-browser"), "candidate", world_host=True
            )
        # History provides no completed outcome revision for this failed attempt.
        return dict(
            result,
            interrupted=True,
            **decision(directory, request, thread, turn, attempt, bindings),
        )
    outcome = load(path, "original-outcome")
    saved = outcome["saved_turn"]
    if (
        outcome["status"] != "found"
        or status != 200
        or saved["status"] != "completed"
        or load(path, "browser")["status"] != 200
        or response["conversation"]["turn_id"] != request["turn_id"]
        or response["conversation"]["client_thread_id"] != request["turn_id"]
        or response["answer"]["status"] != "ok"
        or response["saved_turn"] != saved
        or response["client_thread_id"] != request["turn_id"]
        or response["conversation"]["conversation_id"] != thread
        or saved["client_thread_id"] != request["turn_id"]
        or saved["client_turn_id"] != request["turn_id"]
        or saved["conversation_id"] != thread
        or saved["world_id"] != journey.record["world"]
        or saved != load(path, "reload-evidence")["saved"]
        or "revision" not in saved
    ):
        raise ValueError("Unbound saved result")
    return dict(
        result,
        interrupted=False,
        **decision(directory, request, thread, saved, attempt, bindings),
    )
