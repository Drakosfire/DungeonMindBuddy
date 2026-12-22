"""Fail closed before a second B04 submission. No dispatch or grade here."""

from hashlib import sha256
import json

from evals.buddy_benchmark.artifacts import immutable_save
from evals.buddy_benchmark.browser_capture import build_browser_terminal
from evals.buddy_benchmark.workflow import first_requested_work
from evals.creative_partner.home_replay import audit_wire
from evals.think_with_me import reload_evidence, veto_projection
from evals.think_with_me.reload_evidence import load
from .agency_browser import AgencyJourney
from .agency_cases import schedule


class RecordingJourney(AgencyJourney):
    """Capture the real header after validation for strict offline replay."""

    def __init__(self, job, world, work, directory):
        super().__init__(job, world, work, directory)
        self.step["reload"] = False
        self.initial["postReceipt"] = str(directory / "browser-posts.json")

    def validate(self, raw, history, question, prefer):
        super().validate(raw, history, question, prefer)
        immutable_save(
            self.directory,
            "submission-header",
            dict(client=raw["turn_id"], prefer=prefer.decode("ascii")),
        )


def _pair(attempt, vote, bindings, calls):
    """A World opening has a linked retrieval selection rather than opening_validated."""
    first, second = bindings
    controller, writer = first["attempt"], second["attempt"]
    prompts = [e for e in attempt["observations"] if e["kind"] == "prompt_reference"]
    if (
        not controller
        or not writer
        or controller == writer
        or set(calls) != {controller, writer}
        or vote.get("status") != "observed"
        or vote.get("attempt") != 1
        or vote["provider_attempt_id"] != controller
        or [
            r["controller_attempt_id"]
            for r in attempt["effective_retrieval_selections"]
        ]
        != [controller]
        or [
            r["provider_attempt_id"]
            for r in attempt["decision_actions"]
            if r["action"] == "reply_completed"
        ]
        != [writer]
        or [p["api_mode"] for p in prompts] != ["decision", "responses"]
    ):
        raise ValueError("Unverified B04 decision or writer")
    for proof, ref, (provider, model) in zip(
        bindings,
        prompts,
        [("typesafe", "jev-1.14.0"), ("openai", "gpt-6-luna")],
        strict=True,
    ):
        key = proof["attempt"]
        if (
            proof["binding"] != "digest"
            or proof["model"] != model
            or ref["provider_attempt_id"] != key
            or ref["payload_sha256"] != proof["sha256"]
            or calls[key]["model"] != model
            or calls[key]["provider"] != provider
            or calls[key]["outcomes"]
            != ["authorized", "response_received", "response_received"]
        ):
            raise ValueError("Unverified B04 provider pair")
    return dict(controller=controller, writer=writer)


def require_smoke(directory, wire, targets):
    """Run only after closure, using the original audited browser group and wire."""
    job = schedule()[0]
    key = job["id"]
    if key != "CLARIFY-1" or not job["smoke"]:
        raise ValueError("Changed B04 first position")
    path = directory / key
    request = load(path, "request")
    history = load(path, "history-before")
    question = job["fixture"]["question"]
    journey = AgencyJourney(job, *targets["build"], path)
    header = load(path, "submission-header")
    if header["client"] != request["turn_id"]:
        raise ValueError("Changed B04 submission header")
    journey.validate(request, history, question, header["prefer"].encode("ascii"))
    terminal = load(path, "answer-http")
    if terminal["status"] != 200:
        raise ValueError("Failed B04 smoke delivery")
    stream = load(path, "plan-wire-response")
    response, status = build_browser_terminal(
        bytes.fromhex(stream["raw_body_hex"]),
        stream["status"],
        stream["content_type"],
        request["turn_id"],
    )
    if stream["complete"] is not True or terminal != dict(body=response, status=status):
        raise ValueError("Unbound B04 terminal")
    body = terminal["body"]
    saved = body["saved_turn"]
    final = load(directory, "final-history")
    (turn,) = final["turns"]
    client = request["turn_id"]
    thread = history["active_conversation_id"]
    tid = turn["turn_id"]
    trace = load(path, "context-trace")
    raw = bytes.fromhex(trace["raw_body_hex"])
    if (
        sha256(raw).hexdigest() != trace["raw_body_sha256"]
        or json.dumps(json.loads(raw), sort_keys=True)
        != json.dumps(trace["body"], sort_keys=True)
        or load(path, "browser-posts") != {"turnPosts": [request]}
    ):
        raise ValueError("Changed trace or browser POSTs")
    if (
        request != load(path, "browser")["submission"]
        or history != load(directory, "thread")
        or load(path, "browser")["status"] != 200
        or load(path, "original-outcome")["status"] != "found"
        or body["conversation"]["turn_id"] != client
        or body["conversation"]["client_thread_id"] != client
        or saved["client_thread_id"] != client
        or body["answer"]["status"] != "ok"
        or body["turn_id"] != client
        or body["client_thread_id"] != client
        or body["conversation"]["conversation_id"] != thread
        or not tid
        or not client
        or not thread
        or final["active_conversation_id"] != thread
        or final["world_id"] != journey.record["world"]
        or turn["sequence"] != 1
        or turn["lifecycle_status"] != "completed"
        or saved["status"] != "completed"
        or saved["client_turn_id"] != client
        or saved["conversation_id"] != thread
        or saved["world_id"] != final["world_id"]
        or saved["user_text"] != question
        or not saved["assistant_text"].strip()
        or any(
            saved[k] != turn[k]
            for k in ("turn_id", "sequence", "user_text", "assistant_text")
        )
        or saved != load(path, "original-outcome")["saved_turn"]
        or trace["http_status"] != 200
    ):
        raise ValueError("Unbound B04 smoke")
    from unittest.mock import patch
    from evals.creative_partner.home_replay import compare

    with patch.object(reload_evidence, "immutable_save", compare):
        reload_evidence.finish_group(
            directory, [(key, question)], "candidate", world_host=True, max_reviews=2
        )
    attempts = trace["body"]["attempts"]
    (attempt,) = attempts
    events = attempt["observations"]
    calls = load(path, "provider-calls")
    bindings = audit_wire(wire, calls, events)
    prompts = [e for e in events if e["kind"] == "prompt_reference"]
    vote = veto_projection.attach(
        "candidate",
        question,
        directory,
        first_requested_work(attempts),
        attempts,
        prompts,
        single_loop=True,
    )
    return dict(
        case=key,
        status="passed",
        turn_id=tid,
        client=client,
        thread=thread,
        **_pair(attempt, vote, bindings, calls),
    )
