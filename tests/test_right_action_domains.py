import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy

from evals.right_action_intent.domain_score import DOMAINS, HERE, labels, score


class DomainScoring(unittest.TestCase):
    def setUp(self):
        self.key = labels()
        self.rows = []
        for name, (digest, primary, _, action) in self.key.items():
            selected = primary or "run"
            vote = dict(selected=selected, probabilities={k: int(k == selected) for k in DOMAINS})
            self.rows.append(dict(id=name, input_sha256=digest, domain=vote, action=action))

    def test_reference_and_control(self):
        report = score(self.rows, self.key)
        self.assertEqual(report["cases"], 103)
        self.assertEqual(report["counts"], dict(
            correct=103, strict=98, acceptable=98, joint=98, domain_cases=98, unresolved=5))
        for row in self.rows:
            row["domain"] = None
        self.assertEqual(score(self.rows, self.key, control=True)["counts"], {"correct": 103})

    def test_alternative_and_original_action_are_independent(self):
        row = self.rows[11]
        row["domain"] = dict(selected="understand", probabilities={
            k: int(k == "understand") for k in DOMAINS})
        self.rows[0]["action"] = "read_source"
        self.rows[1].update(domain=None, action=None, failure="timeout")
        self.rows[4].update(action=None, failure="interrupted")
        counts = score(self.rows, self.key)["counts"]
        self.assertEqual((counts["strict"], counts["acceptable"], counts["joint"]), (96, 97, 95))
        self.assertEqual((counts["failed"], counts["wrong_action"]), (2, 1))

    def test_reject_unmatched_evidence(self):
        for change in (dict(domain=None), dict(action=None), dict(input_sha256="other"),
                       dict(failure="timeout"), dict(id=self.rows[1]["id"])):
            rows = deepcopy(self.rows)
            rows[0].update(change)
            with self.assertRaises(ValueError):
                score(rows, self.key)
        with self.assertRaises(ValueError):
            score(self.rows[1:], self.key)
        with self.assertRaises(ValueError):
            score(self.rows, self.key, control=True)

    def test_all_seven_weights(self):
        for bad in (float("nan"), -1, 2, True, None):
            self.rows[0]["domain"]["probabilities"]["run"] = bad
            with self.assertRaises(ValueError):
                score(self.rows, self.key)
        del self.rows[0]["domain"]["probabilities"]["run"]
        with self.assertRaises(ValueError):
            score(self.rows, self.key)

    def test_binding_and_duplicate_context(self):
        with self.assertRaises(ValueError):
            score([], {})
        original = json.loads((HERE / "domain-v1.json").read_bytes())
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "key.json"
            for field in ("fixture", "duplicate", "order"):
                data = deepcopy(original)
                if field == "fixture":
                    data["fixture_sha256"] = "wrong"
                elif field == "duplicate":
                    data["rows"][92][1] = "run"
                else:
                    data["rows"].reverse()
                path.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    labels(path)
        self.rows[0]["domain"]["probabilities"] = dict.fromkeys(DOMAINS, 0)
        with self.assertRaises(ValueError):
            score(self.rows, self.key)
