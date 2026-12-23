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


def test_retained_scope_proof(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from evals.think_with_me import opening_decision as run

    gate = SimpleNamespace(load=lambda path: json.loads(path.read_bytes()),
                           digest=lambda path: run.digest(path.read_bytes()))
    folder = tmp_path / "plan"
    folder.mkdir()
    body = b"retained"
    ref = tmp_path / (run.PRIOR + ".json")
    row = {"control": "fixture"}
    ref.write_text(json.dumps(dict(family="buddy-campaign-opening-evidence", status="completed",
        frozen=dict(guidance=run.TEMPORAL, rows={"plan":dict(row, candidate=run.digest(body))}))))
    monkeypatch.setattr(run, "PRIOR_SHA", gate.digest(ref))
    (tmp_path / "receipt.json").write_text(json.dumps(dict(path=str(ref))))
    (folder / "request.json").write_bytes(body)
    (folder / "http.json").write_text('{"status":200}')
    (folder / "response.raw").write_text('{"answers":{"choice":"read_source"}}')
    (folder / "selection.json").write_text('{"votes":{"choice":"read_source"}}')
    (folder / "events.json").write_text('["sending","response_received"]')

    def check_prior():
        return run.retained(gate, tmp_path, "plan", (None, None, body), row)

    assert check_prior()["wire"] == run.digest(body)
    for file, bad in [(ref,b"{}"), (folder/"request.json",b"other"),
                      (folder/"events.json",b'["sending","sending","response_received"]'),
                      (folder/"selection.json",b'{"votes":{}}')]:
        before = file.read_bytes()
        file.write_bytes(bad)
        with pytest.raises(ValueError):
            check_prior()
        file.write_bytes(before)


@pytest.mark.parametrize("origin", [None, "build", "plan", "play"])
def test_focus_only_dispatches_different_menus(origin):
    import asyncio
    from evals.think_with_me import focused_opening as focus

    parent = original(origin)
    wire = check._wire(prepare_decision(parent))
    digest = sha256(wire).hexdigest()
    with pytest.raises(ValueError, match="Changed original"):
        focus.focused(parent, "0"*64)
    job = focus.focused(parent, digest)
    if origin:
        assert job[2] != wire
        asyncio.run(focus.old.decide(job))
        with pytest.raises(ValueError, match="Modified control"):
            focus.focused(job[0], digest)
    else:
        assert job is None


def test_focus_schedule_separates_derived_card_and_identical_wires():
    from evals.think_with_me import focused_opening as focus

    assert len(focus.LIVE) == 12 and len(focus.UNCHANGED) == 5
    assert set(focus.LIVE).isdisjoint(focus.UNCHANGED)
    assert len(set(focus.old.ORDER)) == 17
    assert set(focus.old.ORDER) == set(focus.LIVE + focus.UNCHANGED)
    assert focus.LIVE.count("card") == 1 and "A04" in focus.LIVE
    assert len(set(focus.old.ORDER) - {"card"}) == 16
