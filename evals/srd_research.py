"""Guard the frozen 3B paired retrieval reproduction. No production imports."""

import argparse
import hashlib
import importlib.util
import os
from pathlib import Path
import shutil
import json
import time
import inspect
import resource

ROOT = Path(__file__).resolve().parents[1]
# This profile is valid only for the exact archived entry point and implementation.
RUNNER = "ee458a1b2ec87b40286078a8df8d3950bf22665449626d1768990a22a0d7c50f"
MODELS = "4b0a326903de2d8ed8574fc4a71997fdfec6a95d2e064fbca8fc5679913b29e6"
CODE = {
    "hybrid_models.py": "8e8bebb3716a93cb8c03756b17d5a0742bddee2b82ad5bc1dda1467af651c360",
    "hybrid_retrieval.py": "148eaa6912c530407b393826673e088fa498d22ab1c04e6dd7a61920ccd98f97",
}
INPUTS = {
    "passages.json": "4bf1bfd36cbfe53d52334a84ef84f670caf36eba217354be4a2ecc1432e27ecb",
    "auto.json": "afd7e0de89f21cc649d70d993511e3029b06c6bd43f5c74f55f0910140fb26f1",
    "gold.json": "3dd944254cd1dcd99f162bae72a165efff35c17c833c2bb843412e02b669e571",
}
PROFILE = {
    "search": "mpnet-bm25",
    "knowledge": "paired-passage-links",
    "index": "passage",
    "passages": "native-items",
    "seeds": "top-8",
    "reranking": "ettin-filter-64",
    "decomposition": "absent",
    "dependencies": "directed-bfs-2-24",
    "tables": "whole-grid",
}


def policy():
    root = os.environ.get("DUNGEON_RESEARCH_ROOT")
    if not root or not Path(root).is_absolute():
        raise ValueError("Set DUNGEON_RESEARCH_ROOT to the trusted OverMind checkout")
    path = Path(root) / "Research/preflight/gate.py"
    spec = importlib.util.spec_from_file_location("research_preflight", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify(gate, folder, pins):
    for name, expected in pins.items():
        if gate.digest(folder / name) != expected:
            raise ValueError(f"Unreviewed 3B input or implementation: {name}")


def inspect_run(gate, bundle, models):
    verify(gate, bundle, {"runner.py": RUNNER, **INPUTS})
    verify(gate, ROOT / "src/corpus", CODE)
    files = sorted(
        p
        for model in ("mpnet", "ettin")
        for p in (models / model).rglob("*")
        if p.is_file()
    )
    inventory = "".join(f"{p.relative_to(models)} {gate.digest(p)}\n" for p in files)
    if hashlib.sha256(inventory.encode()).hexdigest() != MODELS:
        raise ValueError("Model snapshot mismatch")
    return dict(
        benchmark=gate.digest(bundle / "benchmark/queries.json"),
        evaluation=gate.digest(bundle / "benchmark/evaluation.json"),
        scoring=gate.digest(bundle / "score.py"),
        crosswalk=gate.digest(bundle / "map.json"),
        writer="off",
    )


def construct(gate, bundle, models, output, frozen):
    # A fresh directory protects archived packets. No evaluation keys enter it.
    output.mkdir()
    (output / "benchmark").mkdir()
    for name in [*INPUTS, "runner.py", "benchmark/queries.json"]:
        shutil.copyfile(bundle / name, output / name)
    verify(
        gate,
        output,
        {"runner.py": RUNNER, **INPUTS, "benchmark/queries.json": frozen["benchmark"]},
    )
    os.environ.update(
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        CUDA_VISIBLE_DEVICES="",
        OMP_NUM_THREADS="2",
        MKL_NUM_THREADS="2",
        OPENBLAS_NUM_THREADS="2",
    )
    from src.corpus.hybrid_retrieval import Passage, HybridRetriever
    from src.corpus.hybrid_models import local_hybrid_retriever
    import numpy as np

    start = time.perf_counter()
    data = gate.load(output / "passages.json")
    passages = [Passage(k, v["text"], f"PDF p. {v['page']}") for k, v in data.items()]
    base = local_hybrid_retriever(
        passages, [], mpnet=models / "mpnet", ettin=models / "ettin"
    )
    state = inspect.getclosurevars(base.dense_search).nonlocals
    if state["ids"] != list(data):
        raise ValueError("Dense index order mismatch")
    from rules_precision.probes import vectors

    vectors(state["vectors"], len(data))
    np.save(output / "vectors.npy", state["vectors"])
    workers = {}
    for arm in ("gold", "auto"):
        links = gate.load(output / (arm + ".json"))["links"]
        workers[arm] = HybridRetriever(
            passages, [(i, j) for i, j, _ in links], base.dense_search, base.rerank
        )
    print("build seconds", time.perf_counter() - start, flush=True)
    probes = [measure(w, data) for w in workers.values()]
    return workers, {key: min(p[key] for p in probes) for key in probes[0]}


def measure(worker, data):
    # Exercise each arm independently. A healthy control cannot mask an empty candidate.
    for source in list(worker.links)[:8]:
        query = worker.passages[source].text.strip()[:240]
        if not query:
            continue
        from math import isfinite

        scores = tuple(worker.rerank(query, [query, "unrelated passage"]))
        if len(scores) != 2 or not all(map(isfinite, scores)) or scores[0] == scores[1]:
            raise ValueError("Inactive paired reranker")
        result = worker.retrieve(query)
        if any(h.depth for h in result.hits) and result.dense and result.lexical:
            return dict(
                dense_rows=len(result.dense),
                lexical_terms=len(result.lexical),
                linked_pairs=sum(map(len, worker.links.values())),
                rerank_scores=len(result.reranked),
                walk_probe=1,
                seed_count=sum(h.depth == 0 for h in result.hits),
                objects=len(worker.passages),
                cited_passages=sum(bool(v.citation) for v in worker.passages.values()),
                grids=sum(
                    bool(p.text.strip())
                    and any(r.startswith("#/tables/") for r in data[k]["refs"])
                    for k, p in worker.passages.items()
                ),
            )
    raise ValueError("Paired retrieval failed to reach a linked passage")


def launch(workers, output, queries):
    # Preserve the pinned runner's trial order, packet format and timing boundary.
    out = []
    for n in range(5):
        for j in range(len(queries)):
            q = queries[(j + 5 * n) % len(queries)]
            for arm in ("gold", "auto") if (n + j) % 2 == 0 else ("auto", "gold"):
                start = time.perf_counter()
                r = workers[arm].retrieve(q["question"])
                packet = "\n\n".join(
                    f"[{h.passage.citation}] {h.passage.text}" for h in r.hits
                )
                ms = (time.perf_counter() - start) * 1000
                out.append(
                    dict(
                        arm=arm,
                        id=q["id"],
                        trial=n,
                        ms=ms,
                        stages=r.milliseconds,
                        packet=packet,
                        dense=r.dense,
                        lexical=r.lexical,
                        fused=r.fused,
                        rank=r.reranked,
                        hits=[[h.passage.id, h.depth, h.via] for h in r.hits],
                    )
                )
        (output / "runs.json").write_text(json.dumps(out, ensure_ascii=False))
        print(
            n,
            len(out),
            "rss_kib",
            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            flush=True,
        )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "bundle", "models", "evidence"):
        parser.add_argument(name, type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check", action="store_true")
    action.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    gate = policy()
    models = args.models.absolute()
    if models.name != "server-bundle":
        parser.error("models must point at the frozen server-bundle")
    frozen = inspect_run(gate, args.bundle, models)
    workers = None

    def build():
        nonlocal workers
        if os.environ.get("PYTHONHASHSEED") != "0":
            raise ValueError("Start with PYTHONHASHSEED=0")
        workers, measurements = construct(
            gate, args.bundle, models, args.output, frozen
        )
        return measurements

    with gate.experiment(
        "srd-retrieval",
        args.plan,
        args.evidence,
        PROFILE,
        frozen,
        check=args.check,
        construct=build,
    ) as receipt:
        if args.check:
            print("Plan only. Construction has not been verified.")
            return
        print("Preflight receipt", receipt)
        launch(workers, args.output, gate.load(args.output / "benchmark/queries.json"))


if __name__ == "__main__":
    main()
