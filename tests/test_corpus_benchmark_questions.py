import json

from evals.buddy_benchmark.corpus_questions import SOURCES, cases_for
from evals.buddy_benchmark.workflow import load_manifest


def test_corpus_suites_project_only_case_ids_and_questions(tmp_path):
    cases = [case for suite in SOURCES for case in cases_for(suite)]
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
