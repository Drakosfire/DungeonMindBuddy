"""Single-edition Precision L bootstrap. No benchmark or evaluator inputs."""

import hashlib
import os
from pathlib import Path
import sys

from . import probes


REQUIRED = frozenset(
    """
dense_rows lexical_terms claim_rows bound_claims objects seed_owners
cited_passages subqueries rerank_scores grids headers rows typed_edges
mechanics_links walk_probe role_links reviewed_routes_retained srd_routes_excluded
""".split()
)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(root, inputs, models):
    required = {"inputs.json", "claim-vectors-de2ab44.npy", "passage-vectors.npy"}
    if set(inputs) != required or any(
        digest(root / name) != inputs[name] for name in required
    ):
        raise ValueError("Reader snapshot mismatch")
    files = sorted(
        p
        for folder in ("mpnet", "ettin")
        for p in (root / folder).rglob("*")
        if p.is_file()
    )
    inventory = "".join(f"{p.relative_to(root)} {digest(p)}\n" for p in files)
    if not files or hashlib.sha256(inventory.encode()).hexdigest() != models:
        raise ValueError("Reader model inventory mismatch")


def select_reviewed(bundle):
    # Mixed research arms may load other indexes (notably search.npy).
    if set(bundle) != {"source", "chunks", "objects", "supports", "owners", "adjacent"}:
        raise ValueError("Unexpected reviewed snapshot fields")
    bundle["without_srd_routes"] = True


def require_ready(counts):
    inactive = sorted(
        k for k in REQUIRED if type(counts.get(k)) is not int or counts[k] <= 0
    )
    if inactive:
        raise ValueError("Missing Precision capabilities: " + ", ".join(inactive))


def open_reviewed(root: Path, inputs, models):
    """Use only trusted read-only mounts and operator-pinned digests.

    A failed startup retires the process. The caller serializes all queries.
    """
    if "rules_precision.snapshot" in sys.modules:
        raise RuntimeError("Use a fresh process per edition")
    if os.environ.get("PYTHONHASHSEED") != "0" or sys.flags.hash_randomization:
        raise RuntimeError("Set PYTHONHASHSEED=0 before launching the worker")
    root = root.resolve(strict=True)
    verify(root, inputs, models)
    os.environ.update(
        PRECISION_INPUT=str(root),
        PRECISION_MPNET=str(root / "mpnet"),
        PRECISION_ETTIN=str(root / "ettin"),
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        CUDA_VISIBLE_DEVICES="",
    )
    from .snapshot import bundle

    # Set before the first import of core and its static indexes.
    select_reviewed(bundle)
    from . import pipeline

    counts = probes.measure()
    counts.update(probes.route_counts(pipeline))
    require_ready(counts)
    return pipeline.search, counts
