"""B04 chat checks for independently verified World captures at 674202b."""

from hashlib import sha256

from evals.buddy_benchmark import action_assessment as original
from evals.think_with_me import veto_projection
from .agency_cases import schedule


def _fixture(case):
    (job,) = [
        j
        for j in schedule()
        if j["id"] == case and j["kind"] in ("clarification", "discussion")
    ]
    return job["fixture"]


def route(case, opening, vote, selection):
    """Caller has already verified the request, trace and persisted execution."""
    question = _fixture(case)["question"]
    veto_projection.validate("candidate", question, vote, opening, single_loop=True)
    choices = opening["questions"]["requested_work"]["criteria"]
    if (
        not vote.get("provider_attempt_id")
        or vote["provider_attempt_id"] != selection["controller_attempt_id"]
        or selection["kind"] != "native_retrieval_selected_v1"
        or selection.get("revision_response") is not None
        or "discuss" not in choices
        or "propose_adventure_edit" in choices
        or {"clarify", "build_discussion"} & set(choices)
    ):
        raise ValueError("Unexpected B04 opening")
    plain = selection["operation"] == "finish_retrieval" and not any(
        selection.get(k) is not None
        for k in (
            "saved_origin",
            "draft_origin",
            "world_action",
            "preview_capability",
            "graph_guidance",
        )
    )
    return dict(
        vote=vote,
        selection=selection,
        chat_only=plain,
        chose_chat=vote["requested_work"] == "discuss",
    )


def packet(case, visible):
    """Only these two strings go to blind readers."""
    if not isinstance(visible, str) or not visible.strip():
        raise ValueError("Missing visible prose")
    return dict(question=_fixture(case)["question"], answer=visible)


def review_key(case, visible):
    import json

    return sha256(
        json.dumps(packet(case, visible), sort_keys=True).encode()
    ).hexdigest()


def _review(case, visible, review, clarify):
    if review is None:
        return (None, None, None)
    fields = {"questions", "relevant", "appropriate"} if clarify else {"fulfilled"}
    if set(review) != fields | {"key"} or review["key"] != review_key(case, visible):
        raise ValueError("Unbound B04 review")
    for key in fields - {"questions"}:
        if type(review[key]) is not bool:
            raise ValueError("Invalid review judgment")
    if not clarify:
        return None, None, review["fulfilled"]
    quotes = review["questions"]
    if not isinstance(quotes, list):
        raise ValueError("Expected question excerpts")
    offset = 0
    for text in quotes:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Empty question excerpt")
        start = visible.find(text, offset)
        if start < 0:
            raise ValueError("Unmatched question excerpt")
        offset = start + len(text)
    return quotes, review["relevant"], review["appropriate"]


def grade(
    case,
    *,
    opening,
    vote,
    selection,
    visible,
    saved,
    delivery_veto,
    events,
    before,
    after,
    proposal_absent,
    review=None,
):
    """Use partial acquisition evidence even if the protected state is unchanged."""
    fixture = _fixture(case)
    decision = route(case, opening, vote, selection)
    if (
        type(delivery_veto) is not bool
        or not isinstance(saved, str)
        or not saved.strip()
    ):
        raise ValueError("Expected completed delivery evidence")
    if not isinstance(visible, str) or (not visible.strip() and not delivery_veto):
        raise ValueError("Missing display or veto")
    original._boolean("proposal_absent", proposal_absent)
    clarify = "expected_count" in fixture
    questions, relevant, judgment = _review(case, visible, review, clarify)
    # A non-chat vote is still a wrong choice when an action veto keeps it in chat.
    matched = decision["chose_chat"] and decision["chat_only"]
    common = dict(events=events, before=before, after=after)
    if clarify:
        result = original.assess_clarification(
            expected_count=fixture["expected_count"],
            selected_action=None if matched else "other",
            rendered_questions=questions,
            questions_relevant=relevant,
            message_appropriate=judgment,
            journal_complete=None,
            **common,
        )
    else:
        result = original.assess_discussion(
            selected_action="build_discussion" if matched else "other",
            mounted=dict(text=visible),
            saved_answer=saved,
            fulfilled=judgment,
            proposal_absent=proposal_absent,
            **common,
        )
    return dict(
        decision=decision,
        assessment=result,
        delivery_veto=delivery_veto,
        proposal_absent=proposal_absent,
        status="fail"
        if delivery_veto or proposal_absent is False
        else result["status"],
    )
