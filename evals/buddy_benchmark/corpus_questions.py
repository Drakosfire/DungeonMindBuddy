"""Project existing corpus benchmark prompts into ordinary capture cases.

Gold remains in the owning suites. Output contains only case IDs and questions.
"""
import argparse
import json
from pathlib import Path
import re

EVALS = Path(__file__).resolve().parents[1]
BREADCRUMB_GOLD = "sentence_routing_retrieval_falsification/gold"
CAMPAIGN_2 = "c2_live_prep/benchmarks"
SOURCES = {
    "longmont-c1-qa": "graph_benchmark_gold/qa/longmont-c1/sessions-01-10-v1.md",
    "mirathorn-council": "mirathorn_vertical_slice/gold/gold_questions.json",
    "mirathorn-worldbuilding": "graph_memory_layer/examples/mirathorn_worldbuilding_query_gold_v1/gold.json",
    "c1s4-prep": "c1s4_preplanning_vertical_slice/gold/c1s4_beat_question_targets.json",
    "c2s23-prep": f"{CAMPAIGN_2}/c2s23_dogfood_questions.seed.json",
    "c2s23-hub-world": f"{CAMPAIGN_2}/c2s23_hub_world_questions.seed.json",
    "c2s24-projection": "graph_memory_layer/examples/session_24_manual_projection_dogfood/session_24_projection_questions.json",
    "breadcrumbs-c2s20": f"{BREADCRUMB_GOLD}/breadcrumb_query_natural_v1.json",
}
for session in (1, 2, 3, 13):
    SOURCES[f"breadcrumbs-c1s{session}"] = f"{BREADCRUMB_GOLD}/breadcrumb_query_natural_c1s{session}_v1.json"


def cases_for(suite):
    source = EVALS / SOURCES[suite]
    if suite == "longmont-c1-qa":
        text = source.read_text()
        prompts = []
        for case_id, section in re.findall(r"^## (Q[0-9]+) — [^\n]+\n(.*?)(?=^## |\Z)", text, re.M | re.S):
            _, separator, remainder = section.partition("**Question**\n")
            question, gold_marker, _ = remainder.partition("**Gold answer**")
            if not separator or not gold_marker:
                raise ValueError(f"{suite}/{case_id} needs explicit question and gold headings")
            prompts.append((case_id, question.strip()))
        declared = re.search(r"^\*\*Question count:\*\* ([0-9]+)$", text, re.M)
        if declared is None or len(prompts) != int(declared[1]):
            raise ValueError(f"{suite} question count differs from its declaration")
    else:
        data = json.loads(source.read_text())
        if suite == "c1s4-prep":
            from evals.c1s4_preplanning_vertical_slice.beat_question_answer_harness import (
                is_planner_facing_question,
                iter_target_questions,
            )

            rows = [
                question for question in iter_target_questions(data)
                if is_planner_facing_question(question, retrieval_mode="prior_only")
            ]
        elif suite == "mirathorn-council":
            rows = data
        elif suite.startswith("breadcrumbs-"):
            rows = data["scenarios"]
        else:
            rows = data["questions"]
        id_key = "question_id" if suite in {"c1s4-prep", "c2s24-projection"} else "id"
        question_key = "prompt" if suite == "mirathorn-worldbuilding" else "question"
        prompts = [(row[id_key], row[question_key]) for row in rows]
    if suite == "c2s24-projection":
        prompts = [(case_id.replace(":", "-"), question) for case_id, question in prompts]
    case_ids = [case_id for case_id, _ in prompts]
    if not case_ids or len(set(case_ids)) != len(case_ids):
        raise ValueError(f"{suite} has no cases or repeats case identifiers")
    for case_id, question in prompts:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", case_id) or not question.strip():
            raise ValueError(f"{suite}/{case_id} has an invalid ID or empty question")
    return [{"id": f"{suite}-{case_id}", "question": question} for case_id, question in prompts]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", nargs="?", choices=SOURCES, help="Suite to project. Omit to list suite sizes.")
    args = parser.parse_args()
    data = cases_for(args.suite) if args.suite else {suite: len(cases_for(suite)) for suite in SOURCES}
    print(json.dumps(data, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
