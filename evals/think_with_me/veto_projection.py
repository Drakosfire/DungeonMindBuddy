"""Capture the two votes separately from the persisted event and writer context."""

import json
from .world_projection import payload

SCREEN = dict(
    name="Adventure",
    purpose="Prepare scenes and run the adventure at the table.",
    scope="Screen at Send only. No selection, contents or live state are established.",
)
RESULTS = {"develop_in_chat", "answer_in_chat", "use_action"}
ACTIONS = {
    "prepare_combat",
    "preview_prepare_combat",
    "propose_adventure_edit",
    "propose_adventure_edit_with_source",
    "editable_chat_drafts",
    "preview_sky_accent",
    "preview_theme_accent",
}


def require(test):
    if not test:
        raise ValueError("Unbound integrated World evidence")


def validate_request(arm, question, opening, *, single_loop=False):
    state = opening["state"]
    menu = opening["questions"]
    active = arm == "candidate" and not single_loop
    result = active
    if single_loop:
        from application_state.agent_conversation.surface_action_catalog import (
            ADVENTURE_SUGGESTIONS,
            BUILD_SUGGESTIONS,
            WORLD_SUGGESTIONS,
        )

        offered = WORLD_SUGGESTIONS.intersection(menu["requested_work"]["criteria"])
        require(
            not offered
            or offered in (set(ADVENTURE_SUGGESTIONS), set(BUILD_SUGGESTIONS))
        )
        result = bool(offered)
    require(
        arm in {"candidate", "control"}
        and opening["model"] == "jev-1.14.0"
        and state["surface"] == "world"
        and state["user_utterance"] == question
        and not {"page_at_send", "page_key", "screen_key", "screen_at_send"}
        & state.keys()
        and ("describe_screen" in menu["requested_work"]["criteria"]) == active
        and ("requested_result" in menu) == result
        and bool(menu["requested_work"]["criteria"])
    )
    if result:
        require(set(menu["requested_result"]["criteria"]) == RESULTS)
    return result


def validate(arm, question, vote, opening, *, single_loop=False):
    active = validate_request(arm, question, opening, single_loop=single_loop)
    require(("requested_result" in vote) == active)
    menu = opening["questions"]
    raw = vote["answers"]
    require(set(menu) == set(raw))
    for name in (
        ("requested_work", "requested_result") if active else ("requested_work",)
    ):
        item = raw[name]
        probs = item["probabilities"]
        require(
            item["kind"] == "choice"
            and item["selected"] == vote[name]
            and vote[name] in probs
            and set(probs) == set(menu[name]["criteria"])
            and all(type(x) in (int, float) and 0 <= x <= 1 for x in probs.values())
            and abs(sum(probs.values()) - 1) < 0.001
            and probs[vote[name]] == max(probs.values())
        )


def attach(arm, question, directory, vote, attempts, prompts, *, single_loop=False):
    (attempt,) = attempts
    require(attempt["attempt"] == 1)
    if prompts:
        require(prompts[0]["api_mode"] == "decision")
        validate_request(
            arm, question, payload(directory, prompts[0]), single_loop=single_loop
        )
    if vote["status"] != "observed":
        require(vote["status"] == "unknown")
        return vote
    key = vote["provider_attempt_id"]
    require(
        vote["attempt"] == attempt["attempt"] == 1
        and prompts[0]["provider_attempt_id"] == key
        and prompts[0]["api_mode"] == "decision"
    )
    (event,) = [
        e
        for e in attempt["observations"]
        if e["kind"] == "context_snapshot" and e["sequence"] == vote["trace_sequence"]
    ]
    (material,) = [
        m
        for m in event["materials"]
        if (
            m.get("item_id") == f"unvalidated-native-retrieval-result:{key}"
            and event.get("stage") == "after"
            and m.get("role") == "assistant"
            and m.get("state") == "model_context"
            or (m.get("item_id") or "").startswith(
                f"unvalidated-controller-decision:{key}:"
            )
            and event.get("snapshot_kind") == "provider_response"
        )
    ]
    full = dict(vote, answers=json.loads(material["text"])["answers"])
    validate(
        arm, question, full, payload(directory, prompts[0]), single_loop=single_loop
    )
    return full


def project(arm, question, vote, opening, execution, writers):
    validate(arm, question, vote, opening)
    require(execution["policy"]["action"]["intent"]["page_key"] == "plan")
    (selected,) = [
        e
        for e in execution["events"]
        if e["kind"] == "native_retrieval_selected_v1"
        and e["controller_attempt_id"] == vote["provider_attempt_id"]
    ]
    require(
        "creative_response" not in selected
        and selected["operation"] in ("discover_more", "finish_retrieval")
    )
    effective = {
        k: selected.get(k)
        for k in (
            "operation",
            "world_action",
            "preview_capability",
            "screen_key",
            "saved_origin",
            "draft_origin",
            "revision_destination",
            "graph_guidance",
        )
    }
    revision = selected.get("revision_response")
    require(("pending_revision" in opening["state"]) == (revision is not None))
    relation = revision["relation"] if revision else None
    fields = []
    for packet in writers:
        frame = json.loads(packet["input"][0]["content"])
        require(
            not {
                "page_at_send",
                "requested_result",
                "creative_response",
                "page_key",
                "screen_key",
            }
            & frame.keys()
        )
        if effective["screen_key"] is None:
            require("screen_at_send" not in frame)
        else:
            require(
                effective["screen_key"] == "plan" and frame["screen_at_send"] == SCREEN
            )
        fields.append(
            dict(
                requested_work=frame["requested_work"],
                screen_at_send=frame.get("screen_at_send"),
            )
        )
    work = vote["requested_work"]

    def majority(name):
        return vote["answers"][name]["probabilities"][vote[name]] > 0.5

    veto = (
        arm == "candidate"
        and work in ACTIONS
        and not (
            majority("requested_work")
            and vote["requested_result"] == "use_action"
            and majority("requested_result")
        )
    )
    expected_screen = (
        "plan"
        if work == "describe_screen" and relation in (None, "new_topic")
        else None
    )
    violation = effective["screen_key"] != expected_screen or (
        veto
        and (
            effective["operation"] != "finish_retrieval"
            or any(
                effective[k]
                for k in (
                    "world_action",
                    "preview_capability",
                    "draft_origin",
                    "saved_origin",
                )
            )
        )
    )
    if veto and relation in (None, "new_topic"):
        violation = violation or any(x["requested_work"] != "discuss" for x in fields)
    return dict(
        arm=arm,
        vote=vote,
        effective=effective,
        writers=fields,
        revision_relation=relation,
        veto_expected=veto,
        contract_mismatch=violation,
    )
