"""Local C3 delivery evidence. A changed display cannot earn a pass."""

import json
from .score import binding, messages
from evals.buddy_benchmark.artifacts import immutable_save


def load(path, name):
    return json.loads((path / (name + ".json")).read_bytes())


def control_display(path, restored):
    prior = load(path, "browser")
    tid = prior["visibleTurn"]

    def select(packet):
        (row,) = [x for x in packet["turns"] if x["id"] == tid]
        return row

    before, after = select(prior), select(restored)
    request = load(path, "request")
    answer = load(path, "answer-http")["body"]
    history = load(path, "history-after")
    (turn,) = [t for t in history["turns"] if t["turn_id"] == tid]
    (attempt,) = load(path, "attempt-rows")
    text = turn["assistant_text"]
    owner = request["owner_scope"]["world_id"]
    thread = history["active_conversation_id"]
    if not (
        bool(tid)
        and text.strip()
        and answer["answer"]["text"] == text
        and answer["turn_id"] == request["turn_id"] == attempt["client_turn_id"]
        and answer["client_thread_id"] == request["client_thread_id"]
        and answer["conversation"]["conversation_id"]
        == thread
        == attempt["conversation_id"]
        and answer["owner_scope"]["owner_id"]
        == history["world_id"]
        == owner
        == attempt["world_id"]
        and answer["surface"] == dict(request["surface"], status="resolved")
        and turn["sequence"] == attempt["sequence"]
        and tid == attempt["turn_id"]
        and turn["user_text"] == request["message"] == messages()[path.name]
        and turn["lifecycle_status"] == "completed"
    ):
        raise ValueError("Unbound control display")
    from markdown_it import MarkdownIt

    def space(value):
        return " ".join(value.split())

    def prose(row):
        if space(row["message"]) != space(turn["user_text"]):
            raise ValueError("Unrelated control message")
        body = space(row["reply"])
        if not body:
            raise ValueError("Empty control message")
        return body

    display = [prose(value) for value in (before, after)]
    rendered = " ".join(
        "".join(
            " " if part.type.endswith("break") else part.content
            for part in token.children
        )
        if token.children
        else token.content
        for token in MarkdownIt().parse(text)
        if token.children or token.type in {"code_block", "fence"}
    )
    accepted = (
        {
            space(text),
            space(rendered),
            space(rendered.replace("[!READ-ALOUD]", "Read aloud")),
        }
    )
    return display[0] != display[1] or any(value not in accepted for value in display)


def retain(path, arm, before, after, saved, changed):
    immutable_save(
        path,
        "reload-evidence",
        dict(
            arm=arm,
            before=before,
            after=after,
            saved=saved,
            turn_id=saved["turn_id"],
            hard=["reload_mismatch"] if changed else [],
        ),
    )


def verify_effects(path):
    effects = load(path, "browser-effects")
    if effects["complete"] is not True or not isinstance(effects["events"], list):
        raise ValueError("Incomplete editor coverage")
    if any(e.get("kind") not in ("review", "document") for e in effects["events"]):
        raise ValueError("Unknown browser effect")
    if load(path, "app-before").keys() != load(path, "app-after").keys():
        raise ValueError("Changed inventory coverage")
    counters = load(path, "db-effects")
    keys = {
        name + "/" + op
        for name in load(path, "app-before")
        for op in ("insert", "update", "delete", "truncate")
    }
    start, end = counters["before"], counters["after"]
    if (
        not keys
        or start.keys() != keys
        or end.keys() != keys
        or any(type(n) is not int or n < 0 for n in [*start.values(), *end.values()])
        or any(start[k] > end[k] for k in keys)
        or counters["changes"]
        != {k: end[k] - start[k] for k in keys if end[k] != start[k]}
        or counters["changes"].get("agent.turn/insert") != 1
        or counters["changes"].get("agent.turn_client_identity/insert") != 1
    ):
        raise ValueError("Incomplete turn journal")
    return counters


def check_binding(path, saved, turn, *, max_reviews=1):
    from .c3_capture import calls, _accounting

    request = load(path, "request")
    (original,) = load(path, "attempt-rows")
    terminal = load(path, "answer-http")
    thread = saved["active_conversation_id"]
    world = saved["world_id"]
    client = request["turn_id"]
    if (
        terminal["status"] != 200
        or terminal["body"]["turn_id"] != client
        or request["message"] != turn["user_text"]
        or request["owner_scope"]["world_id"] != world
        or original
        != dict(
            world_id=world,
            conversation_id=thread,
            client_turn_id=client,
            turn_id=turn["turn_id"],
            sequence=turn["sequence"],
            attempt=1,
            status="completed",
            predecessor_id=None,
            successor_id=None,
        )
    ):
        raise ValueError("Mismatched original identity")
    observed = calls(
        load(path, "context-trace")["body"],
        world,
        thread,
        turn["turn_id"],
        max_reviews=max_reviews,
        accounting=lambda: _accounting(terminal["body"]["answer"]["trace"], client),
    )
    if observed != load(path, "provider-calls"):
        raise ValueError("Changed provider evidence")


def finish_group(directory, cases, arm, *, world_host=False, max_reviews=1, creative_partner=False, campaign=False, supplemental_steps=None):
    """Run after final reload counters are closed, before acknowledging the peer."""
    rows = delivery_rows(directory, cases, arm, world_host=world_host, max_reviews=max_reviews,
                         creative_partner=creative_partner, campaign=campaign, supplemental_steps=supplemental_steps)
    immutable_save(directory, "delivery", rows)


def delivery_rows(directory, cases, arm, *, world_host=False, max_reviews=1, creative_partner=False, campaign=False, supplemental_steps=None):
    """Rebuild the same evidence in a read-only replay."""
    from .interrupted import scheduled_steps
    steps = scheduled_steps(directory, cases, supplemental_steps, world_host=world_host,
                            creative_partner=creative_partner, campaign=campaign)
    if steps and load(directory, "final-browser").get("priorEffects") != {"complete": True, "events": []}:
        raise ValueError("Unverified pre-reload effects")
    if load(directory, "final-effects") != {"complete": True, "events": []}:
        raise ValueError("Unexpected final editor state")
    final = load(directory / "final-reload", "db-effects")
    if final["changes"] or final["before"] != final["after"]:
        raise ValueError("Unexpected reload write")
    saved = load(directory, "final-history")
    rows = []
    previous = None
    for case, prompt in cases:
        path = directory / case
        event = load(path, "reload-evidence")
        (turn,) = [t for t in saved["turns"] if t["turn_id"] == event["turn_id"]]
        status_key = (
            "status" if (world_host or arm == "candidate") and turn["lifecycle_status"] == "completed"
            else "lifecycle_status"
        )
        if (
            event["arm"] != arm
            or turn["user_text"] != prompt
            or any(
                turn[k] != event["saved"][k]
                for k in ("turn_id", "sequence", "assistant_text", "user_text")
            )
            or turn["lifecycle_status"] != event["saved"].get(status_key)
            or not load(path, "provider-calls")
        ):
            raise ValueError("Incomplete restored record")
        if turn["lifecycle_status"] == "interrupted":
            from . import interrupted
            if steps:
                interrupted.verify_displays(path, turn, event)
            original = load(path, "history-after")
            if (
                original["world_id"] != saved["world_id"]
                or original["active_conversation_id"] != saved["active_conversation_id"]
                or event["hard"] != ["delivery_failure"]
                or event["interruption"] != binding(load(path, "delivery-failure"))
                or interrupted.verify(path, event["saved"], max_reviews=max_reviews,
                                      creative_partner=creative_partner, campaign=campaign,
                                      step=steps.get(case)) != load(path, "provider-calls")
            ):
                raise ValueError("Unbound interrupted reload")
        else:
            if (turn["lifecycle_status"] != "completed" or not turn["assistant_text"].strip()
                    or (path / "delivery-failure.json").exists()):
                raise ValueError("Invalid completed delivery")
            check_binding(path, saved, turn, max_reviews=max_reviews)
        counters = verify_effects(path)
        if previous is not None and previous != counters["before"]:
            raise ValueError("Discontinuous turn journal")
        previous = counters["after"]
        rows.append(
            dict(
                case=case,
                turn_id=turn["turn_id"],
                hard=event["hard"],
                evidence=binding(event),
            )
        )
    if previous != final["before"]:
        raise ValueError("Discontinuous reload journal")
    return rows


def delivery_report(run, captures, reviews):
    """Retain the original score and independently veto any changed transcript."""
    from .admission import schedule
    from .scorecard import report, audit_browser, audit_saved_pages

    original = report(captures, reviews)
    browser = audit_browser(run, captures)
    audit_saved_pages(run, captures)
    veto = {}
    for i, group in enumerate(schedule()):
        directory = run / f"group-{i:02}"
        rows = load(directory, "delivery")
        for row, (case, _) in zip(rows, group, strict=True):
            event = load(directory / case, "reload-evidence")
            if (
                row["case"] != case
                or row["turn_id"] != captures[case]["turn_id"]
                or row["evidence"] != binding(event)
                or row["hard"] != event["hard"]
            ):
                raise ValueError("Unbound delivery score")
            if "delivery_failure" in row["hard"] and (
                captures[case].get("delivered") is not False
                or captures[case]["answer"] is not None
                or original["turns"][case]["status"] != "fail"
            ):
                raise ValueError("Interrupted answer cannot receive credit")
            if row["hard"]:
                veto[case] = row["hard"]
    return dict(
        original=original,
        delivery_hard=veto,
        development_pass=browser["unassisted_visible"]
        and not veto
        and original["arc_pass"]
        and original["pairs_passed"] == 5
        and not original["hard"],
    )
