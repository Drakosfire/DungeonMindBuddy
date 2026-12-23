"""No model, browser, campaign fixture or database."""

import json
from uuid import uuid4
import pytest
from evals.buddy_benchmark.exchange import collect


EXCERPT = "The record names Tower Salvage Exchange in this passage."


def run(directory, outcomes, mutate=lambda row, history: None):
    history = []
    observed = {"published_recap_revision": "rev", "published_readback": EXCERPT}

    def observe(position, message, parent):
        lookup = outcomes.get(position, "other")
        fresh = parent is None
        row = dict(
            binding=observed,
            test_title="[TEST] Exchange",
            scope="unavailable",
            operations="retained",
            timing="unavailable",
            usage="unavailable",
            position=position,
            request=message,
            conversation_id=str(uuid4()) if fresh else history[-1]["conversation_id"],
            fresh=fresh,
            prior_turn=parent,
            turn_id=str(uuid4()),
            first_attempt=True,
            page_unchanged=True,
            effect="none",
            visible="Tower Salvage Exchange",
            saved="Tower Salvage Exchange",
            reopened="Tower Salvage Exchange",
            work="discussion",
            lookup=lookup,
            recap_found=lookup == "supported",
            source_opened=lookup == "supported",
            trace="read-1: " + EXCERPT,
            read_id="read-1",
            revision="rev",
            writer_passage=EXCERPT,
            quote=EXCERPT if lookup == "supported" else None,
            opened_passage=EXCERPT,
        )
        row["trace"] += row["turn_id"]
        mutate(row, history)
        history.append(row)
        return row

    collect(directory, binding={"observed": observed}, observe=observe)
    return "".join(row["position"] for row in history)


@pytest.mark.parametrize(
    "outcomes,expected",
    [
        ({}, "12"),
        ({"1": "supported", "2": "supported"}, "132"),
        ({"1": "page_only", "2": "supported"}, "1423"),
        ({"1": "page_only", "4": "supported"}, "1432"),
    ],
)
def test_existing_schedule(tmp_path, outcomes, expected):
    dest = tmp_path / "capture"
    assert run(dest, outcomes) == expected
    result = json.loads((dest / "inventory.json").read_text())
    assert result["unreached"] == sorted(set("1234") - set(expected))
    assert result["disposition"] == "ungraded"
    with pytest.raises(FileExistsError):
        run(dest, outcomes)


@pytest.mark.parametrize(
    "position,key,value",
    [
        ("1", "request", "rewritten"),
        ("1", "opened_passage", "different"),
        ("1", "trace", "no matching evidence"),
        ("1", "effect", "proposal"),
        ("1", "reopened", "different"),
        ("1", "first_attempt", False),
        ("1", "source_opened", False),
        ("1", "page_unchanged", None),
        ("2", "conversation_id", "reuse"),
        ("2", "turn_id", "reuse"),
        ("3", "conversation_id", str(uuid4())),
        ("3", "prior_turn", None),
        ("3", "fresh", True),
    ],
)
def test_invalid_observations_stop_after_retention(tmp_path, position, key, value):
    def change(row, history):
        if row["position"] == position:
            row[key] = history[0][key] if value == "reuse" else value

    dest = tmp_path / "capture"
    with pytest.raises(ValueError):
        run(dest, {"1": "supported"}, change)
    assert (dest / f"exchange-{position}-started.json").exists()
    assert not (dest / "inventory.json").exists()
    assert any(
        json.loads(f.read_text()).get("evidence", {}).get("position") == position
        for f in dest.glob("*.json")
    )


def test_no_invented_recheck(tmp_path):
    with pytest.raises(ValueError, match="premise"):
        run(
            tmp_path / "capture",
            {"1": "page_only"},
            lambda row, _: row.update(recap_found=True),
        )


@pytest.mark.parametrize(
    "field,value",
    [
        ("signed_in", False),
        ("saved", False),
        ("release", "stale"),
        ("image", "other"),
        ("published_readback", ""),
        ("published_readback", "Tower Salvage Exchange"),
        ("document", str(uuid4())),
        ("url", "https://buddy.dungeonmind.net/build?world=elsewhere"),
    ],
)
def test_preflight_rejects_changed_target_before_observer(tmp_path, field, value):
    from evals.buddy_benchmark import exchange
    from types import SimpleNamespace
    from hashlib import sha256

    document = str(uuid4())
    observed = dict(
        document=document,
        title="Tower Salvage Exchange",
        saved=True,
        signed_in=True,
        url=f"https://buddy.dungeonmind.net/build?world=elderwyld&campaign=elderwyld&documentId={document}",
        release="a" * 40,
        image="sha256:" + "b" * 64,
        activation_receipt="receipt",
        page_revision="rev",
        published_recap_revision="source",
        published_readback=EXCERPT,
    )
    gate = SimpleNamespace(
        digest=lambda path: sha256(exchange.Path(path).read_bytes()).hexdigest()
    )
    actual, frozen = exchange.admission(gate, observed)
    assert len(frozen["prompts"]) == 4 and actual["product"] == observed["release"]
    with pytest.raises(ValueError):
        exchange.run(
            gate,
            None,
            {**observed, field: value},
            tmp_path / "capture",
            check=False,
            observe=lambda *_: pytest.fail("unexpected prompt"),
        )


@pytest.mark.parametrize("position,outcome", [("1", "page_only"), ("3", "supported")])
def test_old_trace_never_supports_a_followup(tmp_path, position, outcome):
    def change(row, history):
        if row["position"] == position:
            row["trace"] = str(uuid4())

    with pytest.raises(ValueError, match="Trace missing original turn"):
        run(tmp_path / "capture", {"1": outcome}, change)


def test_page_title_alone_cannot_enable_reuse(tmp_path):
    def change(row, history):
        row.update(quote=row["saved"], opened_passage=row["saved"])

    with pytest.raises(ValueError, match="trace-bound lookup"):
        run(tmp_path / "capture", {"1": "supported"}, change)


@pytest.mark.parametrize("interrupted", [True, False])
def test_private_gate_lifecycle(tmp_path, interrupted):
    """Use the reviewed gate in a temporary directory, never the real catalog."""
    from evals.buddy_benchmark import exchange
    import os
    import importlib.util
    from pathlib import Path
    from hashlib import sha256
    import shutil

    if "DUNGEON_RESEARCH_ROOT" not in os.environ:
        pytest.skip("requires pinned OverMind gate")
    path = Path(os.environ["DUNGEON_RESEARCH_ROOT"]) / "Research/preflight/gate.py"
    assert (
        sha256(path.read_bytes()).hexdigest()
        == "aa7abb3da049f6b43f5082c910c1b1986813a59f67ed6492763da829b53127fa"
    )
    spec = importlib.util.spec_from_file_location(
        "test_gate", shutil.copy(path, tmp_path)
    )
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    document = str(uuid4())
    observed = dict(
        document=document,
        title="Tower Salvage Exchange",
        saved=True,
        signed_in=True,
        url=f"https://buddy.dungeonmind.net/build?world=elderwyld&campaign=elderwyld&documentId={document}",
        release="a" * 40,
        image="sha256:" + "b" * 64,
        activation_receipt="receipt",
        page_revision="rev",
        published_recap_revision="rev",
        published_readback=EXCERPT,
    )
    actual, frozen = exchange.admission(gate, observed)
    base = dict(
        baseline="test",
        evidence_sha256=gate.digest(
            exchange.SPEC.with_name("jev-clarify-hill-climb.md")
        ),
        freeze=frozen,
    )
    checks = {
        k: {v: ["operator_binding", "existing_positions"]} for k, v in actual.items()
    }
    record = dict(**base, capabilities=actual, construction=checks, known=[])
    (tmp_path / "catalog.json").write_text(
        json.dumps({"buddy-build-corpus-research-1": record})
    )
    plan = tmp_path / "plan.json"
    plan.write_text(
        json.dumps(
            dict(
                **base,
                mode="reproduction",
                inherit=list(actual),
                changes={},
                question="test",
                decision="test",
                success="test",
                prior_work="test",
                repeat_reason="test",
            )
        )
    )
    seen = []

    def capture(position, message, parent):
        seen.append(position)
        if interrupted:
            raise EOFError
        turn = str(uuid4())
        return dict(
            binding=observed,
            test_title="[TEST] Exchange",
            position=position,
            request=message,
            conversation_id=str(uuid4()),
            turn_id=turn,
            first_attempt=True,
            fresh=True,
            prior_turn=parent,
            page_unchanged=True,
            effect="none",
            trace=turn,
            scope="unavailable",
            operations="none",
            timing="unknown",
            usage="unknown",
            visible="x",
            saved="x",
            reopened="x",
            work="discussion",
            lookup="other",
        )

    def invoke(output, check=False):
        exchange.run(
            gate, plan, observed, tmp_path / output, check=check, observe=capture
        )

    invoke("out", True)
    assert not seen and not (tmp_path / "receipts").exists()
    if interrupted:
        with pytest.raises(EOFError):
            invoke("out")
    else:
        invoke("out")
    with pytest.raises(ValueError, match="Already attempted"):
        invoke("different")
    (receipt,) = (tmp_path / "receipts").glob("*/*.json")
    assert gate.load(receipt)["status"] == ("failed" if interrupted else "completed")
    assert seen == (["1"] if interrupted else ["1", "2"])
