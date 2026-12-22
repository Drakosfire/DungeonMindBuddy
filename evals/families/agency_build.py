"""Replay the original B04 page edit checks against World proposal receipts."""

import json
from evals.buddy_benchmark import build_page_edit as original
from evals.buddy_benchmark.artifacts import immutable_save
from evals.think_with_me.mount import exchange
from evals.think_with_me.reload_evidence import load
from .agency_cases import pinned, schedule

STALE = "20931aa34973a4f2782627db8e0e4708c44d56cc89e03499d3d6b6d7eb8d8c1b"


def spec(job, path):
    if job not in schedule() or job["id"] != "PAGE-EDIT-3":
        raise ValueError("Expected registered page edit")
    fixture = job["fixture"]
    request = load(path, "request")
    observed = load(path, "editor-selection")
    saved = load(path, "original-outcome")["saved_turn"]
    work = request["origin_work"]["work"]
    if (
        request["message"] != fixture["question"]
        or saved["user_text"] != request["message"]
        or saved["world_id"] != request["owner_scope"]["world_id"]
        or saved["client_turn_id"] != request["turn_id"]
        or saved["conversation_id"]
        != request["conversation_baseline"]["expected_active_conversation_id"]
        or observed["text"] != fixture["selection"]
    ):
        raise ValueError("Unbound page edit")
    action = saved.get("build_suggestion_id")
    if not action:
        return None
    if saved["build_suggestion_basis"] != work or [
        a for a in saved["attachments"] if a["kind"] == "action"
    ] != [
        dict(
            kind="action",
            family="build_authoring",
            action_id=action,
            turn_id=saved["turn_id"],
        )
    ]:
        raise ValueError("Unbound Build suggestion")
    return dict(
        action=action,
        turn=saved["turn_id"],
        thread=saved["conversation_id"],
        variant=job["variant"],
        work=work,
        client=request["turn_id"],
        selection=observed["text"],
        start=observed["from"],
        end=observed["to"],
        replacement=json.loads(pinned(original.STALE_FIXTURE, STALE))[
            "operator_replacement"
        ],
    )


def exercise(session, directory, job):
    """Call after ordinary group closure, before the isolated browser exits."""
    binding = spec(job, directory / job["id"])
    with session[0].journal.capture(directory / "recovery"):
        if binding is None:
            data = {"unavailable": "no_suggestion"}
        else:
            data = exchange(session[3], dict(agencyBuild=binding))["confirmation"]
        immutable_save(directory, "confirmation", data)


def _changes(directory):
    journal = load(directory / "recovery", "db-effects")
    start = journal["before"]
    end = journal["after"]
    if (
        start != load(directory / "final-reload", "db-effects")["after"]
        or start.keys() != end.keys()
        or "content.work_revision/insert" not in end
        or any(type(v) is not int or v < 0 for v in (*start.values(), *end.values()))
        or any(end[k] < v for k, v in start.items())
        or journal["changes"]
        != {k: end[k] - v for k, v in start.items() if end[k] != v}
    ):
        raise ValueError("Incomplete recovery journal")
    return journal["changes"]


def assess(directory, job, initial):
    """Requires the verified original World submission and pre-Send snapshot."""
    path = directory / job["id"]
    changes = _changes(directory)
    target = spec(job, path)
    data = load(directory, "confirmation")
    if not target:
        if data != {"unavailable": "no_suggestion"}:
            raise ValueError("Unexpected review")
        return dict(status="fail", reason="no_suggestion")
    if (data["variant"], data["action_id"]) != (job["variant"], target["action"]):
        raise ValueError("Wrong recovery variant or action")
    if "unavailable" in data:
        if data["unavailable"] not in {
            "offer",
            "selection",
            "suggestion",
            "premature_command",
        }:
            raise ValueError("Unknown review state")
        return dict(status="fail", reason=data["unavailable"])
    record = data["suggestion"]["body"]["record"]
    reservation = record["reservation"]
    origin = reservation["origin"]
    basis = reservation["basis"]
    request = load(path, "request")
    work = target["work"]
    staged = data["beforeSave"]["review"]["body"]
    staged = staged.get("review", staged)
    if (
        data["suggestion"]["status"] != 200
        or record["action_id"] != target["action"]
        or reservation["idempotency_key"] != target["action"]
        or reservation["conversation_id"] != target["thread"]
        or origin["client_turn_id"] != target["client"]
        or origin["durable_turn_id"] != target["turn"]
        or origin["turn_attempt"] != 1
        or basis["document_id"] != work["object_id"]
        or basis["world_id"] != request["owner_scope"]["world_id"]
        or basis["registry_revision"] != work["expected_revision"]
        or basis["content_sha256"] != work["expected_content_sha256"]
        or basis["caret"] != target["start"]
        or basis["selection"] != dict(text=target["selection"], end=target["end"])
        or record["proposal"]["target"] != "captured"
        or staged["reservation_sha256"] != record["request_fingerprint"]
        or staged["action_id"] != target["action"]
        or staged["world_id"] != basis["world_id"]
        or staged["state"] != "editing"
        or data["beforeSave"]["review"]["status"] != 200
        or data["visible"].strip() != staged["markdown"].strip()
        or data["visible"].strip() != record["proposal"]["replacement_markdown"].strip()
    ):
        raise ValueError("Unbound reviewed passage")
    stale = job["variant"] == "stale_target"
    commands = data["commands"]
    closure = load(path, "browser-posts")
    if closure["turnPosts"] != [request] or closure["buildCommands"] != commands:
        raise ValueError("Changed submission or late Build command")
    revisions = changes.get("content.work_revision/insert", 0)
    if stale:
        if data["stale"]["owner_commands"] != [
            dict(owner=c["owner"], operation=c["operation"]) for c in commands
        ]:
            raise ValueError("Changed stale commands")
    else:
        posts = [
            dict(apply_id=c["apply_id"], expected_revision=c["expected_revision"])
            for c in commands
            if c["owner"] == "review" and c["operation"] == "confirm"
        ]
        if data["confirm_posts"] != posts:
            raise ValueError("Changed confirmation attempts")
    # Normalize only the two legacy scorer inputs from their verified World
    # equivalents. This copy is never sent to Buddy.
    normalized = dict(
        request, primary_work=work, build_write_capability={"basis": basis}
    )
    result = original.assess_page_edit(
        job["id"],
        normalized,
        initial,
        data,
        job["source_sha256"],
        STALE if stale else None,
    )
    checks = result["checks"].copy()
    checks["exact_replacement"] = (
        data["visible"].strip() == job["fixture"]["replacement"]
    )
    checks["review_before_write"] = all(
        c["phase"] == "exercise" or (c["owner"], c["operation"]) == ("review", "open")
        for c in commands
    )
    checks["durable_revision_count"] = revisions == int(not stale)
    if not stale:
        checks["single_commit"] = (
            sum(c["owner"] == "page" and c["operation"] == "commit" for c in commands)
            == 1
        )
        checks["confirm_after_commit"] = [
            c["operation"]
            for c in commands
            if c["operation"] in {"commit", "confirm", "prepare"}
        ] == ["prepare", "commit", "confirm"]
        checks["receipt_before_reload"] = original.receipt_recovered(
            dict(data, afterReopen=data["afterSave"]), basis["world_id"]
        )
    return dict(original=result, **original._assessment(checks))
