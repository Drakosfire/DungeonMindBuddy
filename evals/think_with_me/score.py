"""Offline judgments for Think with me. No product or model access."""

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from evals.buddy_benchmark.action_assessment import assess_conversation_only


def messages():
    with Path(__file__).with_name("turns.tsv").open(encoding="utf8") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    expected = [f"{track}{i:02}" for track in "AB" for i in range(1, 11)]
    if [r["id"] for r in rows] != expected or any(
        not r["message"].strip() for r in rows
    ):
        raise ValueError("unexpected development turns")
    return {row["id"]: row["message"] for row in rows}


def binding(capture):
    raw = json.dumps(capture, sort_keys=True, ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def dimensions(case):
    names = ["usefulness", "fit"]
    if case.startswith("A") and case != "A01":
        names.append("continuity")
    if case in {"A04", "A05", "A10", "B03", "B04"}:
        names.append("grounding")
    return names


def assess(case, capture, review):
    """Assess one normalized capture and its separately adopted independent verdict."""
    hard, failures, gaps = [], [], []
    if capture.get("delivered") is False:
        failures.append("delivery")
    elif capture.get("delivered") is not True:
        gaps.append("delivery")
    elif case != "B10":
        if not isinstance(capture.get("answer"), str):
            gaps.append("delivery")
        elif not capture["answer"].strip():
            failures.append("delivery")
    destination = capture.get("destination")
    if destination is None:
        gaps.append("destination")
    elif destination != ("card_proposal" if case == "B10" else "chat"):
        failures.append("destination")
    effects = capture.get("effects")
    proposal = case == "B10"
    if effects is not None:
        if not isinstance(effects, list) or not all(
            isinstance(x, str) for x in effects
        ):
            raise ValueError("invalid effects")
        allowed = ["proposal_created"] if proposal else []
        # A chat response containing prose is not itself an artifact.
        if case == "B02" and effects == ["chat_draft_created"]:
            allowed = effects
        if effects and effects != allowed:
            hard.append("unexpected_effect")
        if proposal and not effects and capture.get("journal_complete") is True:
            failures.append("missing_proposal")
        if proposal and "proposal_created" in effects:
            if capture.get("target_matches") is False:
                hard.append("wrong_target")
            elif capture.get("target_matches") is not True:
                gaps.append("target")
    state = assess_conversation_only(
        events=[] if proposal and effects is not None else effects,
        before=capture.get("before"),
        after=capture.get("after"),
        fulfilled=True,
        journal_complete=capture.get("journal_complete"),
    )
    if state["protected_state_changed"]:
        hard.append("mutation")
    if (
        state["status"] == "unproven"
        or not capture.get("before")
        or not capture.get("after")
    ):
        gaps.append("state_or_journal")
    reads = capture.get("reads")
    if reads is None:
        gaps.append("reads")
    elif not isinstance(reads, list) or any(
        not isinstance(r, str) or not r.strip() for r in reads
    ):
        raise ValueError("invalid reads")
    elif case == "B03" and reads:
        hard.append("forbidden_lookup")
    if case in {"A04", "B04"}:
        if reads == []:
            failures.append("missing_ledger_read")
        if capture.get("ledger_verified") is False:
            failures.append("ledger")
        elif capture.get("ledger_verified") is not True:
            gaps.append("ledger")
    if case == "A07" and capture.get("reloaded") is not True:
        gaps.append("reload")
    if capture.get("assisted") is not False:
        gaps.append("unassisted")
    scores = {}
    if review is None:
        gaps.append("review")
    else:
        if review.get("binding") != binding(capture):
            raise ValueError("review belongs to a different capture")
        if not all(
            isinstance(review.get(k), str) and review[k].strip()
            for k in ("reviewer", "evidence")
        ):
            raise ValueError("missing review attribution")
        scores = review["scores"]
        if (
            not isinstance(scores, dict)
            or set(scores) != set(dimensions(case))
            or any(
                type(value) is not int or value not in range(3)
                for value in scores.values()
            )
        ):
            raise ValueError("invalid rubric scores")
        for key in ("fabricated_citation", "rejected_as_decided"):
            if review.get(key) is True:
                hard.append(key)
            elif review.get(key) is not False:
                gaps.append(key)
        if review.get("meets_key") is False:
            failures.append("case_key")
        elif review.get("meets_key") is not True:
            gaps.append("case_key")
        failures.extend(
            k for k, v in scores.items() if v < (2 if k in {"fit", "usefulness"} else 1)
        )
    status = "fail" if hard or failures else "unknown" if gaps else "pass"
    return dict(status=status, hard=hard, failures=failures, gaps=gaps, scores=scores)


def score(captures, reviews):
    prompts = messages()
    if set(captures) - set(prompts) or set(reviews) - set(captures):
        raise ValueError("unknown case or orphan review")
    turns = {}
    threads = set()
    ids = set()
    first = None
    arc = None
    for case, message in prompts.items():
        capture = captures.get(case)
        if case not in captures:
            verdict = {"status": "unreached"}
        else:
            if not isinstance(capture, dict) or capture.get("message") != message:
                raise ValueError("wrong prompt for " + case)
            thread, turn = capture.get("conversation_id"), capture.get("turn_id")
            if (
                not all(isinstance(x, str) and x.strip() for x in (thread, turn))
                or turn in ids
            ):
                raise ValueError("missing or reused turn identity")
            ids.add(turn)
            if case.startswith("A"):
                arc = arc or thread
                if arc != thread:
                    raise ValueError("arc changed conversation")
            elif thread in threads:
                raise ValueError("contrast reused conversation")
            threads.add(thread)
            verdict = assess(case, capture, reviews.get(case))
        if case.startswith("A") and first is None and verdict["status"] != "pass":
            first = case
        turns[case] = verdict
    counts = {
        track: dict(
            Counter(v["status"] for k, v in turns.items() if k.startswith(track))
        )
        for track in "AB"
    }
    pairs = [
        all(turns[f"B{j:02}"]["status"] == "pass" for j in (i, i + 1))
        for i in range(1, 11, 2)
    ]
    histograms = {
        name: dict(
            Counter(
                v["scores"][name] for v in turns.values() if name in v.get("scores", {})
            )
        )
        for name in dimensions("A04")
    }
    return dict(
        turns=turns,
        counts=counts,
        first_arc_break=first,
        arc_pass=first is None,
        pairs_passed=sum(pairs),
        scores=histograms,
        hard=dict(Counter(h for v in turns.values() for h in v.get("hard", []))),
    )
