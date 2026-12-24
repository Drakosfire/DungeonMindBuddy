"""Capture a whole conversation on one ordinary mounted page."""

from hashlib import sha256
import json
import os
from time import monotonic, sleep

from evals.buddy_benchmark import workflow
from evals.buddy_benchmark.artifacts import immutable_save, row_inventory
from evals.buddy_benchmark.browser_capture import build_browser_terminal
from evals.buddy_benchmark.cohort_capture import APP_DSN, readonly
from .citations import retain_related_pages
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
                assistant_text_sha256=digest(t["assistant_text"])
                if t["assistant_text"] is not None
                else None,
                **(
                    {"lifecycle_status": t["lifecycle_status"]}
                    if t["lifecycle_status"] != "completed"
                    else {}
                ),
            )
            for t in sorted(history["turns"], key=lambda t: t["sequence"])
        ],
    )


def settled_history(client, route, dest, world):
    request_path = dest / "request.json"
    request = json.loads(request_path.read_bytes()) if request_path.exists() else None
    deadline = monotonic() + 60
    while True:
        history = (
            client.get(route, params={"include_turn_correlation": "true"})
            .raise_for_status()
            .json()
        )
        if not request or monotonic() >= deadline:
            return history
        matches = workflow._request_turns(history, request, world, browser_plan=True)
        if matches and (
            len(matches) != 1
            or matches[0]["lifecycle_status"] not in {"accepted", "running", "checking"}
        ):
            return history
        sleep(0.5)


def record_group(session, group, directory, *, creative_partner=False, campaign=False, supplemental_steps=None):
    mount, client, route, process = session
    thread = json.loads((directory / "thread.json").read_bytes())[
        "active_conversation_id"
    ]
    assisted = False
    previous = None
    from .c3_capture import bind_browser, preserve_failure
    from .mount import uses_world
    arm = getattr(mount, "arm", None)
    world_host = uses_world(mount)
    from .interrupted import scheduled_steps
    steps = scheduled_steps(directory, group, supplemental_steps, world_host=world_host,
                            creative_partner=creative_partner, campaign=campaign)
    if steps and (
        arm != "candidate" or mount.journey.steps != steps
        or list(mount.journey.steps.values()) != supplemental_steps
    ):
        raise ValueError("Different supplemental mount")
    readback = getattr(getattr(mount, "journey", None), "recap_readback", False)
    if readback:
        from .recap_readback import capture
        if not arm or not world_host or len(group) != 1:
            raise ValueError("Saved-page study requires one World Send")
    pending_reload = []
    for case, message in group:
        dest = directory / case
        with preserve_failure(session, dest, thread), mount.journal.capture(dest):
            if getattr(mount, "journey", None):
                mount.journey.arrive(process, dest, case, previous)
            if case == "A07":
                try:
                    reload = exchange(
                        process,
                        dict(reload=previous["prior_turns"][-1]["turn_id"], body=BODY),
                    )
                except Exception as error:
                    immutable_save(dest, "browser-failure", dict(error=str(error)))
                    raise
                if world_host:
                    bind_browser(reload, client.get(route).raise_for_status().json())
                immutable_save(dest, "reload", reload)
            history = client.get(route).raise_for_status().json()
            immutable_save(dest, "history-before", history)
            if arm and case == "A07":
                from .c3_capture import verify_reload
                verify_reload(session, pending_reload, reload, dest, "reload-effects")
                pending_reload.clear()
            if history["active_conversation_id"] != thread or (
                previous is None and history["turns"]
            ):
                raise ValueError("Unexpected starting thread")
            if previous is not None:
                workflow.require_pinned_history(
                    history, previous, allow_interrupted=True
                )
            immutable_save(
                dest,
                "app-before",
                row_inventory(os.environ[APP_DSN], readonly=readonly),
            )
            failure = None
            command = dict(
                **(dict(evidence=str(dest)) if getattr(mount, "journey", None) else {}),
                message=message,
                sequence=1 + max((t["sequence"] for t in history["turns"]), default=0),
            )
            mount.pending = dest, message, history
            try:
                visible = exchange(process, command)
                if visible.get("blockedBeforeActivation"):
                    immutable_save(dest, "blocked", visible)
                    if (
                        previous is None
                        or (dest / "request.json").exists()
                        or mount.pending is None
                    ):
                        raise ValueError("Cannot recover an uncertain submission")
                    mount.pending = None
                    immutable_save(
                        dest,
                        "assisted-reload",
                        dict(previous=previous["prior_turns"][-1]["turn_id"]),
                    )
                    recovery = exchange(
                        process,
                        dict(reload=previous["prior_turns"][-1]["turn_id"], body=BODY),
                    )
                    if world_host:
                        bind_browser(recovery, client.get(route).raise_for_status().json())
                    immutable_save(dest, "restored-browser", recovery)
                    assisted = True
                    restored = client.get(route).raise_for_status().json()
                    workflow.require_pinned_history(
                        restored, previous, allow_interrupted=True
                    )
                    if (
                        restored["pointer_revision"] != history["pointer_revision"]
                        or (dest / "request.json").exists()
                    ):
                        raise ValueError("Conversation changed during recovery")
                    mount.pending = dest, message, restored
                    visible = exchange(process, command)
                    if visible.get("blockedBeforeActivation"):
                        immutable_save(dest, "blocked-after-reload", visible)
                        raise ValueError("Send remains unavailable")
                immutable_save(dest, "browser-raw" if world_host else "browser", dict(visible, assisted=assisted))
            except Exception as error:
                immutable_save(dest, "browser-failure", dict(error=str(error)))
                failure = error
            finally:
                mount.pending = None
                after = settled_history(client, route, dest, mount.record["world"])
                immutable_save(dest, "history-after", after)
                # Review opens asynchronously after visible text. Keep that command
                # inside this turn's journal without extending visible reply time.
                if failure is None and len(after["turns"]) == len(history["turns"]) + 1:
                    latest = max(after["turns"], key=lambda item: item["sequence"])
                    proposal = latest.get("plan_proposal")
                    if proposal and not world_host:
                        review = dict(world=mount.record["world"], action=proposal["origin"]["action_id"])
                        try:
                            acknowledgment = exchange(process, dict(review=review))["review"]
                            immutable_save(dest, "review-open", acknowledgment)
                        except Exception as error:
                            immutable_save(dest, "browser-failure", dict(error=str(error)))
                            failure = error
                immutable_save(
                    dest,
                    "app-after",
                    row_inventory(os.environ[APP_DSN], readonly=readonly),
                )
            if world_host and not failure:
                bind_browser(visible, after)
                immutable_save(dest, "browser", dict(visible, assisted=assisted))
            if failure and not all(
                (dest / name).exists()
                for name in ("request.json", "plan-wire-response.json")
            ):
                raise failure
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
            if status == 200:
                retain_related_pages(client, dest, route, mount.record, turn)
                workflow.retain_citation_readbacks(
                    client, dest, route, mount.record["world"], turn["turn_id"], answer
                )
            trace = client.get(route + "/turns/" + turn["turn_id"] + "/context-trace")
            immutable_save(dest, "context-trace", workflow.response_envelope(trace))
            from evals.trace_collection import retain_exports
            retain_exports(client, dest, route, turn["turn_id"], trace, failure=failure)
            if failure:
                raise failure
            from .interrupted import delivery_code
            interrupted = (
                status == 503
                and turn["lifecycle_status"] == "interrupted"
                and turn["assistant_text"] is None
                and isinstance(answer, dict)
                and isinstance(answer.get("detail"), dict)
                and answer["detail"].get("code") == delivery_code(campaign, step=steps.get(case), request=request)
            )
            completed = (
                status == 200
                and turn["lifecycle_status"] == "completed"
                and isinstance(turn["assistant_text"], str)
            )
            if (
                not wire["complete"]
                or not (completed or interrupted)
                or len(after["turns"]) != len(history["turns"]) + 1
            ):
                raise ValueError("Incomplete turn")
            current = pin(after)
            if (
                current["prior_turns"][:-1] != pin(history)["prior_turns"]
                or current["prior_turns"][-1]["turn_id"] != turn["turn_id"]
            ):
                raise ValueError("Unexpected history extension")
            if not world_host and visible.get("visible_ms") is not None and (
                not completed
                or visible.get("visibleTurn") != turn["turn_id"]
                or command["sequence"] != turn["sequence"]
            ):
                raise ValueError("Unmatched visible reply")
            if interrupted:
                immutable_save(
                    dest,
                    "delivery-failure",
                    dict(turn_id=turn["turn_id"], status=status),
                )
            effects = exchange(process, dict(drain=True))["effects"]
            immutable_save(dest, "browser-effects", effects)
            previous = current
            if arm:
                from .c3_capture import observe
                observe(session, dest, history, request, answer, turn, visible,
                        trace.raise_for_status().json(), creative_partner=creative_partner, campaign=campaign,
                        step=steps.get(case))
                if readback and not interrupted:
                    capture(process, dest, "before")
                pending_reload.append(dest)
        if arm and interrupted:
            # The journal is sealed only after leaving capture(dest).
            from .reload_evidence import verify_effects
            verify_effects(dest)
    if arm:
        from .c3_capture import verify_reload
        with mount.journal.capture(directory / "final-reload"):
            restored = exchange(process, dict(reload=turn["turn_id"], body=BODY))
            immutable_save(directory, "final-browser", restored)
            final_history = client.get(route).raise_for_status().json()
            immutable_save(directory, "final-history", final_history)
            verify_reload(session, pending_reload, restored, directory, "final-effects")
            if readback and not interrupted:
                capture(process, dest, "after")
            workflow.require_pinned_history(final_history, previous, allow_interrupted=True)
        from .reload_evidence import finish_group
        from .c3_capture import review_limit
        finish_group(directory, group, arm, world_host=world_host, max_reviews=review_limit(mount),
                     creative_partner=creative_partner, campaign=campaign,
                     supplemental_steps=supplemental_steps)
