"""Score the mounted Plan card review against the submitted selection."""

from hashlib import sha256
import json
from pathlib import Path

from .action_assessment import _assessment


FIXTURE = Path(__file__).with_name("fixtures") / "plan_cards.json"
EVIDENCE = ("request", "answer-http", "history-after", "committed-page-before",
            "committed-page-after", "browser-timing", "context-trace")


def _has_scene_card(markdown, title):
    from markdown_it import MarkdownIt

    from apps.live_control_server.services.play_run_reference_manifest import (
        derive_play_run_reference_elements,
        derive_play_run_reference_elements_v2,
        detect_playable_grammar_version,
    )

    try:
        version = detect_playable_grammar_version(markdown)
        if version == 2:
            scenes = [item.scene_id for item in derive_play_run_reference_elements_v2(markdown).scenes]
        else:
            scenes = [item.element_id for item in derive_play_run_reference_elements(markdown) if item.kind == "scene"]
    except ValueError:
        return False
    if len(scenes) != 1:
        return False
    marker = f"<!-- dmb-playable-element:v{version} kind=scene id={scenes[0]} -->"
    tokens = MarkdownIt().parse(markdown)
    return any(
        comment.type == "html_block" and comment.content.strip() == marker
        and heading.type == "heading_open" and text.content == title
        for comment, heading, text in zip(tokens, tokens[1:], tokens[2:])
    )


def _selected_source_only(envelope, *, turn, world, conversation):
    from evals.negative_retrieval.trace_observation import observed_acquisitions

    if envelope["http_status"] != 200:
        return None
    context = envelope["body"]
    if context["turn_id"] != turn or context["world_id"] != world:
        raise ValueError("Plan source evidence belongs to another turn")
    found = False
    for attempt in context["attempts"]:
        if (attempt["turn_id"], attempt["world_id"], attempt["conversation_id"]) != (turn, world, conversation):
            raise ValueError("Plan source attempt belongs to another turn")
        found |= bool(observed_acquisitions(attempt)["observed"])
    # This trace can prove a positive acquisition but does not cover all owners.
    return False if found else None


def assess_plan_cards(case, observation, base):
    from .workflow import _request_turns, read_pin

    fixture_bytes = FIXTURE.read_bytes()
    fixture = json.loads(fixture_bytes)
    digest = sha256(fixture_bytes).hexdigest()
    if case != fixture["id"] or observation["fixture_sha256"] != digest:
        raise ValueError("Plan card observation differs from the pinned fixture")
    documents = {name: json.loads(read_pin(observation[name], base)) for name in EVIDENCE}
    request, answer, history, before, after, browser, trace = (documents[name] for name in EVIDENCE)
    answer_body = answer["body"]
    history = history["body"]
    before, after = before["body"], after["body"]
    world = request["owner_scope"]["world_id"]
    work = request["primary_work"]
    target = request["plan_authoring_capture"]
    if (request != browser["request"] or request["message"] != fixture["question"]
            or request["surface"]["surface_id"] != fixture["surface"]
            or target["target_kind"] != "replace_selection" or target["selected_text"] != fixture["selection"]
            or before["markdown"] != fixture["starting_markdown"] or before["has_divergent_working_copy"]
            or (before["world_id"], before["document_id"], before["object_revision"],
                before["revision_n"], before["content_sha256"]) != (
                world, work["object_id"], work["expected_revision"],
                work["expected_revision_n"], work["expected_content_sha256"])):
        raise ValueError("Mounted Plan evidence differs from the submitted fixture")
    turns = _request_turns(history, request, world, browser_plan=True)
    if (answer["http_status"] != 200 or answer_body["turn_id"] != request["turn_id"]
            or len(turns) != 1 or turns[0]["lifecycle_status"] != "completed"
            or history["world_id"] != world or history["conversation_id"] != target["conversation_id"]):
        raise ValueError("Plan card evidence does not bind a completed ordinary turn")
    turn = turns[0]
    proposal = answer_body.get("plan_proposal")
    staged = bool(proposal and proposal == turn.get("plan_proposal")
                  and proposal["origin"]["turn_id"] == turn["turn_id"]
                  and proposal["origin"]["conversation_id"] == history["conversation_id"])
    rendered = browser.get("plan_review")
    visible = bool(staged and rendered and rendered["visible"]
                   and rendered["action_id"] == proposal["origin"]["action_id"])
    markdown = proposal["replacement_markdown"] if staged else ""
    terms = ("ferry bell", "mara", "boathouse")
    result = _assessment({
        "single_submission": browser["plan_keyboard_send"]["turn_posts"] == 1,
        "staged_plan_proposal": staged,
        "exact_selection": bool(staged and proposal["capture"] == target),
        "rendered_review": bool(visible and rendered["save_enabled"]
                                and rendered["text"].partition("\n")[0].strip() == fixture["title"]
                                and all(term in rendered["text"].casefold() for term in terms)),
        "selected_source_only": _selected_source_only(trace, turn=turn["turn_id"],
                                                     world=world, conversation=history["conversation_id"]),
        "typed_playable_scene": _has_scene_card(markdown, fixture["title"]),
        "committed_plan_unchanged": before == after,
    })
    result["fixture_binding"] = {
        "plan_cards": digest,
        "starting_plan": {key: value for key, value in before.items()
                          if key not in {"document_id", "work_revision_id", "markdown"}},
    }
    return result
