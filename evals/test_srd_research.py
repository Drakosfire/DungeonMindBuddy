"""Run with DUNGEON_RESEARCH_ROOT pointing at OverMind."""
import json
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
        bad = dict(self.plan, inherit=list(self.record["capabilities"]), changes={},
                   mode="comparison", repeat_reason="host changed")
        with self.assertRaisesRegex(ValueError, "Inheritance mismatch") as raised:
            self.gate.validate(self.record, bad, runner.PROFILE, self.plan["freeze"])
        for key in ("index", "seeds", "reranking", "dependencies", "tables", "decomposition"):
            self.assertIn(key, str(raised.exception))

    def test_3b_requires_ablation_and_repeat_reason(self):
        def check(**changes):
            self.gate.validate(self.record, dict(self.plan, **changes),
                               runner.PROFILE, self.plan["freeze"])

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
            (root / "catalog.json").write_text(json.dumps({"srd-retrieval": self.record}))
            plan = root / "plan"
            self.plan["evidence_sha256"] = self.record["evidence_sha256"]
            args = [str(plan), d, "server-bundle", str(evidence), "--output", "unused"]
            with patch.object(runner, "policy", return_value=self.gate), \
                    patch.object(self.gate, "ROOT", root), \
                    patch.object(runner, "inspect_run", return_value=self.plan["freeze"]), \
                    patch.object(runner, "launch") as launch:
                plan.write_text(json.dumps(self.plan))
                with self.assertRaisesRegex(ValueError, "Existing experiment"):
                    runner.main(args)
                launch.assert_not_called()
                self.plan["repeat_reason"] = "changed hardware"
                plan.write_text(json.dumps(self.plan))
                runner.main(args)
                launch.assert_called_once()
