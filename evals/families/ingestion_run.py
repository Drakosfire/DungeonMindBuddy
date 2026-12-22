"""Registered B08 reader. Run by absolute path from the clean pinned shipment."""

import argparse
from collections import Counter
from importlib.metadata import version
import json
import os
from pathlib import Path
import sys
from time import monotonic_ns
from uuid import uuid5, NAMESPACE_URL

import evals.families
from evals import srd_research
from evals.buddy_benchmark.artifacts import immutable_save as save

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    evals.families.__path__ = [str(HERE)]
from evals.families import (  # noqa: E402
    ingestion_control as control,
    ingestion_pages as pages,
    ingestion_publication as publication,
    ingestion_wire as wire,
)
from evals.families.inventory import require  # noqa: E402

FAMILY = "buddy-mirathorn-publication-674202b"
EVIDENCE = HERE / "ingestion-control-2026-12-21.md"
SCHEMAS = ["20261220_0293", "0029_deletion_decision"]
COUNTS = dict(databases=2, pages=2, reader=1, verified_inputs=2)


def registration(gate):
    from graph_memory.extraction.category_candidate_graph_extractor import (
        resolve_category_graph_model,
    )
    from graph_memory.extraction.worldbuilding_extraction_profile import (
        WORLDBUILDING_PROFILE as profile,
    )

    control.clean()
    require(
        Path(srd_research.__file__).resolve() == Path.cwd() / "evals/srd_research.py"
        and all(
            Path(m.__file__).resolve().parent == HERE
            for m in (control, pages, publication, wire)
        ),
        "B08 module provenance",
    )
    require(
        sys.version_info[:3] == (3, 13, 12)
        and sys.dont_write_bytecode
        and resolve_category_graph_model(None) == wire.MODEL
        and [x.pass_id for x in (*profile.node_passes, profile.edge_pass)]
        == [p + "_pass" for p in wire.PASSES]
        and profile.edge_review_pass is None,
        "B08 product profile",
    )
    actual = dict(
        reader=control.git("rev-parse", "HEAD:apps"),
        source=control.git("rev-parse", "HEAD:src"),
        model=wire.MODEL,
    )
    frozen = dict(
        product=control.PRODUCT,
        files={
            f.name: gate.digest(f)
            for f in [
                Path(__file__).resolve(),
                *(
                    HERE / (m + ".py")
                    for m in (
                        "ingestion_control",
                        "ingestion_pages",
                        "ingestion_publication",
                        "ingestion_wire",
                        "inventory",
                    )
                ),
            ]
        },
        python=gate.digest(sys.executable),
        lock=gate.digest("uv.lock"),
        dependencies={
            n: version(n) for n in ("openai", "httpx", "httpx2", "psycopg", "pydantic")
        },
        schemas=SCHEMAS,
        manifest=pages.MANIFEST,
        inputs=[r["digest"] for r in pages.inputs()],
        profile=[profile.profile_id, profile.profile_version],
        passes=list(wire.PASSES),
        grounding_batches=wire.MAX_BATCHES,
        claims_per_batch=12,
        attempts_per_page=1,
        endpoint=wire.URL,
        mode="local_operator",
    )
    common = dict(
        baseline="B08-Mirathorn-control-674202b",
        evidence_sha256=gate.digest(EVIDENCE),
        freeze=frozen,
    )
    base = dict(actual, reader="seeded-control", model="absent")
    entry = dict(
        common,
        known=[],
        capabilities=base,
        construction={
            "source": {actual["source"]: ["verified_inputs"]},
            "reader": {
                base["reader"]: ["verified_inputs"],
                actual["reader"]: ["databases", "pages"],
            },
            "model": {"absent": [], actual["model"]: ["reader"]},
        },
    )
    require(
        gate.requirements(entry, base) == {"verified_inputs"},
        "B08 seeded construction checks",
    )
    require(
        set(gate.requirements(entry, actual)) == set(COUNTS), "B08 construction checks"
    )
    plan = dict(
        common,
        mode="ablation",
        inherit=["source"],
        changes={
            "reader": dict(
                to=actual["reader"],
                why="Run both saved pages through the original automatic reader and reopen graph assertions.",
            ),
            "model": dict(
                to=actual["model"],
                why="Measure actual category extraction and source assessment.",
            ),
        },
        question="Which published assertions reopen against their exact source revision?",
        prior_work="The deterministic control passed with two fallback texts and no exact stored line spans.",
        decision="Report per-page scope, failures and exact support independently of seeded gates.",
        success="Finished current jobs with complete journals and exact links for every new assertion. Identity reuse earns no assertion credit.",
    )
    return actual, frozen, entry, plan


def extraction_check(extracted, calls, settled, error):
    doc = extracted["document"]
    same = (
        doc["campaign_id"] == extracted["campaign"]
        and doc["session_id"] == extracted["session"]
        and doc["source_artifact_ids"] == [extracted["artifact"]]
    )
    require(
        (not settled or same)
        and (
            error is None
            or (
                not settled
                and error == "candidate_document_scope_mismatch"
                and not same
            )
        ),
        "B08 extraction scope",
    )
    telemetry = extracted["usage"]
    passes = telemetry["passes"]
    require(
        telemetry["requested_model_id"] == wire.MODEL
        and set(passes) == {s + "_pass" for s in wire.PASSES},
        "B08 pass inventory",
    )
    for stage, call in zip(wire.PASSES, calls[:4], strict=True):
        row = passes[stage + "_pass"]
        usage = row["usage"]
        require(
            call["stage"] == stage
            and call["returned"] == row["returned_model_id"]
            and call["output"] == usage["output_tokens"]
            and call["cached"] == usage["cached_tokens"]
            and call["cached"] + call["uncached"] == usage["input_tokens"],
            "B08 pass usage",
        )
    return (
        [("node", r["node_id"]) for r in doc["nodes"]]
        + [("edge", r["edge_id"]) for r in doc["edges"]]
        + [
            ("source_observation", r["observation_id"])
            for r in doc.get("source_observations", [])
        ]
    )


def score(row, packet, calls):
    record, report = packet["record"], packet["report"]
    source = record["source"]
    pages.verify(row, source["document"], source["revision"], source)
    op = report["operation"]
    attempt = str(
        uuid5(
            NAMESPACE_URL,
            f"dungeonbuddy:markdown-reader:{record['revision_id']}:{record['work_id']}:1",
        )
    )
    require(
        record["key"] == row["key"]
        and report["source"] == source
        and op["current_revision"] is True
        and op["operation_id"] == record["operation_id"]
        and op["work_id"] == record["work_id"]
        and op["attempt_id"] == attempt
        and op["binding"] == record["binding"]
        and op["profile"] == record["profile"]
        and op["campaign_id"] == source["campaign"]
        and op["content_sha256"] == source["digest"]
        and op["page_revision"] == source["revision"]
        and packet["elapsed_ns"] > 0
        and calls,
        "B08 attempt",
    )
    publication.verify_binding(report["binding"], record["binding"])
    state = op["state"]
    settled = state == "finished"
    require(
        packet["done"] is settled
        and state in ("finished", "publishing", "failed", "unknown"),
        "B08 settlement",
    )
    if state in ("finished", "publishing"):
        extracted = report["extraction"]
        require(
            len(calls) >= 4
            and extracted["revision"] == source["revision"]
            and extracted["run"] == op["run_id"]
            and extracted["campaign"] == row["campaign"]
            and all(c["status"] == "completed" for c in calls),
            "B08 extraction",
        )
        expected = extraction_check(extracted, calls, settled, packet["error"])
    status = Counter()
    decisions = Counter()
    if settled:
        require(
            not packet["error"] and [tuple(x) for x in report["preview"]] == expected,
            "B08 unexpected selection",
        )
        journal = {}
        from types import SimpleNamespace

        for observed in report["candidates"]:
            candidate = observed["journal"]
            key = (candidate["kind"], candidate["candidate_id"])
            require(
                key not in journal
                and candidate["run_id"] == op["run_id"]
                and candidate["work_id"] == op["work_id"]
                and candidate["binding_version"] == report["binding"]["binding_version"]
                and (
                    candidate["state"] != "published"
                    or candidate["payload"]["binding"] == report["binding"]
                ),
                "B08 journal drift",
            )
            journal[key] = SimpleNamespace(**candidate)
            value = publication.classify(
                source, candidate, report["assertions"], report["evidence"]
            )
            require(value == observed["support"], "B08 support drift")
            status[value] += 1
            decisions[candidate["state"]] += 1
        publication.check_journal(
            [tuple(x) for x in report["preview"]],
            [x["ordinal"] for x in report["reader_rejections"]],
            journal,
        )
    else:
        require(
            not report["candidates"] and "unsettled" in report, "B08 incomplete journal"
        )
    return dict(
        key=row["key"],
        state=state,
        error=packet["error"],
        elapsed_ns=packet["elapsed_ns"],
        preview_campaign=report.get("extraction", {})
        .get("document", {})
        .get("campaign_id"),
        decisions=dict(decisions),
        unsettled={} if settled else pending_counts(report),
        support=dict(status),
        calls=calls,
    )


def run_page(root, out, row, work, record):
    from apps.live_control_server.services import automatic_markdown_reader as reader
    from apps.live_control_server.services.native_recap_preparation import ReviewRefused

    folder = out / row["key"]
    save(folder, "prepared", record)
    start = monotonic_ns()
    done, error = False, None
    try:
        with wire.capture(folder / "wire"):
            try:
                done = reader.read_markdown_import(root, work)
            except ReviewRefused as exc:
                error = exc.code
                if error != "candidate_document_scope_mismatch":
                    raise
    finally:
        save(
            folder,
            "outcome",
            dict(elapsed_ns=monotonic_ns() - start, done=done, error=error),
        )
        report = publication.collect(root, row, record)
        save(folder, "publication", json.loads(json.dumps(report, default=str)))
    return read_page(row, out)


def read_page(row, out):
    folder = out / row["key"]
    require(
        {p.name for p in folder.iterdir()}
        == {"prepared.json", "outcome.json", "publication.json", "wire"},
        "B08 page files",
    )

    def load(name):
        return json.loads((folder / (name + ".json")).read_bytes())

    return score(
        row,
        dict(record=load("prepared"), report=load("publication"), **load("outcome")),
        wire.readback(folder / "wire"),
    )


def pending_counts(report):
    counts = Counter()
    op = report["operation"]
    for item in report["unsettled"]:
        require(
            item["work_id"] == op["work_id"]
            and item["run_id"] == op["run_id"]
            and item["binding_version"] == report["binding"]["binding_version"],
            "B08 unsettled drift",
        )
        counts[item["state"]] += 1
    return dict(counts)


def private_paths(root):
    require(
        Path(os.environ["DMB_MANAGED_WORLD_DATA_ROOT"]).resolve() == root,
        "B08 lab root",
    )
    names = (
        "DUNGEONMIND_LIVE_SESSION_DIR",
        "DUNGEONMIND_WORLD_GRAPH_ROOT",
        "DMB_ARTIFACT_DATA_ROOT",
    )
    paths = [Path(os.environ[name]) for name in names]
    require(
        len(set(p.resolve() for p in paths)) == 3
        and all(
            p.is_dir()
            and not p.is_symlink()
            and p.resolve().parent == root
            and not any(p.iterdir())
            for p in paths
        ),
        "B08 private directory",
    )
    require(
        set(root.iterdir()) == set(paths) | {root / "clones.json"}
        and (root / "clones.json").is_file()
        and not (root / "clones.json").is_symlink(),
        "B08 lab contents",
    )


def construct(root, clones):
    import psycopg
    from evals.think_with_me.fixture import _database
    from evals.buddy_benchmark.cohort_capture import APP_DSN, CORE_DSN
    from evals.think_with_me.supplemental_run import LOCAL

    require(
        all(os.environ.get(k) == v for k, v in LOCAL.items())
        and not os.environ.get("OPENAI_BASE_URL")
        and os.environ.get("OPENAI_API_KEY"),
        "B08 local setup",
    )
    private_paths(root)
    app, core = clones["app"], clones["core"]
    require(app["database"] != core["database"], "B08 shared database")
    for clone, var, query, schema in zip(
        (app, core),
        (APP_DSN, CORE_DSN),
        (
            "SELECT version_num FROM application_state.schema_migrations",
            "SELECT version_num FROM dungeonmind.alembic_version",
        ),
        SCHEMAS,
        strict=True,
    ):
        with psycopg.connect(_database(clone, var)) as conn:
            require(conn.execute(query).fetchall() == [(schema,)], "B08 schema")
    return pages.stage(root, app, core, pages.inputs())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["prepare", "check", "run", "replay"])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--inventory-sha256")
    parser.add_argument("--lab", type=Path)
    args = parser.parse_args()
    gate = srd_research.policy()
    actual, frozen, entry, plan = registration(gate)
    folder = control.outside(args.folder)
    manifest = folder / "plan.json"
    if args.mode == "prepare":
        folder.mkdir(mode=0o700)
        control.write(manifest, plan)
        control.write(folder / "entry.json", entry)
        return
    require(
        gate.load(manifest) == plan
        and gate.load(gate.ROOT / "catalog.json")[FAMILY] == entry,
        "B08 registration",
    )
    params = (FAMILY, manifest, EVIDENCE, actual, frozen)
    with gate.experiment(*params, check=True):
        pass
    history = gate.ROOT / "receipts" / gate.fingerprint(FAMILY, actual, frozen)
    out = folder / "observed"

    def inventory():
        return {
            str(p.relative_to(out)): gate.digest(p)
            for p in out.rglob("*")
            if p.is_file() and p != out / "inventory.json"
        }

    def grade():
        scores = [read_page(r, out) for r in pages.inputs()]
        calls = [call["response_id"] for s in scores for call in s["calls"]]
        require(len(calls) == len(set(calls)), "B08 reused response")
        return scores

    if args.mode == "replay":
        control.verify_inventory(
            gate, out / "inventory.json", args.inventory_sha256, inventory()
        )
        (receipt,) = history.glob("*.json")
        require(
            gate.load(receipt)
            == dict(
                family=FAMILY,
                actual=actual,
                frozen=frozen,
                measurements=COUNTS,
                status="completed",
                plan=plan,
            )
            and receipt.stem == gate.load(out / "receipt.json")
            and grade() == gate.load(out / "score.json"),
            "B08 replay",
        )
        print(receipt.stem, gate.digest(out / "score.json"))
        return
    require(not out.exists() and not list(history.glob("*.json")), "B08 spent")
    if args.mode == "check":
        return
    root = control.outside(args.lab)
    jobs = []

    def build():
        require(
            len(list(history.glob("*.json"))) == 1
            and registration(gate) == (actual, frozen, entry, plan),
            "B08 drift",
        )
        jobs.extend(construct(root, gate.load(root / "clones.json")))
        require(len(jobs) == 2, "B08 construction")
        return COUNTS.copy()

    with gate.experiment(*params, construct=build) as receipt:
        require(
            gate.load(receipt)
            == dict(
                family=FAMILY,
                actual=actual,
                frozen=frozen,
                measurements=COUNTS,
                status="verified",
                plan=plan,
            ),
            "B08 admission",
        )
        save(out, "receipt", receipt.stem)
        scores = [
            run_page(root, out, row, *job)
            for row, job in zip(pages.inputs(), jobs, strict=True)
        ]
        require(scores == grade(), "B08 score replay")
        save(out, "score", scores)
        save(out, "inventory", inventory())
    print(receipt.stem, gate.digest(out / "inventory.json"))


if __name__ == "__main__":
    main()
