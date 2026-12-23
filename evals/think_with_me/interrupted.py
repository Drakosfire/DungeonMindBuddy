"""Evidence for the single recognized interrupted delivery. Never retry it."""

import json
from hashlib import sha256

from evals.buddy_benchmark import workflow
from evals.buddy_benchmark.artifacts import immutable_save
from evals.buddy_benchmark.browser_capture import build_browser_terminal
from .reload_evidence import load
from .score import binding, messages


def delivery_code(campaign, *, step=None, request=None):
    """The caller supplies the frozen schedule step, never a response label."""
    if step is not None:
        from .journey import PAGES

        expected = PAGES[step["page"]][1]
        if (
            campaign
            or expected not in {"workspace", "build", "plan", "play"}
            or request["surface"]["surface_id"] != expected
            or request["message"] != step["message"]
            or not request["turn_id"]
            or request["turn_id"] != request["client_thread_id"]
        ):
            raise ValueError("Unbound supplemental interruption")
        return f"{expected}_jev_delivery_failure"
    return "workspace_jev_delivery_failure" if campaign else "plan_jev_delivery_failure"


def _check_location(path, step, request, browser):
    from .journey import Journey

    fixture = load(path.parent, "fixture")
    record, steps = fixture["record"], fixture["steps"]
    (index,) = [n for n, item in enumerate(steps) if item["id"] == step["id"]]
    if steps[index] != step:
        raise ValueError("Unrecognized supplemental step")
    direct = all(item["page"] == step["page"] for item in steps[:index])
    target = Journey(record, steps).target(step["page"], direct=direct)
    location = browser["location"]
    if (
        location != load(path, "arrival")["location"]
        or location["name"] != target["name"]
        or location["path"] != target["path"]
        or request["owner_scope"]["world_id"] != record["world"]
        or any(location["params"].get(k) != v for k, v in target["params"].items())
        or (step["page"] == "Adventure Prep" and location["params"].get("mode") == "run")
    ):
        raise ValueError("Unrecognized supplemental location")


def terminal(path, turn, *, campaign=False, step=None):
    request = load(path, "request")
    wire = load(path, "plan-wire-response")
    raw = bytes.fromhex(wire["raw_body_hex"])
    client = request["turn_id"]
    body, status = build_browser_terminal(
        raw, wire["status"], wire["content_type"], client
    )
    if wire["content_type"].split(";")[0].strip().lower() == "text/event-stream":
        frames = raw.decode().replace("\r\n", "\n").split("\n\n")
        tail = frames.pop()
        events = []
        for frame in frames:
            data = "\n".join(
                line[5:].lstrip()
                for line in frame.splitlines()
                if line.startswith("data:")
            )
            if data:
                events.append(json.loads(data))
        if tail.strip() or [
            i for i, e in enumerate(events) if e.get("kind") in ("error", "result")
        ] != [len(events) - 1]:
            raise ValueError("Ambiguous interruption stream")
        if events[-1].get("kind") != "error" or events[-1].get("status") != 503:
            raise ValueError("Expected terminal 503 error")
    elif wire["content_type"].split(";")[0].strip().lower() != "application/json":
        raise ValueError("Unknown interruption transport")
    browser = load(path, "browser")
    if step is not None:
        _check_location(path, step, request, browser)
    if (
        wire["complete"] is not True
        or wire["status"] not in (200, 503)
        or browser["status"] != wire["status"]
        or status != 503
        or body["detail"]["code"] != delivery_code(campaign, step=step, request=request)
        or (step is not None and (
            path.name != step["id"]
            or browser["submission"] != request
            or turn["lifecycle_status"] != "interrupted"
            or turn["assistant_text"] is not None
            or turn["user_text"] != request["message"]
        ))
        or load(path, "answer-http") != dict(status=status, body=body)
        or load(path, "delivery-failure")
        != dict(status=status, turn_id=turn["turn_id"])
        or browser["visible_ms"] is not None
        or browser["visibleTurn"] is not None
        or browser.get("completion") is not None
    ):
        raise ValueError("Unrecognized interrupted delivery")


def verify(path, turn, *, max_reviews=1, creative_partner=False, campaign=False, step=None):
    from .c3_capture import calls
    from .turns import pin

    if step is not None:
        if creative_partner or campaign:
            raise ValueError("Ambiguous interruption schedule")
        prompts = {step["id"]: step["message"]}
    elif creative_partner or campaign:
        if creative_partner and campaign:
            raise ValueError("Ambiguous interruption schedule")
        from evals.creative_partner.home import schedule

        prompts = dict(item for group in schedule(campaign=campaign) for item in group)
    else:
        prompts = messages()
    terminal(path, turn, campaign=campaign, step=step)
    request = load(path, "request")
    before, after = (load(path, "history-" + name) for name in ("before", "after"))
    world, thread = after["world_id"], after["active_conversation_id"]
    client, tid = request["turn_id"], turn["turn_id"]
    (matched,) = workflow._request_turns(after, request, world, browser_plan=True)
    expected = dict(
        world_id=world,
        conversation_id=thread,
        client_turn_id=client,
        turn_id=tid,
        sequence=turn["sequence"],
        status="interrupted",
        attempt=1,
        predecessor_id=None,
        successor_id=None,
    )
    if (
        not all((client, tid, world, thread))
        or request["owner_scope"]["world_id"] != world
        or before["active_conversation_id"] != thread
        or before["world_id"] != world
        or request["message"] != prompts[path.name]
        or turn["user_text"] != request["message"]
        or turn["assistant_text"] is not None
        or turn["lifecycle_status"] != "interrupted"
        or matched != turn
        or load(path, "attempt-rows") != [expected]
        or pin(after)["prior_turns"][:-1] != pin(before)["prior_turns"]
        or pin(after)["prior_turns"][-1]["turn_id"] != tid
        or turn["sequence"]
        != 1 + max((t["sequence"] for t in before["turns"]), default=0)
        or load(path, "turn-inventory")["client_turn_id"] != client
        or not isinstance(load(path, "draft-exchanges"), list)
    ):
        raise ValueError("Unbound interrupted attempt")
    trace = load(path, "context-trace")
    raw = bytes.fromhex(trace["raw_body_hex"])
    if (
        trace["http_status"] != 200
        or sha256(raw).hexdigest() != trace["raw_body_sha256"]
        or json.loads(raw) != trace["body"]
    ):
        raise ValueError("Missing interruption trace")
    return calls(trace["body"], world, thread, tid, interrupted=True, max_reviews=max_reviews,
                 campaign=campaign, supplemental=step is not None)


def projection(browser, turn, arm, *, world_host=False):
    if world_host or arm == "candidate":
        (row,) = [r for r in browser["turns"] if r["sequence"] == str(turn["sequence"])]
        if row["state"] != "interrupted":
            raise ValueError("Changed interrupted state")
    else:
        (row,) = [r for r in browser["turns"] if r["id"] == turn["turn_id"]]
    if row["message"] != turn["user_text"] or (row["reply"] or "").strip():
        raise ValueError("Unbound interruption display")
    return row


def retain(path, browser, arm, *, world_host=False):
    (turn,) = [
        t
        for t in load(path, "history-after")["turns"]
        if t["turn_id"] == load(path, "delivery-failure")["turn_id"]
    ]
    if world_host or arm == "candidate":
        for name in ("interrupted-world", "interrupted-world-reloaded"):
            world_history(load(path, name), load(path, "history-after"), turn)
    prior = projection(load(path, "browser"), turn, arm, world_host=world_host)
    restored = projection(browser, turn, arm, world_host=world_host)
    immutable_save(
        path,
        "reload-evidence",
        dict(
            arm=arm,
            before=prior,
            after=restored,
            saved=turn,
            turn_id=turn["turn_id"],
            hard=["delivery_failure"],
            interruption=binding(load(path, "delivery-failure")),
        ),
    )


def world_history(active, history, turn):
    (row,) = [r for r in active["messages"] if r["sequence"] == turn["sequence"]]
    if (
        active["schema"] != "dmb_active_conversation_messages_v5"
        or active["world_id"] != history["world_id"]
        or active["conversation_id"] != history["active_conversation_id"]
        or active["active_conversation_id"] != active["conversation_id"]
        or row["turn_id"] != turn["turn_id"]
        or row["status"] != "interrupted"
        or row["assistant_text"] is not None
        or row["user_text"] != turn["user_text"]
        or "retry_lineage" in row
    ):
        raise ValueError("Unbound World interruption")

def scheduled_steps(directory, cases, steps, *, world_host, creative_partner, campaign):
    """Only a separately supplied, ordered supplemental schedule can opt in."""
    if steps is None:
        return {}
    indexed = {step["id"]: step for step in steps}
    if (
        not world_host or creative_partner or campaign
        or not indexed or len(indexed) != len(steps)
        or [(s["id"], s["message"]) for s in steps] != list(cases)
        or load(directory, "fixture")["steps"] != steps
    ):
        raise ValueError("Different supplemental interruption schedule")
    return indexed


def verify_displays(path, turn, event):
    """Replay both views, including the saved active-history witnesses."""
    history = load(path, "history-after")
    for name in ("interrupted-world", "interrupted-world-reloaded"):
        world_history(load(path, name), history, turn)
    for key, root, name in (
        ("before", path, "browser"),
        ("after", path.parent, "final-browser"),
    ):
        view = projection(load(root, name), turn, event["arm"], world_host=True)
        if view != event[key]:
            raise ValueError("Changed interruption display")
