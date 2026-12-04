from hashlib import sha256

from evals.rules_pilot_mechanics import bind_rules


def test_rules_bind_decimal_selectors_to_exact_numbered_source_lines():
    lines = ["é\n", "\n", "last line\n"]
    source = {1: lines[0], 3: lines[2]}
    offsets = [0, 3, 4, 14]
    rule = {"evidence_lines": ["3", 1]}

    valid, rejected, bindings = bind_rules([rule], source, lines, offsets, 12)

    assert rule["evidence_lines"] == ["3", 1]
    assert valid == [{"evidence_lines": [3, 1]}]
    assert rejected == []
    assert bindings == [[
        {"pdf_page": 12, "line": 3, "start_byte": 4, "end_byte": 14,
         "sha256": sha256(lines[2].encode()).hexdigest()},
        {"pdf_page": 12, "line": 1, "start_byte": 0, "end_byte": 3,
         "sha256": sha256(lines[0].encode()).hexdigest()},
    ]]


def test_rules_reject_ambiguous_or_unmapped_selectors_individually():
    lines = ["first\n", "\n"]
    invalid = [{"evidence_lines": [value]} for value in (True, 1.0, "01", "+1", " 1", "١", "2")]
    valid, rejected, _ = bind_rules([*invalid, {"evidence_lines": ["1"]}], {1: lines[0]}, lines, [0, 6, 7], 12)

    assert valid == [{"evidence_lines": [1]}]
    assert [row["proposal"] for row in rejected] == invalid


def _copied_heading_data():
    prior = "## Lantern\n\nCasting: One Action.\n"
    text = "## Lantern\n\nEmit Dim Light.\n\n## Wick\n\nAnyone nearby can see it.\n"
    packets = [
        {"pdf_page": page, "source_artifact_id": f"rulebook:{page}",
         "source_sha256": sha256(source.encode()).hexdigest(), "source_text": source}
        for page, source in ((6, prior), (7, text))
    ]
    lines = {
        "6": {"1": {"pdf_pages": [6], "structural_path": ["Lantern"], "unit_id": "heading"},
              "3": {"pdf_pages": [6], "structural_path": ["Lantern"], "unit_id": "activation"}},
        "7": {"1": {"pdf_pages": [6], "structural_path": ["Lantern"], "unit_id": "copied",
                    "owner_origin": {"pdf_page": 6, "line": 1}},
              "3": {"pdf_pages": [7], "structural_path": ["Lantern"], "unit_id": "clause"},
              "5": {"pdf_pages": [7], "structural_path": ["Wick"], "unit_id": "other-heading"},
              "7": {"pdf_pages": [7], "structural_path": ["Wick"], "unit_id": "other-clause"}},
    }
    manifest = {"schema": "buddy_rules_physical_citations_v1", "pages": {
        str(p["pdf_page"]): {"source_artifact_id": p["source_artifact_id"],
                            "source_sha256": p["source_sha256"], "lines": lines[str(p["pdf_page"])]}
        for p in packets
    }}
    return packets, manifest


def _review_bundle_data():
    packets, manifest = _copied_heading_data()

    def span(packet, number, role):
        lines = packet["source_text"].splitlines(keepends=True)
        start = len("".join(lines[:number - 1]).encode())
        text = lines[number - 1].rstrip("\r\n").encode()
        return {"pdf_page": packet["pdf_page"], "line": number, "start_byte": start,
                "end_byte": start + len(text), "sha256": sha256(text).hexdigest(), "role": role}

    bundle = {"id": "host-review-1", "kind": "selection_context", "owner": ["Wick"],
              "primary": span(packets[1], 5, "printed_heading"),
              "context": [span(packets[0], 3, "prior_condition")]}
    manifest["pages"]["7"]["review_bundles"] = [bundle]
    return packets, manifest, bundle


def test_mechanics_cli_preserves_clause_and_physical_owner_separately(tmp_path, monkeypatch, capsys):
    import argparse
    import json
    import sys

    import pytest

    from evals import rules_pilot_mechanics as pilot
    from evals.rules_pilot_spend import DEEPSEEK_FLASH, GLM_FLASH, route_identity

    packets, manifest, bundle = _review_bundle_data()
    sources = tmp_path / "packets.json"
    sources.write_text(json.dumps(packets))
    citations = tmp_path / "citations.json"
    citations.write_text(json.dumps(manifest))
    graph = tmp_path / "initial"
    graph.mkdir()
    (graph / "page-007.json").write_text(json.dumps({"status": "reviewable", "candidate_graph": {"nodes": []}, "pilot_route": route_identity(GLM_FLASH)}))
    called = []

    class Runner:
        def extract(self, stage, *, instructions, user_content):
            called.append(stage)
            assert "rulebook:6" not in user_content
            assert "owner_origin" not in user_content
            assert bundle["id"] not in user_content
            assert "prior_condition" not in user_content
            assert "Casting: One Action." not in user_content
            parsed = {"rules": [
                {"subject": "Lantern", "evidence_lines": [999]},
                {"subject": "Lantern", "evidence_lines": [1, 3]},
                {"subject": "Lantern", "evidence_lines": [1]},
                {"subject": "Other", "evidence_lines": [1, 3]},
                {"subject": "Wick", "evidence_lines": [7]},
                {"subject": "Wick", "evidence_lines": [5]},
                {"subject": "Lantern", "evidence_lines": [1, 7]},
            ], "unresolved": []}
            return {"response_id": "test", "usage": {}, "raw_text": json.dumps(parsed), "parsed": parsed}

    def offline_options(parser: argparse.ArgumentParser):
        parser.add_argument("--model", default=GLM_FLASH)
        parser.set_defaults(packets=sources, output=tmp_path)

    monkeypatch.setattr(pilot, "add_paid_arguments", offline_options)
    monkeypatch.setattr(pilot, "pilot_runner", lambda *_: Runner())
    monkeypatch.setattr(sys, "argv", ["rules-mechanics", "--stage", "mechanics", "--physical-citations", str(citations), "7"])
    original_dump = json.dump

    def interrupt_final_write(record, stream, **kwargs):
        if "proposals" in record:
            stream.write("{")
            raise OSError("interrupted final receipt write")
        return original_dump(record, stream, **kwargs)

    with monkeypatch.context() as interrupted:
        interrupted.setattr(pilot.json, "dump", interrupt_final_write)
        with pytest.raises(OSError, match="interrupted final receipt write"):
            pilot.main()
    assert not (tmp_path / "mechanics-page-007.json").exists()
    assert (tmp_path / "mechanics-page-007.raw.json").exists()
    pilot.main()
    receipt = json.loads((tmp_path / "mechanics-page-007.json").read_text())
    assert [row["evidence_lines"] for row in receipt["proposals"]["rules"]] == [[3], [7]]
    assert [row["ordinal"] for row in receipt["rejected"]] == [1, 3, 4, 6, 7]
    assert receipt["rejected"][-1]["evidence_issues"][0]["reason"] == "copied owner has no cited clause in its structural scope"
    assert [row["proposal_ordinal"] for row in receipt["owner_context"]] == [2, 5]
    assert [row[0]["pdf_page"] for row in receipt["bindings"]] == [7, 7]
    owner, = receipt["owner_context"][0]["owner_context"]
    assert (owner["pdf_page"], owner["line"], owner["source_artifact_id"]) == (6, 1, "rulebook:6")
    assert owner["sha256"] == sha256(b"## Lantern").hexdigest()
    assert receipt["owner_context"][1]["owner_context"] == []
    review, = receipt["source_review"]
    assert review["id"] == bundle["id"]
    assert review["primary"]["text"] == "## Wick"
    assert review["context"][0]["text"] == "Casting: One Action."
    assert [(proof["pdf_page"], proof["line"]) for proof in [review["primary"], *review["context"]]] == [(7, 5), (6, 3)]
    pilot.main()
    assert called == ["mechanics"]
    output = tmp_path / "mechanics-page-007.json"
    output.unlink()
    pilot.main()
    assert json.loads(output.read_text()) == receipt
    assert called == ["mechanics"]
    assert receipt["pilot_route"] == route_identity(GLM_FLASH)
    arguments = sys.argv.copy()
    monkeypatch.setattr(sys, "argv", [*arguments, "--model", DEEPSEEK_FLASH])
    with pytest.raises(SystemExit, match="2"):
        pilot.main()
    assert "manifest, route, or source" in capsys.readouterr().err
    monkeypatch.setattr(sys, "argv", arguments)
    raw = output.with_suffix(".raw.json")
    saved = raw.read_text()
    raw.write_text(json.dumps({**json.loads(saved), "pilot_route": route_identity(DEEPSEEK_FLASH)}))
    output.unlink()
    with pytest.raises(SystemExit, match="2"):
        pilot.main()
    assert "cannot be resumed for these inputs" in capsys.readouterr().err
    raw.write_text(saved)
    bundle["kind"] = "changed_review_disposition"
    citations.write_text(json.dumps(manifest))
    with pytest.raises(SystemExit, match="2"):
        pilot.main()
    assert "cannot be resumed for these inputs" in capsys.readouterr().err
    assert called == ["mechanics"]
    bundle["context"][0]["sha256"] = "0" * 64
    citations.write_text(json.dumps(manifest))
    with pytest.raises(SystemExit, match="2"):
        pilot.main()
    assert "Source review span hash mismatch on PDF page 6, line 3" in capsys.readouterr().err
    assert called == ["mechanics"]
    manifest["pages"]["7"]["lines"]["1"]["owner_origin"] = [6, 1]
    citations.write_text(json.dumps(manifest))
    with pytest.raises(SystemExit, match="2"):
        pilot.main()
    assert "Malformed physical citation on PDF page 7, line 1" in capsys.readouterr().err
    assert called == ["mechanics"]


def test_physical_origin_refuses_wrong_source_identity_and_wrong_heading():
    import pytest

    from evals.rules_pilot_citations import PhysicalCitationIndex

    packets, manifest = _copied_heading_data()
    manifest["pages"]["7"]["lines"]["1"]["owner_origin"]["line"] = 3
    citations = PhysicalCitationIndex(packets, manifest, [7])
    assert citations.owner_proof(7, 1, "Lantern") == (None, "owner origin does not match the physical heading")
    manifest["pages"]["6"]["source_artifact_id"] = "another-artifact-with-identical-bytes"
    with pytest.raises(ValueError, match="source mismatch for PDF page 6"):
        PhysicalCitationIndex(packets, manifest, [7])


def test_source_review_preflights_cross_page_context_and_refuses_forged_spans():
    import pytest

    from evals.rules_pilot_citations import PhysicalCitationIndex

    packets, manifest, bundle = _review_bundle_data()
    # Remove the old copied-heading path so page 6 is reachable only via the new bundle.
    manifest["pages"]["7"]["lines"]["1"] = {"pdf_pages": [7], "structural_path": ["Lantern"]}
    assert PhysicalCitationIndex(packets, manifest, [7]).review[7][0]["context"][0]["pdf_page"] == 6
    with pytest.raises(ValueError, match="Missing physical citation input for PDF page 6"):
        PhysicalCitationIndex(packets[1:], manifest, [7])

    context = bundle["context"][0]
    context["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="Source review span hash mismatch"):
        PhysicalCitationIndex(packets, manifest, [7])
    context["start_byte"] = 0
    with pytest.raises(ValueError, match="Unproven source review span"):
        PhysicalCitationIndex(packets, manifest, [7])
    context["start_byte"] = True
    with pytest.raises(ValueError, match="Malformed source review span"):
        PhysicalCitationIndex(packets, manifest, [7])


def test_source_review_refuses_unicode_blank_or_split_codepoint():
    import pytest

    from evals.rules_pilot_citations import PhysicalCitationIndex

    packets, manifest, bundle = _review_bundle_data()
    prior = packets[0]
    start = len(prior["source_text"].encode())
    prior["source_text"] += "\N{NO-BREAK SPACE}\n"
    prior["source_sha256"] = sha256(prior["source_text"].encode()).hexdigest()
    page = manifest["pages"]["6"]
    page["source_sha256"] = prior["source_sha256"]
    page["lines"]["4"] = {"pdf_pages": [6], "structural_path": ["Lantern"]}
    blank = "\N{NO-BREAK SPACE}".encode()
    bundle["context"][0].update(line=4, start_byte=start, end_byte=start + len(blank),
                                sha256=sha256(blank).hexdigest())
    with pytest.raises(ValueError, match="Blank source review span on PDF page 6, line 4"):
        PhysicalCitationIndex(packets, manifest, [7])
    bundle["context"][0].update(end_byte=start + 1, sha256=sha256(blank[:1]).hexdigest())
    with pytest.raises(ValueError, match="Invalid UTF-8 in source review span on PDF page 6, line 4"):
        PhysicalCitationIndex(packets, manifest, [7])
