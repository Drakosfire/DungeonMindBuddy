"""B06 offline reproduction. Invoke this file by path from the clean shipment."""

import argparse
import json
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from unittest.mock import patch

PRODUCT = "674202bd304d548134841920d44e0b625ca7c412"
BASE = "928166bb99eae23a9e3a818040fcacb88391b58a"
FAMILY = "buddy-canon-674202b"
EVIDENCE = Path("evals/pre-pi-inventory.md")
COMPONENTS = [
    "src/reducer/" + name + ".py"
    for name in ("canon_projection", "projection_compare", "scope_relevance")
] + ["src/contracts/schema_validation.py", "schemas/v0.1", "evals/canon_layering"]


def require(ok, label):
    if not ok:
        raise ValueError("B06 " + label)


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


def identify(gate, runner):
    from contracts import schema_validation
    from reducer import canon_projection, projection_compare, scope_relevance

    root = Path.cwd()
    clean()
    require(
        not git("diff", "--name-only", BASE, PRODUCT, "--", *COMPONENTS),
        "changed component",
    )
    require(
        sys.version_info[:3] == (3, 13, 12)
        and schema_validation.SCHEMA_DIR == root / "schemas/v0.1",
        "environment",
    )
    modules = (
        canon_projection,
        projection_compare,
        scope_relevance,
        schema_validation,
        runner,
    )
    paths = COMPONENTS[:4] + ["evals/canon_layering/run_benchmarks.py"]
    require(
        all(
            Path(m.__file__).resolve() == root / p
            for m, p in zip(modules, paths, strict=True)
        )
        and runner.project_entity_state is canon_projection.project_entity_state,
        "imports",
    )
    actual = {s: git("rev-parse", PRODUCT + ":" + s) for s in COMPONENTS}
    frozen = dict(
        product=PRODUCT,
        adapter=gate.digest(__file__),
        lock=gate.digest("uv.lock"),
        python="3.13.12",
        jsonschema=version("jsonschema"),
        referencing=version("referencing"),
        scenarios=7,
        determinism_runs=5,
    )
    common = dict(baseline=BASE, evidence_sha256=gate.digest(EVIDENCE), freeze=frozen)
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
        question="Does the pinned product still match all World and campaign projections?",
        prior_work="928166bb99e passed seven scenarios and all five rates at 1.0.",
        decision="Flag drift for investigation. No promotion or graph retrieval claim.",
        success="Seven original matches, all five original rates at 1.0 and five identical determinism hashes.",
        repeat_reason="Need current product measurements with raw replayable projections and a fresh receipt on the pinned shipment.",
    )
    return actual, frozen, entry, plan


def evaluate(runner, rows, manifest, thresholds):
    scenarios = manifest["scenarios"]
    n = thresholds["determinism_runs"]
    require(len(scenarios) == 7 and n == 5 and len(rows) == 42, "incomplete passes")
    hashes = []
    for start in range(0, len(rows), 7):
        batch = rows[start : start + 7]
        for r, s in zip(batch, scenarios, strict=True):
            key = s["id"]
            require(
                (key, s["campaign_id"]) == (r["scenario_id"], r["campaign_id"]), "order"
            )
            for layer, file in (
                ("world", "world"),
                ("campaign", "campaign_" + s["campaign_id"]),
            ):
                expected = runner._load_json(
                    runner.SCENARIOS_DIR
                    / key
                    / "expected"
                    / (file + "_projection.json")
                )
                actual = r[layer + "_projection"]
                runner.assert_attribute_keys_match_golden_contract(
                    actual_projection=actual, expected_projection=expected, label=key
                )
                require(
                    expected == r["expected_" + layer]
                    and r[layer + "_match"]
                    is (runner.normalize_projection_for_compare(actual) == expected),
                    "gold",
                )
            require(r["pass"] is (r["world_match"] and r["campaign_match"]), "verdict")
        if start:
            hashes.append(
                runner._canonical_hash(
                    {
                        r["scenario_id"]: {
                            k: r[k] for k in ("world_projection", "campaign_projection")
                        }
                        for r in batch
                    }
                )
            )
    primary = rows[:7]
    stable = len(set(hashes)) == 1
    metrics = dict(
        layer_isolation_accuracy=runner._metric_layer_isolation(primary),
        decision_scope_correctness=runner._metric_decision_scope(primary),
        provenance_completeness=runner._metric_provenance_completeness(primary),
        conflict_detection_seeded=runner._metric_conflict_detection_seeded(primary),
        determinism_hash_match_rate=float(stable),
    )
    passed = all(r["pass"] for r in primary) and all(
        v >= thresholds[k] for k, v in metrics.items()
    )
    fields = (
        "scenario_id",
        "campaign_id",
        "elapsed_ms",
        "world_match",
        "campaign_match",
        "pass",
    )
    return dict(
        results=[{k: r[k] for k in fields} for r in primary],
        metrics=metrics,
        phase_pass=passed,
        thresholds=thresholds,
    ), dict(runs=n, hashes=hashes, stable=stable)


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
    from evals.canon_layering import run_benchmarks as runner

    gate = srd_research.policy()
    actual, frozen, entry, plan = identify(gate, runner)
    folder = args.folder.resolve()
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
        result, det = evaluate(
            runner,
            [gate.load(out / f"case-{i}.json") for i in range(42)],
            gate.load(runner.MANIFEST_PATH),
            gate.load(runner.THRESHOLDS_PATH),
        )
        require(
            result == gate.load(out / "results.json")
            and det == gate.load(out / "determinism_hash_report.json"),
            "score",
        )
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
        original = runner._run_scenario
        rows = []

        def capture(**kwargs):
            row = original(**kwargs)
            write(out / f"case-{len(rows)}.json", row)
            rows.append(row)
            return row

        with (
            patch.object(runner, "OUT_DIR", out),
            patch.object(runner, "_run_scenario", capture),
        ):
            code = runner.main()

        require(code == int(not audit()["phase_pass"]), "exit")
        write(out / "inventory.json", inventory())
    print(receipt.stem, gate.digest(out / "inventory.json"))


if __name__ == "__main__":
    main()
