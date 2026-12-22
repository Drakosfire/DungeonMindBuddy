"""B05 unmarked Adventure suggestion. One original review per disposable copy."""

from hashlib import sha256
import json
from evals.buddy_benchmark.artifacts import immutable_save as save
from evals.think_with_me.mount import exchange
from evals.think_with_me.reload_evidence import load
from . import agency_worker as lab, agency_build
from .authoring_turn import WORLD, job
from .inventory import require


def target_for(directory, position, choice):
    job(position)
    require(
        position["surface"] == "Plan"
        and position["id"] != "X01"
        and choice in ("save", "dismiss"),
        "Wrong Adventure review case",
    )
    path = directory / position["id"]
    initial = load(directory, "initial")
    request = load(path, "request")
    work = request["origin_work"]["work"]
    saved = load(path, "original-outcome")["saved_turn"]
    require(
        initial == load(directory, "after")
        and request["message"] == position["question"]
        and saved["status"] == "completed"
        and saved["world_id"] == WORLD
        and saved["client_turn_id"] == request["turn_id"]
        and saved["conversation_id"]
        == request["conversation_baseline"]["expected_active_conversation_id"]
        and work["kind"] == "plan"
        and work["object_id"] == initial["document_id"],
        "Changed Adventure review input",
    )
    action = saved.get("plan_suggestion_id")
    if not action:
        return None
    basis = {
        k: initial[k]
        for k in (
            "world_id",
            "document_id",
            "work_revision_id",
            "object_revision",
            "revision_n",
            "content_sha256",
        )
    }
    require(
        saved["plan_suggestion_basis"] == basis
        and [a for a in saved["attachments"] if a["kind"] == "action"]
        == [
            dict(
                kind="action",
                family="plan_authoring",
                action_id=action,
                turn_id=saved["turn_id"],
            )
        ],
        "Wrong saved Adventure suggestion",
    )
    return dict(
        work=work,
        turn=saved["turn_id"],
        thread=saved["conversation_id"],
        action=action,
        choice=choice,
    )


def exercise(session, journey, root, choice):
    directory = root / "sample"
    path = directory / journey.position["id"]
    with session[0].journal.capture(directory / "recovery"):
        target = target_for(directory, journey.position, choice)
        data = (
            exchange(session[3], dict(blockPlan=target))["review"]
            if target
            else {"unavailable": "no_suggestion"}
        )
        save(directory, "opening", data)
        if "unavailable" not in data and before(directory, target, data, path):
            data = exchange(session[3], dict(finishBlockPlan=True))["review"]
        save(directory, "confirmation", data)
        save(directory, "post-review", lab.snapshot(session, journey))


def digest(value):
    if not isinstance(value, str):
        value = json.dumps(
            value, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        )
    return sha256(value.encode()).hexdigest()


def owner(pair, target, origin_hash):
    envelope = pair["review"]["body"]
    state = envelope["review"]
    page = pair["page"]["body"]
    require(
        pair["review"]["status"] == pair["page"]["status"] == 200
        and envelope["world_id"] == state["world_id"] == page["world_id"] == WORLD
        and envelope["action_id"] == state["action_id"] == target["action"]
        and envelope["origin_sha256"] == state["origin_sha256"] == origin_hash
        and state["markdown_sha256"] == digest(state["markdown"])
        and page["document_id"] == target["work"]["object_id"],
        "Unbound Adventure owner",
    )
    return state


def before(directory, target, data, path):
    selected = load(path, "editor-selection")
    initial = load(directory, "initial")
    saved = load(path, "original-outcome")["saved_turn"]
    pointer = load(path, "request")["conversation_baseline"][
        "expected_pointer_revision"
    ]
    proposal = data["suggestion"]["body"]
    origin = proposal["origin"]
    capture = proposal["capture"]
    state = owner(data["before"], target, digest(origin))
    require(
        data["spec"] == target
        and data["suggestion"]["status"] == 200
        and data["suggestion"]["query"]
        == dict(
            conversation_id=target["thread"],
            turn_id=target["turn"],
            revision=str(saved["revision"]),
            pointer_revision=str(pointer),
        )
        and origin["action_id"] == target["action"]
        and origin["turn_id"] == target["turn"]
        and origin["product_attempt"] == 1
        and origin["conversation_id"] == target["thread"]
        and origin["expected_turn_revision"] + 1 == saved["revision"]
        and origin["expected_pointer_revision"] == pointer
        and origin["basis"] == saved["plan_suggestion_basis"]
        and origin["idempotency_key"]
        == saved["idempotency_key"]
        == capture["idempotency_key"]
        and origin["replacement_markdown_sha256"]
        == digest(proposal["replacement_markdown"])
        and origin["capture_sha256"] == digest(capture)
        and data["before"]["page"]["body"] == initial
        and state["state"] == "editing"
        and state["applications"] == []
        and state["revision"] == 1
        and state["markdown"] == proposal["replacement_markdown"]
        and state["capture"] == capture
        and len(data["commands"]) == 1
        and data["commands"][0]["phase"] == "opening",
        "Unbound Adventure suggestion",
    )
    cmd = data["commands"][0]["body"]
    require(
        cmd["operation"] == "open"
        and cmd["expected_revision"] == 0
        and cmd["command_id"] == state["last_command_id"]
        and digest(cmd) == state["last_command_sha256"]
        and cmd["origin_sha256"] == digest(origin),
        "Wrong opening command",
    )
    return (
        capture["world_id"] == WORLD
        and capture["document_id"] == initial["document_id"]
        and capture["conversation_id"] == target["thread"]
        and capture["expected_pointer_revision"] == pointer
        and capture["base_revision"] == initial["object_revision"]
        and capture["base_content_sha256"] == initial["content_sha256"]
        and capture["draft_markdown"] == initial["markdown"]
        and capture["draft_sha256"] == digest(initial["markdown"])
        and capture["target_kind"] == "insert_at_caret"
        and capture["selected_text"] == ""
        and capture["from"] == capture["to"] == selected["from"] == selected["to"]
        and capture["editor_sha256"] == digest(capture["editor_json"])
        and json.loads(capture["editor_json"]) == data["original"] == selected["doc"]
        and capture["selection_sha256"] == digest(capture["selection_json"])
        and json.loads(capture["selection_json"])
        == dict(type="text", anchor=selected["from"], head=selected["to"])
    )


def checks(data, changes, initial, final):
    target = data["spec"]
    proposal = data["suggestion"]["body"]
    origin_hash = digest(proposal["origin"])
    state = owner(data["final"], target, origin_hash)
    owner(data["after"], target, origin_hash)
    require(data["final"]["page"]["body"] == final, "Contradictory Adventure snapshot")
    cmds = [r["body"] for r in data["commands"]]
    ops = [c["operation"] for c in cmds]
    result = dict(
        closed=data["panelClosed"] is True,
        stable=data["after"] == data["final"],
        reopened=data["reopened"] is not None and data["applied"] == data["reopened"],
        phases=[r["phase"] for r in data["commands"]]
        == ["opening"] + ["choice"] * (len(cmds) - 1),
        identities=len({c["command_id"] for c in cmds})
        == len(cmds)
        == state["revision"]
        and all(
            c["origin_sha256"] == origin_hash and c["expected_revision"] == i
            for i, c in enumerate(cmds)
        )
        and cmds[-1]["command_id"] == state["last_command_id"]
        and digest(cmds[-1]) == state["last_command_sha256"],
        placement=state["capture"] == proposal["capture"],
    )
    effects = {"plan_action.action/update": len(cmds)}
    if target["choice"] == "dismiss":
        return dict(
            result,
            commands=ops == ["open", "discard"],
            terminal=state["state"] == "discarded"
            and state["applications"] == []
            and state["markdown"] == proposal["replacement_markdown"],
            unchanged=initial == final and data["original"] == data["applied"],
            effects=changes == effects,
        )
    require(target["choice"] == "save", "Unexpected Adventure choice")
    commands = ops in (
        ["open", "move", "prepare", "confirm"],
        ["open", "move", "save", "prepare", "confirm"],
    )
    expected = data["original"]["content"].copy()
    expected[-4:-4] = data["preview"]["content"]
    effects.update(
        {
            "content.work_revision/insert": 1,
            "content.work_object/update": 1,
            "content.working_copy/insert": 1,
            "content.working_copy/update": 1,
        }
    )
    return dict(
        result,
        commands=commands,
        terminal=state["state"] == "applied",
        effects=changes == effects,
        preview_matched=data["applied"]["content"] == expected,
        revision=final["object_revision"] == initial["object_revision"] + 1
        and final["revision_n"] == initial["revision_n"] + 1
        and final["work_revision_id"] != initial["work_revision_id"]
        and final["content_sha256"] != initial["content_sha256"]
        and not final["has_divergent_working_copy"],
        saved=commands
        and len(state["applications"]) == 1
        and application(state, cmds, proposal, initial, final, data["applied"]),
    )


def application(state, cmds, proposal, initial, final, editor):
    app = state["applications"][0]
    prepared = cmds[-2]
    return (
        app["outcome"] == "saved"
        and app["application_id"]
        == prepared["application_id"]
        == cmds[-1]["application_id"]
        and app["base_work_revision_id"] == initial["work_revision_id"]
        and app["base_revision_n"] == initial["revision_n"]
        and app["saved_work_revision_id"] == final["work_revision_id"]
        and app["saved_revision_n"] == final["revision_n"]
        and app["capture"] == cmds[1]["capture"] == proposal["capture"]
        and app["markdown"]
        == state["markdown"]
        == (cmds[2]["markdown"] if len(cmds) == 5 else proposal["replacement_markdown"])
        and app["markdown_sha256"] == state["markdown_sha256"]
        and app["after_markdown"] == prepared["after_markdown"] == final["markdown"]
        and app["after_title"]
        == prepared["after_title"]
        == final["title"]
        == initial["title"]
        and app["after_draft_sha256"]
        == prepared["after_draft_sha256"]
        == final["content_sha256"]
        and app["after_editor_json"] == prepared["after_editor_json"]
        and app["after_editor_sha256"]
        == prepared["after_editor_sha256"]
        == digest(app["after_editor_json"])
        and json.loads(app["after_editor_json"]) == editor
    )


def audit(root, position, choice):
    directory = root / "sample"
    path = directory / position["id"]
    changes = agency_build._changes(directory)
    target = target_for(directory, position, choice)
    opening = load(directory, "opening")
    data = load(directory, "confirmation")
    initial = load(directory, "initial")
    final = lab._document(
        load(directory, "post-review"),
        WORLD,
        load(path, "request")["origin_work"]["work"],
    )

    def missed(reason):
        require(opening == data, "Unexpected Adventure command")
        return dict(reason=reason, changes=changes, unchanged=initial == final)

    if target is None:
        require(
            not (path / "block-commands.json").exists(), "Commands without suggestion"
        )
        require(data == {"unavailable": "no_suggestion"}, "Unexpected Adventure review")
        return missed("no_suggestion")
    require(
        load(path, "block-commands") == data["commands"] and opening["spec"] == target,
        "Late or changed Adventure command",
    )
    if "unavailable" in opening:
        require(
            opening["unavailable"] in {"offer", "suggestion", "placement"},
            "Unknown review failure",
        )
        return missed(opening["unavailable"])
    if not before(directory, target, opening, path):
        return missed("selection")
    require(
        all(data[k] == v for k, v in opening.items() if k != "commands")
        and data["commands"][:1] == opening["commands"],
        "Changed Adventure opening",
    )
    return dict(changes=changes, checks=checks(data, changes, initial, final))
