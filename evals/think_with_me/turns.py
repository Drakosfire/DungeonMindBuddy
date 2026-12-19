"""Capture a whole conversation on one ordinary mounted page."""

from hashlib import sha256
import json
import os

from evals.buddy_benchmark import workflow
from evals.buddy_benchmark.artifacts import immutable_save, row_inventory
from evals.buddy_benchmark.browser_capture import build_browser_terminal
from evals.buddy_benchmark.cohort_capture import APP_DSN, readonly
from .fixture import BODY
from .mount import exchange


def pin(history):
    def digest(value):
        return sha256(value.encode()).hexdigest()

    return dict(
        conversation_id=history["active_conversation_id"],
        prior_turns=[
            dict(
                turn_id=t["turn_id"],
                sequence=t["sequence"],
                user_text_sha256=digest(t["user_text"]),
                assistant_text_sha256=digest(t["assistant_text"]),
            )
            for t in sorted(history["turns"], key=lambda t: t["sequence"])
        ],
    )


def record_group(session, group, directory):
    mount, client, route, process = session
    thread = json.loads((directory / "thread.json").read_bytes())[
        "active_conversation_id"
    ]
    previous = None
    for case, message in group:
        dest = directory / case
        if case == "A07":
            reload = exchange(
                process, dict(reload=previous["prior_turns"][-1]["turn_id"], body=BODY)
            )
            immutable_save(dest, "reload", reload)
        history = client.get(route).raise_for_status().json()
        immutable_save(dest, "history-before", history)
        if history["active_conversation_id"] != thread or (
            previous is None and history["turns"]
        ):
            raise ValueError("Unexpected starting thread")
        if previous is not None:
            workflow.require_pinned_history(history, previous)
        immutable_save(
            dest, "app-before", row_inventory(os.environ[APP_DSN], readonly=readonly)
        )
        mount.pending = dest, message, history
        try:
            visible = exchange(process, dict(message=message))
            immutable_save(dest, "browser", visible)
        except Exception as error:
            immutable_save(dest, "browser-failure", dict(error=str(error)))
            raise
        finally:
            mount.pending = None
            after = client.get(route).raise_for_status().json()
            immutable_save(dest, "history-after", after)
            immutable_save(
                dest, "app-after", row_inventory(os.environ[APP_DSN], readonly=readonly)
            )
        request = json.loads((dest / "request.json").read_bytes())
        wire = json.loads((dest / "plan-wire-response.json").read_bytes())
        answer, status = build_browser_terminal(
            bytes.fromhex(wire["raw_body_hex"]),
            wire["status"],
            wire["content_type"],
            request["turn_id"],
        )
        immutable_save(dest, "answer-http", dict(status=status, body=answer))
        turns = workflow._request_turns(
            after, request, mount.record["world"], browser_plan=True
        )
        if len(turns) != 1 or after["active_conversation_id"] != thread:
            raise ValueError("Unmatched saved turn")
        turn = turns[0]
        trace = client.get(route + "/turns/" + turn["turn_id"] + "/context-trace")
        immutable_save(dest, "context-trace", workflow.response_envelope(trace))
        if (
            not wire["complete"]
            or status != 200
            or turn["lifecycle_status"] != "completed"
            or len(after["turns"]) != len(history["turns"]) + 1
        ):
            raise ValueError("Incomplete turn")
        current = pin(after)
        if (
            current["prior_turns"][:-1] != pin(history)["prior_turns"]
            or current["prior_turns"][-1]["turn_id"] != turn["turn_id"]
        ):
            raise ValueError("Unexpected history extension")
        previous = current
