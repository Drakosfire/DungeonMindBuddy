"""Checks for the isolated Graph comparison. No inference or database."""

import hashlib
import subprocess
import unittest
from unittest.mock import patch

from . import run


class BindingGate(unittest.TestCase):
    def historical_inputs(self, gate, frozen):
        # Only tests read history. The live runner must reject a changed checkout.
        record = gate.load(gate.ROOT / "catalog.json")[run.FAMILY]
        ref = "b49b56d8048e0f362681737331e78be79a695faf"

        def digest(path):
            data = subprocess.check_output(
                ["git", "show", f"{ref}:{path.relative_to(run.ROOT)}"], cwd=run.ROOT
            )
            return hashlib.sha256(data).hexdigest()

        self.assertEqual(digest(run.EVIDENCE), record["evidence_sha256"])
        return dict(frozen, control=digest(run.PRODUCT))

    def test_no_expected_values_or_other_metadata(self):
        state = run.request_state(["Ada", "Bay"], ["Earlier", "Now"])
        self.assertEqual(
            state,
            dict(
                objects={"a": "Ada", "b": "Bay"},
                previous_user_messages=["Earlier"],
                request="Now",
            ),
        )

    def test_wrong_direction_is_not_a_miss(self):
        self.assertEqual(
            run.grade(["Bay", "leads", "Ada"], ["Ada", "leads", "Bay"]), "direction"
        )
        self.assertEqual(run.grade(["Bay", "leads", "Ada"], None), "unrequested")

    def test_actual_policy_and_frozen_inputs(self):
        gate = run.policy()
        for arm in ("command", "finite", "selective", "writer"):
            actual, frozen = run.facts(gate, arm)
            manifest = run.HERE / (arm + ".json")
            record = gate.load(gate.ROOT / "catalog.json")[run.FAMILY]
            frozen = self.historical_inputs(gate, frozen)
            with self.assertRaisesRegex(ValueError, "Existing experiment"):
                gate.validate(record, gate.load(manifest), actual, frozen)
            gate.validate(
                record,
                dict(gate.load(manifest), repeat_reason="Validation only"),
                actual,
                frozen,
            )
            with self.assertRaisesRegex(ValueError, "Frozen"):
                with gate.experiment(
                    run.FAMILY,
                    manifest,
                    run.EVIDENCE,
                    actual,
                    dict(frozen, cases="altered"),
                    check=True,
                ):
                    self.fail("Changed inputs accepted")
            with self.assertRaisesRegex(ValueError, "Inheritance"):
                with gate.experiment(
                    run.FAMILY,
                    manifest,
                    run.EVIDENCE,
                    dict(actual, effects="on"),
                    frozen,
                    check=True,
                ):
                    self.fail("Undeclared effect accepted")

    def test_no_inference_by_default(self):
        from contextlib import nullcontext

        gate = run.policy()
        with (
            patch("sys.argv", ["run", "finite"]),
            patch.object(run, "policy", return_value=gate),
            patch.object(
                gate, "experiment", return_value=nullcontext(None)
            ) as admission,
            patch.object(run, "capture") as capture,
        ):
            run.main()
            admission.assert_called_once()
            self.assertIs(admission.call_args.kwargs["check"], True)
            capture.assert_not_called()

    def test_known_work_stops_before_inference(self):
        gate = run.policy()
        record = gate.load(gate.ROOT / "catalog.json")[run.FAMILY]
        _, frozen = run.facts(gate, "command")
        reason = "Existing experiment" if frozen == record["freeze"] else "Frozen"
        with (
            patch("sys.argv", ["run", "command"]),
            patch.object(run, "capture") as capture,
        ):
            with self.assertRaisesRegex(ValueError, reason):
                run.main()
            capture.assert_not_called()

    def test_advice_requires_reviewed_implementation(self):
        from . import advice

        gate = run.policy()
        record = gate.load(gate.ROOT / "catalog.json")[run.FAMILY]
        actual, frozen = run.facts(
            gate, "finite-advice-" + gate.digest(advice.__file__)
        )
        frozen = self.historical_inputs(gate, frozen)
        plan = gate.load(run.HERE / "advice.json")
        with self.assertRaisesRegex(ValueError, "Existing experiment"):
            gate.validate(record, plan, actual, frozen)
        gate.validate(
            record, dict(plan, repeat_reason="Validation only"), actual, frozen
        )
        with self.assertRaisesRegex(ValueError, "Incorrect or unexplained"):
            gate.validate(record, plan, dict(actual, binding="changed"), frozen)

    def test_advice_rejects_authorization_even_when_binding_declines(self):
        from .verify import verify

        cases = run.policy().load(run.HERE / "cases.json")
        rows = []
        for index, (_, _, expected) in enumerate(cases):
            intent = {8: "page", 13: "advice"}.get(
                index, "connect" if expected else "discuss"
            )
            rows.append(
                dict(
                    index=index,
                    intent=intent,
                    calls=[{}] * (1 + int(expected is not None)),
                    prediction=expected,
                    grade="correct",
                )
            )
        verify(rows)
        rows[13].update(intent="connect", calls=[{}, {}])
        with self.assertRaisesRegex(ValueError, "Wrong intent at case 14"):
            verify(rows)
