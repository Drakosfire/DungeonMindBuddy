"""No model, browser, campaign fixture or database."""

import json
from uuid import uuid4
import pytest
from evals.buddy_benchmark.exchange import collect


def run(directory, outcomes, mutate=lambda row, history: None):
    history = []
    observed = {"published_recap_revision": "rev"}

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
            trace="read-1: Tower Salvage Exchange",
            read_id="read-1",
            revision="rev",
            writer_passage="Tower Salvage Exchange",
            quote="Tower Salvage Exchange" if lookup == "supported" else None,
            opened_passage="Tower Salvage Exchange",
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
        published_readback="readback",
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
