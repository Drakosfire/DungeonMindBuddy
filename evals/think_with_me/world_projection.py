"""Collect the original World decision after terminal effects and reload."""

from hashlib import sha256
import json
import os
import re
from uuid import UUID

from evals.buddy_benchmark import workflow
from evals.buddy_benchmark.artifacts import immutable_save
from evals.buddy_benchmark.cohort_capture import APP_DSN, readonly
from .reload_evidence import load


def payload(directory, prompt):
    path = (
        directory
        / "artifacts/out/agent_request_evidence"
        / (str(UUID(prompt["evidence_id"])) + ".json")
    )
    raw = path.read_bytes()
    if (
        len(raw) != prompt["payload_utf8_bytes"]
        or sha256(raw).hexdigest() != prompt["payload_sha256"]
    ):
        raise ValueError("Changed provider request")
    return json.loads(raw)


def project(
    arm,
    question,
    vote,
    opening,
    execution,
    writers,
    *,
    pi_summary=None,
    single_loop=False,
):
    """Distinguish input identity, raw choice, resolved work and emitted purpose."""
    active = arm == "candidate" and pi_summary is None
    page = "Adventure" if active else None
    state = opening["state"]
    menu = opening["questions"]
    intent = execution["policy"]["action"]["intent"]
    purpose = vote.get("requested_result")
    if single_loop:
        from . import veto_projection

        veto_projection.validate(arm, question, vote, opening, single_loop=True)
        if (
            pi_summary is None
            or {"page_key", "screen_key", "page_at_send", "screen_at_send"}
            & intent.keys()
        ):
            raise ValueError("Unbound single-loop intent")
    result_menu = "requested_result" in menu if single_loop else active
    if (
        arm not in ("control", "candidate")
        or state["user_utterance"] != question
        or state["surface"] != "world"
        or state.get("page_at_send") != page
        or intent.get("page_key") != ("plan" if active else None)
        or vote["requested_work"] not in menu["requested_work"]["criteria"]
        or ("requested_result" in menu) != result_menu
        or ("requested_result" in vote) != result_menu
        or (active and purpose not in menu["requested_result"]["criteria"])
    ):
        raise ValueError("Unbound World opening")
    (selected,) = [
        e
        for e in execution["events"]
        if e["kind"] == "native_retrieval_selected_v1"
        and e["controller_attempt_id"] == vote["provider_attempt_id"]
    ]
    if pi_summary is not None:
        from .domain_capture import check_ledger
        from .pi_pair import check_choice

        check_ledger(pi_summary, execution["events"])

        check_choice(pi_summary, vote, selected, single_loop=single_loop)
        if "optional_read" in pi_summary:
            from . import optional_read
            optional_read.ledger(pi_summary["optional_read"], execution, selected)
    effective = {
        k: selected.get(k)
        for k in (
            "operation",
            "world_action",
            "preview_capability",
            "creative_response",
            "saved_origin",
            "draft_origin",
        )
    }
    revision = selected.get("revision_response")
    if ("pending_revision" in state) != (revision is not None):
        raise ValueError("Unbound pending revision")
    relation = revision["relation"] if revision else None
    expected = (
        not single_loop
        and purpose == "develop_in_chat"
        and relation in (None, "new_topic")
    )
    frames = []
    for packet in writers:
        content = packet["input"][0]["content"]
        frame = json.loads(content)
        if single_loop:
            check_loop_frame(frame)
        if frame.get("page_at_send") != page or frame.get("requested_result") != (
            "develop_in_chat" if effective["creative_response"] else None
        ):
            raise ValueError("Unbound World writer frame")
        frames.append(
            {
                k: frame.get(k)
                for k in ("page_at_send", "requested_work", "requested_result")
            }
        )
    return dict(
        arm=arm,
        opening_page=page,
        vote=vote,
        effective=effective,
        writers=frames,
        revision_relation=relation,
        purpose_mismatch=expected != bool(effective["creative_response"]),
    )


def loop_evidence(summary, status):
    """Project only verified public metadata. Pi checks wire order and authority."""
    import re

    count = summary.get("invocation_count")
    reason = summary.get("terminal_reason")
    steps = summary.get("steps")
    if (
        type(count) is not int
        or not isinstance(steps, list)
        or status not in ("completed", "interrupted")
        or summary.get("lifecycle_status") != status
    ):
        raise ValueError("Missing loop evidence")
    if status == "completed":
        if (
            count != 1
            or not steps
            or type(summary.get("revision")) is not bool
            or reason not in ("written", "question", "committed", "declined")
            or (reason == "written" and not summary.get("writer_provider_attempt_ids"))
        ):
            raise ValueError("Invalid completed loop")
    elif count not in (0, 1) or reason != "interrupted":
        raise ValueError("Invalid interrupted loop")
    previous = None
    result = []
    for step in steps:
        if not isinstance(step, dict):
            raise ValueError("Invalid loop step")
        seq = step.get("sequence")
        if (
            type(seq) is not int
            or (previous is not None and seq <= previous)
            or not isinstance(step.get("digest"), str)
            or not re.fullmatch("[a-f0-9]{64}", step["digest"])
            or any(
                not isinstance(step.get(k), str) or not step[k].strip()
                for k in ("event", "operation")
                if k == "event" or k in step
            )
        ):
            raise ValueError("Invalid loop step")
        result.append(
            {
                k: step[k]
                for k in ("event", "sequence", "digest", "operation")
                if k in step
            }
        )
        previous = seq
    return dict(invocation_count=count, terminal_reason=reason, steps=result)


def review_evidence(
    observations, summary, *, registered_reads, interrupted, max_reviews=1
):
    """Join freshly verified observer IDs to typed calls, never to writer prompts."""
    reviews = summary.get(
        "review_provider_attempt_ids", None if registered_reads else []
    )
    prompts = [e for e in observations if e["kind"] == "prompt_reference"]
    writers = [
        p["provider_attempt_id"] for p in prompts if p["api_mode"] == "responses"
    ]
    fields = ("review_basis", "review_request_sha256", "review_response_sha256")
    events = [
        e
        for e in observations
        if e["kind"] == "provider_call" and any(e.get(k) is not None for k in fields)
    ]
    if type(max_reviews) is not int or max_reviews < 0:
        raise ValueError("Invalid evidence review budget")
    if (
        not isinstance(reviews, list)
        or len(reviews) > (max_reviews if registered_reads else 0)
        or any(not isinstance(key, str) or not key.strip() for key in reviews + writers)
        or writers != summary.get("writer_provider_attempt_ids")
        or len(set(writers)) != len(writers)
        or any(p["provider_attempt_id"] in reviews for p in prompts)
        or [e["provider_attempt_id"] for e in events if e["outcome"] == "authorized"]
        != reviews
        or any(e["provider_attempt_id"] not in reviews for e in events)
    ):
        raise ValueError("Unbound Pi review or writer")
    if not events:
        return []
    if len(reviews) > 1:
        from .c3_capture import _review_groups

        groups = _review_groups(
            observations, interrupted=interrupted, max_reviews=max_reviews
        )
        if list(groups) != reviews:
            raise ValueError("Mismatched review order")
    return [
        _review_proof(
            [e for e in events if e["provider_attempt_id"] == key],
            interrupted=interrupted and key == reviews[-1],
        )
        for key in reviews
    ]


def _review_proof(events, *, interrupted):
    auth = events[0]
    outcomes = [e["outcome"] for e in events]
    if outcomes != ["authorized", "response_received"] and not (
        interrupted and outcomes in (["authorized"], ["authorized", "failed"])
    ):
        raise ValueError("Invalid review lifecycle")
    for event in events:
        if (
            event["provider"] != "openai"
            or not event.get("review_basis")
            or event["review_basis"] != auth["review_basis"]
            or event.get("review_request_sha256") != auth.get("review_request_sha256")
            or not re.fullmatch(
                "[0-9a-f]{64}", event.get("review_request_sha256") or ""
            )
            or (
                event["outcome"] == "response_received"
                and not re.fullmatch(
                    "[0-9a-f]{64}", event.get("review_response_sha256") or ""
                )
            )
            or (
                event["outcome"] != "response_received"
                and event.get("review_response_sha256") is not None
            )
        ):
            raise ValueError("Changed review proof")
    return dict(
        provider_attempt_id=auth["provider_attempt_id"],
        review_basis=auth["review_basis"],
        review_request_sha256=auth["review_request_sha256"],
        review_response_sha256=events[-1].get("review_response_sha256"),
        outcome=outcomes[-1],
    )


def check_loop_frame(frame):
    if {
        "page_at_send",
        "requested_result",
        "creative_response",
        "page_key",
        "screen_key",
        "screen_at_send",
    } & frame.keys():
        raise ValueError("Unexpected single-loop writer fields")


def partial(directory, vote, prompts, *, veto=False, single_loop=False):
    """Preserve the available request witnesses even without a terminal selection."""
    requests = []
    for prompt in prompts:
        body = payload(directory, prompt)
        row = {
            k: prompt[k] for k in ("api_mode", "provider_attempt_id", "payload_sha256")
        }
        if prompt["api_mode"] == "responses":
            frame = json.loads(body["input"][0]["content"])
            if single_loop:
                check_loop_frame(frame)
            if veto:
                row["writer_context"] = {
                    key: frame[key]
                    for key in (
                        "page_key",
                        "screen_key",
                        "screen_at_send",
                        "creative_response",
                    )
                    if key in frame
                }
            row.update(
                {
                    k: frame.get(k)
                    for k in ("page_at_send", "requested_result", "requested_work")
                }
            )
        requests.append(row)
    if vote["status"] == "observed" and not any(
        r["api_mode"] == "decision"
        and r["provider_attempt_id"] == vote["provider_attempt_id"]
        for r in requests
    ):
        raise ValueError("Unbound interrupted vote")
    return dict(interrupted=True, vote=vote, requests=requests)


def retain(directory, group, arm, record, *, veto=False, pi=False, pi_options=None):
    single_loop = pi and (pi_options or {}).get("single_loop") is True
    if veto and pi:
        raise ValueError("Ambiguous World contract")
    with readonly(os.environ[APP_DSN]) as conn:
        for case, question in group:
            path = directory / case
            req = load(path, "request")
            history = load(path, "history-after")
            turn = history["turns"][-1]
            tid = turn["turn_id"]
            wrong_page = "page_key" in req if pi else req["page_key"] != "plan"
            if wrong_page or turn["user_text"] != question:
                raise ValueError("Changed page or message")
            attempts = load(path, "context-trace")["body"]["attempts"]
            vote = workflow.first_requested_work(attempts)
            prompts = [
                e
                for e in attempts[0]["observations"]
                if e["kind"] == "prompt_reference"
            ]
            evidence = {}
            projector = project
            if veto:
                from . import veto_projection

                vote = veto_projection.attach(
                    arm, question, directory, vote, attempts, prompts
                )
                projector = veto_projection.project
            if pi:
                from . import c3_capture, pi_pair, veto_projection

                from . import domain_capture
                if (pi_options or {}).get("expected_scheduler") == domain_capture.SCHEDULER:
                    # pi_pair.replay independently checks the prefix and its Action binding.
                    prompts = prompts[1:]
                # Only a single-loop suggestion menu adds the second question.
                vote = veto_projection.attach(
                    arm if single_loop else "control",
                    question,
                    directory,
                    vote,
                    attempts,
                    prompts,
                    single_loop=single_loop,
                )
                summary = pi_pair.replay(path, arm, req, turn, pi_options=pi_options)
                if pi_options is not None:
                    if pi_options.get("single_loop") is True:
                        evidence["loop"] = loop_evidence(
                            summary, turn["lifecycle_status"]
                        )
                    evidence["evidence_reviews"] = review_evidence(
                        attempts[0]["observations"],
                        summary,
                        registered_reads=pi_options.get("registered_reads", False),
                        max_reviews=c3_capture.option_limit(pi_options),
                        interrupted=turn["lifecycle_status"] == "interrupted",
                    )
            if turn["lifecycle_status"] == "interrupted":
                immutable_save(
                    path,
                    "opening-evidence",
                    dict(
                        arm=arm,
                        turn_id=tid,
                        **evidence,
                        **partial(
                            directory, vote, prompts, veto=veto, single_loop=single_loop
                        ),
                    ),
                )
                continue
            if vote["status"] != "observed" or vote["attempt"] != 1:
                raise ValueError("Missing original opening vote")
            (first,) = [
                p
                for p in prompts
                if p["provider_attempt_id"] == vote["provider_attempt_id"]
                and p["api_mode"] == "decision"
            ]
            writers = [
                payload(directory, p) for p in prompts if p["api_mode"] == "responses"
            ]
            (row,) = conn.execute(
                """
                SELECT agent.reconstruct_plan_execution(turn_id, revision, attempt, graph_context_execution) AS execution
                FROM agent.turn WHERE world_id=%s AND conversation_id=%s AND turn_id=%s AND attempt=1
                """,
                (record["world"], history["active_conversation_id"], tid),
            ).fetchall()
            result = projector(
                arm,
                question,
                vote,
                payload(directory, first),
                row["execution"],
                writers,
                **({"pi_summary": summary, "single_loop": single_loop} if pi else {}),
            )
            if pi:
                pi_pair.check_revision(
                    path,
                    summary,
                    result["revision_relation"],
                    single_loop="loop" in evidence,
                )
            immutable_save(
                path, "opening-evidence", dict(result, turn_id=tid, **evidence)
            )
