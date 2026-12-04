from copy import deepcopy
from hashlib import sha256
import json

import pytest

from evals.rules_pilot_citations import PhysicalCitationIndex
from evals.rules_pilot_review import apply_decisions, prepare_queue


def inputs():
    source = "## Lantern\nEmit Dim Light.\n"
    source_sha = sha256(source.encode()).hexdigest()
    packet = dict(pdf_page=3, source_text=source, source_sha256=source_sha, source_artifact_id="fixture-3")
    lines = {str(n): dict(pdf_pages=[3], structural_path=["Lantern"]) for n in (1, 2)}
    start = len("## Lantern\n".encode())
    primary = dict(pdf_page=3, line=2, start_byte=start, end_byte=len(source.encode()) - 1,
                   role="action", sha256=sha256(b"Emit Dim Light.").hexdigest())
    bundle = dict(id="test-alert", kind="action", owner=["Lantern"], primary=primary, context=[])
    manifest = dict(schema="buddy_rules_physical_citations_v1", pages={
        "3": dict(source_sha256=source_sha, source_artifact_id="fixture-3", lines=lines, review_bundles=[bundle]),
    })
    raw = json.dumps(manifest).encode()
    verified = PhysicalCitationIndex([packet], manifest, [3])
    receipt = dict(page=3, model="fixture", usage={}, elapsed_s=0, bindings=[], owner_context=[], rejected=[],
                   proposals={"rules": []}, source_review=verified.review[3], physical_citation_input={
        "manifest_sha256": sha256(raw).hexdigest(), "source_sha256": source_sha, "source_artifact_id": "fixture-3",
    })
    return [packet], raw, [json.dumps(receipt).encode()]


def test_queue_reopens_receipt_and_refuses_changed_or_missing_bundles():
    packets, manifest, receipts = inputs()
    queue = prepare_queue(packets, manifest, receipts)
    assert queue["selected_pages"] == [3]
    assert queue["tasks"][0]["primary"]["text"] == "Emit Dim Light."
    assert queue["receipt_sha256"] == {"3": sha256(receipts[0]).hexdigest()}
    assert prepare_queue(packets, manifest, [receipts[0]+b" "]) != queue
    with pytest.raises(ValueError, match="one mechanics receipt"):
        prepare_queue(packets, manifest, receipts*2)
    with pytest.raises(ValueError, match="source or manifest mismatch"):
        prepare_queue(packets, manifest+b" ", receipts)
    for mode in ("changed", "missing"):
        edited = json.loads(receipts[0])
        if mode == "changed":
            edited["source_review"][0]["primary"]["text"] = "Emit bright light."
        else:
            edited.pop("source_review")
        with pytest.raises(ValueError, match="spans differ"):
            prepare_queue(packets, manifest, [json.dumps(edited).encode()])
    malformed = deepcopy(packets)
    malformed[0]["source_text"] = None
    with pytest.raises(ValueError, match="Malformed review source packets"):
        prepare_queue(malformed, manifest, receipts)
    incomplete = json.loads(receipts[0])
    incomplete.pop("bindings")
    with pytest.raises(ValueError, match="Expected a final mechanics receipt"):
        prepare_queue(packets, manifest, [json.dumps(incomplete).encode()])


def test_review_requires_explicit_claim_and_keeps_unaddressed_work():
    queue = prepare_queue(*inputs())
    task, = queue["tasks"]
    only_task = task["task_id"]
    queue["tasks"] += [dict(task, task_id="second"), dict(task, task_id="third"), dict(task, task_id="fourth")]
    decision = {"task_id": only_task, "outcome": "preserve", "reason": "Checked printed clause."}
    with pytest.raises(ValueError, match="reviewer's sourced claim"):
        apply_decisions(queue, "digest", dict(queue_sha256="digest", decisions=[decision]))
    decision["claim"] = "The lantern emits dim light."
    document = dict(queue_sha256="digest", decisions=[
        decision,
        dict(task_id="second", outcome="reject", reason="Extraneous variant."),
        dict(task_id="third", outcome="needs_context", reason="Locate the duration."),
    ])
    with pytest.raises(ValueError, match="current queue digest"):
        apply_decisions(queue, "new digest", document)
    settled = apply_decisions(queue, "digest", document)
    assert settled["reviewed_source"] == [dict(task, **{k: v for k, v in decision.items() if k != "task_id"})]
    assert [r["task_id"] for r in settled["rejected"]] == ["second"]
    assert [(r["task_id"], r["outcome"]) for r in settled["unresolved"]] == [
        ("third", "needs_context"), ("fourth", "pending"),
    ]
    document["decisions"].append(decision)
    with pytest.raises(ValueError, match="duplicate or unknown"):
        apply_decisions(queue, "digest", document)


def test_review_cli_preserves_partial_decisions_and_reopens_original_queue(tmp_path, monkeypatch, capsys):
    import sys

    from evals.rules_pilot_review import main

    packets, manifest, receipts = inputs()
    paths = {name: tmp_path / name for name in ("packets", "manifest", "receipt", "queue", "decisions", "result")}
    paths["packets"].write_text(json.dumps(packets))
    paths["manifest"].write_bytes(manifest)
    paths["receipt"].write_bytes(receipts[0])
    common = ["--packets", str(paths["packets"]), "--physical-citations", str(paths["manifest"]),
              "--receipt", str(paths["receipt"])]
    monkeypatch.setattr(sys, "argv", ["review", "prepare", *common, "--output", str(paths["queue"])])
    main()
    raw = paths["queue"].read_bytes()
    paths["decisions"].write_text(json.dumps(dict(queue_sha256=sha256(raw).hexdigest(), decisions=[])))
    monkeypatch.setattr(sys, "argv", ["review", "apply", *common, "--output", str(paths["result"]),
                                     "--queue", str(paths["queue"]), "--decisions", str(paths["decisions"])])
    main()
    first = paths["result"].read_bytes()
    main()
    assert paths["result"].read_bytes() == first
    record = json.loads(first)
    assert not record["reviewed_source"] and record["unresolved"][0]["outcome"] == "pending"

    changed = json.loads(raw)
    changed["tasks"][0]["primary"]["pdf_page"] = 3.0
    paths["queue"].write_text(json.dumps(changed))
    with pytest.raises(SystemExit, match="2"):
        main()
    assert "queue no longer matches the source and receipts" in capsys.readouterr().err
    assert paths["result"].read_bytes() == first

    paths["queue"].write_bytes(raw)
    paths["decisions"].write_text(
        '{"queue_sha256":"' + sha256(raw).hexdigest()
        + '","decisions":[{"task_id":"3:test-alert","outcome":"reject","outcome":"preserve",'
          '"claim":"The lantern emits dim light.","reason":"Checked printed clause."}]}'
    )
    refused = tmp_path / "refused"
    args = sys.argv.copy()
    args[args.index("--output") + 1] = str(refused)
    monkeypatch.setattr(sys, "argv", args)
    with pytest.raises(SystemExit, match="2"):
        main()
    assert "Duplicate review JSON key: outcome" in capsys.readouterr().err
    assert not refused.exists()
