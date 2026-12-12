from __future__ import annotations

import copy

import pytest

from contracts.schema_validation import list_validation_failures, validate_instance, validate_many
from ingestion.source_anchor import hash_source_bytes
from tests.evals.scenario_utils import ROOT, load_json, load_manifest, scenario_paths


EXAMPLES = ROOT / "schemas" / "v0.1" / "examples"


@pytest.mark.parametrize("example", sorted(EXAMPLES.glob("*.example.json")), ids=lambda path: path.name)
def test_minimal_example_matches_contract(example) -> None:
    validate_instance(load_json(example), example.name.replace(".example.json", ".schema.json"))


def test_placeholder_evidence_does_not_claim_a_verified_source() -> None:
    row = load_json(EXAMPLES / "evidence_unit.example.json")
    anchor, = row["source_anchors"]
    assert anchor["source_type"] == "legacy_unanchored"
    assert anchor["content_hash"] == hash_source_bytes(row["text"].encode("utf-8"))


def test_scenario_inputs_validate_against_contracts() -> None:
    manifest = load_manifest()
    for scenario in manifest["scenarios"]:
        paths = scenario_paths(scenario["id"])
        validate_many(load_json(paths["evidence_units"]), "evidence_unit.schema.json")
        validate_many(load_json(paths["facts"]), "fact.schema.json")
        validate_many(load_json(paths["conflicts"]), "conflict.schema.json")
        validate_many(load_json(paths["canon_decisions"]), "canon_decision.schema.json")


def test_list_validation_failures_returns_indices() -> None:
    manifest = load_manifest()
    paths = scenario_paths(manifest["scenarios"][0]["id"])
    evidence = load_json(paths["evidence_units"])
    invalid = copy.deepcopy(evidence[0])
    invalid["canon_layer"] = "campaign"
    invalid["campaign_id"] = None
    bad = list_validation_failures([evidence[0], invalid], "evidence_unit.schema.json")
    assert len(bad) == 1
    assert bad[0][0] == 1


def test_campaign_evidence_requires_campaign_id() -> None:
    manifest = load_manifest()
    paths = scenario_paths(manifest["scenarios"][0]["id"])
    evidence = load_json(paths["evidence_units"])
    invalid = copy.deepcopy(evidence[0])
    invalid["canon_layer"] = "campaign"
    invalid["campaign_id"] = None
    with pytest.raises(Exception):
        validate_many([invalid], "evidence_unit.schema.json")

