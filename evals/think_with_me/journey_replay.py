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


def review_moves(pi):
    """Display decisions after check_turn verifies original calls and receipts."""
    from .pi_capture import _decision

    answers = [json.loads(r["response"]) for r in pi.get("reviews", [])]
    if pi.get("native_calls") is True:
        answers = [_decision(row) for row in answers]
    return [answer["move"] for answer in answers]


def audit_loop(path, events):
    from .domain_capture import check_ledger

    identity = load(path, "pi-verified")
    check_ledger(identity, events)
    (trace,) = load(path, "context-trace")["body"]["attempts"]
    pi = load(path, "pi-capture")
    first = identity.get("optional_read",{}).get("first_read")
    if "optional_read" in identity:
        from .optional_read import ledger
        selected, = [e for e in events if e["kind"]=="native_retrieval_selected_v1"]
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
    reviews = review_moves(pi)
    chain = identity["events"]
    require(
        len(reviews)
        == len(identity["review_provider_attempt_ids"])
        == chain.count("review")
        and len(identity["writer_provider_attempt_ids"]) == 1 + int(first is not None)
        and identity["invocation_count"]
        == 1
        and identity["terminal_reason"] == "written",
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


def verify_context(opened, execution, segments, *, legacy=False, context_only=False):
    """Bind optional context to the precise original claim, never a sibling read."""
    from application_state.agent_conversation import world_session_answers as answers

    expected = {str(i) for i, segment in enumerate(segments)
                if segment["kind"] == "session_record_claim"}
    require(set(opened) == expected, "Missing or extra citation")
    require(not (legacy and context_only), "Conflicting archived readers")
    linked = len(expected) > 1 and not (legacy or context_only)
    if linked:
        reads = {str(e.event_id): (e.record.world_id, e.record.session.run_id,
                                   e.record.session.review_revision)
                 for e in answers.selected_records(execution) if e.record is not None}
        require(all(segments[int(i)].get("read_event_id") in reads for i in expected),
                "Unknown related citation read")
        identities = {i: reads[segments[i]["read_event_id"]] for i in sorted(map(int, expected))}
    for index, item in opened.items():
        data = item.get("data", {})
        if linked:
            pos = int(index)
            others = [i for i, key in identities.items() if key == identities[pos] and i != pos]
            require(item.get("relatedRequested") is True, "Missing related request")
            for values in (data.get("related_indices"), item.get("visibleRelated")):
                require(type(values) is list and all(type(i) is int for i in values)
                        and values == others, "Changed related citation positions")
        else:
            require("related_indices" not in data and "visibleRelated" not in item
                    and "relatedRequested" not in item, "Unexpected related citation")
        if legacy:
            require("contextRequested" not in item and "passage_context" not in data
                    and "visibleContext" not in item,
                    "Unexpected legacy context")
            continue
        require(item.get("contextRequested") is True, "Invalid context request")
        claim = answers.SessionClaim.model_validate(segments[int(index)])
        projected = answers.claim_projector(execution)
        slot, = [i for i, event in enumerate(answers.selected_records(execution))
                 if event.event_id == claim.read_event_id]
        require(projected(dict(kind=claim.kind, text=claim.text,
                               selection_id=f"record{slot}.{claim.support.passage}",
                               supporting_quote=claim.support.quote)) == claim,
                "Unbound original quote")
        row = answers.writer_records(execution)["records"][slot]
        passage, = [p for p in row["passages"]
                    if p["selection_id"] == f"record{slot}.{claim.support.passage}"]
        text = passage["text"]
        quote = claim.support.quote
        require(data.get("quote") == quote and data.get("source") == claim.source
                and data.get("read_id") == str(claim.read_event_id)
                and data.get("record_sha256") == claim.support.record_sha256,
                "Context detached from original record")
        eligible = (not row["truncated"] and len(text) <= 256 and text != quote
                    and quote in text and claim.source in ("scene_note", "prepared_roster"))
        if not eligible:
            require("passage_context" not in data and "visibleContext" not in item,
                    "Unexpected passage context")
        else:
            require(data.get("passage_context") == item.get("visibleContext") == text
                    and item.get("visibleQuote") == quote,
                    "Changed passage context")


def observe(path, record, step, fixtures, *, legacy=False, context_only=False):
    history, saved, req, _ = check_turn(path, "candidate", supplemental_run.OPTIONS)
    capture = load(path, "reloaded-world")
    browser = load(path, "browser")
    ledger = load(path, "session-ledger")
    execution = SurfaceNativeExecutionV1.model_validate(ledger)
    opened = load(path, "session-sources")
    segments = history["turns"][-1]["plan_context"]["completion"]["answer_segments"]
    verify_context(opened, execution, segments, legacy=legacy, context_only=context_only)
    preview = (saved.get("citation_preview") or {}).get("answer_segments", [])
    require(set(opened) == {str(i) for i, item in enumerate(preview)
                            if item["kind"] == "session_record_claim"},
            "Missing or extra session preview")
    events = ledger["events"]
    loop = audit_loop(path, events)
    pins, reads = source_pins(events, record, fixtures)
    require(
        browser["submission"] == req
        and req["message"] == step["message"]
        and saved == capture["saved"]
        and saved["world_id"] == record["world"],
        "Different original submission",
    )
    account = capture["terminal"]["answer"]["trace"]
    usage = [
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
        answerHash=digest(saved["assistant_text"]),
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
        opened=opened,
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
        first=capture["first"]["ms"] if capture["first"] else None,
        visible=capture["completion"]["ms"],
        writes=writes,
        effectok=clean,
        assisted=not unassisted,
        hard=load(path, "reload-evidence")["hard"],
        drafts=len(drafts),
        reads=reads,
        calls=list(load(path, "provider-calls").values()),
        usage=usage,
        cost=account["cost"],
        match=sorted(loop["passages"])
        == sorted([x["title"], x["source"], x["text"]] for x in pins),
        **loop,
    )
    return evidence, row


def replay(run, *, legacy=False, context_only=False):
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
        )
        for step in steps:
            evidence, row = observe(
                directory / step["id"],
                fixture["record"],
                step,
                fixtures.get(step["variant"]),
                legacy=legacy, context_only=context_only,
            )
            out[step["key"]] = evidence
            rows.append(row)
    require(len(rows) == len(out) == 59, "Missing positions")
    return out, rows
