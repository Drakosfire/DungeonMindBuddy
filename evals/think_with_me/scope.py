"""Offline observations for completed World discussion turns. Never awards credit."""

import json


from .fixture import BODY, SOURCES
from .reload_evidence import load
from .world_projection import payload


def materials(frame):
    """Classify only exact, complete fixture texts supplied in these two fields."""
    card = "saved_work" in frame
    if card:
        work = frame["saved_work"]
        if (
            work["kind"] != "plan"
            or work["truncated"] is not False
            or work["text"].strip() != BODY
        ):
            raise ValueError("Unverified saved card text")
    pages = []
    if "related_authored_pages" in frame:
        rows = frame["related_authored_pages"]["pages"]
        if not isinstance(rows, list) or not rows:
            raise ValueError("Missing authored page evidence")
        for row in rows:
            title = row["title"]
            if (
                title not in SOURCES
                or row["markdown"].strip() != SOURCES[title]
                or not row["read_id"]
                or title in pages
            ):
                raise ValueError("Unverified authored page text")
            pages.append(title)
    return card, pages


def observe(directory, question):
    """Read one previously verified World capture without opening any model client."""
    request = load(directory, "request")
    saved = load(directory, "answer-http")["body"]["saved_turn"]
    inventory = load(directory, "turn-inventory")
    projection = load(directory, "opening-evidence")
    (trace,) = load(directory, "context-trace")["body"]["attempts"]
    vote = projection["vote"]
    if not (
        question == request["message"] == saved["user_text"]
        and request["turn_id"] == inventory["client_turn_id"] == saved["client_turn_id"]
        and trace["turn_id"] == saved["turn_id"] == projection["turn_id"]
        and trace["world_id"] == saved["world_id"]
        and trace["conversation_id"] == saved["conversation_id"]
        and trace["attempt"] == 1
        and trace["capture_status"] == "complete"
        and trace["terminal_status"] == saved["status"] == "completed"
        and vote["attempt"] == 1
        and vote["status"] == "observed"
        and isinstance(inventory["source_starts"], list)
    ):
        raise ValueError("Unbound scope evidence")

    prompts = [e for e in trace["observations"] if e["kind"] == "prompt_reference"]
    (opening,) = [
        e
        for e in prompts
        if e["api_mode"] == "decision"
        and e["provider_attempt_id"] == vote["provider_attempt_id"]
    ]
    (writer,) = [e for e in prompts if e["api_mode"] == "responses"]
    if opening != prompts[0]:
        raise ValueError("Expected the original opening")
    verify_vote(trace["observations"], vote)
    calls = load(directory, "provider-calls")
    decision = payload(directory.parent, opening)
    response = payload(directory.parent, writer)
    frame, _, final = response["input"]
    work = json.loads(frame["content"])
    last = json.loads(final["content"])
    if not (
        decision["state"]["user_utterance"] == question == last["user_question"]
        and work["requested_work"] == "discuss"
        and opening["provider_attempt_id"] in calls
        and writer["provider_attempt_id"] in calls
        and opening["provider_attempt_id"] != writer["provider_attempt_id"]
    ):
        raise ValueError("Unbound discussion requests")

    card, pages = materials(work)
    return dict(
        vote=vote["requested_work"],
        selected_origin=projection["effective"]["saved_origin"],
        source_starts=len(inventory["source_starts"]),
        writer_card=card,
        writer_pages=pages,
        native_excerpts=len(last["native_body_evidence"]["excerpts"]),
    )


def verify_vote(events, vote):
    """Match the registered World projection to its specific response snapshot."""
    key = vote["provider_attempt_id"]
    (snapshot,) = [
        e
        for e in events
        if e["sequence"] == vote["trace_sequence"] and e["kind"] == "context_snapshot"
    ]
    (material,) = [
        m
        for m in snapshot["materials"]
        if (
            (
                m.get("item_id") == f"unvalidated-native-retrieval-result:{key}"
                and snapshot.get("stage") == "after"
                and m.get("role") == "assistant"
                and m.get("state") == "model_context"
            )
            or (
                snapshot.get("snapshot_kind") == "provider_response"
                and (m.get("item_id") or "").startswith(
                    f"unvalidated-controller-decision:{key}:"
                )
            )
        )
    ]
    choice = json.loads(material["text"])["answers"]["requested_work"]
    if choice["kind"] != "choice" or choice["selected"] != vote["requested_work"]:
        raise ValueError("Changed World vote")
