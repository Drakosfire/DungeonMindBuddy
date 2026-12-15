from types import SimpleNamespace
from unittest import TestCase
from .probes import walk_counts


class TraversalProbe(TestCase):
    def test_requires_distinct_supported_destination_and_working_walk(self):
        worker = SimpleNamespace(
            causal={"a": {"b": 2, "c": 5, "a": 3, "missing": 2}},
            view=SimpleNamespace(objects={k: SimpleNamespace(label=k) for k in "abc"}),
            supports={k: [k] for k in "abc"},
            traverse=lambda label, seeds: (seeds + ["c"], set()),
        )
        self.assertEqual(
            walk_counts(worker), dict(typed_edges=1, mechanics_links=1, walk_probe=0)
        )
        worker.traverse = lambda label, seeds: (seeds + ["b"], set())
        self.assertEqual(walk_counts(worker)["walk_probe"], 1)
        worker.supports["b"] = []
        self.assertEqual(walk_counts(worker)["typed_edges"], 0)
        worker.causal = {}
        self.assertEqual(
            walk_counts(worker), dict(typed_edges=0, mechanics_links=0, walk_probe=0)
        )
