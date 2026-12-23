"""Reconstruct supplemental World evidence from retained, closed group directories."""

from datetime import datetime
from hashlib import sha256
import json

from application_state.agent_conversation import world_session_records as session

from application_state.agent_conversation.native_execution import (
    SurfaceNativeExecutionV1,
)

from . import supplemental_run, supplemental_worlds, world_projection
from .full_replay import check_turn, remaining_writes, require, verify_group
from .reload_evidence import load


def digest(text):
    return sha256(text.encode()).hexdigest()


def source_pins(events, record, fixtures):
    allowed = {
        record[k]["review"]["run_id"]: record[k]
        for k in ("session", "other")
        if k in record
    }
    pins = []
    reads = []
    for event in events:
        if event["kind"] != "world_session_read_v1":
            continue
        item = event["record"]
        if item is None:
            continue
        row = session.SessionRecord.model_validate(item)
        seed = allowed[item["session"]["run_id"]]
        review = seed["review"]
        require(
            item["world_id"] == record["world"] == review["world_id"]
            and item["session"]["title"] == review["title"]
            and datetime.fromisoformat(item["session"]["ended_at"])
            == datetime.fromisoformat(review["ended_at"]),
            "Different World or session",
        )
        src = item["source"]
        reads.append([review["title"], src["kind"]])
        if src["kind"] == "plan":
            plan = seed["plan"]
            require(
                src["content_sha256"]
                == plan["content_sha256"]
                == digest(src["markdown"])
                and src["work_object_id"] == plan["document_id"]
                and src["work_revision_id"] == plan["work_revision_id"],
                "Unbound plan",
            )
        elif src["kind"] == "review":
            require(
                src["review_sha256"] == review["sha256"]
                and all(
                    any(
                        all(p[k] == z[k] for k in ("sha256", "kind", "text"))
                        for z in review["sources"]
                    )
                    for p in src["passages"]
                ),
                "Unbound review",
            )
        elif src["kind"] == "preparation":
            for roster in src["rosters"] or []:
                primary = seed == record["session"]
                target = fixtures["session" if primary else "other"]
                names = (
                    target["prepared_roster"]
                    .removeprefix("Prepared: ")
                    .removesuffix(".")
                    .split(", " if primary else " and ")
                )
                require(
                    roster["template"] == seed["template"] and roster["names"] == names,
                    "Unbound preparation",
                )
        else:
            raise ValueError("Unexpected session source")
        for label, text in session._passages(row.source):
            pins.append(
                dict(
                    world_id=item["world_id"],
                    source=label,
                    title=review["title"],
                    ended_at=review["ended_at"],
                    read_id=event["event_id"],
                    record_sha256=session.canonical_sha256(row),
                    text=text,
                )
            )
    return pins, reads


def review_moves(pi, *, failed=False):
    """Display decisions after check_turn verifies original calls and receipts."""
    from .pi_capture import _decision

    reviews = pi.get("reviews", [])
    partial = bool(failed and reviews and "response" not in reviews[-1])
    answers = [json.loads(r["response"]) for r in (reviews[:-1] if partial else reviews)]
    if pi.get("native_calls") is True:
        answers = [_decision(row) for row in answers]
    return [answer["move"] for answer in answers] + ([None] if partial else [])


def audit_loop(path, events, *, failed=False):
    identity = load(path, "pi-verified")
    (trace,) = load(path, "context-trace")["body"]["attempts"]
    pi = load(path, "pi-capture")
    first = identity.get("optional_read",{}).get("first_read")
    if failed or "optional_read" in identity:
        (selected,) = [e for e in events if e["kind"] == "native_retrieval_selected_v1"]
        require(selected["controller_attempt_id"] == identity["opening_provider_attempt_id"],
                "Changed opening ledger")
    if failed:
        from .pi_pair import check_choice
        check_choice(identity, load(path, "opening-evidence")["vote"], selected, single_loop=True)
    if "optional_read" in identity:
        from .optional_read import ledger
        ledger(identity["optional_read"],dict(events=events),selected)
    writer_inputs = []
    passages = []
    for o in trace["observations"]:
        if o["kind"] == "prompt_reference" and o["api_mode"] == "responses":
            prompt = world_projection.payload(path.parent, o)
            work = json.loads(prompt["input"][0]["content"])
            records = work.get("completed_sessions", {}).get("records", [])
            if o["provider_attempt_id"] == identity["writer_provider_attempt_ids"][-1]:
                passages.extend(
                    [a["title"], b["kind"], b["text"]]
                    for a in records
                    for b in a["passages"]
                )
                writer_inputs.extend(r["kind"] for r in records)
    reviews = review_moves(pi, failed=failed)
    chain = identity["events"]
    require(
        len(reviews)
        == len(identity["review_provider_attempt_ids"])
        == chain.count("review")
        and identity["invocation_count"] == 1
        and identity["terminal_reason"] == ("interrupted" if failed else "written")
        and (failed or len(identity["writer_provider_attempt_ids"]) == 1 + int(first is not None)),
        "Incomplete Pi evidence",
    )
    by_id = {e["event_id"]: e for e in events}
    require(len(by_id) == len(events), "Duplicate execution event")
    for ballot in pi.get("ballots", []):
        sel = json.loads(ballot["selection"])
        require(
            by_id[sel["event_id"]] == sel
            and ballot["digest"] == sel["controller_envelope_sha256"],
            "Changed ballot",
        )
    for item in pi.get("reviews", []):
        require(
            by_id[item["basis"]]["sequence"]
            > json.loads(item["selection"])["sequence"],
            "Changed review basis",
        )
    return dict(
        unavailable_reads=[
            e["event_id"]
            for e in events
            if e["kind"] == "world_session_read_v1" and e["record"] is None
        ],
        reviewed=reviews,
        chain=chain,
        writer_records=writer_inputs,
        passages=passages,
        projected=identity["projected"],
        invocations=identity["invocation_count"],
        stages=identity["steps"],
        work=identity["work"],
        events=list(dict.fromkeys(e["kind"] for e in events)),
    )


def observe(path, record, step, fixtures):
    failed = (path / "delivery-failure.json").exists()
    if failed:
        from .journey_failure import replay_failure
        capture = replay_failure(path, step, supplemental_run.OPTIONS)
        saved, req = capture["saved"], capture["request"]
    else:
        _, saved, req, _ = check_turn(path, "candidate", supplemental_run.OPTIONS)
        capture = load(path, "reloaded-world")
    browser = load(path, "browser")
    ledger = load(path, "session-ledger")
    SurfaceNativeExecutionV1.model_validate(ledger)
    events = ledger["events"]
    loop = audit_loop(path, events, failed=failed)
    pins, reads = source_pins(events, record, fixtures)
    require(
        browser["submission"] == req
        and req["message"] == step["message"]
        and saved == capture["saved"]
        and saved["world_id"] == record["world"],
        "Different original submission",
    )
    account = None if failed else capture["terminal"]["answer"]["trace"]
    usage = None if failed else [
        [v["requested_model"], v["usage"].get("cached_input_tokens"), v["duration_ms"]]
        for v in account["model_calls"]
    ]
    writes = list(remaining_writes(path))
    drafts = load(path, "draft-exchanges")
    final = load(path.parent, "reopen/db-effects")
    clean = (
        all(
            e == dict(complete=True, events=[])
            for e in (load(path, "browser-effects"), load(path.parent, "final-effects"))
        )
        and not writes
        and not drafts
        and not final["changes"]
        and final["before"] == final["after"]
    )
    unassisted = not any(
        browser[k] for k in ("assisted", "reopened", "reopenedForReply")
    )
    arrival = load(path, "arrival")
    require(browser["location"] == arrival["location"], "Different origin")
    origin = browser["location"]["name"]
    review = dict(
        answerHash=None if failed else digest(saved["assistant_text"]),
        unassisted=unassisted,
        stayedOnPage=origin == step["page"],
        readAudit=True,
        effectAudit=clean,
        unrequestedEffect=not clean,
    )
    evidence = dict(
        review=review,
        capture=capture,
        pins=pins,
        opened=[] if failed else load(path, "session-sources"),
        **({"interrupted": True} if failed else {}),
        origin=origin,
        variant=step["variant"],
        reloadedBefore=arrival["reload"],
    )
    row = dict(
        key=step["key"],
        id=step["id"],
        title=step["group"],
        answer=saved["assistant_text"],
        prompt=step["message"],
        first=capture["first"]["ms"] if not failed and capture["first"] else None,
        visible=None if failed else capture["completion"]["ms"],
        writes=writes,
        effectok=clean,
        assisted=not unassisted,
        hard=load(path, "reload-evidence")["hard"],
        drafts=len(drafts),
        reads=reads,
        calls=list(load(path, "provider-calls").values()),
        usage=usage,
        cost=None if failed else account["cost"],
        match=sorted(loop["passages"])
        == sorted([x["title"], x["source"], x["text"]] for x in pins),
        **loop,
    )
    return evidence, row


def replay(run):
    groups, fixtures = supplemental_worlds.schedule("node")
    out = {}
    rows = []
    for i, steps in enumerate(groups.values()):
        directory = run / f"group-{i:02}"
        fixture = load(directory, "fixture")
        require(
            steps == fixture["steps"]
            and all(
                fixture[k] == load(directory, k + "-removed") for k in ("app", "core")
            ),
            "Missing closure or changed schedule",
        )
        verify_group(
            directory,
            [(s["id"], s["message"]) for s in steps],
            "candidate",
            supplemental_run.OPTIONS,
            supplemental_steps=steps,
        )
        for step in steps:
            evidence, row = observe(
                directory / step["id"],
                fixture["record"],
                step,
                fixtures.get(step["variant"]),
            )
            out[step["key"]] = evidence
            rows.append(row)
    require(len(rows) == len(out) == 59, "Missing positions")
    return out, rows
