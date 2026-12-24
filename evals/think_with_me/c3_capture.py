"""Extra independent observations for the two local C3 arms."""

from contextlib import contextmanager
import json
import os
from .mount import exchange, uses_world
from .citations import retain_related_pages
from evals.buddy_benchmark.artifacts import immutable_save
from evals.buddy_benchmark.cohort_capture import APP_DSN, readonly


def validate_world(raw, record, question, history, prefer, *, page=False):
    from apps.live_control_server.models.agent_turn import AgentTurnRequest

    parsed = AgentTurnRequest.model_validate(raw)
    world = record["world"]
    baseline = raw["conversation_baseline"]
    prior = history["turns"]
    if (
        not parsed.world_question
        or (
            page
            and (
                raw.get("page_key") != "plan"
                or getattr(parsed, "page_key", None) != "plan"
            )
        )
        or prefer != b"return=saved-turn"
        or parsed.surface.surface_id != "plan"
        or raw["turn_id"] != raw["client_thread_id"]
        or raw["message"] != question
        or raw["client_work_state"] != "none"
        or raw["owner_scope"] != {"kind": "world", "world_id": world}
        or raw["graph_request"]["world_id"] != world
        or raw["graph_selection"] is not None
        or set(raw)
        - ({"page_key"} if page else set())
        - {
            "schema",
            "turn_id",
            "client_thread_id",
            "surface",
            "message",
            "owner_scope",
            "origin_work",
            "primary_work",
            "client_work_state",
            "graph_request",
            "graph_selection",
            "conversation_baseline",
        }
        or set(baseline)
        - {
            "expected_active_conversation_id",
            "expected_pointer_revision",
            "observed_reply_id",
        }
        or baseline["expected_active_conversation_id"]
        != history["active_conversation_id"]
        or baseline["expected_pointer_revision"] != history["pointer_revision"]
        or baseline.get("observed_reply_id")
        not in (
            None,
            max(prior, key=lambda t: t["sequence"])["turn_id"] if prior else None,
        )
    ):
        raise ValueError("Unexpected shared World submission")
    origin = raw.get("origin_work")
    if origin is not None and (
        origin["work"] != record["work"]
        or set(origin) - {"work", "playable_target", "scene_saved"}
        or origin.get("playable_target")
        not in (
            None,
            dict(
                schema="dmb_plan_playable_target_v1", kind="scene", id="scene:crossing"
            ),
        )
    ):
        raise ValueError("Changed Adventure origin")


async def capture_draft(mount, scope, receive, send):
    # Never duplicate editor text, selection or placement catalog into logs.
    entry = {"path": scope["path"]}
    mount.drafts.append(entry)
    data = bytearray()

    async def observe():
        frame = await receive()
        data.extend(frame.get("body", b""))
        if not frame.get("more_body"):
            body = json.loads(data)
            for k in (
                "client_turn_id",
                "turn_id",
                "request_id",
                "attempt",
                "purpose",
                "instance_id",
                "surface_id",
            ):
                if k in body:
                    entry[k] = body[k]
            entry["supplied"] = [
                k
                for k in ("draft", "authoring", "saved_scene", "build")
                if body.get(k) is not None
            ]
        return frame

    async def reply(frame):
        if frame["type"] == "http.response.start":
            entry["status"] = frame["status"]
        await send(frame)

    await mount.app(scope, observe, reply)


def _valid_call(events, prompts, *, failed_writer=False):
    # Historical captures use their pinned evaluator. This collector separately
    # appends provider_usage after recording the lifecycle response.
    outcomes = [event["outcome"] for event in events]
    if len(prompts) != 1:
        return False
    if failed_writer:
        if outcomes != ["authorized", "failed"] or any(
            (e.get("provider"), e.get("model")) != ("openai", "gpt-6-luna")
            for e in events
        ):
            return False
    elif outcomes != ["authorized", "response_received", "response_received"]:
        return False
    auth, usage = events[0], events[-1]
    prompt = prompts[0]
    sequence = [e.get("sequence") for e in (prompt, *events)]
    fields = ("input_tokens", "output_tokens", "duration_ms")
    duration = usage.get("duration_ms")
    return (
        all(type(n) is int and n >= 0 for n in sequence)
        and sequence == sorted(set(sequence))
        and all(prompt.get(k) == auth[k] for k in ("provider", "model"))
        and all(e.get(k) is None for e in events[:-1] for k in fields)
        and all(type(usage.get(k)) is int for k in fields[:2])
        and type(duration) in (int, float)
        and 0 <= duration < float("inf")
    )


def _matches_usage(event, accounting):
    # Placement and revision selection emit usage directly. Require a
    # separate successful runtime record for the same GenerationEngine ID.
    duration = event.get("duration_ms")
    if (
        event["outcome"] != "response_received"
        or type(duration) not in (int, float)
        or not 0 <= duration < float("inf")
        or type(event.get("sequence")) is not int
        or event["sequence"] < 0
    ):
        return False
    matches = [
        c
        for c in accounting
        if c.get("runtime_api_request_id")
        == "generationengine:" + event["provider_attempt_id"]
    ]
    if len(matches) != 1:
        return False
    call = matches[0]
    usage = call.get("usage") or {}
    return (
        call.get("status") == "ok"
        and call.get("provider") == event["provider"]
        and call.get("requested_model") == event["model"]
        and call.get("response_model") == event["model"]
        and usage.get("status") == "reported"
        and all(
            type(usage.get(k)) is int and usage[k] == event.get(k)
            for k in ("input_tokens", "output_tokens")
        )
    )


def _accounting(trace, client_id):
    if (
        trace.get("schema") != "dmb_agent_turn_trace_v1"
        or trace.get("turn_id") != client_id
        or trace.get("status") != "ok"
    ):
        raise ValueError("Missing or ambiguous runtime accounting")
    return trace["model_calls"]


def _review_groups(observations, *, interrupted, max_reviews=1):
    """Count attempts in trace order, never usage rows or model names."""
    if type(max_reviews) is not int or max_reviews < 0:
        raise ValueError("Invalid evidence review budget")
    keys = dict.fromkeys(
        e["provider_attempt_id"]
        for e in observations
        if any(
            e.get(k) is not None
            for k in ("review_basis", "review_request_sha256", "review_response_sha256")
        )
    )
    if len(keys) > max_reviews:
        raise ValueError("Evidence review budget exceeded")
    result = {}
    bases = set()
    previous = -1
    for index, key in enumerate(keys):
        group = _review_attempt(
            observations, key, interrupted=interrupted and index == len(keys) - 1
        )
        first = group[0]
        if first["sequence"] <= previous or first["review_basis"] in bases:
            raise ValueError("Overlapping or repeated evidence review")
        bases.add(first["review_basis"])
        result[key] = group
        previous = group[-1]["sequence"]
    if len(keys) > 1 and [
        e for e in observations
        if e.get("provider_attempt_id") in keys and e["kind"] == "provider_call"
    ] != [e for group in result.values() for e in group]:
        raise ValueError("Interleaved evidence reviews")
    return result


def _review_attempt(observations, key, *, interrupted):
    from uuid import UUID
    import re

    group = [
        e
        for e in observations
        if e.get("provider_attempt_id") == key
        and e["kind"] in ("prompt_reference", "provider_call")
    ]
    first = group[0]
    outcomes = [e["outcome"] for e in group if e["kind"] == "provider_call"]
    sequence = [e["sequence"] for e in group]
    complete = outcomes == ["authorized", "response_received", "response_received"]
    if not (
        (
            complete
            or (interrupted and outcomes in (["authorized"], ["authorized", "failed"]))
        )
        and len(group) == len(outcomes)
        and all(type(n) is int and n >= 0 for n in sequence)
        and sequence == sorted(set(sequence))
        and str(UUID(key)) == key
        and str(UUID(first["review_basis"])) == first["review_basis"]
        and re.fullmatch("[0-9a-f]{64}", first["review_request_sha256"])
        and not first.get("review_response_sha256")
        and all((e["provider"], e["model"]) == ("openai", "gpt-6-luna") for e in group)
        and all(
            e.get(k) == first[k]
            for e in group[:2]
            for k in ("review_basis", "review_request_sha256")
        )
        and all(
            e.get(k) is None
            for e in group[: 2 if complete else 1]
            for k in ("input_tokens", "output_tokens", "duration_ms")
        )
        and (
            not complete
            or (
                re.fullmatch("[0-9a-f]{64}", group[1]["review_response_sha256"])
                and all(
                    group[-1].get(k) is None
                    for k in (
                        "review_basis",
                        "review_request_sha256",
                        "review_response_sha256",
                    )
                )
                and all(
                    type(group[-1].get(k)) is int and group[-1][k] >= 0
                    for k in ("input_tokens", "output_tokens")
                )
                and type(group[-1].get("duration_ms")) in (float, int)
                and 0 <= group[-1]["duration_ms"] < float("inf")
            )
        )
    ):
        raise ValueError("Invalid evidence review trace")
    return group


def calls(
    trace, world, thread, turn, *, accounting=None, interrupted=False, max_reviews=1, campaign=False
):
    attempts = trace["attempts"]
    if (
        len(attempts) != 1
        or attempts[0]["attempt"] != 1
        or trace["turn_id"] != turn
        or trace["world_id"] != world
    ):
        raise ValueError("Missing or repeated attempt")
    row = attempts[0]
    if (row["world_id"], row["conversation_id"], row["turn_id"]) != (
        world,
        thread,
        turn,
    ):
        raise ValueError("Unrelated trace")
    found, events, prompts = {}, {}, {}
    for event in row["observations"]:
        if event["kind"] == "prompt_reference":
            prompts.setdefault(event.get("provider_attempt_id"), []).append(event)
        if event["kind"] != "provider_call":
            continue
        key = event.get("provider_attempt_id")
        if not isinstance(key, str) or not key.strip():
            raise ValueError("Missing call identity")
        events.setdefault(key, []).append(event)
        call = found.setdefault(
            key, dict(provider=event["provider"], model=event["model"], outcomes=[])
        )
        if not key or (call["provider"], call["model"]) != (
            event["provider"],
            event["model"],
        ):
            raise ValueError("Inconsistent call identity")
        call["outcomes"].append(event["outcome"])
        for field in ("input_tokens", "output_tokens"):
            n = event.get(field)
            if n is not None and (
                type(n) is not int or n < 0 or call.setdefault(field, n) != n
            ):
                raise ValueError("Inconsistent token evidence")
    reviews = _review_groups(
        row["observations"], interrupted=interrupted, max_reviews=max_reviews
    )
    if reviews and (not prompts or (accounting is None and not interrupted)):
        raise ValueError("Uncorroborated review")
    singles = events.keys() - prompts.keys() - reviews.keys()
    if singles and (not prompts or accounting is None):
        raise ValueError("Uncorroborated usage")
    if accounting is not None:
        records = accounting()
        expected = {"generationengine:" + key for key in found}
        if (
            len(records) != len(expected)
            or {r.get("runtime_api_request_id") for r in records} != expected
        ):
            raise ValueError("Runtime attempt IDs differ from context trace")
        if any(not _matches_usage(group[-1], records) for group in events.values()):
            raise ValueError("Inconsistent runtime usage")
        if singles:
            first = next(iter(events))
            jev = ("typesafe", "jev-1.14.0")
            if (
                first not in prompts
                or (found[first]["provider"], found[first]["model"]) != jev
                or any(
                    len(events[k]) != 1
                    or (found[k]["provider"], found[k]["model"]) != jev
                    or events[k][0]["sequence"] <= events[first][-1]["sequence"]
                    for k in singles
                )
            ):
                raise ValueError("Invalid usage-only call")
    provider_events = [
        e for e in row["observations"] if e["kind"] in ("provider_call", "prompt_reference")
    ]
    if (
        row.get("capture_status") != "complete"
        or row.get("terminal_status") != ("interrupted" if interrupted else "completed")
        or not found
        or not prompts.keys() <= found.keys()
        or any(
            not _valid_call(
                group, prompts.get(key, []),
                failed_writer=campaign and interrupted and accounting is None
                and group[-1]["outcome"] == "failed"
                and provider_events[-3:] == prompts[key] + group
                and all(
                    type(e.get("sequence")) is int
                    and type(prompts[key][0].get("sequence")) is int
                    and e["sequence"] < prompts[key][0]["sequence"]
                    for e in provider_events[:-3]
                ),
            )
            for key, group in events.items()
            if key in prompts
        )
    ):
        raise ValueError("Incomplete provider trace")
    return found


def attempt_rows(world, thread, key):
    with readonly(os.environ[APP_DSN]) as conn:
        return conn.execute(
            """
        SELECT t.world_id,t.conversation_id::text,t.turn_id::text,i.client_turn_id,
               t.sequence,t.status,t.attempt,p.predecessor_id::text,n.successor_id::text
        FROM agent.turn t JOIN agent.turn_client_identity i ON i.turn_id=t.turn_id
        LEFT JOIN agent.turn_retry p ON p.successor_id=t.turn_id
        LEFT JOIN agent.turn_retry n ON n.predecessor_id=t.turn_id
        WHERE t.world_id=%s AND t.conversation_id=%s AND i.client_turn_id=%s
        """,
            (world, thread, key),
        ).fetchall()


def review_limit(mount):
    return option_limit(getattr(mount, "pi_options", None) or {})


def option_limit(options):
    if options.get("single_loop") is True:
        if options.get("registered_reads") is not True:
            raise ValueError("Single loop requires registered reads")
        return options["max_reviews"]
    return 1


def observe(session, dest, history, request, answer, turn, visible, trace, *, creative_partner=False, campaign=False, step=None):
    mount, client, route, process = session
    thread = history["active_conversation_id"]
    key = request["turn_id"]
    world = mount.record["world"]
    tid = turn["turn_id"]
    rows = attempt_rows(world, thread, key)
    immutable_save(dest, "attempt-rows", rows)
    immutable_save(dest, "draft-exchanges", mount.drafts)
    if getattr(mount, "pi_options", None) is not None:
        from . import pi_capture

        summary = pi_capture.verify(dest, request, turn, trace, **mount.pi_options)
        immutable_save(dest, "pi-verified", summary)
    if turn["lifecycle_status"] == "interrupted":
        from .interrupted import projection, verify, world_history

        projection(visible, turn, mount.arm, world_host=uses_world(mount))
        inventory = verify(dest, turn, max_reviews=review_limit(mount),
                           creative_partner=creative_partner, campaign=campaign, step=step)
        if uses_world(mount):
            active = active_messages(client, route)
            immutable_save(dest, "interrupted-world", active)
            world_history(active, history, turn)
        immutable_save(dest, "provider-calls", inventory)
        return
    if rows != [
        dict(
            world_id=world,
            conversation_id=thread,
            turn_id=tid,
            client_turn_id=key,
            sequence=turn["sequence"],
            status="completed",
            attempt=1,
            predecessor_id=None,
            successor_id=None,
        )
    ]:
        raise ValueError("Not one original completed attempt")
    inventory = calls(
        trace,
        world,
        thread,
        tid,
        accounting=lambda: _accounting(answer["answer"]["trace"], key),
        max_reviews=review_limit(mount),
    )
    immutable_save(dest, "provider-calls", inventory)
    if not inventory or visible["visible_ms"] is None:
        raise ValueError("Missing calls or visible timing")
    if not uses_world(mount):
        if visible["visibleTurn"] != tid or not any(
            row["id"] == tid for row in visible["turns"]
        ):
            raise ValueError("Missing control transcript")
        return
    outcome = (
        client.get(
            route + "s/turn-outcome",
            params=dict(client_turn_id=key, expected_conversation_id=thread),
        )
        .raise_for_status()
        .json()
    )
    immutable_save(dest, "original-outcome", outcome)
    if outcome["status"] != "found":
        raise ValueError("Unconfirmed World outcome")
    saved = outcome["saved_turn"]
    active = (
        client.get(route + "s/active/messages", params={"retry_lineage": "true"})
        .raise_for_status()
        .json()
    )
    packet = dict(
        request=request,
        terminal=answer,
        saved=saved,
        history=active,
        attemptRows=rows,
        expected=dict(
            client=key,
            world=world,
            surface=request["surface"],
            message=turn["user_text"],
            baseline=request["conversation_baseline"],
        ),
        before=visible["display"],
        first=visible.get("first"),
        completion=visible.get("completion"),
    )
    immutable_save(dest, "world-capture", packet)
    if (
        tid != saved["turn_id"]
        or turn["assistant_text"] != saved["assistant_text"]
        or saved["sequence"] != turn["sequence"]
    ):
        raise ValueError("Saved World reply differs from original turn")
    preview = saved.get("citation_preview") or {}
    if (
        preview.get("answer_segments")
        and not (dest / "related-citation-reopen.json").exists()
    ):
        retain_related_pages(
            client,
            dest,
            route,
            mount.record,
            dict(turn_id=tid, plan_context=dict(completion=preview)),
        )


def verify_reload(session, folders, browser, directory, effect_name):
    mount, client, route, process = session
    from .reload_evidence import control_display, load, retain

    from . import interrupted

    failed = [p for p in folders if (p / "delivery-failure.json").exists()]
    folders = [p for p in folders if p not in failed]
    # Retain every World projection and drain the browser before any verdict.
    try:
        if uses_world(mount):
            capture_world_reload(client, route, process, folders, failed)
    except Exception as error:
        # page.cjs drains on a command error and closes its input loop.
        packet = error.args[0] if error.args else None
        if isinstance(packet, dict) and "error" in packet and "effects" in packet:
            immutable_save(directory, effect_name, packet["effects"])
        else:
            try:
                drain = exchange(process, dict(drain=True))
                immutable_save(directory, effect_name, drain["effects"])
            except Exception as failure:
                error.add_note(
                    f"Could not drain browser after snapshot failure: {failure}"
                )
        raise
    effects = exchange(process, dict(drain=True))["effects"]
    immutable_save(directory, effect_name, effects)
    if effects != {"complete": True, "events": []}:
        raise ValueError("Incomplete final effect evidence")
    if browser["priorEffects"] != {"complete": True, "events": []}:
        raise ValueError("Incomplete reload effect evidence")
    for path in failed:
        interrupted.retain(path, browser, mount.arm, world_host=uses_world(mount))
    if not uses_world(mount):
        for path in folders:
            changed = control_display(path, browser)
            prior = load(path, "browser")
            tid = prior["visibleTurn"]
            (saved,) = [
                r for r in load(path, "history-after")["turns"] if r["turn_id"] == tid
            ]
            retain(path, mount.arm, prior["turns"], browser["turns"], saved, changed)
        return
    for path in folders:
        packet = load(path, "reloaded-world")
        measurement = exchange(process, dict(verify=packet))["measurement"]
        immutable_save(path, "verified-display", measurement)
        retain(
            path,
            mount.arm,
            packet["before"],
            packet["after"],
            packet["saved"],
            measurement["reloadMismatch"],
        )


def active_messages(client, route):
    return (
        client.get(route + "s/active/messages", params={"retry_lineage": "true"})
        .raise_for_status()
        .json()
    )


def capture_world_reload(client, route, process, folders, failed):
    packets = [
        json.loads((path / "world-capture.json").read_bytes()) for path in folders
    ]
    active = active_messages(client, route)
    for path in failed:
        immutable_save(path, "interrupted-world-reloaded", active)
    displays = exchange(
        process, dict(snapshot=[p["saved"]["sequence"] for p in packets])
    )["displays"]
    for path, packet, display in zip(folders, packets, displays, strict=True):
        packet.update(after=display, history=active)
        immutable_save(path, "reloaded-world", packet)


def bind_browser(browser, history):
    # World DOM exposes sequence, not the durable UUID. Never match by wording.
    rows = browser["turns"]
    by_seq = {str(t["sequence"]): t["turn_id"] for t in history["turns"]}
    if (
        len(by_seq) != len(history["turns"])
        or [row.get("sequence") for row in rows] != list(by_seq)
        or any(
            row.get("state") != turn["lifecycle_status"]
            or turn["lifecycle_status"] not in ("completed", "interrupted")
            for row, turn in zip(rows, history["turns"], strict=True)
        )
    ):
        raise ValueError("Incomplete World transcript")
    for row in rows:
        row["id"] = by_seq[row["sequence"]]
    if "display" in browser:
        if str(browser["display"]["sequence"]) != rows[-1]["sequence"]:
            raise ValueError("Unexpected visible sequence")
        browser["visibleTurn"] = (
            rows[-1]["id"] if browser["visible_ms"] is not None else None
        )


@contextmanager
def preserve_failure(session, dest, thread):
    # A reload or composer check can fail before Mounted receives the next POST.
    if getattr(session[0], "arm", None):
        session[0].drafts = []
    try:
        yield
    except Exception as error:
        mount, client, route, process = session
        if getattr(mount, "arm", None):
            try:
                immutable_save(dest, "failure-drafts", getattr(mount, "drafts", []))
                path = dest / "request.json"
                if path.exists():
                    key = json.loads(path.read_bytes())["turn_id"]
                    rows = attempt_rows(mount.record["world"], thread, key)
                    immutable_save(dest, "failure-attempts", rows)
                    for index, row in enumerate(rows):
                        response = client.get(
                            route + "/turns/" + row["turn_id"] + "/context-trace"
                        )
                        immutable_save(
                            dest,
                            "failure-trace-" + str(index),
                            dict(
                                status=response.status_code, raw=response.content.hex()
                            ),
                        )
                        if response.is_success:
                            events = [
                                event
                                for attempt in response.json()["attempts"]
                                for event in attempt["observations"]
                                if event["kind"] == "provider_call"
                            ]
                            immutable_save(
                                dest, "failure-call-events-" + str(index), events
                            )
                            from evals.trace_collection import retain_exports
                            retain_exports(client, dest, route, row["turn_id"], response, failure=error)
            except Exception as capture_error:
                error.add_note("Incomplete failure readback: " + str(capture_error))
                immutable_save(
                    dest,
                    "failure-readback-error",
                    dict(type=type(capture_error).__name__),
                )
        raise
