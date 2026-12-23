"""Offline diagnostic for previously verified World runs. Never awards credit."""

from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path
import sys

from application_state.agent_conversation import world_session_answers as answers
from application_state.agent_conversation.native_execution import (
    SurfaceNativeExecutionV1,
)
from application_state.agent_conversation.rules_authority_types import canonical_sha256

from application_state.agent_conversation.revision_output import producing_writer

from .full_replay import check_turn, require
from .journey_replay import audit_loop, digest, verify_context
from .reload_evidence import load
from .supplemental_run import OPTIONS
from .world_projection import payload


@dataclass(frozen=True)
class Record:
    world: str
    conversation: str
    run: str
    revision: int
    kind: str
    sha: str


def identity(record, conversation):
    return Record(
        record.world_id,
        conversation,
        str(record.session.run_id),
        record.session.review_revision,
        record.source.kind,
        canonical_sha256(record),
    )


def classify(previous, inputs, reopened):
    """One outcome per distinct previously cited record, independent of claim count."""
    require(reopened <= inputs, "Citation outside writer evidence")
    outcomes = Counter()
    for old in previous:
        candidates = [
            r
            for r in inputs
            if (r.world, r.conversation, r.run, r.kind)
            == (old.world, old.conversation, old.run, old.kind)
        ]
        require(len(candidates) <= 1, "Ambiguous current session revision")
        if not candidates:
            outcomes["absent"] += 1
        elif old != candidates[0]:
            outcomes["changed"] += 1
        elif old in reopened:
            outcomes["reopened"] += 1
        else:
            outcomes["supplied"] += 1
    return outcomes


def verify_quote(claim, preview, opened, index, saved):
    expected = dict(
        world_id=saved["world_id"],
        title=claim.title,
        ended_at=claim.ended_at,
        source=claim.source,
        read_id=str(claim.read_event_id),
        record_sha256=claim.support.record_sha256,
    )
    extra = {}
    # verify_context has already bound these positions to the original ledger.
    if "related_indices" in opened["data"]:
        extra["related_indices"] = opened["visibleRelated"]
    if "passage_context" in opened["data"]:
        extra["passage_context"] = opened["data"]["passage_context"]
        require(opened.get("contextRequested") is True
                and opened.get("visibleContext") == extra["passage_context"], "Changed visible context")
    require(
        preview
        == dict(
            expected,
            kind=claim.kind,
            text=claim.text,
            quote_sha256=digest(claim.support.quote),
        )
        and opened["data"]
        == dict(
            expected,
            turn_id=saved["turn_id"],
            segment_index=index,
            quote=claim.support.quote,
            **extra,
        )
        and opened["visibleQuote"].split() == claim.support.quote.split(),
        "Changed session citation",
    )


def verify_writer(authorization, prompt):
    require(
        authorization is not None
        and str(authorization.provider_attempt_id) == prompt["provider_attempt_id"]
        and authorization.envelope_sha256 == prompt["payload_sha256"],
        "Detached writer authorization",
    )


def records(path, saved, turn, trace, *, legacy=False, context_only=False):
    ledger = load(path, "session-ledger")
    execution = SurfaceNativeExecutionV1.model_validate(ledger)
    audit_loop(path, ledger["events"])
    completion = turn["plan_context"]["completion"]
    writer = load(path, "pi-verified")["writer_provider_attempt_ids"][-1]
    intent = ledger["policy"]["action"]["intent"]
    require(
        intent["world_id"] == saved["world_id"]
        and intent["message"] == saved["user_text"]
        and intent["client_thread_id"] == saved["client_thread_id"]
        and completion["context_receipt_sha256"] == ledger["context_receipt_sha256"]
        and completion["producing_provider_attempt_id"] == writer,
        "Detached session ledger",
    )
    (prompt,) = [
        o
        for o in trace["observations"]
        if o["kind"] == "prompt_reference"
        and o["api_mode"] == "responses"
        and o["provider_attempt_id"] == writer
    ]
    verify_writer(producing_writer(execution), prompt)
    body = payload(path.parent, prompt)
    work = json.loads(body["input"][0]["content"])
    packet, refs = answers._project(execution)
    require(
        work.get("completed_sessions", {"records": [], "truncated": False}) == packet,
        "Writer session projection differs from the ledger",
    )
    available = {
        identity(e.record, saved["conversation_id"]) for e, _, _ in refs.values()
    }
    events = answers.selected_records(execution)
    project = answers.claim_projector(execution)
    opened = load(path, "session-sources")
    verify_context(opened, execution, completion["answer_segments"], legacy=legacy, context_only=context_only)
    cited = set()
    positions = set()
    for i, item in enumerate(completion["answer_segments"]):
        if item["kind"] != "session_record_claim":
            continue
        claim = answers.SessionClaim.model_validate(item)
        (slot,) = [j for j, e in enumerate(events) if e.event_id == claim.read_event_id]
        require(
            project(
                dict(
                    kind=claim.kind,
                    text=claim.text,
                    selection_id=f"record{slot}.{claim.support.passage}",
                    supporting_quote=claim.support.quote,
                )
            )
            == claim,
            "Altered session support",
        )
        verify_quote(
            claim,
            saved["citation_preview"]["answer_segments"][i],
            opened[str(i)],
            i,
            saved,
        )
        positions.add(str(i))
        cited.add(identity(events[slot].record, saved["conversation_id"]))
    preview = (saved.get("citation_preview") or {}).get("answer_segments", [])
    displayed = {
        str(i) for i, row in enumerate(preview) if row["kind"] == "session_record_claim"
    }
    require(set(opened) == positions == displayed, "Unexpected session quotes")
    return available, cited, {str(e.event_id) for e in events}


def without_key(row):
    return {k: v for k, v in row.items() if k != "idempotency_key"}


def record_reads(seen, ids):
    require(seen.isdisjoint(ids), "Session read ID reused across turns")
    seen.update(ids)


def inspect_group(directory, *, legacy=False, context_only=False):
    seen, previous, prior_rows = set(), set(), []
    scope = None
    result = {}
    steps = load(directory, "fixture")["steps"]
    cases = [step["id"] for step in steps]
    require(
        cases in (["T01", "T02", "T03", "T04"], ["R01", "R02", "R03", "R04"]),
        "Expected a complete attribution or recall sequence",
    )
    for step in steps:
        path = directory / step["id"]
        history, saved, request, trace = check_turn(path, "candidate", OPTIONS)
        before = load(path, "history-before")
        current = saved["world_id"], saved["conversation_id"]
        rows = history["turns"]
        require(
            request["message"] == step["message"]
            and (scope is None or current == scope)
            and (history["world_id"], history["conversation_id"]) == current
            and [without_key(row) for row in rows[:-1]] == prior_rows
            and [without_key(row) for row in before["turns"]] == prior_rows
            and (
                not prior_rows
                or (before["world_id"], before["conversation_id"]) == current
            ),
            "Changed history or scope",
        )
        inputs, reopened, ids = records(path, saved, rows[-1], trace, legacy=legacy, context_only=context_only)
        record_reads(seen, ids)
        result[step["id"]] = dict(
            previous=len(previous),
            supplied=len(inputs),
            cited=len(reopened),
            continuity=dict(classify(previous, inputs, reopened)),
        )
        scope = current
        prior_rows.append(without_key(rows[-1]))
        previous.update(reopened)
    return result


if __name__ == "__main__":
    for name in sys.argv[1:]:
        print(json.dumps(inspect_group(Path(name)), sort_keys=True))
