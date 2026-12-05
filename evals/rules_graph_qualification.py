"""Replay the qualified rules pilot or stage a new, unreviewed batch."""

import argparse
import fcntl
from hashlib import sha256
import json
from pathlib import Path
from shutil import copyfile
import sys
from unittest.mock import patch

from evals import rules_pilot_graph as graph
from evals import rules_pilot_mechanics as mechanics
from evals import rules_pilot_review as review
from evals.rules_pilot_spend import route_identity

MANIFEST = Path(__file__).with_suffix(".json")


def read(path):
    return json.loads(path.read_bytes())


def verify(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Fingerprint mismatch for {path}")


def invoke(module, arguments):
    with patch.object(sys, "argv", [module.__name__, *map(str, arguments)]):
        module.main()


def no_dispatch(*args, **kwargs):
    raise RuntimeError("Offline replay attempted a provider call")


def run_batch(args, route, pages, *, replay_frozen_graphs=False):
    common = ["--packets", args.packets, "--arm", "candidate", "--ledger",
              args.output / "spend.sqlite", "--no-cap", "--model", route["model"],
              "--input-tokens-ceiling", 1_048_576, "--input-rate", 36, "--output-rate", 82]
    graph_dir = args.output / "graph"
    mechanics_dir = args.output / "mechanics"
    review_args = ["prepare", "--packets", args.packets, "--physical-citations",
                   args.citations, "--output", args.output / "review-queue.json"]
    for page in pages:
        graph_receipt = graph_dir / "initial" / f"page-{page:03}.json"
        mechanics_receipt = mechanics_dir / f"mechanics-page-{page:03}-explicit-branches.json"
        if graph_receipt.with_suffix(".provider.jsonl").exists() and (
            not graph_receipt.exists() or read(graph_receipt)["status"] != "reviewable"
        ):
            raise ValueError(f"Reconcile the earlier graph dispatch for page {page} before resuming")
        if mechanics_receipt.with_suffix(".provider.jsonl").exists() and not (
            mechanics_receipt.exists() or mechanics_receipt.with_suffix(".raw.json").exists()
        ):
            raise ValueError(f"Reconcile the earlier mechanics dispatch for page {page} before resuming")
        if not replay_frozen_graphs:
            invoke(graph, [*common, "--output", graph_dir, "--page", page])
        if read(graph_receipt)["status"] != "reviewable":
            raise ValueError(f"Reviewable graph missing for page {page}: {graph_receipt}")
        invoke(mechanics, [*common, "--output", mechanics_dir, "--graph-dir",
                           graph_dir / "initial", "--stage", "mechanics", "--explicit-branches",
                           "--physical-citations", args.citations, page])
        review_args.extend(["--receipt", mechanics_receipt])
    invoke(review, review_args)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packets", type=Path, required=True)
    parser.add_argument("--citations", type=Path, required=True)
    parser.add_argument("--docling-export", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--replay", type=Path, help="Directory containing the frozen staging receipts")
    mode.add_argument("--batch", type=Path, help="Reserved batch JSON with a list of physical pages")
    args = parser.parse_args()
    manifest = read(MANIFEST)
    for name, digest in manifest["entry_points"].items():
        verify(MANIFEST.parent.parent / name, digest)
    route = manifest["route"]
    if route_identity(route["model"]) != route or graph.PROFILE.qualified_id != manifest["graph_profile"]:
        raise ValueError("The extraction profile or provider route differs from staging")
    for label, path in (("packets", args.packets), ("citations", args.citations),
                        ("docling_export", args.docling_export)):
        verify(path, manifest["inputs"][label])
    if args.replay is None:
        batch = read(args.batch)
        pages = batch["pages"]
        if not pages or any(type(page) is not int or not 1 <= page <= 364 for page in pages):
            raise ValueError("The batch must list physical SRD pages")
        if len(set(pages)) != len(pages):
            raise ValueError("The batch lists duplicate pages")
        focal_pages = batch["focal_pages"]
        if not focal_pages or any(type(page) is not int or page not in pages for page in focal_pages):
            raise ValueError("The reserved focal pages must be part of the batch")
        if len(set(focal_pages)) != len(focal_pages):
            raise ValueError("The batch lists duplicate focal pages")
        if set(focal_pages).intersection(manifest["staging_pages"]):
            raise ValueError("A staging fixture cannot be a qualification focal page")
        mechanics.PhysicalCitationIndex(read(args.packets), read(args.citations), pages)
        identity = {
            "manifest_sha256": sha256(MANIFEST.read_bytes()).hexdigest(),
            "batch_sha256": sha256(args.batch.read_bytes()).hexdigest(),
        }
        marker = args.output / "qualification-inputs.json"
        lock_path = args.output / ".qualification.lock"
        args.output.mkdir(parents=True, exist_ok=True)
        with lock_path.open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise ValueError("Another process is running this qualification") from error
            if marker.exists():
                if read(marker) != identity:
                    raise ValueError("The output belongs to a different qualification batch")
            else:
                if any(path != lock_path for path in args.output.iterdir()):
                    raise ValueError("Use a fresh output directory for a new qualification batch")
                pending = marker.with_suffix(".pending")
                pending.write_text(json.dumps(identity))
                pending.replace(marker)
            run_batch(args, route, pages)
        return

    args.output.mkdir(parents=True, exist_ok=False)
    for name, digest in manifest["receipts"].items():
        verify(args.replay / name, digest)
        if name.startswith("graph/") or name.endswith(".raw.json"):
            destination = args.output / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            copyfile(args.replay / name, destination)
    with patch.object(graph, "pilot_runner", no_dispatch), patch.object(mechanics, "pilot_runner", no_dispatch):
        run_batch(args, route, manifest["staging_pages"], replay_frozen_graphs=True)
    for name, digest in manifest["receipts"].items():
        verify(args.output / name, digest)
    print(f"Verified {len(manifest['staging_pages'])} staging pages with dispatch disabled")


if __name__ == "__main__":
    main()
