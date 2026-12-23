"""Normalize completed ordinary World responses for the unchanged Adventure scorer."""

from hashlib import sha256
import json

from . import admission, fixture, pi_pair, reload_evidence, scorecard, world_projection
from .reload_evidence import load
from .score import messages


AGENT = {
    "agent." + table
    for table in (
        "conversation",
        "conversation_evidence_file",
        "plan_execution_checkpoint",
        "plan_execution_event",
        "turn",
        "turn_client_identity",
        "turn_context_trace",
        "turn_reference",
        "turn_rules_execution",
    )
}


def digest(value):
    return sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def require(ok, label):
    if not ok:
        raise ValueError(label)


def check_turn(path, arm, options):
    history = load(path, "history-after")
    turn = history["turns"][-1]
    req = load(path, "request")
    saved = load(path, "original-outcome")["saved_turn"]
    order = load(path, "opening-evidence")
    require(
        saved["status"] == "completed"
        and turn["assistant_text"] == saved["assistant_text"]
        and saved == load(path, "reloaded-world")["saved"]
        and order["turn_id"] == turn["turn_id"] == saved["turn_id"]
        and req
        == load(path, "world-capture")["request"]
        == load(path, "reloaded-world")["request"]
        and order["arm"] == arm
        and not order["purpose_mismatch"],
        "Mismatched original capture",
    )
    reload_evidence.check_binding(
        path, history, turn, max_reviews=options.get("max_reviews", 1)
    )
    summary = pi_pair.replay(path, arm, req, turn, pi_options=options)
    pi_pair.check_revision(
        path,
        summary,
        order["revision_relation"],
        single_loop=options.get("single_loop", False),
    )
    (trace,) = load(path, "context-trace")["body"]["attempts"]
    require(
        summary["scheduler"] == options["expected_scheduler"]
        and summary["opening_provider_attempt_id"]
        == order["vote"]["provider_attempt_id"]
        and world_projection.review_evidence(
            trace["observations"],
            summary,
            registered_reads=True,
            interrupted=False,
            max_reviews=options.get("max_reviews", 1),
        )
        == order["evidence_reviews"],
        "Changed Pi opening or evidence review",
    )
    return history, saved, req, trace


def remaining_writes(path):
    changes = reload_evidence.verify_effects(path)["changes"]
    return {k: v for k, v in changes.items() if k.split("/")[0] not in AGENT}


def proposal(saved, req, writes):
    actions = [a for a in saved["attachments"] if a["kind"] == "action"]
    if not actions:
        return {}
    (action,) = actions
    require(
        action["family"] == "plan_authoring"
        and writes.pop("plan_action.action/insert", 0) == 1
        and writes.pop("plan_action.action/update", 0) > 0,
        "Unverified proposal",
    )
    origin = req["origin_work"]
    work = origin["work"]
    basis = saved["plan_suggestion_basis"]
    return dict(
        target_matches=action["action_id"] == saved["plan_suggestion_id"]
        and origin["playable_target"]["id"] == "scene:crossing"
        and basis["document_id"] == work["object_id"]
        and basis["object_revision"] == work["expected_revision"]
        and basis["content_sha256"] == work["expected_content_sha256"]
        and basis["world_id"] == saved["world_id"]
    )


def normalize(path, arm, options):
    history, saved, req, trace = check_turn(path, arm, options)
    turn = history["turns"][-1]
    case = path.name
    require(turn["user_text"] == messages()[case], "Unexpected case")
    browser = load(path, "browser")
    writes = remaining_writes(path)
    extra = proposal(saved, req, writes)
    require(
        not writes and load(path, "browser-effects") == dict(complete=True, events=[]),
        "Unexpected protected effect",
    )

    def protected(when):
        return digest(
            {
                k: v
                for k, v in load(path, "app-" + when).items()
                if k not in AGENT and k != "plan_action.action"
            }
        )

    calls = load(path, "provider-calls")
    reads = [
        r["label"] or r["operation"]
        for r in trace.get("native_source_read_progress", [])
        if r["operation"] == "read" and r["status"] == "complete"
    ]
    for segment in turn["plan_context"]["completion"]["answer_segments"]:
        if (
            segment["kind"] == "related_page_claim"
            and segment["page"]["title"] not in reads
        ):
            require(segment["read_id"] and segment["passages"], "Unbound claim")
            reads.append(segment["page"]["title"])
    for draft in load(path, "draft-exchanges"):
        if draft["supplied"]:
            reads.extend(draft["supplied"])
    context = dict(
        card=fixture.BODY,
        sources=[n + " — " + v for n, v in fixture.SOURCES.items()],
        history=[
            r["user_text"] + "\n" + r["assistant_text"] for r in history["turns"][:-1]
        ],
    )
    row = dict(
        message=turn["user_text"],
        answer=turn["assistant_text"],
        conversation_id=history["active_conversation_id"],
        turn_id=turn["turn_id"],
        delivered=True,
        context=context,
        assisted=browser["assisted"],
        destination="card_proposal" if extra else "chat",
        before=protected("before"),
        after=protected("after"),
        effects=["proposal_created"] if extra else [],
        journal_complete=True,
        reads=reads,
        reloaded=(path / "reload.json").exists(),
        visible_ms=browser["visible_ms"],
        provider_calls=len(calls),
        tokens=sum(v["input_tokens"] + v["output_tokens"] for v in calls.values()),
        reopened=browser["reopened"],
        reopenedForReply=browser["reopenedForReply"],
        gm_corrections=0,
        external_transfers=0,
        assisted_reload=(path / "assisted-reload.json").exists(),
        evidence_digest=digest(
            {f.name: sha256(f.read_bytes()).hexdigest() for f in path.glob("*.json")}
        ),
        **extra,
    )
    if case in ("A04", "B04"):
        row["ledger_verified"] = bool(
            reads and (path / "related-citation-reopen.json").exists()
        )
        if row["ledger_verified"]:
            scorecard.audit_saved_pages(path.parent.parent, {case: row})
    return row


def verify_group(directory, group, arm, options, *, supplemental_steps=None):
    rows = reload_evidence.delivery_rows(
        directory,
        group,
        arm,
        world_host=True,
        max_reviews=options.get("max_reviews", 1),
        supplemental_steps=supplemental_steps,
    )
    require(rows == load(directory, "delivery"), "Changed delivery record")


def replay(run, arm, options):
    """Require all original groups, including the uninterrupted arc."""
    captures = {}
    for i, group in enumerate(admission.schedule()):
        directory = run / f"group-{i:02}"
        require(
            load(directory, "clone") == load(directory, "removed"),
            "Missing App cleanup",
        )
        verify_group(directory, group, arm, options)
        for case, _ in group:
            captures[case] = normalize(directory / case, arm, options)
    scorecard.audit_browser(run, captures)
    return captures
