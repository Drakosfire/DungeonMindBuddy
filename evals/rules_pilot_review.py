"""Prepare and settle host-only source review tasks from mechanics receipts."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from evals.rules_pilot_citations import PhysicalCitationIndex
from evals.rules_pilot_mechanics import publish_receipt


def prepare_queue(packets, manifest_bytes, receipts):
    """Verify receipts against original source and materialize page-scoped tasks."""
    if any(not isinstance(receipt, dict) for receipt in receipts):
        raise ValueError("Malformed mechanics receipt")
    selected = [receipt.get("page") for receipt in receipts]
    if (not selected or any(type(page) is not int or page < 1 for page in selected)
            or len(set(selected)) != len(selected)):
        raise ValueError("Review needs exactly one mechanics receipt per selected physical page")
    index = PhysicalCitationIndex(packets, json.loads(manifest_bytes), selected)
    manifest_sha = sha256(manifest_bytes).hexdigest()
    tasks = []
    for receipt in sorted(receipts, key=lambda row: row["page"]):
        page = receipt["page"]
        source, _ = index.pages[page]
        expected = {
            "manifest_sha256": manifest_sha,
            "source_sha256": source["source_sha256"],
            "source_artifact_id": source["source_artifact_id"],
        }
        if receipt.get("physical_citation_input") != expected:
            raise ValueError(f"Review receipt source or manifest mismatch for PDF page {page}")
        review = index.review[page]
        if json.dumps(receipt.get("source_review", []), sort_keys=True) != json.dumps(review, sort_keys=True):
            raise ValueError(f"Review receipt spans differ from physical source for PDF page {page}")
        tasks.extend({"task_id": f"{page}:{bundle['id']}", **bundle} for bundle in review)
    return {
        "schema": "buddy_rules_source_review_queue_v1",
        "manifest_sha256": manifest_sha,
        "selected_pages": sorted(selected),
        "tasks": tasks,
    }


def apply_decisions(queue, queue_sha, decisions):
    """Record sourced assertions and keep all unresolved work visible."""
    if (not isinstance(decisions, dict) or decisions.get("queue_sha256") != queue_sha
            or not isinstance(decisions.get("decisions"), list)):
        raise ValueError("Review decisions must reference the current queue digest")
    tasks = {task["task_id"]: task for task in queue["tasks"]}
    by_task = {}
    for decision in decisions["decisions"]:
        if (not isinstance(decision, dict) or not isinstance(decision.get("task_id"), str)
                or decision["task_id"] not in tasks or decision["task_id"] in by_task):
            raise ValueError("Review decision names a duplicate or unknown task")
        outcome = decision.get("outcome")
        if (outcome not in ("preserve", "reject", "needs_context")
                or not isinstance(decision.get("reason"), str) or not decision["reason"].strip()):
            raise ValueError("Review decision requires an outcome and a reason")
        claim = decision.get("claim")
        if outcome == "preserve" and (not isinstance(claim, str) or not claim.strip()):
            raise ValueError("Preserving a rule requires the reviewer's sourced claim")
        by_task[decision["task_id"]] = {
            "outcome": outcome, "reason": decision["reason"],
            **({"claim": claim} if outcome == "preserve" else {}),
        }
    return {
        "schema": "buddy_rules_source_review_decisions_v1",
        "queue_sha256": queue_sha,
        "reviewed_source": [
            {**task, **by_task[task_id]} for task_id, task in tasks.items()
            if task_id in by_task and by_task[task_id]["outcome"] == "preserve"
        ],
        "rejected": [
            {**task, **by_task[task_id]} for task_id, task in tasks.items()
            if task_id in by_task and by_task[task_id]["outcome"] == "reject"
        ],
        "unresolved": [
            {**task, **by_task.get(task_id, {"outcome": "pending"})} for task_id, task in tasks.items()
            if task_id not in by_task or by_task[task_id]["outcome"] == "needs_context"
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "apply"))
    parser.add_argument("--packets", type=Path, required=True)
    parser.add_argument("--physical-citations", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True, action="append")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--queue", type=Path)
    parser.add_argument("--decisions", type=Path)
    args = parser.parse_args()
    try:
        queue = prepare_queue(
            json.loads(args.packets.read_bytes()), args.physical_citations.read_bytes(),
            [json.loads(path.read_bytes()) for path in args.receipt],
        )
        if args.action == "apply":
            if not args.queue or not args.decisions:
                raise ValueError("Applying a review requires --queue and --decisions")
            raw = args.queue.read_bytes()
            if json.loads(raw) != queue:
                raise ValueError("Review queue no longer matches the source and receipts")
            result = apply_decisions(queue, sha256(raw).hexdigest(), json.loads(args.decisions.read_bytes()))
        else:
            if args.queue or args.decisions:
                raise ValueError("Preparing a review does not take --queue or --decisions")
            result = queue
        if args.output.exists():
            if json.loads(args.output.read_bytes()) != result:
                raise ValueError("Existing review output differs. Use a fresh output file.")
        else:
            publish_receipt(args.output, result)
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
