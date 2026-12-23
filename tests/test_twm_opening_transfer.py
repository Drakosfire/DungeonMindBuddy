import json
from hashlib import sha256
from uuid import uuid4

import pytest

from application_state.agent_conversation.jev_retrieval_contract import (
    NativeRetrievalDecisionInputV2, OpeningPresentation, prepare_decision,
)
from evals.think_with_me import opening_transfer as check


def original(origin=None):
    return NativeRetrievalDecisionInputV2(
        request_id=uuid4(), parent_attempt_id=uuid4(), scope_sha256="0"*64,
        question="Which ones did I prepare in Combat Tracker?", candidates=(),
        source_authority_status="available", source_revision="1", graph_revision=None,
        allowed_operations=("discover_more", "finish_retrieval"),
        world_opening_version="v4", source_scope="optional_v1",
        dialogue=({"role":"user","content":"What threats did I plan for last session?"},
                  {"role":"assistant","content":"A, B."}),
        history_format="completed_pairs", saved_origin=origin,
        draft_origin=origin if origin != "play" else None,
        suggestion_origin=origin if origin in ("plan","build") else None,
        result_format="proposal_v1" if origin in ("plan","build") else None,
    )


def digest(parent):
    return sha256(check._wire(prepare_decision(parent))).hexdigest()


@pytest.mark.parametrize("origin", [None, "plan", "build", "play"])
def test_exact_change(origin):
    p = original(origin)
    candidate, decision, expected = check.construct(p, archived_sha256=digest(p), evidence="History")
    assert candidate.model_copy(update={"presentation":None}) == p
    assert decision.state == prepare_decision(p).state
    wire = json.loads(expected)
    criteria = wire["questions"]["requested_work"]["criteria"]
    assert criteria["read_source"].endswith(" History")
    check.verify_body(expected, expected)
    for bad in (expected+b" ", expected.replace(b"History", b""), expected.replace(b"A, B.", b"B.")):
        with pytest.raises(ValueError):
            check.verify_body(bad, expected)


def test_drift():
    p = original("plan")
    for changed in (original("play"), p.model_copy(update={"question":"Other"}),
                    p.model_copy(update={"dialogue":(), "history_format":None}),
                    p.model_copy(update={"presentation":OpeningPresentation(exchanges=1)})):
        with pytest.raises(ValueError):
            check.construct(changed, archived_sha256=digest(p), evidence="History")
    for text in (" ", "x"*513, "\x00"):
        with pytest.raises(ValueError):
            check.construct(p, archived_sha256=digest(p), evidence=text)


@pytest.mark.parametrize("origin", [None, "plan", "build", "play"])
def test_offline_sdk_wire(origin, monkeypatch):
    import asyncio
    import socket
    from evals.think_with_me import opening_decision as run

    def denied(*args, **kwargs):
        pytest.fail("Unexpected network access")

    monkeypatch.setattr(socket.socket, "connect", denied)
    p = original(origin)
    job = check.construct(p, archived_sha256=digest(p), evidence="History")
    result = asyncio.run(run.decide(job))
    assert set(result["votes"]) == {q.name for q in job[1].questions}
    assert result["operation"] in ("discover_more", "finish_retrieval")


def test_wrong_bytes_before_send():
    import asyncio
    from evals.think_with_me import opening_decision as run
    from generationengine.providers.errors import ProviderError

    p = original("plan")
    parent, decision, wire = check.construct(p, archived_sha256=digest(p), evidence="History")
    with pytest.raises(ProviderError):
        asyncio.run(run.decide((parent, decision, wire + b" ")))
