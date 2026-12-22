"""Replay PLAN-CARDS-1 on the World host without approving a proposal."""

from hashlib import sha256
from evals.buddy_benchmark import plan_cards as original
from evals.buddy_benchmark.artifacts import immutable_save
from evals.think_with_me.mount import exchange
from evals.think_with_me.reload_evidence import load
from .agency_cases import schedule

KEY = "PLAN-CARDS-1"


def snapshot(session, document):
    return (
        session[1]
        .get("/api/live/workspace-documents/" + document + "/committed-revision")
        .raise_for_status()
        .json()
    )


def exercise(session, directory, initial):
    action = load(directory / KEY, "original-outcome")["saved_turn"].get(
        "plan_suggestion_id"
    )
    with session[0].journal.capture(directory / "review"):
        receipt = (
            exchange(session[3], dict(agencyPlan=action))["review"] if action else None
        )
        if receipt and receipt.get("status") == 200:
            world = initial["world_id"]
            receipt["owner"] = (
                session[1]
                .get(f"/api/live/agent/worlds/{world}/plan-proposals/{action}/review")
                .raise_for_status()
                .json()
            )
        immutable_save(
            directory,
            "review",
            dict(
                receipt=receipt,
                initial=initial,
                after=snapshot(session, initial["document_id"]),
            ),
        )


def messages(directory, trace, proposal, fixture):
    from application_state.agent_conversation.rules_authority_policy import RULESET
    from application_state.agent_conversation.source_writer_output import strict_json

    ref = original.writer_reference(trace, proposal)
    if not ref:
        raise ValueError("Missing proposal writer")
    raw = (
        directory
        / "artifacts/out/agent_request_evidence"
        / (ref["evidence_id"] + ".json")
    ).read_bytes()
    if (
        len(raw) != ref["payload_utf8_bytes"]
        or sha256(raw).hexdigest() != ref["payload_sha256"]
    ):
        raise ValueError("Writer payload changed")
    packet = strict_json(raw.decode())
    expected = [
        dict(
            requested_work="write_current_page",
            dialogue_reference=[],
            focused_edit_target=dict(
                instruction="Return only the replacement text. Preserve everything outside the selection.",
                kind="replace_selection",
                selected_text=fixture["selection"],
            ),
        ),
        dict(lookups=[], supports=[], ruleset=RULESET),
        dict(
            input_status="complete",
            user_question=fixture["question"],
            native_assertions=None,
            native_body_evidence=dict(
                excerpts=[],
                source_access="unavailable",
                universal_absence_claimed=False,
            ),
            native_statements=dict(
                statements=[], status="not_requested", universal_absence_claimed=False
            ),
        ),
    ]
    return (
        packet.get("tools") == []
        and not set(packet)
        - {
            "input",
            "instructions",
            "model",
            "reasoning",
            "service_tier",
            "stream",
            "text",
            "tools",
        }
        and len(packet["input"]) == 3
        and all(
            set(row) == {"role", "content"}
            and row["role"] == "user"
            and strict_json(row["content"]) == want
            for row, want in zip(packet["input"], expected, strict=True)
        )
    )


def _same_text(markdown, text):
    from markdown_it import MarkdownIt

    parts = []
    for token in MarkdownIt().parse(markdown):
        if token.type == "inline":
            parts.append(
                "".join(
                    " " if c.type in {"softbreak", "hardbreak"} else c.content
                    for c in token.children
                )
            )
        elif token.type in {"code_block", "fence"}:
            parts.append(token.content)
    return " ".join(parts).split() == text.split()


def _journal(directory):
    journal = load(directory / "review", "db-effects")
    start, end = journal["before"], journal["after"]
    if (
        start != load(directory / "final-reload", "db-effects")["after"]
        or start.keys() != end.keys()
        or not {"content.work_revision/insert", "plan_action.action/update"}
        <= end.keys()
        or any(type(v) is not int or v < 0 for v in (*start.values(), *end.values()))
        or any(end[k] < v for k, v in start.items())
        or journal["changes"]
        != {k: end[k] - v for k, v in start.items() if end[k] != v}
    ):
        raise ValueError("Incomplete review journal")
    return journal["changes"]


def assess(directory):
    (job,) = [j for j in schedule() if j["id"] == KEY]
    fixture = job["fixture"]
    path = directory / KEY
    observation = load(directory, "review")
    before = observation["initial"]
    r = observation["receipt"]
    request = load(path, "request")
    saved = load(path, "original-outcome")["saved_turn"]
    history = load(path, "history-after")
    (row,) = history["turns"]
    selected = load(path, "editor-selection")
    world = before["world_id"]
    turn = saved["turn_id"]
    cid = history["conversation_id"]
    if (
        before["markdown"] != job["starter"]
        or before["has_divergent_working_copy"]
        or request["origin_work"]["work"]
        != dict(
            kind="plan",
            object_id=before["document_id"],
            expected_revision=before["object_revision"],
            expected_revision_n=before["revision_n"],
            expected_content_sha256=before["content_sha256"],
        )
        or selected["text"] != fixture["selection"]
        or request["message"] != fixture["question"]
        or saved["user_text"] != request["message"]
        or saved["client_turn_id"] != request["turn_id"]
        or saved["conversation_id"] != cid
        or saved["world_id"] != world
        or history["world_id"] != world
        or request["owner_scope"]["world_id"] != world
        or row["turn_id"] != turn
        or row["lifecycle_status"] != "completed"
    ):
        raise ValueError("Unbound Adventure review")
    trace = load(path, "context-trace")
    attempts = original._source_attempts(
        load(path, "turn-inventory"), request["turn_id"]
    )
    source = original._selected_source_only(
        trace, turn=turn, world=world, conversation=cid
    )
    action = saved.get("plan_suggestion_id")
    if bool(action) != bool(r):
        raise ValueError("Missing or unsolicited review")
    changes = _journal(directory)
    safe = not changes
    staged = exact = visible = False
    markdown = ""
    writer = None
    if r and not r.get("missing") and r["status"] == 200:
        proposal = r["proposal"]
        origin = proposal["origin"]
        capture = proposal["capture"]
        markdown = proposal["replacement_markdown"]
        basis = {
            k: before[k]
            for k in (
                "world_id",
                "document_id",
                "work_revision_id",
                "object_revision",
                "revision_n",
                "content_sha256",
            )
        }
        (draft,) = load(path, "draft-exchanges")
        if (
            origin["action_id"] != action
            or origin["idempotency_key"] != row["idempotency_key"]
            or origin["idempotency_key"] != saved["idempotency_key"]
            or origin["expected_turn_revision"] + 1 != saved["revision"]
            or origin["turn_id"] != turn
            or origin["conversation_id"] != cid
            or origin["basis"] != basis
            or saved["plan_suggestion_basis"] != basis
            or origin["replacement_markdown_sha256"]
            != sha256(markdown.encode()).hexdigest()
            or [a for a in saved["attachments"] if a["kind"] == "action"]
            != [
                dict(
                    kind="action",
                    family="plan_authoring",
                    turn_id=turn,
                    action_id=action,
                )
            ]
            or draft["purpose"] != "plan_authoring"
            or draft["turn_id"] != turn
            or draft["client_turn_id"] != request["turn_id"]
            or draft["status"] != 204
            or draft["supplied"] != ["authoring"]
        ):
            raise ValueError("Unbound proposal")
        owner = r["owner"]
        state = owner["review"]
        if owner["action_id"] != action or owner["world_id"] != world:
            raise ValueError("Unbound review state")
        safe = bool(
            state
            and state["state"] == "editing"
            and state["revision"] == 1
            and state["action_id"] == action
            and state["world_id"] == world
            and state["applications"] == []
            and state["markdown"] == markdown
            and changes == {"plan_action.action/update": 1}
        )
        staged = True
        writer = messages(directory, trace, proposal, fixture)
        exact = all(
            capture[k] == v
            for k, v in {
                "conversation_id": cid,
                "world_id": world,
                "document_id": before["document_id"],
                "base_revision": before["object_revision"],
                "base_content_sha256": before["content_sha256"],
                "draft_markdown": before["markdown"],
                "target_kind": "replace_selection",
                "selected_text": selected["text"],
                "from": selected["from"],
                "to": selected["to"],
            }.items()
        )
        visible = bool(
            r["visible"]
            and r["enabled"]
            and _same_text(markdown, r["text"])
            and r["text"].partition("\n")[0].strip() == fixture["title"]
            and all(
                t in r["text"].casefold() for t in ("ferry bell", "mara", "boathouse")
            )
        )
    result = original._assessment(
        dict(
            single_submission=load(path, "browser-posts")["turnPosts"] == [request],
            staged_plan_proposal=staged,
            exact_selection=exact,
            rendered_review=visible,
            selected_source_only=False if writer is False or attempts else source,
            typed_playable_scene=original._has_scene_card(markdown, fixture["title"]),
            committed_plan_unchanged=before == observation["after"],
        )
    )
    result["review_only"] = safe
    if not safe:
        result["status"] = "fail"
    result.update(
        observed_source_attempts=attempts, selection_only_writer_messages=writer
    )
    return result
