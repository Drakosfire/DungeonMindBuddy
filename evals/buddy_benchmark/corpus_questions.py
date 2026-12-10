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
SUBSETS = {
    "mirathorn-worldbuilding-gm": "mirathorn-worldbuilding",
    "c2s23-prep-read-only": "c2s23-prep",
    "c2s24-projection-retrieval": "c2s24-projection",
}
INVENTORY_ONLY = set(SUBSETS.values())
C2S23_READ_ACTIONS = {"timeline_read", "manual_corpus_read"}
C2S24_INTERACTIVE_INTENTS = {"projection_chip_node_view", "proposed_write_review", "review_friction"}

for session in (1, 2, 3, 13):
    SOURCES[f"breadcrumbs-c1s{session}"] = f"{BREADCRUMB_GOLD}/breadcrumb_query_natural_c1s{session}_v1.json"


def _questions(suite):
    owner = SUBSETS.get(suite, suite)
    source = EVALS / SOURCES[owner]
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
        if suite == "mirathorn-worldbuilding-gm":
            rows = [row for row in rows if row["audience"] == "gm"]
        elif suite == "c2s23-prep-read-only":
            rows = [row for row in rows if set(row["expected_artifact_actions"]) <= C2S23_READ_ACTIONS]
        elif suite == "c2s24-projection-retrieval":
            rows = [row for row in rows if row["intent"] not in C2S24_INTERACTIVE_INTENTS]
        id_key = "question_id" if owner in {"c1s4-prep", "c2s24-projection"} else "id"
        question_key = "prompt" if owner == "mirathorn-worldbuilding" else "question"
        prompts = [(row[id_key], row[question_key]) for row in rows]
    return prompts


def _identified_questions(suite):
    owner = SUBSETS.get(suite, suite)
    rows = [(owner + "-" + source_id.replace(":", "-"), source_id, question)
            for source_id, question in _questions(suite)]
    case_ids = [case_id for case_id, _, _ in rows]
    if not case_ids or len(set(case_ids)) != len(case_ids):
        raise ValueError(f"{suite} has no cases or repeats case identifiers")
    for case_id, _, question in rows:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", case_id) or not question.strip():
            raise ValueError(f"{suite}/{case_id} has an invalid ID or empty question")
    return rows


def cases_for(suite):
    if suite in INVENTORY_ONLY:
        raise ValueError(f"{suite} mixes audiences or actions and requires its own capture routing")
    return [{"id": case_id, "question": question} for case_id, _, question in _identified_questions(suite)]


def source_ids_for(suite):
    """Return the offline join from ordinary case IDs to the owning gold IDs."""
    return {case_id: source_id for case_id, source_id, _ in _identified_questions(suite)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    suites = SOURCES.keys() | SUBSETS.keys()
    parser.add_argument("suite", nargs="?", choices=sorted(suites), help="Suite to project. Omit to list suite sizes.")
    parser.add_argument("--source-ids", action="store_true", help="Emit the offline case-ID mapping for a suite.")
    args = parser.parse_args()
    if args.source_ids:
        if not args.suite:
            parser.error("--source-ids requires a suite")
        data = source_ids_for(args.suite)
    elif args.suite:
        if args.suite in INVENTORY_ONLY:
            parser.error(f"{args.suite} mixes audiences or actions and requires its own capture routing")
        data = cases_for(args.suite)
    else:
        data = {
            suite: {"questions": len(_identified_questions(suite)), "prompt_export": suite not in INVENTORY_ONLY}
            for suite in sorted(suites)
        }
    print(json.dumps(data, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
