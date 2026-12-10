import json

import pytest

from evals.buddy_benchmark.corpus_questions import INVENTORY_ONLY, SOURCES, SUBSETS, cases_for, source_ids_for
from evals.buddy_benchmark.workflow import load_manifest


def test_corpus_suites_project_only_case_ids_and_questions(tmp_path):
    cases = [case for suite in (SOURCES.keys() - INVENTORY_ONLY) | SUBSETS.keys() for case in cases_for(suite)]
    assert all(set(case) == {"id", "question"} for case in cases)
    path = tmp_path / "cases.json"
    path.write_text(json.dumps({"schema": "dmb_ordinary_benchmark_v1", "cases": cases}))
    manifest, _ = load_manifest(path)
    assert manifest["cases"] == cases


def test_longmont_qa_extracts_questions_without_gold():
    cases = cases_for("longmont-c1-qa")
    assert len(cases) == 16
    assert cases[0] == {
        "id": "longmont-c1-qa-Q01",
        "question": "What did the party's arcana check reveal about the strange meat found beneath the guardhouse?",
    }


def test_c1s4_keeps_planner_meta_questions_and_excludes_evaluator_control():
    cases = cases_for("c1s4-prep")
    assert len(cases) == 37
    assert any(case["id"].startswith("c1s4-prep-q38_") for case in cases)
    assert not any(case["id"].startswith("c1s4-prep-q35_") for case in cases)



@pytest.mark.parametrize("suite", sorted(INVENTORY_ONLY))
def test_mixed_suite_cannot_export_to_one_ordinary_capture(suite):
    with pytest.raises(ValueError, match="requires its own capture routing"):
        cases_for(suite)


def test_normalized_case_identifier_joins_original_gold_identifier():
    mapping = source_ids_for("c2s24-projection-retrieval")
    assert mapping["c2s24-projection-q-s24-opening-state"] == "q:s24-opening-state"
    assert mapping.keys() == {case["id"] for case in cases_for("c2s24-projection-retrieval")}

def test_export_subsets_have_expected_audience_and_action_boundaries():
    gm = source_ids_for("mirathorn-worldbuilding-gm")
    assert len(gm) == 9
    assert "q_thalia_player_safe_stance" not in gm.values()
    prep = source_ids_for("c2s23-prep-read-only")
    assert set(prep.values()) == {"xsession-01", "xsession-03", "npc-03", "auth-02", "auth-04"}
    projection = source_ids_for("c2s24-projection-retrieval")
    assert len(projection) == 20
    assert not any("-chip-" in source_id for source_id in projection.values())
    assert not {"q:s24-proposed-writes", "q:s24-high-risk"} & set(projection.values())
