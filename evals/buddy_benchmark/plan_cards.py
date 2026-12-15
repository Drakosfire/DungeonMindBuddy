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


def writer_reference(trace, proposal):
    """Select the producing attempt, never a nearby Jev or retry prompt."""
    if not proposal or trace["http_status"] != 200:
        return None
    origin = proposal["origin"]
    references = [(attempt, event) for attempt in trace["body"]["attempts"]
                  for event in attempt["observations"] if event["kind"] == "prompt_reference"
                  and event["provider_attempt_id"] == origin["writer_attempt_id"]]
    if not references:
        return None
    if len(references) != 1:
        raise ValueError("Ambiguous Plan writer prompt")
    attempt, reference = references[0]
    if (reference["api_mode"] != "responses" or reference["serializer_version"] != "openai-sdk-json-v1"
            or attempt["attempt"] != origin["product_attempt"]
            or attempt["conversation_id"] != origin["conversation_id"]
            or attempt["turn_id"] != origin["turn_id"]
            or reference["payload_sha256"] != origin["writer_envelope_sha256"]):
        raise ValueError("Plan writer prompt differs from the producing proposal")
    return reference


def _selection_messages(raw, reference, fixture):
    """Inspect actual SDK input independently of Buddy's projection code."""
    from application_state.agent_conversation.rules_authority_policy import RULESET
    from application_state.agent_conversation.source_writer_output import strict_json

    if len(raw) != reference["payload_utf8_bytes"] or sha256(raw).hexdigest() != reference["payload_sha256"]:
        raise ValueError("Plan writer prompt bytes differ from the trace")
    packet = strict_json(raw.decode("utf-8"))
    rows = packet["input"]
    if (packet.get("tools") != [] or set(packet) - {
            "input", "instructions", "model", "reasoning", "service_tier", "stream", "text", "tools"}
            or not isinstance(rows, list) or len(rows) != 3
            or any(not isinstance(row, dict) or set(row) != {"role", "content"}
                   or row["role"] != "user" or not isinstance(row["content"], str) for row in rows)):
        return False
    native, rules, work = (strict_json(row["content"]) for row in rows)
    return (
        native == {"input_status": "complete", "user_question": fixture["question"],
                   "native_assertions": None,
                   "native_body_evidence": {"excerpts": [], "source_access": "unavailable",
                                            "universal_absence_claimed": False},
                   "native_statements": {"statements": [], "status": "not_requested",
                                         "universal_absence_claimed": False}}
        and rules == {"lookups": [], "supports": [], "ruleset": RULESET}
        and work == {"requested_work": "write_current_page", "authored_sources": [],
                     "committed_plan_blocks": [], "dialogue_reference": [], "session_evidence": [],
                     "focused_edit_target": {"kind": "replace_selection", "selected_text": fixture["selection"]}}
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


def _source_attempts(inventory, client_turn):
    if inventory is None or "source_starts" not in inventory:
        return None
    if inventory["client_turn_id"] != client_turn or not isinstance(inventory["source_starts"], list):
        raise ValueError("Plan source inventory differs from the submitted request")
    attempts = []
    for row in inventory["source_starts"]:
        if row["entry"] not in inventory["entries"] or type(row["scoped"]) is not bool:
            raise ValueError("Source observation lacks a matching Python entry")
        if row["scoped"]:
            attempts.append(row["entry"][:2])
    return attempts


def assess_plan_cards(case, observation, base, *, inventory=None):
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
    messages = None
    if "writer_prompt" in observation:
        # The SDK evidence belongs to the HTTP proposal even when the saved
        # history lost or changed that proposal. Score persistence separately.
        reference = writer_reference(trace, proposal)
        if reference is None:
            raise ValueError("Pinned Plan writer prompt lacks its producing reference")
        messages = _selection_messages(read_pin(observation["writer_prompt"], base), reference, fixture)
    source = _selected_source_only(trace, turn=turn["turn_id"], world=world,
                                   conversation=history["conversation_id"])
    attempts = _source_attempts(inventory, request["turn_id"])
    result = _assessment({
        "single_submission": browser["plan_keyboard_send"]["turn_posts"] == 1,
        "staged_plan_proposal": staged,
        "exact_selection": bool(staged and proposal["capture"] == target),
        "rendered_review": bool(visible and rendered["save_enabled"]
                                and rendered["text"].partition("\n")[0].strip() == fixture["title"]
                                and all(term in rendered["text"].casefold() for term in terms)),
        "selected_source_only": False if messages is False or attempts else source,
        "typed_playable_scene": _has_scene_card(markdown, fixture["title"]),
        "committed_plan_unchanged": before == after,
    })
    result["observed_source_attempts"] = attempts
    result["selection_only_writer_messages"] = messages
    result["fixture_binding"] = {
        "plan_cards": digest,
        "starting_plan": {key: value for key, value in before.items()
                          if key not in {"document_id", "work_revision_id", "markdown"}},
    }
    return result
