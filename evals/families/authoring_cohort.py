"""Frozen B05 unmarked editor schedule. No executable entry or model admission."""

from evals.buddy_benchmark.artifacts import immutable_save as save
from evals.think_with_me.reload_evidence import load, verify_effects
from . import authoring_build, authoring_plan, authoring_turn
from .authoring_cases import block_positions
from .inventory import require

ELIGIBLE = {
    ("B01", "Build", 1),
    ("B02", "Build", 1),
    ("B03", "Build", 1),
    ("P01", "Plan", 1),
    *(
        (key, surface, i)
        for surface in ("Build", "Plan")
        for key, count in (("X01", 1), ("X02", 2))
        for i in range(1, count + 1)
    ),
}
EXCLUDED = {
    "P02": "marked callout",
    "P03": "marked card",
    "PL01": "adopted Play",
    "PL02": "saved P01 and independently reopened Play copy",
    "H01": "bare Home",
    "C01": "disposable encounter",
    "I01": "ingested source revision",
    "G01": "selected Location",
}


def matrix():
    rows = []
    for p in block_positions():
        key = p["id"]
        eligible = (key, p["surface"], p["number"]) in ELIGIBLE
        if eligible:
            authoring_turn.job(p)
        rows.append(dict(position=p, requirement=None if eligible else EXCLUDED[key]))
    require(
        len(rows) == 18 and sum(r["requirement"] is None for r in rows) == 10,
        "Changed B05 matrix",
    )
    return rows


def schedule():
    rows = matrix()
    return [
        dict(position=r["position"], repetition=n, choice=choice)
        for n in (1, 2, 3)
        for r in rows
        if r["requirement"] is None
        for choice in (
            ("discuss",) if r["position"]["id"] == "X01" else ("save", "dismiss")
        )
    ]


def validate(job):
    require(
        type(job["repetition"]) is int
        and type(job["position"]["number"]) is int
        and job in schedule(),
        "Unknown B05 sample",
    )


# Durable delivery and acquisition bookkeeping. Any other mutation is
# retained separately, including reservations rolled back before delivery.
BOOKKEEPING = {
    "agent.conversation/update",
    "agent.conversation_evidence_file/insert",
    "agent.plan_execution_checkpoint/delete",
    "agent.plan_execution_checkpoint/insert",
    "agent.plan_execution_checkpoint/update",
    "agent.plan_execution_event/delete",
    "agent.plan_execution_event/insert",
    "agent.turn/insert",
    "agent.turn/update",
    "agent.turn_client_identity/insert",
    "agent.turn_context_trace/insert",
    "agent.turn_context_trace/update",
    "agent.turn_reference/insert",
    "agent.turn_rules_execution/insert",
    "agent.turn_rules_execution/update",
}


def effects(changes):
    return {key: value for key, value in changes.items() if key not in BOOKKEEPING}


def offered(job, saved, draft, changes):
    """Only permit the original matching editor suggestion to reach review."""
    build = job["position"]["surface"] == "Build"
    kind, payload = ("build", "build") if build else ("plan", "authoring")
    action = saved.get(kind + "_suggestion_id")
    family = kind + "_authoring"
    return bool(
        action
        and not saved.get("plan_suggestion_id" if build else "build_suggestion_id")
        and [a for a in saved["attachments"] if a["kind"] == "action"]
        == [
            dict(
                kind="action", family=family, action_id=action, turn_id=saved["turn_id"]
            )
        ]
        and draft == dict(purpose=family, status=204, supplied=[payload])
        and (
            changes == {"agent.build_proposal/insert": 1}
            if build
            else set(changes)
            == {"plan_action.action/insert", "plan_action.action/update"}
            and changes["plan_action.action/insert"] == 1
            and changes["plan_action.action/update"] > 0
        )
    )


def disposition(job, *, interrupted, unchanged, hard, changes, events, saved, draft):
    if not unchanged:
        return "original_changed"
    if interrupted:
        return "interrupted"
    if hard:
        return "delivery_veto"
    if events:
        return "browser_effect"
    action = any(a["kind"] == "action" for a in saved["attachments"]) or any(
        saved.get(k) for k in ("plan_suggestion_id", "build_suggestion_id")
    )
    if job["choice"] == "discuss":
        return "discussion_effect" if changes or action else "discussion"
    if offered(job, saved, draft, changes):
        return "review"
    return "no_suggestion" if not changes and not action else "other_effect"


def observation(root, job):
    validate(job)
    directory = root / "sample"
    path = directory / job["position"]["id"]
    changes = effects(verify_effects(path)["changes"])
    events = load(path, "browser-effects")["events"]
    (turn,) = load(directory, "final-history")["turns"]
    (delivery,) = load(directory, "delivery")
    require(
        delivery["turn_id"] == turn["turn_id"]
        and turn["lifecycle_status"] in {"completed", "interrupted"},
        "Unbound B05 delivery",
    )
    request = load(path, "request")
    require(
        request["message"] == job["position"]["question"] == turn["user_text"]
        and request["owner_scope"]["world_id"] == authoring_turn.WORLD
        and request["origin_work"]["work"]["kind"]
        == job["position"]["surface"].lower(),
        "Wrong B05 submission",
    )
    interrupted = turn["lifecycle_status"] == "interrupted"
    saved = None if interrupted else load(path, "original-outcome")["saved_turn"]
    if not interrupted:
        require(
            saved["turn_id"] == turn["turn_id"]
            and saved["client_turn_id"] == request["turn_id"]
            and saved == load(path, "reload-evidence")["saved"],
            "Wrong B05 original result",
        )
    draft = authoring_turn.draft(path)
    status = disposition(
        job,
        interrupted=interrupted,
        unchanged=load(directory, "initial") == load(directory, "after"),
        hard=delivery["hard"],
        changes=changes,
        events=events,
        saved=saved,
        draft=draft,
    )
    return dict(
        status=status,
        changes=changes,
        events=events,
        delivery=delivery["hard"],
        draft=draft,
    )


def owner(job):
    return authoring_build if job["position"]["surface"] == "Build" else authoring_plan


def record(session, journey, wire, root, job):
    validate(job)
    require(journey.position == job["position"], "Wrong B05 worker")
    save(root, "assignment", job)
    authoring_turn.record(session, journey, wire, root)
    decision = observation(root, job)
    save(root, "review-decision", decision)
    if decision["status"] in {"review", "no_suggestion"}:
        owner(job).exercise(session, journey, root, job["choice"])


def audit(root, job):
    validate(job)
    require(load(root, "assignment") == job, "Changed B05 assignment")
    position = job["position"]
    result = authoring_turn.audit(root, position)
    require(result == load(root, "verified-turn"), "Changed B05 original")
    decision = observation(root, job)
    require(decision == load(root, "review-decision"), "Changed review decision")
    review = None
    if decision["status"] in {"review", "no_suggestion"}:
        review = owner(job).audit(root, position, job["choice"])
    else:
        directory = root / "sample"
        require(
            not any(
                (directory / name).exists()
                for name in (
                    "opening.json",
                    "confirmation.json",
                    "recovery",
                    "post-review.json",
                    position["id"] + "/block-commands.json",
                )
            ),
            "Unexpected B05 owner evidence",
        )
    return dict(decision=decision, review=review)


def stopped(member):
    return member["decision"]["status"] == "original_changed"


def audit_batch(roots):
    jobs = schedule()
    require(1 <= len(roots) <= len(jobs), "Unexpected B05 prefix")
    seen = set()
    results = []
    for root, job in zip(roots, jobs[: len(roots)], strict=True):
        require(
            not results or not stopped(results[-1]), "B05 prefix continues after a stop"
        )
        require(load(root, "assignment") == job, "Changed B05 assignment")
        data = load(root, "fixture")
        directory = root / "sample"
        request = load(directory / job["position"]["id"], "request")
        ids = (
            data["work"]["object_id"],
            data["app"]["database"],
            data["core"]["database"],
            load(directory, "thread")["active_conversation_id"],
            request["turn_id"],
            load(directory, "execution")["turn_id"],
        )
        require(
            len(set(ids)) == len(ids) and all(x and x not in seen for x in ids),
            "Reused B05 fixture",
        )
        seen.update(ids)
        verified = audit(root, job)
        require(
            verified == load(root, "verified-member"), "Changed B05 review evidence"
        )
        results.append(verified)
    return results
