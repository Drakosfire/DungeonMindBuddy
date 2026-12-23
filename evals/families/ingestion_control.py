"""B08 offline reproduction. Invoke this file by path from the clean shipment."""

import argparse
import hashlib
import json
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from unittest.mock import patch

PRODUCT = "674202bd304d548134841920d44e0b625ca7c412"
BASE = "928166bb99eae23a9e3a818040fcacb88391b58a"
FAMILY = "buddy-mirathorn-control-674202b"
EVIDENCE_BLOB = "536707303e51822224db21add1344dc5bcc33c92"
COMPONENTS = [
    "src/reducer",
    "src/ingestion",
    "src/contracts/schema_validation.py",
    "src/contracts/temporal_tick_gate.py",
    "schemas/v0.1",
    "evals/llm_ingestion_slice",
]


def require(ok, label):
    if not ok:
        raise ValueError("B08 " + label)


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def clean():
    require(
        git("rev-parse", "HEAD") == PRODUCT
        and not git("status", "--porcelain", "--untracked-files=all", "--ignored"),
        "dirty or wrong product",
    )


def verify_inventory(gate, path, digest, observed):
    require(digest == gate.digest(path) and observed == gate.load(path), "inventory")


def sources(runner, gate):
    manifest = gate.load(runner.MANIFEST_PATH)
    files = manifest["sources"]
    require(set(files) == {"world_markdown", "campaign_markdown"}, "source inventory")
    for row in files.values():
        path = Path(row["path"])
        require(
            path.resolve().is_relative_to(Path.cwd() / "corpus")
            and gate.digest(path) == row["sha256"],
            "source bytes",
        )
    return files


def identify(gate, runner):
    from ingestion import event_sourced_slice as engine
    from contracts import schema_validation, temporal_tick_gate
    from reducer import canon_projection
    from evals.llm_ingestion_slice import score_gold

    clean()
    files = sources(runner, gate)
    paths = [*COMPONENTS, *(r["path"] for r in files.values())]
    require(
        not git("diff", "--name-only", BASE, PRODUCT, "--", *paths), "component drift"
    )
    require(
        sys.version_info[:3] == (3, 13, 12)
        and runner.ROOT == Path.cwd()
        and schema_validation.SCHEMA_DIR == Path.cwd() / "schemas/v0.1",
        "environment",
    )
    for mod in [
        runner,
        score_gold,
        engine,
        schema_validation,
        temporal_tick_gate,
        canon_projection,
    ]:
        prefix = "" if mod.__name__.startswith("evals.") else "src/"
        require(
            Path(mod.__file__).resolve()
            == Path.cwd() / (prefix + mod.__name__.replace(".", "/") + ".py"),
            "foreign imports",
        )
    require(
        runner.build_mirathorn_event_slice is engine.build_mirathorn_event_slice
        and len(engine._EVIDENCE_SEEDS) == 6,
        "product binding",
    )
    actual = {s: git("rev-parse", PRODUCT + ":" + s) for s in COMPONENTS}
    frozen = dict(
        product=PRODUCT,
        adapter=gate.digest(__file__),
        python=gate.digest(sys.executable),
        dependencies={
            name: version(name)
            for name in ("blake3", "jsonschema", "referencing", "pydantic")
        },
        lock=gate.digest("uv.lock"),
        sources=files,
        anchors=6,
        runs=1,
        provider_calls=0,
        viability=gate.load(runner.VIABILITY_THRESHOLDS_PATH),
        gold=runner.GOLD_SCORE_THRESHOLDS,
    )
    evidence = subprocess.check_output(["git", "cat-file", "blob", EVIDENCE_BLOB])
    common = dict(baseline=BASE, evidence_sha256=hashlib.sha256(evidence).hexdigest(), freeze=frozen)
    entry = dict(
        common,
        known=[],
        capabilities=actual,
        construction={k: {v: ["verified_inputs"]} for k, v in actual.items()},
    )
    plan = dict(
        common,
        mode="reproduction",
        inherit=sorted(actual),
        changes={},
        question="Do the unchanged deterministic ingestion gates still hold and which evidence is sourced rather than fallback?",
        prior_work="Archived A V B C D passed including 0.3333 density and one conflict. The historical harness uses fixed seeds and states.",
        decision="Report component drift and missing source anchors separately. No live extraction, publication or general ingestion credit.",
        success="Retain all original gates including short circuits and warnings. Independently locate all six seed texts in their respective source files.",
        repeat_reason="First receipt at this pinned product revision for the deterministic control including an independent source-line audit.",
    )
    return actual, frozen, entry, plan


def anchors(seeds, units, texts):
    require(
        len(seeds) == len(units)
        and len({u["evidence_id"] for u in units}) == len(units),
        "evidence count",
    )
    result = []
    for seed, unit in zip(seeds, units, strict=True):
        lines = texts[seed.canon_layer].splitlines()
        matches = [
            i for i, line in enumerate(lines, 1) if seed.anchor in line.strip().lower()
        ]
        expected = lines[matches[0] - 1].strip() if matches else seed.fallback_text
        require(
            unit["evidence_id"] == seed.evidence_id
            and unit["document_id"] == seed.document_id
            and unit["canon_layer"] == seed.canon_layer
            and unit["text"] == expected,
            "evidence identity",
        )
        result.append(
            dict(
                id=seed.evidence_id,
                layer=seed.canon_layer,
                line=matches[0] if matches else None,
                matches=len(matches),
                fallback=not matches,
                span_exact=bool(
                    matches
                    and unit["line_span"] == dict(start=matches[0], end=matches[0])
                ),
            )
        )
    return result


def outside(folder):
    path = folder.resolve()
    require(not path.is_relative_to(Path.cwd()), "private output inside product")
    return path


def exact_outputs(out, produced, extra):
    require(
        all(f.is_file() and not f.is_symlink() for f in out.iterdir())
        and {f.name for f in out.iterdir()}
        == set(produced) | {"receipt.json", "timing.json"} | set(extra),
        "unexpected outputs",
    )


def evaluate(runner, out, gate, extra=()):
    from ingestion import event_sourced_slice as engine

    payload = gate.load(out / "run_payload.json")
    texts = {
        k.removesuffix("_markdown"): Path(row["path"]).read_text(encoding="utf-8")
        for k, row in sources(runner, gate).items()
    }
    evidence = anchors(engine._EVIDENCE_SEEDS, payload["evidence_units"], texts)
    # Grade retained events with the original gate ordering, without rebuilding the payload.
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as tmp:
        with (
            patch.object(runner, "OUTPUT_DIR", Path(tmp)),
            patch.object(runner, "run_slice", lambda: payload),
        ):
            code = runner.main()
        exact_outputs(out, [f.name for f in Path(tmp).iterdir()], extra)
        for f in Path(tmp).iterdir():
            require(f.read_bytes() == (out / f.name).read_bytes(), "replay " + f.name)
    report = gate.load(out / "gate_report.json")
    require(code == int(not report["overall_pass"]), "grade exit")
    return dict(
        overall=report["overall_pass"],
        anchors=evidence,
        gates=[
            dict(name=g["name"], passed=g["pass"], metrics=g.get("metrics", {}))
            for g in report["gates"]
        ],
    )


def write(path, value):
    with path.open("x") as f:
        json.dump(value, f, sort_keys=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["prepare", "check", "run", "replay"])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--inventory-sha256")
    args = parser.parse_args()
    clean()
    from evals import srd_research
    from evals.llm_ingestion_slice import run_slice as runner

    gate = srd_research.policy()
    actual, frozen, entry, plan = identify(gate, runner)
    folder = outside(args.folder)
    manifest = folder / "plan.json"
    if args.mode == "prepare":
        folder.mkdir()
        write(manifest, plan)
        write(folder / "entry.json", entry)
        return
    require(
        gate.load(manifest) == plan
        and gate.load(gate.ROOT / "catalog.json")[FAMILY] == entry,
        "registration",
    )
    params = (FAMILY, manifest, EVIDENCE, actual, frozen)
    with gate.experiment(*params, check=True):
        pass
    history = gate.ROOT / "receipts" / gate.fingerprint(FAMILY, actual, frozen)
    out = folder / "observed"

    def inventory():
        return {
            f.name: gate.digest(f) for f in out.iterdir() if f.name != "inventory.json"
        }

    def audit():
        extra = ["summary.json"]
        if args.mode == "replay":
            extra.append("inventory.json")
        result = evaluate(runner, out, gate, extra)
        require(result == gate.load(out / "summary.json"), "score")
        return result

    if args.mode == "replay":
        verify_inventory(
            gate, out / "inventory.json", args.inventory_sha256, inventory()
        )
        (receipt,) = history.glob("*.json")
        require(
            gate.load(receipt)
            == dict(
                plan=plan,
                family=FAMILY,
                actual=actual,
                frozen=frozen,
                measurements=dict(verified_inputs=len(actual)),
                status="completed",
            )
            and gate.load(out / "receipt.json") == receipt.stem,
            "receipt",
        )
        print(json.dumps(audit(), sort_keys=True))
        return
    require(not out.exists() and not list(history.glob("*.json")), "already used")
    if args.mode == "check":
        return

    def construct():
        require(
            len(list(history.glob("*.json"))) == 1
            and identify(gate, runner) == (actual, frozen, entry, plan),
            "construction",
        )
        return dict(verified_inputs=len(actual))

    with gate.experiment(*params, construct=construct) as receipt:
        out.mkdir()
        write(out / "receipt.json", receipt.stem)
        from time import monotonic

        start = monotonic()
        with patch.object(runner, "OUTPUT_DIR", out):
            code = runner.main()
        write(out / "timing.json", dict(seconds=monotonic() - start))
        write(out / "summary.json", evaluate(runner, out, gate))
        require(code == int(not audit()["overall"]), "exit")
        write(out / "inventory.json", inventory())
    print(receipt.stem, gate.digest(out / "inventory.json"))


if __name__ == "__main__":
    main()
