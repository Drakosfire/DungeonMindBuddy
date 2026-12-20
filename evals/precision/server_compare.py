"""Compare the local server evidence path with frozen L. Run in a fresh process."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory

from evals.srd_research import policy
from rules_precision.reader import verify, digest
from rules_precision.local_worker import INPUTS, MODELS
from .verify import pinned
from .verify_l import L_SHA256
from .score_routes import read_packets

REV = "f86442bb24fed8b2b7d251b6542a64f73845bf29"
FILES = ("mpnet", "hybrid_retriever", "buddy_evidence", "ruleslawyer_helper")


def physical(chunks):
    rows = []
    inverse = defaultdict(list)
    for key, chunk in chunks.items():
        page = ", ".join(map(str, chunk["pages"]))
        if not page or len(page) > 32 or key != chunk["id"]:
            raise ValueError("Unresolvable physical location")
        row = dict(
            id=key,
            page=page,
            section=chunk.get("section") or "",
            content=chunk["content"],
            unit_type=chunk.get("unit_type", ""),
        )
        rows.append(row)
        inverse[page, row["section"][:500], row["content"]].append(key)
    return rows, inverse


def resolve(hits, inverse, rejected):
    ids = []
    for hit in hits:
        keys = inverse.get((hit["page"], hit["section"], hit["text"]), ())
        if len(keys) > 1:
            rejected.append(hit["id"])
            continue
        if not keys or keys[0] in ids:
            raise ValueError("Ambiguous or missing source identity")
        ids.append(keys[0])
    return ids


def flags(groups, ids):
    return [any(set(option) <= set(ids) for option in group) for group in groups]


def compare(queries, grade, reference, results):
    rows = {}
    for q, ref, result in zip(queries, reference, results, strict=True):
        key = q["id"]
        if key in rows or ref["id"] != key or grade[key]["question"] != q["question"]:
            raise ValueError("Misaligned question")
        groups = grade[key]["groups"]
        rows[key] = dict(
            reviewed=flags(groups, ref["ids"]),
            server=flags(groups, result or []),
            blocked=result is None,
            server_ids=result,
            reviewed_size=len(ref["ids"]),
        )
    if rows.keys() != grade.keys():
        raise ValueError("Incomplete inventory")
    return rows


def totals(rows):
    pairs = [
        (a, b) for r in rows for a, b in zip(r["reviewed"], r["server"], strict=True)
    ]
    return dict(
        questions=len(rows),
        groups=len(pairs),
        reviewed=sum(a for a, b in pairs),
        server=sum(b for a, b in pairs),
        reviewed_only=pairs.count((True, False)),
        server_only=pairs.count((False, True)),
        reviewed_complete=sum(all(r["reviewed"]) for r in rows),
        server_complete=sum(all(r["server"]) for r in rows),
        reviewed_median=median(r["reviewed_size"] for r in rows),
        server_median=median(len(r["server_ids"] or []) for r in rows),
    )


def run(plan, archive, bundle, server, output):
    gate = policy()
    bench = archive / "3B-full-srd/benchmark"
    reference = archive / "3F-precision/L/packets.jsonl"
    code = {
        name: subprocess.check_output(
            ["git", "-C", str(server), "show", f"{REV}:ruleslawyer/{name}.py"]
        )
        for name in FILES
    }
    verify(bundle, INPUTS, MODELS)
    frozen = dict(
        artifact=digest(bundle / "inputs.json"),
        vectors=digest(bundle / "passage-vectors.npy"),
        models=MODELS,
        queries=digest(bench / "queries.json"),
        evaluation=digest(bench / "evaluation.json"),
        writer="off",
        **{name: sha256(data).hexdigest() for name, data in code.items()},
    )
    actual = dict(edition="srd-521", retrieval="server-58")
    state = {}

    def construct():
        import numpy as np
        from pydantic import ValidationError

        if any(k.split(".")[0] == "ruleslawyer" for k in sys.modules):
            raise RuntimeError("Use a fresh process")
        package = Path(temp) / "ruleslawyer"
        package.mkdir()
        (package / "__init__.py").touch()
        for name, data in code.items():
            (package / (name + ".py")).write_bytes(data)
        sys.path.insert(0, temp)
        os.environ["RULESLAWYER_MPNET_SNAPSHOT"] = str(bundle / "mpnet")
        from ruleslawyer import buddy_evidence as api
        from ruleslawyer.ruleslawyer_helper import EmbeddingLoader

        for name in FILES:
            if (
                digest(Path(sys.modules["ruleslawyer." + name].__file__))
                != frozen[name]
            ):
                raise ValueError("Unexpected server module")
        rows, inverse = physical(
            pinned(bundle / "inputs.json", frozen["artifact"])["chunks"]
        )
        vectors = np.load(bundle / "passage-vectors.npy", allow_pickle=False)
        loader = EmbeddingLoader(cached_data=(rows, vectors))
        edition = api.edition_id(
            "srd",
            dict(
                metadata_sha256=frozen["artifact"], mpnet_index_sha256=frozen["vectors"]
            ),
        )

        def search(text, rejected=None):
            try:
                query = api.EvidenceQuery(question=text, book="srd", edition=edition)
            except ValidationError:
                if len(text.strip()) > 800:
                    return None
                raise
            if query.question != text:
                raise ValueError("Question changed")
            packet = api.passages(loader, query)
            if packet["edition"] != edition or len(packet["passages"]) > 12:
                raise ValueError("Unexpected server packet")
            return resolve(
                packet["passages"], inverse, [] if rejected is None else rejected
            )

        probe = "How does movement work?"
        scores = loader.retriever.retrieve(probe, top_k=12)
        refs, _ = read_packets(reference, L_SHA256)
        if any(not set(r["ids"]) <= set(c["id"] for c in rows) for r in refs):
            raise ValueError("Unknown reference passage")
        state.update(search=search, refs=refs)
        return dict(
            physical_rows=len(rows),
            reference_packets=len(refs),
            dense_scores=sum(bool(r["semantic_score"] > 0) for r in scores),
            lexical_scores=sum(bool(r["lexical_score"] > 0) for r in scores),
            table_aliases=len(loader.table_aliases),
            resolved_passages=len(search(probe)),
            limit_probe=int(search("x" * 801) is None and len(search(probe)) == 12),
        )

    with (
        TemporaryDirectory() as temp,
        gate.experiment(
            "precision-server", plan, reference, actual, frozen, construct=construct
        ) as receipt,
    ):
        queries = pinned(bench / "queries.json", frozen["queries"])
        rejected = {q["id"]: [] for q in queries}
        results = [state["search"](q["question"], rejected[q["id"]]) for q in queries]
        rows = compare(
            queries,
            pinned(bench / "evaluation.json", frozen["evaluation"]),
            state["refs"],
            results,
        )
        full = totals(list(rows.values()))
        if (
            full["questions"],
            full["groups"],
            full["reviewed"],
            full["reviewed_complete"],
        ) != (113, 440, 429, 104):
            raise ValueError("Reviewed control disagreement")
        summary = dict(
            receipt=receipt.name,
            ambiguous=sum(map(len, rejected.values())),
            affected=sum(map(bool, rejected.values())),
            full=full,
            common=totals([r for r in rows.values() if not r["blocked"]]),
        )
        with output.open("x") as f:
            json.dump(dict(summary=summary, rows=rows, rejected=rejected), f)
        print(json.dumps(summary))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "archive", "bundle", "server", "output"):
        parser.add_argument(name, type=Path)
    run(**vars(parser.parse_args()))
