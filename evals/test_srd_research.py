"""Run with DUNGEON_RESEARCH_ROOT pointing at OverMind."""

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from evals import srd_research as runner


class AdmissionTests(unittest.TestCase):
    def setUp(self):
        self.gate = runner.policy()
        self.plan = self.gate.load(Path(runner.__file__).with_suffix(".json"))
        self.record = self.gate.load(self.gate.ROOT / "catalog.json")["srd-retrieval"]

    def test_original_3b_cannot_claim_baseline_inheritance(self):
        bad = dict(
            self.plan,
            inherit=list(self.record["capabilities"]),
            changes={},
            mode="comparison",
            repeat_reason="host changed",
        )
        with self.assertRaisesRegex(ValueError, "Inheritance mismatch") as raised:
            self.gate.validate(self.record, bad, runner.PROFILE, self.plan["freeze"])
        for key in (
            "index",
            "seeds",
            "reranking",
            "dependencies",
            "tables",
            "decomposition",
        ):
            self.assertIn(key, str(raised.exception))

    def test_3b_requires_ablation_and_repeat_reason(self):
        def check(**changes):
            self.gate.validate(
                self.record,
                dict(self.plan, **changes),
                runner.PROFILE,
                self.plan["freeze"],
            )

        with self.assertRaisesRegex(ValueError, "Existing experiment"):
            check()
        with self.assertRaisesRegex(ValueError, "one replacement"):
            check(mode="comparison", repeat_reason="host changed")
        check(repeat_reason="host changed")

    def test_changed_runner_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            (folder / "runner.py").write_text("# changed")
            with self.assertRaisesRegex(ValueError, "runner.py"):
                runner.inspect_run(self.gate, folder, folder)

    def test_launch_boundary(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            evidence = root / "evidence"
            evidence.write_text("sample")
            self.record["evidence_sha256"] = self.gate.digest(evidence)
            (root / "catalog.json").write_text(
                json.dumps({"srd-retrieval": self.record})
            )
            plan = root / "plan"
            self.plan["evidence_sha256"] = self.record["evidence_sha256"]
            output = root / "output"
            (output / "benchmark").mkdir(parents=True)
            (output / "benchmark/queries.json").write_text("[]")
            args = [
                str(plan),
                d,
                "server-bundle",
                str(evidence),
                "--output",
                str(output),
            ]
            with (
                patch.dict(os.environ, PYTHONHASHSEED="0"),
                patch.object(runner, "construct") as build,
                patch.object(runner, "policy", return_value=self.gate),
                patch.object(self.gate, "ROOT", root),
                patch.object(runner, "inspect_run", return_value=self.plan["freeze"]),
                patch.object(runner, "launch") as launch,
            ):
                plan.write_text(json.dumps(self.plan))
                with self.assertRaisesRegex(ValueError, "Existing experiment"):
                    runner.main(args)
                launch.assert_not_called()
                self.plan["repeat_reason"] = "changed hardware"
                plan.write_text(json.dumps(self.plan))
                build.assert_not_called()
                observed = dict(
                    dense_rows=1,
                    lexical_terms=1,
                    linked_pairs=1,
                    rerank_scores=1,
                    grids=1,
                    walk_probe=0,
                    seed_count=1,
                    objects=1,
                    cited_passages=1,
                )
                build.return_value = ({"worker": 1}, observed)
                with self.assertRaisesRegex(ValueError, "walk_probe"):
                    runner.main(args)
                launch.assert_not_called()
                observed["walk_probe"] = 1
                runner.main(args)
                launch.assert_called_once_with({"worker": 1}, output, [])

    def test_paired_probe_requires_real_followup(self):
        from src.corpus.hybrid_retrieval import Passage, HybridRetriever

        worker = HybridRetriever(
            [Passage("a", "source", "1"), Passage("b", "target", "2")],
            [("a", "b")],
            lambda q, n: ["a"],
            lambda q, menu: list(range(len(menu))),
        )
        data = {"a": {"refs": ["#/tables/1"]}, "b": {"refs": []}}
        self.assertEqual(runner.measure(worker, data)["walk_probe"], 1)
        worker.rerank = lambda q, menu: [0] * len(menu)
        with self.assertRaisesRegex(ValueError, "Inactive paired reranker"):
            runner.measure(worker, data)
        worker.links.clear()
        with self.assertRaisesRegex(ValueError, "linked passage"):
            runner.measure(worker, data)
