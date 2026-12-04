"""Prepare and settle host-only source review tasks from mechanics receipts."""

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path

from evals.rules_pilot_citations import PhysicalCitationIndex
from evals.rules_pilot_mechanics import publish_receipt


def _canonical(value):
    return json.dumps(value, sort_keys=True)


def _decode(raw):
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate review JSON key: {key}")
            result[key] = value
        return result

    return json.loads(raw, object_pairs_hook=unique_object)


def _receipt(raw):
    value = _decode(raw)
    if not isinstance(value, dict):
        raise ValueError("Malformed mechanics receipt")
    proposals = value.get("proposals")
    elapsed = value.get("elapsed_s")
    if (not isinstance(proposals, dict) or not isinstance(proposals.get("rules"), list)
            or not isinstance(value.get("model"), str) or not value["model"]
            or type(elapsed) not in (int, float) or elapsed < 0
            or (type(elapsed) is float and not math.isfinite(elapsed))
            or not isinstance(value.get("usage"), dict) or not isinstance(value.get("rejected"), list)
            or not isinstance(value.get("bindings"), list)
            or not isinstance(value.get("owner_context"), list)
            or not len(value["bindings"]) == len(value["owner_context"]) == len(proposals["rules"])):
        raise ValueError("Expected a final mechanics receipt with physical citation context")
    return value


def prepare_queue(packets, manifest_bytes, receipt_bytes):
    """Verify receipts against original source and materialize page-scoped tasks."""
    if (not isinstance(packets, list) or any(
            not isinstance(packet, dict) or type(packet.get("pdf_page")) is not int
            or any(not isinstance(packet.get(k), str)
                   for k in ("source_text", "source_sha256", "source_artifact_id"))
            for packet in packets)):
        raise ValueError("Malformed review source packets")
    receipts = [_receipt(raw) for raw in receipt_bytes]
    selected = [receipt.get("page") for receipt in receipts]
    if (not selected or any(type(page) is not int or page < 1 for page in selected)
            or len(set(selected)) != len(selected)):
        raise ValueError("Review needs exactly one mechanics receipt per selected physical page")
    index = PhysicalCitationIndex(packets, _decode(manifest_bytes), selected)
    manifest_sha = sha256(manifest_bytes).hexdigest()
    receipt_digests = {page: sha256(raw).hexdigest()
                       for page, raw in zip(selected, receipt_bytes, strict=True)}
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
        if _canonical(receipt.get("source_review", [])) != _canonical(review):
            raise ValueError(f"Review receipt spans differ from physical source for PDF page {page}")
        tasks.extend({"task_id": f"{page}:{bundle['id']}", **bundle} for bundle in review)
    return {
        "schema": "buddy_rules_source_review_queue_v1",
        "manifest_sha256": manifest_sha,
        "receipt_sha256": {str(page): receipt_digests[page] for page in sorted(selected)},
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
            _decode(args.packets.read_bytes()), args.physical_citations.read_bytes(),
            [path.read_bytes() for path in args.receipt],
        )
        if args.action == "apply":
            if not args.queue or not args.decisions:
                raise ValueError("Applying a review requires --queue and --decisions")
            raw = args.queue.read_bytes()
            if _canonical(_decode(raw)) != _canonical(queue):
                raise ValueError("Review queue no longer matches the source and receipts")
            result = apply_decisions(queue, sha256(raw).hexdigest(), _decode(args.decisions.read_bytes()))
        else:
            if args.queue or args.decisions:
                raise ValueError("Preparing a review does not take --queue or --decisions")
            result = queue
        if args.output.exists():
            if _canonical(_decode(args.output.read_bytes())) != _canonical(result):
                raise ValueError("Existing review output differs. Use a fresh output file.")
        else:
            publish_receipt(args.output, result)
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
