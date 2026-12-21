"""Private World benchmarks only. Observe the real worker without adding prompt data."""

from contextlib import contextmanager
from hashlib import sha256
import json
import re
from threading import Lock
from unittest.mock import patch
from weakref import WeakKeyDictionary

from evals.buddy_benchmark.artifacts import immutable_save

_binding = Lock()
_active = Lock()
_workers = None


def _require(ok, why):
    if not ok:
        raise ValueError("Pi capture: " + why)


def _digest(value, *, sort=False):
    return sha256(
        json.dumps(
            value, ensure_ascii=False, sort_keys=sort, separators=(",", ":")
        ).encode()
    ).hexdigest()


def _pin(expected):
    _require(re.fullmatch("[0-9a-f]{64}", expected), "invalid scheduler pin")


@contextmanager
def bind_workers(*, expected_scheduler):
    """Install before prestart. Never accept a pooled worker from another binding."""
    from apps.live_control_server.services import pi_world_loop as pi

    global _workers
    _pin(expected_scheduler)
    _require(_binding.acquire(False), "concurrent worker binding")
    try:

        def check():
            _require(
                sha256(pi._BUNDLE.read_bytes()).hexdigest() == expected_scheduler,
                "scheduler drift",
            )

        check()
        _workers = WeakKeyDictionary()
        init = pi._Worker.__init__

        def start(worker):
            check()
            init(worker)
            try:
                check()
                _require(worker.process.args[-1] == str(pi._BUNDLE), "worker path")
                _workers[worker] = (worker.process, expected_scheduler)
            except BaseException:
                worker.close()
                raise

        with patch.object(pi._Worker, "__init__", start):
            yield
        check()
    finally:
        _workers = None
        _binding.release()


def _witness(owner):
    adapter = owner.adapter
    turn = adapter.fence.turn
    return dict(
        client=str(adapter.request.turn_id),
        world=str(turn.world_id),
        conversation=str(turn.conversation_id),
        turn=str(turn.turn_id),
        attempt=turn.attempt,
        provider=str(owner.authorization.provider_attempt_id)
        if owner.authorization
        else None,
        digest=owner.prepared.body_sha256 if owner.prepared else None,
    )


@contextmanager
def _review_capture(record, enabled):
    if not enabled:
        yield
        return
    from apps.live_control_server.services.pi_evidence_review import EvidenceReview

    admit, accept = EvidenceReview.admit, EvidenceReview.accept

    def admitted(owner, prepared):
        admit(owner, prepared)
        turn = owner.adapter.fence.turn
        record.setdefault("reviews", []).append(
            dict(
                client=str(owner.adapter.request.turn_id),
                world=str(turn.world_id),
                conversation=str(turn.conversation_id),
                turn=str(turn.turn_id),
                attempt=turn.attempt,
                basis=str(turn.graph_context_execution.events[-1].event_id),
                provider=prepared.attempt_id,
                body=prepared.body.decode(),
                selection=owner.selected.model_dump_json(),
            )
        )

    def accepted(owner, prepared, raw, answer, call):
        try:
            return accept(owner, prepared, raw, answer, call)
        finally:
            if any(
                getattr(o, "review_response_sha256", None)
                for o in owner.adapter.context_capture.trace.observations
            ):
                record["reviews"][-1]["response"] = raw

    with (
        patch.object(EvidenceReview, "admit", admitted),
        patch.object(EvidenceReview, "accept", accepted),
    ):
        yield


@contextmanager
def observe(
    directory, request, *, expected_scheduler, projection, registered_reads=None
):
    """One original Send in an isolated worker process, including its async callbacks."""
    from apps.live_control_server.services.pi_world_loop import _Worker
    from apps.live_control_server.services.plan_jev_dispatch import PlanJevDispatch
    from apps.live_control_server.services.plan_jev_writer import PlanJevWriter

    _require(_workers is not None, "bind before prestart")
    _pin(expected_scheduler)
    _require(type(projection) is bool, "invalid projection setting")
    _require(not (directory / "pi-capture.json").exists(), "duplicate Send")
    record = dict(
        scheduler=expected_scheduler,
        projection=projection,
        request=_digest(request, sort=True),
        events=[],
        openings=[],
        writers=[],
    )
    exchange, decide, authorize = (
        _Worker.exchange,
        PlanJevDispatch.run,
        PlanJevWriter.authorize,
    )

    def ipc(worker, payload, expected, digest=None, **kwargs):
        _require(
            _workers.get(worker) == (worker.process, expected_scheduler),
            "unverified worker",
        )
        frame = json.loads(payload)
        result = exchange(worker, payload, expected, digest, **kwargs)
        if frame.get("phase") == "world" or (
            record["events"]
            and record["events"][-1]["event"] not in ("complete", "failed", "cancelled")
        ):
            row = dict(
                pid=worker.process.pid,
                sequence=worker.sequence,
                digest=digest,
                event="write" if isinstance(result, list) else result,
            )
            if frame.get("phase") == "world":
                row.update(messages=frame["messages"], menu=frame["menu"])
                if "reads" in frame:
                    row["reads"] = frame["reads"]
            elif isinstance(result, list):
                row["input"] = json.loads(json.dumps(result))
            else:
                row["result"] = frame["result"]
            record["events"].append(row)
        return result

    async def opening(owner, *args, **kwargs):
        try:
            return await decide(owner, *args, **kwargs)
        finally:
            if owner._world_request is not None and owner.adapter.fence is not None:
                record["openings"].append(dict(_witness(owner), work=owner.world_work))
            elif (
                getattr(owner, "_read_request", None) is not None
                and owner.authorization
            ):
                selection = owner.selection_event
                record.setdefault("ballots", []).append(
                    dict(
                        _witness(owner),
                        selection=selection.model_dump_json() if selection else None,
                    )
                )

    def writer(owner, prepared):
        accepted = authorize(owner, prepared)
        if accepted:
            record["writers"].append(_witness(owner))
        return accepted

    _require(_active.acquire(False), "overlapping Send")
    try:
        with (
            _review_capture(record, registered_reads is True and projection),
            patch.object(_Worker, "exchange", ipc),
            patch.object(PlanJevDispatch, "run", opening),
            patch.object(PlanJevWriter, "authorize", writer),
        ):
            yield
    finally:
        _active.release()
        immutable_save(directory, "pi-capture", record)


def _check_reads(active, bound, interrupted):
    """Verify every edge before the common context/write/complete suffix."""
    expected = "read"
    offers = []
    seen = set()
    reviewed = False
    for i, row in enumerate(active[1:], 1):
        if i > 1:
            result = row["result"]
            if expected == "review":
                move, detail = result["move"], result["detail"]
                _require(
                    set(result) == {"move", "detail"}
                    and move in offers
                    and isinstance(detail, str)
                    and len(detail) <= 320
                    and detail == detail.strip()
                    and "\x00" not in detail
                    and bool(detail) == (move != "finish"),
                    "invalid review",
                )
                bound = _digest([bound, dict(move=move, detail=detail)])
                expected = "read" if move == "read_source" else "context"
            elif expected == "choose":
                _require(set(result) == {"operation", "selection"}, "read vote")
                operation = result["operation"]
                _require(operation in offers, "unoffered read")
                _pin(result["selection"])
                bound = _digest(
                    [bound, dict(operation=operation, selection=result["selection"])]
                )
                expected = "context" if operation == "finish_retrieval" else "read"
            else:
                _require(set(result) == {"observation", "offers"}, "tool result")
                offers, text = result["offers"], result["observation"]
                _require(
                    isinstance(text, str) and text and isinstance(offers, list),
                    "read observation",
                )
                review = offers == ["read_source", "clarify", "finish"]
                if review:
                    _require(
                        not reviewed
                        and active[1]["result"]["work"]
                        in (
                            "read_source",
                            "read_saved_work_and_source",
                            "read_draft_and_source",
                        )
                        and i > 2
                        and active[i - 1]["result"].get("operation")
                        == "select_candidates",
                        "review scope",
                    )
                    reviewed = True
                _require(
                    not offers
                    or review
                    or (
                        len(offers) >= 2
                        and len(set(offers)) == len(offers)
                        and "finish_retrieval" in offers
                        and set(offers)
                        <= {"finish_retrieval", "select_candidates", "discover_more"}
                    ),
                    "read offer",
                )
                key = _digest([text, sorted(offers)])
                _require(not offers or key not in seen, "repeated read offer")
                seen.add(key)
                bound = _digest([bound, dict(observation=text, offers=offers)])
                expected = "review" if review else "choose" if offers else "context"
        _require(row["event"] == expected and row["digest"] == bound, "read binding")
        if expected == "context":
            return i, bound
    _require(interrupted, "unfinished read")
    return len(active), bound


def _events(rows, question, projection, interrupted, work):
    first = rows[0]
    _require(
        all(
            r["event"]
            in {
                "world",
                "read",
                "choose",
                "review",
                "write",
                "context",
                "handoff",
                "complete",
                "cancelled",
                "failed",
            }
            for r in rows
        ),
        "invalid event",
    )
    messages = [dict(role=m["role"], content=m["content"]) for m in first["messages"]]
    menu = first["menu"]
    opening = [messages, menu]
    reads = first.get("reads", [])
    if "reads" in first:
        _require(
            projection
            and reads
            == [
                k
                for k in menu
                if k
                in (
                    "read_source",
                    "read_saved_work",
                    "read_saved_work_and_source",
                    "read_current_draft",
                    "read_draft_and_source",
                )
            ],
            "registered reads",
        )
        opening.append(reads)
    _require(
        messages == first["messages"]
        and messages[-1] == dict(role="user", content=question)
        and first["event"] == "world"
        and first["digest"] == _digest(opening),
        "opening frame",
    )
    for i, row in enumerate(rows):
        _require(
            row["pid"] == first["pid"]
            and row["sequence"] == first["sequence"] + i
            and row["sequence"] > 0,
            "worker continuity",
        )
    active = rows
    if interrupted and rows[-1]["event"] in ("failed", "cancelled"):
        _require(
            rows[-1]["result"]
            == {"failed": "failed", "cancelled": "cancel"}[rows[-1]["event"]],
            "failure frame",
        )
        active = rows[:-1]
    if interrupted and len(active) == 1:
        _require(not any("input" in row for row in rows), "early projection")
        return messages, None, None
    _require(len(active) > 1, "missing selection")
    _require(
        active[1]["event"] in ("context", "write", "handoff", "read"),
        "missing selection",
    )
    vote = active[1]["result"]
    choice = dict(work=work, revision=vote["revision"])
    _require(
        vote == choice and type(choice["revision"]) is bool and work in menu, "choice"
    )
    bound = _digest([*opening, choice])
    ordinary = (work == "discuss" or work in reads) and not choice["revision"]
    offset = 1
    if ordinary and "reads" in first and work == "discuss" and len(messages) > 1:
        bound = _digest([bound, dict(conversation=messages[:-1])])
    if ordinary and work in reads:
        offset, bound = _check_reads(active, bound, interrupted)
    path = (
        (["context", "write"] if projection else ["write"]) if ordinary else ["handoff"]
    )
    expected = [*path, "complete"]
    names = [row["event"] for row in active[offset:]]
    _require(
        names == (expected[: len(names)] if interrupted else expected), "scheduler path"
    )
    for row in active[offset:]:
        if row["event"] == "complete":
            _require(
                row["digest"] is None
                and row["result"] == ("written" if ordinary else "transferred"),
                "terminal",
            )
        else:
            _require(row["digest"] == bound, "selection binding")
    has_input = ordinary and projection and len(active) > offset + 1
    _require(
        [i for i, row in enumerate(rows) if "input" in row]
        == ([offset + 1] if has_input else []),
        "unexpected projection",
    )
    projected = active[offset + 1]["input"] if has_input else None
    return messages, ordinary, projected


def _verify_ballots(record, prompts, bodies, interrupted):
    rows = record["events"]
    choices = [i for i, r in enumerate(rows) if r["event"] == "choose"]
    ballots = record.get("ballots", [])
    decisions = [p for p in prompts[1:] if p["api_mode"] == "decision"]
    _require(
        [(b["provider"], b["digest"]) for b in ballots]
        == [(p["provider_attempt_id"], p["payload_sha256"]) for p in decisions],
        "read attempts",
    )
    _require(
        len(ballots) == len(choices)
        or (
            interrupted
            and len(ballots) + 1 == len(choices)
            and all(
                r["event"] in ("failed", "cancelled") for r in rows[choices[-1] + 1 :]
            )
        ),
        "missing read ballot",
    )
    for index, ballot in zip(choices, ballots):
        body = bodies[ballot["provider"]]
        _require(
            json.loads(rows[index]["result"]["observation"]) == body["state"],
            "read input",
        )
        following = rows[index + 1 : index + 2]
        if interrupted and (
            not following or following[0]["event"] in ("failed", "cancelled")
        ):
            continue
        raw = ballot["selection"]
        _require(isinstance(raw, str), "missing selection receipt")
        selection = json.loads(raw)
        _require(
            selection["controller_attempt_id"] == ballot["provider"]
            and following[0]["result"]
            == dict(
                operation=selection["operation"],
                selection=sha256(raw.encode()).hexdigest(),
            ),
            "read outcome",
        )


def _verify_reviews(record, observations, interrupted, question):
    from .c3_capture import _review_groups

    reviews = record.get("reviews", [])
    rows = record["events"]
    indexes = [i for i, r in enumerate(rows) if r["event"] == "review"]
    groups = _review_groups(observations, interrupted=interrupted)
    _require(
        len(reviews) <= len(indexes) <= 1
        and [r["provider"] for r in reviews] == list(groups),
        "review count",
    )
    if not indexes:
        return
    (index,) = indexes
    following = [
        r for r in rows[index + 1 :] if r["event"] not in ("failed", "cancelled")
    ]
    if interrupted and not following and not reviews:
        return
    _require(len(reviews) == 1, "missing provider review")
    from apps.live_control_server.services.pi_evidence_review import (
        FORMAT,
        INSTRUCTIONS,
        MODEL,
        SCHEMA,
    )

    (review,) = reviews
    events = groups[review["provider"]]
    auth = events[0]
    ballots = record["ballots"]
    previous = ballots[sum(r["event"] == "choose" for r in rows[:index]) - 1]
    state = json.loads(rows[index]["result"]["observation"])
    expected = dict(
        model=MODEL,
        input=[dict(role="user", content=json.dumps(state, ensure_ascii=False))],
        instructions=INSTRUCTIONS,
        max_output_tokens=1024,
        tools=[],
        stream=False,
        service_tier="fast",
        reasoning={"effort": "low"},
        text={
            "format": dict(type="json_schema", name=FORMAT, schema=SCHEMA, strict=True)
        },
    )
    _require(
        state["question"] == question
        and json.loads(review["body"]) == expected
        and auth["review_request_sha256"] == sha256(review["body"].encode()).hexdigest()
        and auth["review_basis"] == review["basis"]
        and review["selection"] == previous["selection"]
        and json.loads(review["selection"])["post_read_plan"] == "review_after_reads",
        "review input",
    )
    prompts = [o for o in observations if o["kind"] == "prompt_reference"]
    position = next(
        i
        for i, p in enumerate(prompts)
        if p["provider_attempt_id"] == previous["provider"]
    )
    from .c3_capture import _valid_call

    prior = [
        o
        for o in observations
        if o["kind"] == "provider_call"
        and o["provider_attempt_id"] == previous["provider"]
    ]
    _require(
        _valid_call(prior, [prompts[position]])
        and prior[-1]["sequence"] < auth["sequence"]
        and all(
            p["sequence"] > events[-1]["sequence"] for p in prompts[position + 1 :]
        ),
        "review timing",
    )
    if "response" in review:
        _require(
            len(events) == 3
            and sha256(review["response"].encode()).hexdigest()
            == events[1]["review_response_sha256"],
            "review digest",
        )
    else:
        _require(interrupted and not following and len(events) < 3, "review response")
        return
    if interrupted and not following:
        return
    answer = json.loads(review["response"])
    _require(following and answer == following[0]["result"], "review move")
    if answer["move"] == "read_source" and len(following) > 1:
        _require(
            following[1]["event"] == "choose"
            and json.loads(following[1]["result"]["observation"])["missing_detail"]
            == answer["detail"],
            "missing continuation",
        )


def verify(
    directory,
    request,
    turn,
    trace,
    *,
    expected_scheduler,
    projection,
    registered_reads=None,
):
    """Recheck from files only. Interruptions attest observed prefixes, never success."""
    from application_state.agent_conversation.types import world_turn_key
    from .world_projection import payload

    _pin(expected_scheduler)
    record = json.loads((directory / "pi-capture.json").read_bytes())
    _require(
        record["scheduler"] == expected_scheduler
        and record["projection"] is projection
        and record["request"] == _digest(request, sort=True),
        "arm or Send",
    )
    (attempt,) = trace["attempts"]
    status = turn["lifecycle_status"]
    interrupted = status == "interrupted"
    client = request["turn_id"]
    conversation = attempt["conversation_id"]
    _require(
        conversation
        and request["conversation_baseline"]["expected_active_conversation_id"]
        in (None, conversation)
        and request["owner_scope"]["world_id"] == trace["world_id"],
        "original World",
    )
    identity = dict(
        client=client,
        world=trace["world_id"],
        conversation=conversation,
        turn=turn["turn_id"],
        attempt=attempt["attempt"],
    )
    _require(
        status in ("completed", "interrupted")
        and attempt["terminal_status"] == status
        and attempt["attempt"] == 1
        and request["client_thread_id"] == client
        and request["message"] == turn["user_text"]
        and trace["turn_id"] == attempt["turn_id"] == turn["turn_id"]
        and attempt["conversation_id"] == conversation
        and attempt["world_id"] == trace["world_id"]
        and str(world_turn_key(trace["world_id"], client)) == turn["idempotency_key"],
        "turn identity",
    )
    prompts = [o for o in attempt["observations"] if o["kind"] == "prompt_reference"]
    bodies = {p["provider_attempt_id"]: payload(directory.parent, p) for p in prompts}
    _require(len(bodies) == len(prompts), "duplicate provider attempt")
    openings, writers = record["openings"], record["writers"]
    _require(
        len(openings) == 1
        or (interrupted and not openings and not prompts and not writers),
        "opening count",
    )
    opening = openings[0] if openings else {}
    for witness in (
        openings + writers + record.get("ballots", []) + record.get("reviews", [])
    ):
        _require(all(witness[k] == v for k, v in identity.items()), "wrong attempt")
    work = opening.get("work")
    result = dict(
        lifecycle_status=status,
        scheduler=expected_scheduler,
        work=work,
        opening_provider_attempt_id=opening.get("provider"),
        writer_provider_attempt_ids=[w["provider"] for w in writers],
        events=[r["event"] for r in record["events"]],
        capture_sha256=_digest(record, sort=True),
    )
    if registered_reads is not None:
        result["review_provider_attempt_ids"] = [
            r["provider"] for r in record.get("reviews", [])
        ]
    _require(registered_reads is None or type(registered_reads) is bool, "invalid arm")
    if record["events"] and registered_reads is not None:
        _require(("reads" in record["events"][0]) == registered_reads, "registered arm")
    _verify_reviews(record, attempt["observations"], interrupted, request["message"])
    if record["events"]:
        messages, ordinary, projected = _events(
            record["events"], request["message"], projection, interrupted, work
        )
    else:
        _require(interrupted and not openings, "missing worker")
        return result
    if not prompts:
        _require(
            interrupted
            and not writers
            and not opening.get("provider")
            and work is None,
            "missing decision",
        )
        return result
    first = prompts[0]
    _require(
        first["api_mode"] == "decision"
        and first["provider_attempt_id"] == opening["provider"]
        and first["payload_sha256"] == opening["digest"],
        "opening provider",
    )
    decision = bodies[opening["provider"]]
    _require(
        decision["state"]["user_utterance"] == request["message"]
        and set(decision["questions"]["requested_work"]["criteria"])
        == set(record["events"][0]["menu"]),
        "opening menu",
    )
    responses = [p for p in prompts if p["api_mode"] == "responses"]
    _require(
        [(w["provider"], w["digest"]) for w in writers]
        == [(p["provider_attempt_id"], p["payload_sha256"]) for p in responses],
        "writer attempts",
    )
    _require(not writers or ordinary is not None, "writer without selection")
    if ordinary and "reads" in record["events"][0]:
        _verify_ballots(record, prompts, bodies, interrupted)
    if ordinary:
        _require(
            (interrupted or writers)
            and (not writers or not projection or projected is not None),
            "missing writer",
        )
        for writer in writers:
            inputs = bodies[writer["provider"]]["input"]
            _require(
                len(inputs) == 3
                and all(m["role"] == "user" for m in inputs)
                and json.loads(inputs[0]["content"])["dialogue_reference"]
                == messages[:-1]
                and json.loads(inputs[-1]["content"])["user_question"]
                == request["message"],
                "writer dialogue",
            )
            if projection:
                _require(projected == inputs, "Pi/provider disagreement")
    result.update(projected=projected is not None, message_count=len(messages))
    return result
