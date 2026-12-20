"""Run a hash-verified, offline control in a fresh process."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import time
import sys

from evals.srd_research import MODELS, policy, verify

CONTROL = {
    "inputs.json": "fa4a8eca6836ff5522c659141be3fc81b7ba65049cf803cd262da8439c74f02c",
    "claim-vectors-de2ab44.npy": "43ab917fe49514c38582a3ed0652678a379dcbfd68d04ea9ed73f71394171a56",
    "passage-vectors.npy": "c0d5074cd32d9a143e3dd6cf1ac14855d59dad71736f12fb289f49fe2818d925",
}
PROFILE = {
    "search": "mpnet-bm25",
    "knowledge": "reviewed-claims",
    "index": "passage-and-claim",
    "passages": "historical",
    "seeds": "protected",
    "reranking": "ettin-residual",
    "decomposition": "subqueries",
    "dependencies": "typed-followups",
    "tables": "row-and-governing-prose",
}


def query_snapshot(path):
    data = path.read_bytes()
    return hashlib.sha256(data).hexdigest(), json.loads(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "fixture", "benchmark", "evidence", "output"):
        parser.add_argument(name, type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--arm", choices=list("BCDEFGHIJK"))
    modes.add_argument(
        "--without-srd-routes",
        action="store_true",
        help="Reviewed Precision without the five SRD routes (B packets as evidence)",
    )
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--control", type=Path)
    parser.add_argument(
        "--probe-only",
        action="store_true",
        help="Construct and verify the worker without running benchmark queries",
    )
    args = parser.parse_args()
    if os.environ.get("PYTHONHASHSEED") != "0":
        parser.error("Use PYTHONHASHSEED=0 for reproducible lexical ties")
    if args.output.exists():
        parser.error("Use a new output directory")
    gate = policy()
    root = args.fixture.resolve()
    family = "srd-retrieval"
    actual = PROFILE
    if args.without_srd_routes:
        family = "precision-reviewed-routes"
        actual = dict(PROFILE, dependencies="typed-without-srd-routes")
        if gate.load(args.plan)["mode"] != "ablation":
            parser.error("The reviewed route bundle requires ablation mode")
    if args.arm:
        from .comparison import prepare, profile

        if not args.control or (args.arm != "B" and not args.cache):
            parser.error("Comparison requires a verified control and saved claim cache")
        from .verify import check_control

        check_control(args.control, args.benchmark, args.evidence, args.arm)
        actual = profile(args.arm)
    else:
        verify(gate, root, CONTROL)
    files = sorted(
        p
        for model in ("mpnet", "ettin")
        for p in (root / model).rglob("*")
        if p.is_file()
    )
    inventory = "".join(f"{p.relative_to(root)} {gate.digest(p)}\n" for p in files)
    if hashlib.sha256(inventory.encode()).hexdigest() != MODELS:
        raise ValueError("Model snapshot mismatch")
    b = args.benchmark
    digest, queries = query_snapshot(b / "benchmark/queries.json")
    frozen = dict(
        benchmark=digest,
        evaluation=gate.digest(b / "benchmark/evaluation.json"),
        scoring=gate.digest(b / "score.py"),
        crosswalk=gate.digest(b / "map.json"),
        writer="off",
    )

    def construct():
        nonlocal setup, init, search
        if "rules_precision.snapshot" in sys.modules:
            raise RuntimeError("Run each arm in a fresh process")
        args.output.mkdir()
        start = time.perf_counter()
        corpus = (
            prepare(gate, args.arm, root, b, args.cache, args.output / "snapshot")
            if args.arm
            else root
        )
        setup = time.perf_counter() - start
        os.environ.update(
            PRECISION_INPUT=str(corpus),
            PRECISION_MPNET=str(root / "mpnet"),
            PRECISION_ETTIN=str(root / "ettin"),
            HF_HUB_OFFLINE="1",
            TRANSFORMERS_OFFLINE="1",
            CUDA_VISIBLE_DEVICES="",
        )
        start = time.perf_counter()
        if args.without_srd_routes:
            from rules_precision.snapshot import bundle

            bundle["without_srd_routes"] = True

        from rules_precision import pipeline
        from . import probes

        search = pipeline.search

        init = time.perf_counter() - start
        observed = probes.measure()
        if args.without_srd_routes:
            observed.update(probes.route_counts(pipeline))
        print(json.dumps(observed), flush=True)
        return observed

    setup = init = search = None
    with gate.experiment(
        family, args.plan, args.evidence, actual, frozen, construct=construct
    ) as receipt:
        print("Verified", receipt, flush=True)
        if args.probe_only:
            return
        started = time.perf_counter()
        with (args.output / "packets.jsonl").open("x") as stream:
            for j, q in enumerate(queries, 1):
                row = search(q["question"])
                print(json.dumps(dict(id=q["id"], **row)), file=stream, flush=True)
                if j % 10 == 0:
                    print(j, flush=True)
        (args.output / "summary.json").write_text(
            json.dumps(
                dict(
                    count=j,
                    load=init,
                    prepare=setup,
                    arm="L" if args.without_srd_routes else args.arm or "A",
                    elapsed=init + time.perf_counter() - started,
                    writer_calls=0,
                    receipt=receipt.name,
                )
            )
        )


if __name__ == "__main__":
    main()
