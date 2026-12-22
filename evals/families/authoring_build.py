"""B05 Build owner review and independent replay after the original reload."""

from hashlib import sha256

from evals.buddy_benchmark.artifacts import immutable_save as save
from evals.think_with_me.mount import exchange
from evals.think_with_me.reload_evidence import load
from . import agency_worker as lab
from . import agency_build
from .authoring_turn import WORLD, job
from .inventory import require


def target_for(directory, position, choice):
    job(position)
    require(
        position["surface"] == "Build" and position["id"] != "X01",
        "Not a Build write case",
    )
    path = directory / position["id"]
    require(
        load(directory, "initial") == load(directory, "after")
        and load(path, "request")["message"] == position["question"]
        and load(path, "original-outcome")["saved_turn"]["status"] == "completed",
        "Wrong Build review input",
    )
    return spec(path, choice)


def spec(path, choice):
    require(choice in ("save", "dismiss"), "Unknown Build review choice")
    request = load(path, "request")
    work = request["origin_work"]["work"]
    require(
        work["kind"] == "build" and request["owner_scope"]["world_id"] == WORLD,
        "Wrong Build origin",
    )
    saved = load(path, "original-outcome")["saved_turn"]
    action = saved.get("build_suggestion_id")
    if not action:
        return None
    require(
        saved["client_turn_id"] == request["turn_id"]
        and saved["world_id"] == WORLD
        and saved["conversation_id"]
        == request["conversation_baseline"]["expected_active_conversation_id"]
        and saved["build_suggestion_basis"] == work
        and [a for a in saved["attachments"] if a["kind"] == "action"]
        == [
            dict(
                kind="action",
                family="build_authoring",
                action_id=action,
                turn_id=saved["turn_id"],
            )
        ],
        "Unbound Build offer",
    )
    return dict(
        work=work,
        turn=saved["turn_id"],
        client=request["turn_id"],
        thread=saved["conversation_id"],
        action=action,
        choice=choice,
    )


def exercise(session, journey, root, choice):
    directory = root / "sample"
    path = directory / journey.position["id"]
    require(
        load(directory, "initial") == load(directory, "after"), "Changed before review"
    )
    with session[0].journal.capture(directory / "recovery"):
        target = target_for(directory, journey.position, choice)
        data = (
            exchange(session[3], dict(blockBuild=target))["review"]
            if target
            else {"unavailable": "no_suggestion"}
        )
        save(directory, "opening", data)
        if "unavailable" not in data:
            if before(directory, target, data, path):
                data = exchange(session[3], dict(finishBlockBuild=True))["review"]
        save(directory, "confirmation", data)
        save(directory, "post-review", lab.snapshot(session, journey))


def before(directory, target, data, path):
    require(data["spec"] == target, "Wrong Build target")
    record = data["suggestion"]["body"]["record"]
    source = record["reservation"]
    origin = source["origin"]
    basis = source["basis"]
    work = target["work"]
    selected = load(path, "editor-selection")
    staged = owner(data["before"], target)
    require(
        data["suggestion"]["status"] == 200
        and data["before"]["page"]["body"] == load(directory, "initial")["body"]
        and record["action_id"] == source["idempotency_key"] == target["action"]
        and source["conversation_id"] == target["thread"]
        and origin["durable_turn_id"] == target["turn"]
        and origin["client_turn_id"] == target["client"]
        and origin["turn_attempt"] == 1
        and basis["world_id"] == WORLD
        and basis["document_id"] == work["object_id"]
        and basis["registry_revision"] == work["expected_revision"]
        and basis["content_sha256"] == work["expected_content_sha256"]
        and basis["draft_sha256"] == work["expected_content_sha256"]
        and staged["state"] == "editing"
        and staged["reservation_sha256"] == record["request_fingerprint"]
        and staged["markdown"].strip()
        == record["proposal"]["replacement_markdown"].strip()
        and [(c["phase"], c["body"]["operation"]) for c in data["commands"]]
        == [("opening", "open")],
        "Unbound suggestion or premature write",
    )
    selection = (
        dict(text=selected["text"], end=selected["to"]) if selected["text"] else None
    )
    return (
        record["proposal"]["target"] == "captured"
        and basis["caret"] == selected["from"]
        and basis.get("selection") == selection
        and data["original"] == selected["doc"]
        and staged["placement_caret"] == selected["from"]
    )


def owner(pair, target):
    review = pair["review"]
    state = review["body"].get("review", review["body"])
    require(
        review["status"] == pair["page"]["status"] == 200
        and state["world_id"] == WORLD
        and state["action_id"] == target["action"]
        and pair["page"]["body"]["record"]["document_id"] == target["work"]["object_id"]
        and pair["page"]["body"]["record"]["world_id"] == WORLD,
        "Unbound review state",
    )
    return state


def _without_null_id(value):
    if isinstance(value, list):
        return [_without_null_id(item) for item in value]
    if isinstance(value, dict):
        return {
            k: _without_null_id(v)
            for k, v in value.items()
            if (k != "pageBlockId" or v is not None)
            and not (k == "attrs" and v == {"pageBlockId": None})
        }
    return value


def checks(data, changes, selected, final):
    target = data["spec"]
    choice = target["choice"]
    work = target["work"]
    after = owner(data["after"], target)
    state = owner(data["final"], target)
    require(
        data["final"]["page"]["body"] == final, "Contradictory final Build snapshot"
    )
    cmds = [c["body"] for c in data["commands"]]
    operations = [c["operation"] for c in cmds]
    steady = after == state and data["after"] == data["final"]
    result = dict(
        stable=steady,
        closed=data["panelClosed"] is True,
        reopened=data["applied"] == data["reopened"] and data["reopened"] is not None,
        phase=[c["phase"] for c in data["commands"]]
        == ["opening"] + ["choice"] * (len(cmds) - 1),
        command_revisions=[
            c["expected_revision"] for c in cmds if c["operation"] != "commit"
        ]
        == list(range(state["revision"])),
        reservation=state["reservation_sha256"]
        == data["suggestion"]["body"]["record"]["request_fingerprint"],
    )
    result["review_revision"] = state["revision"] == sum(
        op != "commit" for op in operations
    )
    if choice == "dismiss":
        return dict(
            result,
            commands=operations == ["open", "discard"],
            terminal=state["state"] == "discarded" and state["apply"] is None,
            unchanged=data["original"] == data["applied"]
            and data["before"]["page"]["body"] == final,
            effects=changes
            == {
                "agent.build_proposal_review/insert": 1,
                "agent.build_proposal_review/update": 1,
            },
        )
    require(choice == "save", "Unknown review choice")
    commands = operations in (
        ["open", "prepare", "commit", "confirm"],
        ["open", "save", "prepare", "commit", "confirm"],
    )
    applied = state.get("apply") or {}
    digest = final["committed_content_sha256"]
    expected = data["original"]["content"].copy()
    rewrite = selected["type"] == "node"
    index = 2 if rewrite else len(expected) - 4
    expected[index : index + int(rewrite)] = data["preview"]["content"]
    allowed = {
        "agent.build_proposal/update": 1,
        "agent.build_proposal_review/insert": 1,
        "agent.build_proposal_review/update": len(operations) - 2,
        "content.work_object/update": 1,
        "content.work_revision/insert": 1,
        "content.working_copy/insert": 1,
        "content.working_copy/update": 1,
        "ingest.document_revision_work/insert": 1,
        "ingest.document_revision_work/update": 1,
        "ingest.document_support_work/insert": 1,
        "ingest.document_support_work/update": 1,
    }
    return dict(
        result,
        effects=changes == allowed,
        commands=commands,
        terminal=state["state"] == "applied",
        revision=final["record"]["revision"] == work["expected_revision"] + 1
        and digest != work["expected_content_sha256"],
        writes=changes.get("content.work_revision/insert") == 1
        and changes.get("content.work_object/update") == 1,
        preview_matched=_without_null_id(expected)
        == _without_null_id(data["applied"]["content"]),
        identity=commands
        and applied.get("placement_caret")
        == selected["from"]
        == state["placement_caret"]
        and applied.get("reviewed_sha256")
        == state["markdown_sha256"]
        == sha256(state["markdown"].encode()).hexdigest()
        and applied.get("before_editor_sha256")
        == data["suggestion"]["body"]["record"]["reservation"]["basis"]["editor_sha256"]
        and applied.get("before_draft_sha256") == work["expected_content_sha256"]
        and applied.get("after_draft_sha256")
        == cmds[-3]["after_draft_sha256"]
        == digest
        and applied.get("after_editor_sha256") == cmds[-3]["after_editor_sha256"]
        and applied.get("apply_id") == cmds[-3]["apply_id"] == cmds[-1]["apply_id"],
    )


def audit(root, position, choice):
    """Replay only after authoring_turn.audit. No model, server or browser."""
    directory = root / "sample"
    path = directory / position["id"]
    changes = agency_build._changes(directory)
    target = target_for(directory, position, choice)
    opening = load(directory, "opening")
    data = load(directory, "confirmation")
    work = load(path, "request")["origin_work"]["work"]
    final = lab._document(load(directory, "post-review"), WORLD, work)
    if target is None:
        require(
            not (path / "block-commands.json").exists(), "Commands without suggestion"
        )
        require(
            opening == data == {"unavailable": "no_suggestion"},
            "Unexpected Build review",
        )
        return dict(
            reason="no_suggestion",
            changes=changes,
            unchanged=final == load(directory, "initial")["body"],
        )
    require(
        load(path, "block-commands") == data["commands"],
        "Late or changed Build command",
    )
    require(opening["spec"] == target, "Wrong review specification")
    if "unavailable" in opening:
        require(
            opening == data
            and opening["unavailable"] in ("offer", "placement", "suggestion"),
            "Unexpected Build review failure",
        )
        return dict(
            reason=opening["unavailable"],
            changes=changes,
            unchanged=final == load(directory, "initial")["body"],
        )
    if not before(directory, target, opening, path):
        require(opening == data, "Acted on wrong Build selection")
        return dict(
            reason="selection",
            changes=changes,
            unchanged=final == load(directory, "initial")["body"],
        )
    require(
        all(data[k] == v for k, v in opening.items() if k != "commands")
        and data["commands"][:1] == opening["commands"],
        "Changed Build opening",
    )
    return dict(
        changes=changes,
        checks=checks(data, changes, load(path, "editor-selection"), final),
    )
